"""Medical documents: upload validation, encryption at rest, download, text, CRUD (API §5)."""

from __future__ import annotations

import hashlib
import io

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.time import utcnow
from app.models import AuditLog, MedicalDocument, OcrStatus, Role, TextSource, User
from app.models.sharing import permission_documents
from app.services import storage, text_extraction
from app.services.document_service import content_disposition, sanitize_filename
from tests.factories import auth_headers, make_grant, make_user

PDF_TEXT = "Compte rendu FICTIF - glycemie 1,05 g/L - controle dans 3 mois"
AI_SUMMARY = {
    "summary": "Résumé fictif",
    "key_points": [],
    "dates": [],
    "limitations": [],
    "grounding": {"items_total": 0, "items_verified": 0, "items_rejected": 0},
    "model": "fake-model",
    "prompt_version": "test",
    "generated_at": "2026-11-29T10:00:00+00:00",
    "disclaimer": "Données fictives",
}


def make_pdf(text: str | None = PDF_TEXT, pages: int = 1, **save_options: object) -> bytes:
    import pymupdf

    doc = pymupdf.open()
    for _ in range(pages):
        page = doc.new_page()
        if text:
            page.insert_text((72, 72), text)
    data = doc.tobytes(**save_options)
    doc.close()
    return data


def make_png() -> bytes:
    from PIL import Image

    buffer = io.BytesIO()
    Image.new("RGB", (64, 32), "white").save(buffer, "PNG")
    return buffer.getvalue()


def upload(
    client: TestClient,
    user: User,
    content: bytes,
    *,
    filename: str = "compte-rendu.pdf",
    content_type: str = "application/pdf",
    **fields: object,
):
    data = {"title": "Compte rendu fictif", "category": "medical_report", **fields}
    return client.post(
        "/api/documents",
        headers=auth_headers(user),
        files={"file": (filename, content, content_type)},
        data={k: str(v) for k, v in data.items()},
    )


def actions(db, **where: object) -> list[str]:
    db.expire_all()
    stmt = select(AuditLog).order_by(AuditLog.id)
    for column, value in where.items():
        stmt = stmt.where(getattr(AuditLog, column) == value)
    return [row.action for row in db.scalars(stmt)]


@pytest.fixture(autouse=True)
def _no_tesseract(monkeypatch: pytest.MonkeyPatch) -> None:
    """Deterministic OCR state: behave as on the dev machine (Tesseract not installed)."""
    monkeypatch.setattr(text_extraction, "tesseract_command", lambda: None)


# ---- upload, encryption at rest, download ------------------------------------------------------


def test_pdf_upload_extracts_text_encrypts_and_downloads(client: TestClient, db) -> None:
    patient = make_user(db)
    pdf = make_pdf()
    r = upload(
        client, patient, pdf, filename="../../Résultat analyse.exe", document_date="2026-11-02"
    )
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["mime_type"] == "application/pdf" and body["size_bytes"] == len(pdf)
    assert body["sha256"] == hashlib.sha256(pdf).hexdigest()
    assert body["original_filename"] == "Résultat analyse.pdf"  # base name + real extension
    assert body["text_source"] == "pdf_text" and body["ocr_status"] == "not_needed"
    assert body["has_text"] and "glycemie 1,05 g/L" in body["text_content"]
    assert body["document_date"] == "2026-11-02" and body["ai_summary"] is None

    row = db.get(MedicalDocument, body["id"])
    on_disk = storage.raw_encrypted_bytes(row.stored_filename)
    assert on_disk != pdf and b"%PDF" not in on_disk and b"glycemie" not in on_disk
    assert row.is_encrypted

    inline = client.get(f"/api/documents/{body['id']}/file", headers=auth_headers(patient))
    assert inline.status_code == 200 and inline.content == pdf
    assert inline.headers["content-type"] == "application/pdf"
    assert inline.headers["content-disposition"] == (
        "inline; filename=\"Resultat analyse.pdf\"; filename*=UTF-8''R%C3%A9sultat%20analyse.pdf"
    )
    attachment = client.get(
        f"/api/documents/{body['id']}/file?disposition=attachment", headers=auth_headers(patient)
    )
    assert attachment.headers["content-disposition"].startswith("attachment; ")
    assert actions(db, patient_id=patient.id) == [
        "document.upload",
        "document.download",
        "document.download",
    ]


def test_png_upload_reports_ocr_unavailable(client: TestClient, db) -> None:
    patient = make_user(db)
    r = upload(client, patient, make_png(), filename="scan.png", content_type="image/png")
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["mime_type"] == "image/png"
    assert body["ocr_status"] == "unavailable" and body["text_source"] == "none"
    assert body["has_text"] is False and body["text_content"] is None


def test_manual_text_wins_over_extraction(client: TestClient, db) -> None:
    patient = make_user(db)
    r = upload(client, patient, make_pdf(), manual_text="  Texte saisi\x00 par le patient  ")
    body = r.json()
    assert body["text_source"] == "manual" and body["ocr_status"] == "not_needed"
    assert body["text_content"] == "Texte saisi par le patient"


def test_type_is_detected_from_magic_bytes(client: TestClient, db) -> None:
    patient = make_user(db)
    disguised = b"MZ\x90\x00\x03\x00\x00\x00\x04\x00" + b"\x00" * 200  # Windows executable
    r = upload(client, patient, disguised, filename="analyse.pdf", content_type="application/pdf")
    assert r.status_code == 415 and r.json()["error"]["code"] == "unsupported_file_type"
    # a real PDF declared as an image is still stored as a PDF
    r = upload(client, patient, make_pdf(), filename="photo.jpg", content_type="image/jpeg")
    assert r.status_code == 201 and r.json()["mime_type"] == "application/pdf"
    assert r.json()["original_filename"] == "photo.pdf"
    assert db.scalar(select(func.count()).select_from(MedicalDocument)) == 1


def test_oversized_upload_is_refused(
    client: TestClient, db, monkeypatch: pytest.MonkeyPatch
) -> None:
    patient = make_user(db)
    monkeypatch.setattr(get_settings(), "max_upload_mb", 1)
    limit = get_settings().max_upload_bytes
    r = upload(client, patient, b"%PDF-1.7\n" + b"0" * limit)  # read in chunks, limit + 9 bytes
    assert r.status_code == 413 and r.json()["error"]["code"] == "file_too_large"
    # far above the limit: refused from Content-Length, before parsing and authentication
    r = client.post(
        "/api/documents",
        files={"file": ("gros.pdf", b"%PDF-1.7\n" + b"0" * (4 * limit), "application/pdf")},
        data={"title": "Gros fichier", "category": "other"},
    )
    assert r.status_code == 413 and r.json()["error"]["code"] == "file_too_large"
    assert db.scalar(select(func.count()).select_from(MedicalDocument)) == 0


@pytest.mark.parametrize(
    ("content", "content_type"),
    [
        (b"%PDF-1.7\nthis is not really a pdf", "application/pdf"),
        (b"", "application/pdf"),
        (b"\x89PNG\r\n\x1a\n" + b"corrupted image data", "image/png"),
    ],
    ids=["corrupt-pdf", "empty", "corrupt-png"],
)
def test_invalid_files_are_refused(client: TestClient, db, content: bytes, content_type) -> None:
    patient = make_user(db)
    r = upload(client, patient, content, content_type=content_type)
    assert r.status_code == 422 and r.json()["error"]["code"] == "invalid_file"


def test_password_protected_pdf_is_refused(client: TestClient, db) -> None:
    import pymupdf

    patient = make_user(db)
    locked = make_pdf(encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="u-1234", owner_pw="o-1234")
    r = upload(client, patient, locked)
    assert r.status_code == 422 and r.json()["error"]["code"] == "invalid_file"


def test_upload_roles_and_form_validation(client: TestClient, db) -> None:
    patient = make_user(db)
    other = make_user(db)
    for role in (Role.doctor, Role.admin, Role.caregiver):
        r = upload(client, make_user(db, role=role), make_pdf())
        assert r.status_code == 403 and r.json()["error"]["code"] == "forbidden_role"
    r = client.post(
        "/api/documents",
        files={"file": ("a.pdf", make_pdf(), "application/pdf")},
        data={"title": "Sans jeton", "category": "other"},
    )
    assert r.status_code == 401
    r = upload(client, patient, make_pdf(), title=" ")
    assert r.status_code == 422 and r.json()["error"]["code"] == "validation_error"
    r = upload(client, patient, make_pdf(), category="radiography")
    assert r.status_code == 422
    foreign = client.post(
        "/api/consultations",
        headers=auth_headers(other),
        json={"consulted_at": "2026-10-01T10:00:00"},
    ).json()
    r = upload(client, patient, make_pdf(), consultation_id=foreign["id"])
    assert r.status_code == 404 and r.json()["error"]["code"] == "consultation_not_found"


# ---- ownership, listing, update, delete --------------------------------------------------------


def test_documents_are_private_to_their_owner(client: TestClient, db) -> None:
    owner = make_user(db)
    intruder = make_user(db)
    doc_id = upload(client, owner, make_pdf()).json()["id"]
    h = auth_headers(intruder)
    assert client.get("/api/documents", headers=h).json() == []
    for method, path in [
        ("GET", f"/api/documents/{doc_id}"),
        ("PATCH", f"/api/documents/{doc_id}"),
        ("DELETE", f"/api/documents/{doc_id}"),
        ("GET", f"/api/documents/{doc_id}/file"),
        ("POST", f"/api/documents/{doc_id}/extract-text"),
    ]:
        r = client.request(method, path, headers=h, json={"title": "Piratage"})
        assert r.status_code == 404, (method, path)
        assert r.json()["error"]["code"] == "document_not_found"
    doctor = make_user(db, role=Role.doctor)
    assert client.get("/api/documents", headers=auth_headers(doctor)).status_code == 403


def test_list_filters_and_order(client: TestClient, db) -> None:
    patient = make_user(db)
    h = auth_headers(patient)
    consultation = client.post(
        "/api/consultations", headers=h, json={"consulted_at": "2026-10-01T10:00:00"}
    ).json()
    lab = upload(client, patient, make_pdf(), title="Bilan sanguin", category="lab_result")
    prescription = upload(
        client,
        patient,
        make_pdf(),
        title="Ordonnance",
        category="prescription",
        notes="Renouvellement fictif",
        manual_text="Paracétamol (exemple fictif)",
        consultation_id=consultation["id"],
    )
    lab_id, presc_id = lab.json()["id"], prescription.json()["id"]

    def ids(query: str = "") -> list[int]:
        r = client.get(f"/api/documents{query}", headers=h)
        assert r.status_code == 200
        return [d["id"] for d in r.json()]

    assert ids() == [presc_id, lab_id]  # newest first
    assert ids("?category=lab_result") == [lab_id]
    assert ids("?q=GLYCÉMIE") == [lab_id]  # extracted text, case/accent-insensitive
    assert ids("?q=renouvellement") == [presc_id]  # notes
    assert ids("?q=paracetamol") == [presc_id]  # manual text
    assert ids(f"?consultation_id={consultation['id']}") == [presc_id]
    assert "text_content" not in client.get("/api/documents", headers=h).json()[0]


def test_patch_text_marks_manual_and_clears_summary(client: TestClient, db) -> None:
    patient = make_user(db)
    h = auth_headers(patient)
    doc_id = upload(client, patient, make_pdf()).json()["id"]
    row = db.get(MedicalDocument, doc_id)
    row.ai_summary = AI_SUMMARY
    row.ai_summary_generated_at = utcnow()
    db.commit()

    r = client.patch(f"/api/documents/{doc_id}", headers=h, json={"title": "Nouveau titre"})
    assert r.status_code == 200 and r.json()["has_ai_summary"] is True
    assert r.json()["ai_summary"]["summary"] == "Résumé fictif"

    r = client.patch(f"/api/documents/{doc_id}", headers=h, json={"text_content": "Texte corrigé"})
    body = r.json()
    assert body["text_source"] == "manual" and body["text_content"] == "Texte corrigé"
    assert body["ai_summary"] is None and body["has_ai_summary"] is False
    db.expire_all()
    assert db.get(MedicalDocument, doc_id).ai_summary_generated_at is None

    r = client.patch(f"/api/documents/{doc_id}", headers=h, json={"text_content": "   "})
    assert r.json()["has_text"] is False and r.json()["text_source"] == "none"
    r = client.patch(f"/api/documents/{doc_id}", headers=h, json={"title": "x"})
    assert r.status_code == 422
    assert "document.update" in actions(db, patient_id=patient.id)


def test_delete_removes_file_and_grant_links(client: TestClient, db) -> None:
    patient = make_user(db)
    doctor = make_user(db, role=Role.doctor)
    doc_id = upload(client, patient, make_pdf()).json()["id"]
    row = db.get(MedicalDocument, doc_id)
    stored = row.stored_filename
    make_grant(db, patient, doctor, documents=[row])

    r = client.delete(f"/api/documents/{doc_id}", headers=auth_headers(patient))
    assert r.status_code == 204 and r.content == b""
    with pytest.raises(AppError) as gone:
        storage.read_file(stored)
    assert gone.value.status_code == 404
    db.expire_all()
    links = select(func.count()).select_from(permission_documents)
    assert db.scalar(links.where(permission_documents.c.document_id == doc_id)) == 0
    assert client.get(f"/api/documents/{doc_id}", headers=auth_headers(patient)).status_code == 404
    assert actions(db, patient_id=patient.id)[-1] == "document.delete"


def test_extract_text_reruns_without_wiping_manual_text(client: TestClient, db) -> None:
    patient = make_user(db)
    h = auth_headers(patient)
    pdf_id = upload(client, patient, make_pdf(), manual_text="Texte saisi").json()["id"]
    r = client.post(f"/api/documents/{pdf_id}/extract-text", headers=h)
    assert r.status_code == 200
    assert r.json()["text_source"] == "pdf_text" and "glycemie" in r.json()["text_content"]

    png_id = upload(
        client,
        patient,
        make_png(),
        filename="scan.png",
        content_type="image/png",
        manual_text="Résultat recopié à la main",
    ).json()["id"]
    r = client.post(f"/api/documents/{png_id}/extract-text", headers=h)
    body = r.json()
    assert body["ocr_status"] == "unavailable"
    assert body["text_source"] == "manual" and body["text_content"] == "Résultat recopié à la main"


# ---- pure helpers ------------------------------------------------------------------------------


def test_filename_sanitising_and_content_disposition() -> None:
    assert sanitize_filename("../../etc/passwd.exe", "application/pdf") == "passwd.pdf"
    assert sanitize_filename("C:\\Users\\x\\scan.JPG", "image/jpeg") == "scan.JPG"
    assert sanitize_filename("photo", "image/png") == "photo.png"
    assert sanitize_filename("  ...  ", "application/pdf") == "document.pdf"
    assert sanitize_filename('a<b>:"c".pdf', "application/pdf") == "a_b_c_.pdf"
    assert sanitize_filename(None, "image/webp") == "document.webp"
    assert len(sanitize_filename("x" * 400 + ".pdf", "application/pdf")) == 200
    assert content_disposition('rapport "final".pdf', "attachment") == (
        "attachment; filename=\"rapport _final_.pdf\"; filename*=UTF-8''rapport%20%22final%22.pdf"
    )


def test_extract_text_never_raises_and_maps_statuses(monkeypatch: pytest.MonkeyPatch) -> None:
    extract = text_extraction.extract_text
    garbage = extract(b"%PDF-1.7 garbage", "application/pdf")
    assert (garbage.text, garbage.ocr_status) == (None, OcrStatus.failed)

    scanned = make_pdf(text=None)
    unavailable = extract(scanned, "application/pdf")
    assert unavailable.text is None and unavailable.ocr_status == OcrStatus.unavailable
    assert unavailable.pages == 1

    monkeypatch.setattr(text_extraction, "tesseract_command", lambda: "tesseract-fictif")
    monkeypatch.setattr(text_extraction, "_ocr_image", lambda image, cmd: "Texte OCR fictif\x0c")
    done = extract(scanned, "application/pdf")
    assert (done.text, done.text_source, done.ocr_status) == (
        "Texte OCR fictif",
        TextSource.ocr,
        OcrStatus.done,
    )
    assert extract(make_png(), "image/png").ocr_status == OcrStatus.done

    monkeypatch.setattr(text_extraction, "_ocr_image", lambda image, cmd: " \n\x0c")
    assert extract(make_png(), "image/png").ocr_status == OcrStatus.no_text_found

    def broken(image: object, cmd: str) -> str:
        raise RuntimeError("Tesseract process timeout")

    monkeypatch.setattr(text_extraction, "_ocr_image", broken)
    failed = extract(make_png(), "image/png")
    assert (failed.text, failed.ocr_status) == (None, OcrStatus.failed)

    monkeypatch.setattr(text_extraction, "MAX_PDF_TEXT_PAGES", 1)
    capped = extract(make_pdf(pages=2), "application/pdf")
    assert capped.text_source == TextSource.pdf_text and capped.truncated and capped.pages == 2
    assert text_extraction.clean_text("a\x00b \r\n\n\n\nc ") == "ab\n\nc"
