"""Unit and workflow tests for `documents` private vault, worker queue, and fact review."""

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.events.bus import get_event_bus
from app.modules.audit.models import AuditEvent
from app.modules.audit.service import AuditService
from app.modules.documents.models import Document, ExtractedFact
from app.modules.documents.schemas import ExtractedFactCreate, SourceReferenceCreate
from app.modules.documents.service import DocumentVaultService
from app.modules.documents.storage import LocalPrivateObjectStorage
from app.modules.patient_core.models import Allergy
from app.shared.enums import (
    AccessPurpose,
    ActorRole,
    ProcessingJobStatus,
    VerificationStatus,
)
from app.shared.errors import ErrorCode, WaselCareError
from app.shared.schemas import ActorContext
from tests.documents.conftest import JPEG_SAMPLE_BYTES, PDF_SAMPLE_BYTES, PNG_SAMPLE_BYTES
from tests.patient_core.conftest import create_user, make_headers


def _register_patient(
    client: TestClient,
    db_session: Session,
    *,
    email: str,
    first_name: str,
    last_name: str,
) -> tuple[str, dict[str, str]]:
    user = create_user(db_session, email=email, display_name=f"{first_name} {last_name}")
    headers = make_headers(user_id=user.id, role=ActorRole.PATIENT)
    resp = client.post(
        "/api/v1/patients",
        json={"first_name": first_name, "last_name": last_name},
        headers=headers,
    )
    assert resp.status_code == 201
    return resp.json()["patient"]["id"], headers


def test_upload_validation_mime_magic_bytes_and_size_limit(
    doc_client: TestClient,
    db_session: Session,
    vault_storage: LocalPrivateObjectStorage,
) -> None:
    patient_id, headers = _register_patient(
        doc_client,
        db_session,
        email="doc.val@waselcare.test",
        first_name="Amina",
        last_name="Mansour",
    )

    # Spoofed executable disguised as application/pdf -> 415 UNSUPPORTED_MEDIA_TYPE
    spoofed = doc_client.post(
        f"/api/v1/patients/{patient_id}/documents",
        files={"file": ("evil.pdf", b"MZ\x90\x00not-a-pdf", "application/pdf")},
        data={"document_type": "lab_report", "title": "Spoofed"},
        headers=headers,
    )
    assert spoofed.status_code == 415
    assert spoofed.json()["error"]["code"] == ErrorCode.UNSUPPORTED_MEDIA_TYPE.value

    # Declared PNG but JPEG bytes -> 415 UNSUPPORTED_MEDIA_TYPE
    mismatch = doc_client.post(
        f"/api/v1/patients/{patient_id}/documents",
        files={"file": ("scan.png", JPEG_SAMPLE_BYTES, "image/png")},
        data={"document_type": "imaging_report"},
        headers=headers,
    )
    assert mismatch.status_code == 415
    assert mismatch.json()["error"]["code"] == ErrorCode.UNSUPPORTED_MEDIA_TYPE.value

    # Valid PNG and JPEG uploads succeed with 202
    ok_png = doc_client.post(
        f"/api/v1/patients/{patient_id}/documents",
        files={"file": ("scan.png", PNG_SAMPLE_BYTES, "image/png")},
        data={"document_type": "imaging_report", "title": "Chest X-Ray"},
        headers=headers,
    )
    assert ok_png.status_code == 202
    assert ok_png.json()["status"] == ProcessingJobStatus.QUEUED.value

    # Size limit check directly on service -> 413 DOCUMENT_TOO_LARGE
    svc = DocumentVaultService(
        db_session,
        audit_service=AuditService(db_session),
        storage=vault_storage,
        max_upload_size_bytes=10,
    )
    actor = ActorContext(
        user_id=uuid4(),
        active_role=ActorRole.PATIENT,
        purpose=AccessPurpose.SELF_MANAGEMENT,
        request_id="req_size_limit",
    )
    with pytest.raises(WaselCareError) as exc_info:
        svc.upload_document(
            uuid4(),
            content=PDF_SAMPLE_BYTES,
            declared_mime="application/pdf",
            title="Too Big",
            document_type="other",  # type: ignore[arg-type]
            document_date=None,
            actor=actor,
        )
    assert exc_info.value.status_code == 413
    assert exc_info.value.code == ErrorCode.DOCUMENT_TOO_LARGE


def test_local_storage_blocks_path_traversal(vault_storage: LocalPrivateObjectStorage) -> None:
    with pytest.raises(WaselCareError) as exc_info:
        vault_storage.save_bytes("../escape.pdf", PDF_SAMPLE_BYTES)
    assert exc_info.value.status_code == 400
    assert exc_info.value.code == ErrorCode.VALIDATION_ERROR


def test_worker_lifecycle_fact_review_preserves_ai_json_and_promotes_to_patient_core(
    doc_client: TestClient,
    db_session: Session,
    vault_storage: LocalPrivateObjectStorage,
) -> None:
    patient_id, headers = _register_patient(
        doc_client,
        db_session,
        email="doc.flow@waselcare.test",
        first_name="Youssef",
        last_name="Trabelsi",
    )

    upload_resp = doc_client.post(
        f"/api/v1/patients/{patient_id}/documents",
        files={"file": ("discharge.pdf", PDF_SAMPLE_BYTES, "application/pdf")},
        data={"document_type": "discharge_summary", "title": "Hospital Discharge"},
        headers=headers,
    )
    assert upload_resp.status_code == 202
    body = upload_resp.json()
    doc_id = body["document_id"]
    job_id = body["job_id"]

    # Download returns exact bytes with no-store header and writes AuditEvent
    dl = doc_client.get(f"/api/v1/documents/{doc_id}/download", headers=headers)
    assert dl.status_code == 200
    assert dl.content == PDF_SAMPLE_BYTES
    assert dl.headers["cache-control"] == "no-store"

    dl_audits = db_session.execute(
        select(AuditEvent).where(AuditEvent.action == "document.download")
    ).scalars().all()
    assert len(dl_audits) == 1

    # Worker claims queued job, reads bytes, and submits extracted facts
    worker_svc = DocumentVaultService(
        db_session,
        audit_service=AuditService(db_session),
        event_bus=get_event_bus(),
        storage=vault_storage,
    )
    claimed = worker_svc.claim_next_queued_job()
    assert claimed is not None
    assert str(claimed.id) == job_id
    assert claimed.status == ProcessingJobStatus.PROCESSING
    assert claimed.attempts == 1

    _, raw_bytes = worker_svc.read_document_bytes(claimed.document_id)
    assert raw_bytes == PDF_SAMPLE_BYTES

    submitted = worker_svc.submit_extraction_results(
        claimed.id,
        [
            ExtractedFactCreate(
                fact_category="allergies",
                field_path="allergies[0]",
                extracted_value_json={
                    "substance": "Penicilllin",  # intentional OCR typo to test correction
                    "reaction": "Rash",
                    "severity": "moderate",
                },
                confidence=0.91,
                source_reference=SourceReferenceCreate(
                    page_number=1,
                    section_label="Allergies",
                    text_span="Allergic to Penicilllin (rash)",
                ),
            )
        ],
    )
    assert len(submitted) == 1
    fact = submitted[0]
    assert fact.review_status == VerificationStatus.AI_EXTRACTED

    # List extractions via API
    ext_resp = doc_client.get(f"/api/v1/documents/{doc_id}/extractions", headers=headers)
    assert ext_resp.status_code == 200
    assert ext_resp.json()["total"] == 1

    # Patient corrects typo -> original extracted_value_json preserved, FactReview appended,
    # FactConfirmed promotes Allergy into patient_core with SourceReferenceDTO
    review_resp = doc_client.post(
        f"/api/v1/extractions/{fact.id}/review",
        json={
            "decision": "corrected",
            "corrected_value_json": {
                "substance": "Penicillin",
                "reaction": "Rash",
                "severity": "severe",
            },
            "comment": "Fixed spelling and severity",
        },
        headers=headers,
    )
    assert review_resp.status_code == 200
    reviewed = review_resp.json()
    assert reviewed["review_status"] == VerificationStatus.PATIENT_CONFIRMED.value
    assert reviewed["extracted_value_json"]["substance"] == "Penicilllin"
    assert reviewed["effective_value_json"]["substance"] == "Penicillin"
    assert len(reviewed["reviews"]) == 1

    # Verify DB preservation of original extracted_value_json
    db_fact = db_session.get(ExtractedFact, fact.id)
    assert db_fact is not None
    assert db_fact.extracted_value_json["substance"] == "Penicilllin"

    # Verify promotion into patient_core.allergies
    allergies = db_session.execute(select(Allergy)).scalars().all()
    assert len(allergies) == 1
    assert allergies[0].substance == "Penicillin"
    assert allergies[0].verification_status == VerificationStatus.PATIENT_CONFIRMED.value
    assert allergies[0].source_reference_json["document_id"] == doc_id

    # Timeline contains DocumentUploaded and FactConfirmed
    tl_resp = doc_client.get(f"/api/v1/patients/{patient_id}/timeline", headers=headers)
    assert tl_resp.status_code == 200
    event_types = {item["event_type"] for item in tl_resp.json()["items"]}
    assert {"DocumentUploaded", "FactConfirmed"}.issubset(event_types)


def test_worker_mark_job_failed_transitions_status(
    doc_client: TestClient,
    db_session: Session,
    vault_storage: LocalPrivateObjectStorage,
) -> None:
    patient_id, headers = _register_patient(
        doc_client,
        db_session,
        email="doc.fail@waselcare.test",
        first_name="Nadia",
        last_name="Khelifi",
    )
    upload_resp = doc_client.post(
        f"/api/v1/patients/{patient_id}/documents",
        files={"file": ("scan.pdf", PDF_SAMPLE_BYTES, "application/pdf")},
        data={"document_type": "lab_report"},
        headers=headers,
    )
    job_id = upload_resp.json()["job_id"]

    worker_svc = DocumentVaultService(db_session, storage=vault_storage)
    claimed = worker_svc.claim_next_queued_job()
    assert claimed is not None
    assert str(claimed.id) == job_id

    failed = worker_svc.mark_job_failed(
        claimed.id,
        error_code="OCR_TIMEOUT",
        error_message="Scanned PDF exceeded OCR budget",
        needs_manual_review=True,
    )
    assert failed.status == ProcessingJobStatus.NEEDS_MANUAL_REVIEW
    assert failed.error_code == "OCR_TIMEOUT"

    # Document list still shows the document with latest_job status
    docs_resp = doc_client.get(f"/api/v1/patients/{patient_id}/documents", headers=headers)
    assert docs_resp.status_code == 200
    assert docs_resp.json()["items"][0]["latest_job"]["status"] == "needs_manual_review"
    assert db_session.query(Document).count() == 1
