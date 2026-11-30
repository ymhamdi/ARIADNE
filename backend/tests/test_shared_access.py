"""Doctor / caregiver access to shared data (API §9): grants re-checked and audited per request."""

from __future__ import annotations

from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.time import utcnow
from app.models import AuditLog, AuditOutcome, CarePlan, PreparationStatus, Role, User
from tests.factories import auth_headers, make_grant, make_preparation, make_user

PREP_CONTENT = {
    "summary": "Résumé validé par le patient (fictif)",
    "reason": None,
    "symptoms": [],
    "history": [],
    "questions": [
        {
            "id": "Q1",
            "text": "Question fictive ?",
            "origin": "patient",
            "refs": ["Q1"],
            "quote": None,
            "edited": False,
        }
    ],
    "to_communicate": [],
    "gaps": [],
}


def make_pdf(text: str = "Compte rendu FICTIF - glycemie 1,05 g/L") -> bytes:
    import pymupdf

    doc = pymupdf.open()
    doc.new_page().insert_text((72, 72), text)
    data = doc.tobytes()
    doc.close()
    return data


def upload(client: TestClient, patient: User, content: bytes, title: str) -> int:
    r = client.post(
        "/api/documents",
        headers=auth_headers(patient),
        files={"file": ("document.pdf", content, "application/pdf")},
        data={"title": title, "category": "lab_result"},
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


def doc_row(db, document_id: int):
    from app.models import MedicalDocument

    return db.get(MedicalDocument, document_id)


def audit_trail(db, actor: User) -> list[tuple[str, str, str | None]]:
    db.expire_all()
    rows = db.scalars(select(AuditLog).where(AuditLog.actor_id == actor.id).order_by(AuditLog.id))
    return [(r.action, r.outcome.value, (r.details or {}).get("reason")) for r in rows]


def test_doctor_sees_only_listed_documents_and_reads_are_audited(client: TestClient, db) -> None:
    patient = make_user(db, birth_year=1980, governorate="Sfax", city="Sfax")
    doctor = make_user(db, role=Role.doctor)
    shared_id = upload(client, patient, make_pdf(), "Analyse partagée")
    private_id = upload(client, patient, make_pdf("Document prive FICTIF"), "Analyse privée")
    grant = make_grant(db, patient, doctor, documents=[doc_row(db, shared_id)])
    h = auth_headers(doctor)

    patients = client.get("/api/shared/patients", headers=h).json()
    assert len(patients) == 1
    summary = patients[0]
    assert (summary["patient_id"], summary["birth_year"]) == (patient.id, 1980)
    assert (summary["document_count"], summary["preparation_count"]) == (1, 0)
    assert summary["grant"]["id"] == grant.id

    detail = client.get(f"/api/shared/patients/{patient.id}", headers=h).json()
    assert set(detail) == {"patient_id", "full_name", "birth_year", "governorate", "city", "grant"}
    assert (detail["governorate"], detail["city"]) == ("Sfax", "Sfax")

    listed = client.get(f"/api/shared/patients/{patient.id}/documents", headers=h).json()
    assert [d["id"] for d in listed] == [shared_id] and "text_content" not in listed[0]
    r = client.get(f"/api/shared/documents/{shared_id}", headers=h)
    assert r.status_code == 200 and "glycemie" in r.json()["text_content"]
    r = client.get(f"/api/shared/documents/{private_id}", headers=h)
    assert r.status_code == 404 and r.json()["error"]["code"] == "document_not_found"
    r = client.get(f"/api/shared/documents/{shared_id}/file", headers=h)
    assert r.status_code == 403 and r.json()["error"]["code"] == "download_not_permitted"

    assert audit_trail(db, doctor) == [
        ("shared.patient.view", "success", None),
        ("shared.patient.view", "success", None),
        ("shared.document.view", "success", None),
        ("access.denied", "denied", "document_not_in_grant"),
        ("access.denied", "denied", "download_not_permitted"),
    ]
    db.expire_all()
    rows = db.scalars(
        select(AuditLog).where(AuditLog.actor_id == doctor.id).order_by(AuditLog.id)
    ).all()
    assert {row.patient_id for row in rows} == {patient.id}  # visible in the patient's audit
    assert rows[1].details == {"grant_id": grant.id, "section": "documents"}


def test_download_needs_can_download_and_returns_original_bytes(client: TestClient, db) -> None:
    patient = make_user(db)
    doctor = make_user(db, role=Role.doctor)
    pdf = make_pdf()
    doc_id = upload(client, patient, pdf, "Analyse")
    make_grant(db, patient, doctor, documents=[doc_row(db, doc_id)], can_download=True)
    r = client.get(
        f"/api/shared/documents/{doc_id}/file?disposition=attachment", headers=auth_headers(doctor)
    )
    assert r.status_code == 200 and r.content == pdf
    assert r.headers["content-type"] == "application/pdf"
    assert r.headers["content-disposition"].startswith('attachment; filename="document.pdf"')
    assert audit_trail(db, doctor) == [("shared.document.download", "success", None)]


def test_revocation_and_expiry_take_effect_on_the_next_request(client: TestClient, db) -> None:
    patient = make_user(db)
    doctor = make_user(db, role=Role.doctor)
    doc_id = upload(client, patient, make_pdf(), "Analyse")
    grant = client.post(
        "/api/sharing/grants",
        headers=auth_headers(patient),
        json={"grantee_id": doctor.id, "document_ids": [doc_id]},
    ).json()
    h = auth_headers(doctor)  # the same token is reused after the revocation
    assert client.get(f"/api/shared/documents/{doc_id}", headers=h).status_code == 200
    r = client.post(f"/api/sharing/grants/{grant['id']}/revoke", headers=auth_headers(patient))
    assert r.status_code == 200
    r = client.get(f"/api/shared/documents/{doc_id}", headers=h)
    assert r.status_code == 404
    assert client.get(f"/api/shared/patients/{patient.id}", headers=h).status_code == 404
    assert client.get("/api/shared/patients", headers=h).json() == []

    caregiver = make_user(db, role=Role.caregiver)
    expiring = make_grant(
        db,
        patient,
        caregiver,
        documents=[doc_row(db, doc_id)],
        expires_at=utcnow() + timedelta(hours=1),
    )
    ch = auth_headers(caregiver)
    assert client.get(f"/api/shared/documents/{doc_id}", headers=ch).status_code == 200
    expiring.expires_at = utcnow() - timedelta(seconds=1)  # time has passed
    db.commit()
    r = client.get(f"/api/shared/documents/{doc_id}", headers=ch)
    assert r.status_code == 404 and r.json()["error"]["code"] == "no_active_grant"
    assert client.get("/api/shared/patients", headers=ch).json() == []
    assert ("access.denied", "denied", "no_active_grant") in audit_trail(db, caregiver)


def test_unverified_doctor_is_refused_on_every_shared_endpoint(client: TestClient, db) -> None:
    patient = make_user(db)
    pending = make_user(db, role=Role.doctor, verified=False)
    doc_id = upload(client, patient, make_pdf(), "Analyse")
    prep = make_preparation(db, patient)
    make_grant(
        db,
        patient,
        pending,
        documents=[doc_row(db, doc_id)],
        preparations=[prep],
        share_followup=True,
        can_download=True,
        can_add_careplan=True,
    )
    h = auth_headers(pending)
    calls = [
        ("GET", "/api/shared/patients"),
        ("GET", f"/api/shared/patients/{patient.id}"),
        ("GET", f"/api/shared/patients/{patient.id}/documents"),
        ("GET", f"/api/shared/documents/{doc_id}"),
        ("GET", f"/api/shared/documents/{doc_id}/file"),
        ("GET", "/api/shared/documents/999999"),  # not 404: the account itself is refused
        ("GET", f"/api/shared/patients/{patient.id}/preparations"),
        ("GET", f"/api/shared/preparations/{prep.id}"),
        ("GET", f"/api/shared/patients/{patient.id}/followup"),
        ("POST", f"/api/shared/patients/{patient.id}/care-plans"),
        ("GET", "/api/shared/access-history"),
    ]
    for method, path in calls:
        r = client.request(method, path, headers=h, json={"title": "Titre", "instructions": "x"})
        assert r.status_code == 403, path
        assert r.json()["error"]["code"] == "doctor_not_verified", path
    trail = audit_trail(db, pending)
    assert trail == [("access.denied", "denied", "grantee_not_eligible")] * len(calls)

    r = client.get("/api/shared/patients", headers=auth_headers(patient))
    assert r.status_code == 403 and r.json()["error"]["code"] == "forbidden_role"
    assert audit_trail(db, patient)[-1] == ("access.denied", "denied", "role_not_grantee")


def test_only_ready_preparations_are_shared_without_inputs_or_ai_draft(
    client: TestClient, db
) -> None:
    patient = make_user(db)
    caregiver = make_user(db, role=Role.caregiver)
    ready = make_preparation(db, patient, title="Prête", content=PREP_CONTENT)
    ready.ai_draft = {**PREP_CONTENT, "summary": "Brouillon IA (non validé)"}
    ready.validation = {"items_total": 3, "items_rejected": 1, "warnings": ["avertissement"]}
    ready.ai_meta = {"model": "fake-model", "prompt_version": "test", "latency_ms": 12}
    db.commit()
    draft = make_preparation(db, patient, title="Brouillon", status=PreparationStatus.draft)
    make_grant(db, patient, caregiver, preparations=[ready, draft])
    h = auth_headers(caregiver)

    listed = client.get(f"/api/shared/patients/{patient.id}/preparations", headers=h).json()
    assert [p["id"] for p in listed] == [ready.id]
    shared = client.get(f"/api/shared/preparations/{ready.id}", headers=h).json()
    for prep in (listed[0], shared):
        assert prep["content"]["summary"] == PREP_CONTENT["summary"]
        assert prep["ai_draft"] is None and prep["validation"] is None
        assert prep["inputs"] == {
            "reason": None,
            "symptoms": [],
            "questions": [],
            "info_to_share": [],
            "document_ids": [],
            "consultation_ids": [],
        }
        assert prep["ai"]["model"] == "fake-model"  # provenance of AI-organised content
    r = client.get(f"/api/shared/preparations/{draft.id}", headers=h)
    assert r.status_code == 404 and r.json()["error"]["code"] == "preparation_not_found"
    summary = client.get("/api/shared/patients", headers=h).json()[0]
    assert summary["preparation_count"] == 1
    assert [p["id"] for p in summary["grant"]["preparations"]] == [ready.id]


def test_followup_requires_share_followup(client: TestClient, db) -> None:
    patient = make_user(db)
    doctor = make_user(db, role=Role.doctor)
    caregiver = make_user(db, role=Role.caregiver)
    ph = auth_headers(patient)
    client.post("/api/consultations", headers=ph, json={"consulted_at": "2026-10-01T10:00:00"})
    client.post("/api/care-plans", headers=ph, json={"title": "Consigne", "instructions": "x"})
    client.post("/api/appointments", headers=ph, json={"scheduled_at": "2030-01-01T10:00:00Z"})
    make_grant(db, patient, doctor, share_followup=False, documents=[])
    make_grant(db, patient, caregiver, share_followup=True)

    r = client.get(f"/api/shared/patients/{patient.id}/followup", headers=auth_headers(doctor))
    assert r.status_code == 403 and r.json()["error"]["code"] == "followup_not_shared"
    r = client.get(f"/api/shared/patients/{patient.id}/followup", headers=auth_headers(caregiver))
    assert r.status_code == 200
    body = r.json()
    assert [len(body[k]) for k in ("consultations", "care_plans", "appointments")] == [1, 1, 1]
    assert audit_trail(db, caregiver) == [("shared.followup.view", "success", None)]


def test_care_plan_authoring_needs_doctor_and_can_add_careplan(client: TestClient, db) -> None:
    patient = make_user(db)
    doctor = make_user(db, role=Role.doctor, full_name="Dr Sami Fictif")
    other_doctor = make_user(db, role=Role.doctor)
    caregiver = make_user(db, role=Role.caregiver)
    make_grant(db, patient, doctor, share_followup=False, can_add_careplan=True)
    make_grant(db, patient, other_doctor, share_followup=True)
    make_grant(db, patient, caregiver, share_followup=True, can_add_careplan=True)
    url = f"/api/shared/patients/{patient.id}/care-plans"
    payload = {
        "title": "Contrôle dans 3 mois",
        "instructions": "Consigne fictive",
        "follow_up_date": "2027-03-01",
    }

    r = client.post(url, headers=auth_headers(doctor), json=payload)
    assert r.status_code == 201, r.text
    plan = r.json()
    assert (plan["author_role"], plan["author_name"], plan["author_id"]) == (
        "doctor",
        "Dr Sami Fictif",
        doctor.id,
    )
    assert plan["patient_id"] == patient.id
    db.expire_all()
    entry = db.scalars(select(AuditLog).where(AuditLog.action == "shared.careplan.create")).one()
    assert (entry.resource_type, entry.resource_id, entry.patient_id) == (
        "care_plan",
        plan["id"],
        patient.id,
    )
    mine = client.get("/api/care-plans", headers=auth_headers(patient)).json()
    assert [p["id"] for p in mine] == [plan["id"]]

    consultation = client.post(
        "/api/consultations",
        headers=auth_headers(patient),
        json={"consulted_at": "2026-10-01T10:00"},
    ).json()
    r = client.post(
        url, headers=auth_headers(doctor), json={**payload, "consultation_id": consultation["id"]}
    )
    assert r.status_code == 404  # follow-up not shared with this doctor: no id confirmation
    for user in (other_doctor, caregiver):
        r = client.post(url, headers=auth_headers(user), json=payload)
        assert r.status_code == 403 and r.json()["error"]["code"] == "careplan_not_permitted"
    db.expire_all()
    assert len(db.scalars(select(CarePlan)).all()) == 1


def test_access_history_lists_only_my_entries_newest_first(client: TestClient, db) -> None:
    patient = make_user(db)
    doctor = make_user(db, role=Role.doctor)
    caregiver = make_user(db, role=Role.caregiver)
    doc_id = upload(client, patient, make_pdf(), "Analyse")
    make_grant(db, patient, doctor, documents=[doc_row(db, doc_id)])
    make_grant(db, patient, caregiver, share_followup=True)
    h = auth_headers(doctor)
    client.get(f"/api/shared/patients/{patient.id}", headers=h)
    client.get(f"/api/shared/documents/{doc_id}", headers=h)
    client.get(f"/api/shared/documents/{doc_id}/file", headers=h)  # denied
    client.get(f"/api/shared/patients/{patient.id}/followup", headers=auth_headers(caregiver))

    r = client.get("/api/shared/access-history", headers=h)
    assert r.status_code == 200
    history = r.json()
    assert [e["action"] for e in history] == [
        "access.denied",
        "shared.document.view",
        "shared.patient.view",
    ]
    assert {e["actor_id"] for e in history} == {doctor.id}
    assert history[0]["outcome"] == AuditOutcome.denied.value
    assert history[0]["details"] == {
        "reason": "download_not_permitted",
        "attempted_action": "shared.document.download",
    }
