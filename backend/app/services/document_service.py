"""Medical documents owned by a patient: upload validation, encrypted storage, text, CRUD.

Upload pipeline (docs/ARCHITECTURE.md §5.2): size read in chunks (413 ``file_too_large``) →
type detected from the MAGIC BYTES only, never from the extension or the declared type (415
``unsupported_file_type``) → content sanity check: PDF opens with PyMuPDF, is not
password-protected and has pages; images pass Pillow ``verify()`` under a decompression-bomb pixel
limit (422 ``invalid_file``) → SHA-256 of the plaintext → Fernet-encrypted storage
(``services.storage``) → text: the patient's manual text wins, otherwise extraction
(``services.text_extraction``).

Limitations (prototype): no antivirus scan; the original bytes are kept as uploaded (no
re-encoding / metadata stripping).
"""

from __future__ import annotations

import hashlib
import logging
import posixpath
import re
import unicodedata
from dataclasses import dataclass
from datetime import date
from typing import BinaryIO, Literal
from urllib.parse import quote

from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.responses import Response

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.taxonomy import normalize_text
from app.models.enums import DocumentCategory, OcrStatus, TextSource
from app.models.records import MedicalDocument
from app.models.user import User
from app.schemas.documents import DocumentUpdate
from app.services import audit, care_service, storage
from app.services.audit import AuditAction
from app.services.text_extraction import (
    PDF_MIME,
    clean_text,
    extract_text,
    import_pymupdf,
    open_image,
)

logger = logging.getLogger("wassel.documents")

UPLOAD_CHUNK_BYTES = 1024 * 1024
# Room for the other form fields (manual_text can approach 1 MB) and the multipart framing.
MULTIPART_OVERHEAD_BYTES = 2 * 1024 * 1024
# Hard transport ceiling for the upload route: MAX_UPLOAD_MB is capped at 50 by Settings.
UPLOAD_BODY_CEILING_BYTES = 50 * 1024 * 1024 + MULTIPART_OVERHEAD_BYTES
MAX_FILENAME_LENGTH = 200

ALLOWED_EXTENSIONS: dict[str, tuple[str, ...]] = {
    PDF_MIME: (".pdf",),
    "image/jpeg": (".jpg", ".jpeg", ".jpe", ".jfif"),
    "image/png": (".png",),
    "image/webp": (".webp",),
}

Disposition = Literal["inline", "attachment"]


@dataclass
class UploadForm:
    title: str
    category: DocumentCategory
    document_date: date | None = None
    notes: str | None = None
    consultation_id: int | None = None
    manual_text: str | None = None


# --------------------------------------------------------------------------------------------
# Upload validation
# --------------------------------------------------------------------------------------------


def file_too_large_error() -> AppError:
    limit = get_settings().max_upload_mb
    return AppError(
        413, "file_too_large", f"Le fichier dépasse la taille maximale autorisée ({limit} Mo)."
    )


def check_declared_upload_size(content_length: str | None) -> None:
    """Refuse an upload whose declared body size cannot fit, before the body is parsed."""
    try:
        declared = int(content_length) if content_length is not None else None
    except ValueError:
        return
    if declared is not None and declared > get_settings().max_upload_bytes + (
        MULTIPART_OVERHEAD_BYTES
    ):
        raise file_too_large_error()


def read_upload(stream: BinaryIO) -> bytes:
    """Read the uploaded file in chunks, refusing it as soon as it exceeds ``MAX_UPLOAD_MB``."""
    limit = get_settings().max_upload_bytes
    buffer = bytearray()
    while chunk := stream.read(UPLOAD_CHUNK_BYTES):
        buffer.extend(chunk)
        if len(buffer) > limit:
            raise file_too_large_error()
    return bytes(buffer)


def detect_mime_type(content: bytes) -> str | None:
    """File type from its magic bytes (the extension and declared type are not trusted)."""
    if content.startswith(b"%PDF-"):
        return PDF_MIME
    if content.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if len(content) >= 12 and content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        return "image/webp"
    return None


def _invalid_file(message: str) -> AppError:
    return AppError(422, "invalid_file", message)


def validate_content(content: bytes) -> str:
    """Return the detected MIME type, or raise 415 / 422."""
    if not content:
        raise _invalid_file("Le fichier est vide.")
    mime = detect_mime_type(content)
    if mime is None:
        raise AppError(
            415,
            "unsupported_file_type",
            "Type de fichier non pris en charge : seuls les PDF, JPEG, PNG et WEBP sont acceptés.",
        )
    if mime == PDF_MIME:
        _check_pdf(content)
    else:
        _check_image(content)
    return mime


def _check_pdf(content: bytes) -> None:
    pymupdf = import_pymupdf()
    try:
        doc = pymupdf.open(stream=content, filetype="pdf")
    except Exception as exc:  # noqa: BLE001 - any parser failure means an unusable file
        raise _invalid_file("Le fichier PDF est illisible ou endommagé.") from exc
    with doc:
        if doc.needs_pass or doc.is_encrypted:
            raise _invalid_file("Les PDF protégés par mot de passe ne sont pas acceptés.")
        if doc.page_count < 1:
            raise _invalid_file("Le fichier PDF ne contient aucune page.")


def _check_image(content: bytes) -> None:
    try:
        with open_image(content) as image:  # decompression-bomb guard
            image.verify()
    except Exception as exc:  # noqa: BLE001 - Pillow raises many exception types
        raise _invalid_file("L'image est illisible, endommagée ou trop grande.") from exc


_UNSAFE_FILENAME_CHARS = re.compile(r'[\x00-\x1f\x7f<>:"/\\|?*]+')


def sanitize_filename(raw: str | None, mime_type: str) -> str:
    """Base name only, no control/reserved characters, extension matching the real type."""
    name = (raw or "").replace("\\", "/").rsplit("/", 1)[-1]
    name = _UNSAFE_FILENAME_CHARS.sub("_", unicodedata.normalize("NFC", name))
    name = re.sub(r"\s+", " ", name).strip(" .")
    stem, ext = posixpath.splitext(name)
    allowed = ALLOWED_EXTENSIONS[mime_type]
    if ext.lower() not in allowed:
        ext = allowed[0]
    stem = stem.strip(" .")[: MAX_FILENAME_LENGTH - len(ext)].rstrip(" .") or "document"
    return f"{stem}{ext}"


def content_disposition(filename: str, disposition: Disposition) -> str:
    """RFC 6266 header: ASCII fallback ``filename`` plus UTF-8 ``filename*``."""
    fallback = unicodedata.normalize("NFKD", filename).encode("ascii", "ignore").decode("ascii")
    fallback = re.sub(r"[^A-Za-z0-9._ ()-]+", "_", fallback).strip() or "document"
    return f"{disposition}; filename=\"{fallback}\"; filename*=UTF-8''{quote(filename, safe='')}"


def file_response(document: MedicalDocument, content: bytes, disposition: Disposition) -> Response:
    return Response(
        content=content,
        media_type=document.mime_type,
        headers={
            "Content-Disposition": content_disposition(document.original_filename, disposition)
        },
    )


def _optional_text(value: str | None) -> str | None:
    cleaned = clean_text(value) if value else ""
    return cleaned or None


# --------------------------------------------------------------------------------------------
# CRUD (patient = owner)
# --------------------------------------------------------------------------------------------


def get_owned_document(db: Session, patient: User, document_id: int) -> MedicalDocument:
    document = db.get(MedicalDocument, document_id)
    if document is None or document.patient_id != patient.id:
        raise AppError(404, "document_not_found", "Document introuvable.")
    return document


def list_documents(
    db: Session,
    patient: User,
    *,
    category: DocumentCategory | None = None,
    q: str | None = None,
    consultation_id: int | None = None,
) -> list[MedicalDocument]:
    """Newest first. ``q`` matches title, notes and text (case- and accent-insensitive)."""
    stmt = select(MedicalDocument).where(MedicalDocument.patient_id == patient.id)
    if category is not None:
        stmt = stmt.where(MedicalDocument.category == category)
    if consultation_id is not None:
        stmt = stmt.where(MedicalDocument.consultation_id == consultation_id)
    stmt = stmt.order_by(MedicalDocument.created_at.desc(), MedicalDocument.id.desc())
    documents = list(db.scalars(stmt))
    needle = normalize_text(q) if q else ""
    if not needle:
        return documents
    return [
        d
        for d in documents
        if any(needle in normalize_text(v) for v in (d.title, d.notes, d.text_content) if v)
    ]


def create_document(
    db: Session,
    patient: User,
    form: UploadForm,
    *,
    content: bytes,
    filename: str | None,
    ip_address: str | None = None,
) -> MedicalDocument:
    mime_type = validate_content(content)
    if form.consultation_id is not None:
        care_service.get_consultation(db, patient.id, form.consultation_id)

    manual_text = _optional_text(form.manual_text)
    if manual_text:
        text, text_source, ocr_status = manual_text, TextSource.manual, OcrStatus.not_needed
    else:
        result = extract_text(content, mime_type)
        text, text_source, ocr_status = result.text, result.text_source, result.ocr_status

    stored_filename = storage.save_file(content)
    try:
        document = MedicalDocument(
            patient_id=patient.id,
            consultation_id=form.consultation_id,
            title=form.title,
            category=form.category,
            document_date=form.document_date,
            notes=_optional_text(form.notes),
            original_filename=sanitize_filename(filename, mime_type),
            stored_filename=stored_filename,
            mime_type=mime_type,
            size_bytes=len(content),
            sha256=hashlib.sha256(content).hexdigest(),
            is_encrypted=True,
            text_content=text,
            text_source=text_source,
            ocr_status=ocr_status,
        )
        db.add(document)
        db.flush()
        audit.record(
            db,
            action=AuditAction.DOCUMENT_UPLOAD,
            actor=patient,
            resource_type="document",
            resource_id=document.id,
            patient_id=patient.id,
            details={
                "mime_type": mime_type,
                "size_bytes": len(content),
                "text_source": text_source.value,
                "ocr_status": ocr_status.value,
            },
            ip_address=ip_address,
        )
        db.commit()
    except BaseException:
        db.rollback()
        storage.delete_file(stored_filename)
        raise
    return document


def update_document(
    db: Session,
    patient: User,
    document_id: int,
    data: DocumentUpdate,
    *,
    ip_address: str | None = None,
) -> MedicalDocument:
    """PATCH. A text change marks the text as manual and clears the AI summary (an empty text
    removes it: ``text_source = none``)."""
    document = get_owned_document(db, patient, document_id)
    fields = data.model_fields_set
    if "title" in fields and data.title is not None:
        document.title = data.title
    if "category" in fields and data.category is not None:
        document.category = data.category
    if "document_date" in fields:
        document.document_date = data.document_date
    if "notes" in fields:
        document.notes = _optional_text(data.notes)
    if "consultation_id" in fields:
        if data.consultation_id is not None:
            care_service.get_consultation(db, patient.id, data.consultation_id)
        document.consultation_id = data.consultation_id
    if "text_content" in fields:
        new_text = _optional_text(data.text_content)
        if new_text != document.text_content:
            _replace_text(document, new_text, TextSource.manual if new_text else TextSource.none)
    audit.record(
        db,
        action=AuditAction.DOCUMENT_UPDATE,
        actor=patient,
        resource_type="document",
        resource_id=document.id,
        patient_id=patient.id,
        details={"fields": sorted(fields)},
        ip_address=ip_address,
    )
    db.commit()
    return document


def _replace_text(document: MedicalDocument, text: str | None, source: TextSource) -> None:
    document.text_content = text
    document.text_source = source
    # A summary is grounded in the text it was generated from: it is no longer valid.
    document.ai_summary = None
    document.ai_summary_generated_at = None


def delete_document(
    db: Session, patient: User, document_id: int, *, ip_address: str | None = None
) -> None:
    """Delete the row (grant links cascade in the database), then the encrypted file."""
    document = get_owned_document(db, patient, document_id)
    stored_filename = document.stored_filename
    audit.record(
        db,
        action=AuditAction.DOCUMENT_DELETE,
        actor=patient,
        resource_type="document",
        resource_id=document.id,
        patient_id=patient.id,
        ip_address=ip_address,
    )
    db.delete(document)
    db.commit()
    try:
        storage.delete_file(stored_filename)
    except AppError:
        logger.warning("Stored file of deleted document %s could not be removed", document_id)


def download_document(
    db: Session,
    patient: User,
    document_id: int,
    *,
    disposition: Disposition,
    ip_address: str | None = None,
) -> tuple[MedicalDocument, bytes]:
    document = get_owned_document(db, patient, document_id)
    content = storage.read_file(document.stored_filename)
    audit.record(
        db,
        action=AuditAction.DOCUMENT_DOWNLOAD,
        actor=patient,
        resource_type="document",
        resource_id=document.id,
        patient_id=patient.id,
        details={"disposition": disposition},
        ip_address=ip_address,
        commit=True,
    )
    return document, content


def reextract_text(db: Session, patient: User, document_id: int) -> MedicalDocument:
    """Re-run extraction on the stored file. Existing text is replaced only when extraction
    produced text (a manual text is never wiped because OCR is unavailable)."""
    document = get_owned_document(db, patient, document_id)
    result = extract_text(storage.read_file(document.stored_filename), document.mime_type)
    document.ocr_status = result.ocr_status
    if result.text:
        if result.text != document.text_content:
            _replace_text(document, result.text, result.text_source)
        else:
            document.text_source = result.text_source
    db.commit()
    return document
