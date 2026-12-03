"""Integration test: GET /patients/me, mounted documents router, and live worker bridge."""

from contextlib import contextmanager
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.ai.evaluation.synthetic_fixtures import SYNTHETIC_EN_DISCHARGE_PAGES, build_pdf_bytes
from app.events.bus import get_event_bus
from app.modules.documents.dependencies import get_document_storage
from app.modules.documents.storage import LocalPrivateObjectStorage
from app.workers import runner


def _auth_headers(token: str, role: str) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {token}",
        "X-Active-Role": role,
    }


def test_patient_me_documents_mount_and_live_worker_end_to_end(
    client: TestClient,
    db_session: Session,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    storage = LocalPrivateObjectStorage(tmp_path)
    client.app.dependency_overrides[get_document_storage] = lambda: storage  # type: ignore[attr-defined]

    # 1. Register patient & clinician
    pat_reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "patient.live@waselcare.test",
            "password": "StrongPassword123!",
            "display_name": "Samira Mansour",
        },
    ).json()
    pat_headers = _auth_headers(pat_reg["access_token"], "patient")

    doc_reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "clinician.live@waselcare.test",
            "password": "StrongPassword123!",
            "display_name": "Dr. Karim",
        },
    ).json()
    doc_headers = _auth_headers(doc_reg["access_token"], "clinician")

    # Clinician blocked from GET /patients/me; patient gets 404 before profile creation
    assert client.get("/api/v1/patients/me", headers=doc_headers).status_code == 403
    assert client.get("/api/v1/patients/me", headers=pat_headers).status_code == 404

    # 2. Patient creates profile -> GET /patients/me resolves patient_id
    created = client.post(
        "/api/v1/patients",
        headers=pat_headers,
        json={"first_name": "Samira", "last_name": "Mansour", "preferred_language": "en"},
    )
    assert created.status_code == 201
    patient_id = created.json()["patient"]["id"]

    me = client.get("/api/v1/patients/me", headers=pat_headers)
    assert me.status_code == 200, me.text
    assert me.json()["patient"]["id"] == patient_id
    assert me.json()["profile"]["first_name"] == "Samira"

    # 3. Upload synthetic PDF via mounted documents router & download original bytes
    pdf_bytes = build_pdf_bytes(SYNTHETIC_EN_DISCHARGE_PAGES)
    upload = client.post(
        f"/api/v1/patients/{patient_id}/documents",
        headers=pat_headers,
        files={"file": ("discharge.pdf", pdf_bytes, "application/pdf")},
        data={"document_type": "discharge_summary", "title": "Discharge EN"},
    )
    assert upload.status_code == 202, upload.text
    doc_id = upload.json()["document_id"]

    dl = client.get(f"/api/v1/documents/{doc_id}/download", headers=pat_headers)
    assert dl.status_code == 200
    assert dl.content == pdf_bytes

    # 4. Run live AI worker bridge (`vault_service=None` -> LiveDocumentVaultAdapter)
    @contextmanager
    def _session_ctx():
        yield db_session

    monkeypatch.setattr(runner, "get_session_factory", lambda: _session_ctx)
    assert runner.run_once(event_bus=get_event_bus(), storage=storage) is True
    assert runner.run_once(event_bus=get_event_bus(), storage=storage) is False

    # 5. Document job marked completed and facts available for patient review
    docs_list = client.get(f"/api/v1/patients/{patient_id}/documents", headers=pat_headers)
    assert docs_list.status_code == 200
    assert docs_list.json()["items"][0]["latest_job"]["status"] == "completed"

    extractions = client.get(f"/api/v1/documents/{doc_id}/extractions", headers=pat_headers)
    assert extractions.status_code == 200
    facts = extractions.json()["items"]
    assert len(facts) >= 1

    # Confirm an allergy fact -> FactConfirmed promotes into PatientCore summary
    allergy_fact = next(f for f in facts if f["fact_category"] == "allergies")
    review = client.post(
        f"/api/v1/extractions/{allergy_fact['id']}/review",
        headers=pat_headers,
        json={"decision": "confirmed"},
    )
    assert review.status_code == 200, review.text

    summary = client.get(f"/api/v1/patients/{patient_id}/summary", headers=pat_headers)
    assert summary.status_code == 200
    assert len(summary.json()["allergies"]) == 1
