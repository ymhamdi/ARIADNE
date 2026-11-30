"""Consent-based sharing managed by the patient (API §8)."""

from __future__ import annotations

from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.core.time import utcnow
from app.models import AccessPermission, AuditLog, PreparationStatus, Role
from tests.factories import auth_headers, make_document, make_grant, make_preparation, make_user

FUTURE = "2030-01-01T00:00:00Z"


def test_doctor_search_lists_verified_active_doctors_only(client: TestClient, db) -> None:
    patient = make_user(db)
    elise = make_user(
        db, role=Role.doctor, full_name="Élise Ben Fictif", specialty_code="cardiology"
    )
    make_user(db, role=Role.doctor, full_name="Karim Démo", specialty_code="general_medicine")
    make_user(db, role=Role.doctor, full_name="Elise En Attente", verified=False)
    make_user(db, role=Role.doctor, full_name="Elise Inactive", is_active=False)
    h = auth_headers(patient)

    r = client.get("/api/sharing/doctors?q=elise", headers=h)
    assert r.status_code == 200
    assert r.json() == [
        {
            "id": elise.id,
            "full_name": "Élise Ben Fictif",
            "specialty_code": "cardiology",
            "specialty_name": "Cardiologie",
            "practice_center_name": None,
        }
    ]
    for query in ("cardiologue", "CARDIO", "ben fic"):
        found = client.get(f"/api/sharing/doctors?q={query}", headers=h).json()
        assert [d["id"] for d in found] == [elise.id], query
    assert client.get("/api/sharing/doctors?q=e", headers=h).status_code == 422
    assert client.get("/api/sharing/doctors?q=--", headers=h).json() == []
    caregiver = make_user(db, role=Role.caregiver)
    r = client.get("/api/sharing/doctors?q=elise", headers=auth_headers(caregiver))
    assert r.status_code == 403


def test_create_grant_by_email_with_items_flags_and_audit(client: TestClient, db) -> None:
    patient = make_user(db)
    doctor = make_user(db, role=Role.doctor, email="dr.fictif@example.com")
    doc = make_document(db, patient, title="Bilan fictif")
    prep = make_preparation(db, patient, title="Préparation prête")
    h = auth_headers(patient)
    r = client.post(
        "/api/sharing/grants",
        headers=h,
        json={
            "grantee_email": "DR.Fictif@example.com",
            "document_ids": [doc.id, doc.id],
            "preparation_ids": [prep.id],
            "share_followup": True,
            "can_download": True,
            "can_add_careplan": True,
            "expires_at": FUTURE,
            "purpose": "  Suivi (fictif)  ",
        },
    )
    assert r.status_code == 201, r.text
    grant = r.json()
    assert grant["status"] == "active" and grant["revoked_at"] is None
    assert grant["patient_id"] == patient.id and grant["patient_name"] == patient.full_name
    assert grant["grantee"] == {
        "id": doctor.id,
        "full_name": doctor.full_name,
        "role": "doctor",
        "specialty_name": "Médecine générale",
    }
    assert grant["documents"] == [
        {"id": doc.id, "title": "Bilan fictif", "category": "medical_report"}
    ]
    assert grant["preparations"] == [{"id": prep.id, "title": "Préparation prête"}]
    assert grant["purpose"] == "Suivi (fictif)" and grant["expires_at"] == FUTURE
    assert (grant["share_followup"], grant["can_download"], grant["can_add_careplan"]) == (
        True,
        True,
        True,
    )

    db.expire_all()
    entry = db.scalars(select(AuditLog).where(AuditLog.action == "sharing.grant.create")).one()
    assert entry.resource_id == grant["id"] and entry.patient_id == patient.id
    assert entry.details == {  # counts and flags only — no titles, no medical content
        "grantee_role": "doctor",
        "document_count": 1,
        "preparation_count": 1,
        "share_followup": True,
        "can_download": True,
        "can_add_careplan": True,
        "has_expiry": True,
    }
    assert [g["id"] for g in client.get("/api/sharing/grants", headers=h).json()] == [grant["id"]]
    assert client.get(f"/api/sharing/grants/{grant['id']}", headers=h).status_code == 200
    other = make_user(db)
    r = client.get(f"/api/sharing/grants/{grant['id']}", headers=auth_headers(other))
    assert r.status_code == 404 and r.json()["error"]["code"] == "grant_not_found"
    assert client.get("/api/sharing/grants", headers=auth_headers(doctor)).status_code == 403


def test_grantee_must_be_an_eligible_other_user(client: TestClient, db) -> None:
    patient = make_user(db)
    h = auth_headers(patient)
    not_eligible = [
        {"grantee_id": make_user(db, role=Role.doctor, verified=False).id},
        {"grantee_id": make_user(db, role=Role.doctor, is_active=False).id},
        {"grantee_id": make_user(db).id},  # another patient
        {"grantee_id": make_user(db, role=Role.admin).id},
        {"grantee_id": make_user(db, role=Role.caregiver, is_active=False).id},
        {"grantee_id": patient.id},  # yourself
        {"grantee_id": 999_999},
        {"grantee_email": "personne@example.com"},
    ]
    for grantee in not_eligible:
        r = client.post("/api/sharing/grants", headers=h, json={**grantee, "share_followup": True})
        assert r.status_code == 404, grantee
        assert r.json()["error"]["code"] == "grantee_not_found"
    caregiver = make_user(db, role=Role.caregiver)
    r = client.post(
        "/api/sharing/grants",
        headers=h,
        json={"grantee_id": caregiver.id, "share_followup": True},
    )
    assert r.status_code == 201 and r.json()["grantee"]["role"] == "caregiver"


def test_grant_content_rules(client: TestClient, db) -> None:
    patient = make_user(db)
    other = make_user(db)
    doctor = make_user(db, role=Role.doctor)
    caregiver = make_user(db, role=Role.caregiver)
    h = auth_headers(patient)

    def create(**body: object):
        return client.post("/api/sharing/grants", headers=h, json={"grantee_id": doctor.id, **body})

    r = create(document_ids=[make_document(db, other).id])
    assert r.status_code == 404 and r.json()["error"]["code"] == "document_not_found"
    r = create(preparation_ids=[make_preparation(db, other).id])
    assert r.status_code == 404 and r.json()["error"]["code"] == "preparation_not_found"
    draft = make_preparation(db, patient, status=PreparationStatus.draft)
    r = create(preparation_ids=[draft.id])
    assert r.status_code == 409 and r.json()["error"]["code"] == "preparation_not_ready"
    r = client.post(
        "/api/sharing/grants",
        headers=h,
        json={"grantee_id": caregiver.id, "share_followup": True, "can_add_careplan": True},
    )
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "careplan_permission_doctor_only"
    assert r.json()["error"]["details"][0]["field"] == "can_add_careplan"
    past = (utcnow() - timedelta(minutes=5)).isoformat()
    r = create(share_followup=True, expires_at=past)
    assert r.status_code == 422 and r.json()["error"]["details"][0]["field"] == "expires_at"
    assert create().status_code == 422  # nothing to share
    r = client.post(
        "/api/sharing/grants",
        headers=h,
        json={"grantee_id": doctor.id, "grantee_email": "x@example.com", "share_followup": True},
    )
    assert r.status_code == 422
    assert db.scalar(select(func.count()).select_from(AccessPermission)) == 0


def test_one_active_grant_per_pair_revocation_and_status_filter(client: TestClient, db) -> None:
    patient = make_user(db)
    doctor = make_user(db, role=Role.doctor)
    caregiver = make_user(db, role=Role.caregiver)
    h = auth_headers(patient)
    body = {"grantee_id": doctor.id, "share_followup": True}
    first = client.post("/api/sharing/grants", headers=h, json=body).json()
    r = client.post("/api/sharing/grants", headers=h, json=body)
    assert r.status_code == 409 and r.json()["error"]["code"] == "grant_already_active"

    r = client.post(f"/api/sharing/grants/{first['id']}/revoke", headers=h)
    assert r.status_code == 200
    assert r.json()["status"] == "revoked" and r.json()["revoked_at"] is not None
    r = client.post(f"/api/sharing/grants/{first['id']}/revoke", headers=h)
    assert r.status_code == 409 and r.json()["error"]["code"] == "grant_not_active"
    r = client.patch(f"/api/sharing/grants/{first['id']}", headers=h, json={"can_download": True})
    assert r.status_code == 409 and r.json()["error"]["code"] == "grant_not_active"
    second = client.post("/api/sharing/grants", headers=h, json=body)
    assert second.status_code == 201  # a new grant is possible once the previous one is revoked

    expired = make_grant(
        db, patient, caregiver, share_followup=True, expires_at=utcnow() - timedelta(minutes=1)
    )
    r = client.post(f"/api/sharing/grants/{expired.id}/revoke", headers=h)
    assert r.status_code == 409 and r.json()["error"]["code"] == "grant_not_active"

    def ids(status: str) -> list[int]:
        return [
            g["id"] for g in client.get(f"/api/sharing/grants?status={status}", headers=h).json()
        ]

    assert ids("active") == [second.json()["id"]]
    assert ids("revoked") == [first["id"]]
    assert ids("expired") == [expired.id]
    assert client.get("/api/sharing/grants?status=unknown", headers=h).status_code == 422
    db.expire_all()
    revoke = db.scalars(select(AuditLog).where(AuditLog.action == "sharing.grant.revoke")).one()
    assert revoke.resource_id == first["id"] and revoke.details == {"grantee_role": "doctor"}


def test_update_grant_replaces_items_and_validates(client: TestClient, db) -> None:
    patient = make_user(db)
    doctor = make_user(db, role=Role.doctor)
    caregiver = make_user(db, role=Role.caregiver)
    doc1, doc2 = (
        make_document(db, patient, title="Doc 1"),
        make_document(db, patient, title="Doc 2"),
    )
    h = auth_headers(patient)
    grant = client.post(
        "/api/sharing/grants",
        headers=h,
        json={"grantee_id": doctor.id, "document_ids": [doc1.id], "expires_at": FUTURE},
    ).json()
    url = f"/api/sharing/grants/{grant['id']}"
    r = client.patch(
        url,
        headers=h,
        json={"document_ids": [doc2.id], "can_download": True, "expires_at": None, "purpose": "x"},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert [d["id"] for d in body["documents"]] == [doc2.id]
    assert body["can_download"] is True and body["expires_at"] is None and body["purpose"] == "x"

    r = client.patch(url, headers=h, json={"document_ids": []})
    assert r.status_code == 422 and r.json()["error"]["code"] == "validation_error"
    draft = make_preparation(db, patient, status=PreparationStatus.draft)
    r = client.patch(url, headers=h, json={"preparation_ids": [draft.id]})
    assert r.status_code == 409 and r.json()["error"]["code"] == "preparation_not_ready"
    past = (utcnow() - timedelta(days=1)).isoformat()
    assert client.patch(url, headers=h, json={"expires_at": past}).status_code == 422

    care_grant = make_grant(db, patient, caregiver, share_followup=True)
    r = client.patch(
        f"/api/sharing/grants/{care_grant.id}", headers=h, json={"can_add_careplan": True}
    )
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "careplan_permission_doctor_only"
    other = make_user(db)
    assert client.patch(url, headers=auth_headers(other), json={}).status_code == 404
    db.expire_all()
    updates = db.scalars(select(AuditLog).where(AuditLog.action == "sharing.grant.update")).all()
    assert len(updates) == 1 and updates[0].details["document_count"] == 1
