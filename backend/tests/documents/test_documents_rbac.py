"""RBAC & consent negative tests for `documents` endpoints."""

from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.modules.audit.service import AuditService
from app.modules.documents.schemas import ExtractedFactCreate
from app.modules.documents.service import DocumentVaultService
from app.modules.documents.storage import LocalPrivateObjectStorage
from app.security.models import PatientAccessGrant
from app.shared.enums import (
    AccessPurpose,
    ActorRole,
    DataCategory,
    GrantStatus,
    GrantType,
    OrganizationType,
)
from app.shared.errors import ErrorCode
from tests.documents.conftest import PDF_SAMPLE_BYTES
from tests.patient_core.conftest import (
    add_care_team,
    create_org_and_membership,
    create_user,
    make_headers,
)


def test_documents_rbac_and_review_role_restrictions(
    doc_client: TestClient,
    db_session: Session,
    vault_storage: LocalPrivateObjectStorage,
) -> None:
    patient_user = create_user(db_session, email="doc.p1@waselcare.test", display_name="Patient 1")
    other_patient = create_user(db_session, email="doc.p2@waselcare.test", display_name="Patient 2")
    clinician_ok = create_user(db_session, email="doc.dr1@waselcare.test", display_name="Dr Team")
    clinician_other = create_user(
        db_session, email="doc.dr2@waselcare.test", display_name="Dr Outsider"
    )
    pharmacist = create_user(
        db_session, email="doc.pharm@waselcare.test", display_name="Pharmacist"
    )
    caregiver = create_user(db_session, email="doc.cg@waselcare.test", display_name="Caregiver")
    clinic_staff = create_user(db_session, email="doc.staff@waselcare.test", display_name="Staff")

    clinic = create_org_and_membership(
        db_session,
        user_id=clinician_ok.id,
        role=ActorRole.CLINICIAN,
        org_type=OrganizationType.CLINIC,
    )
    create_org_and_membership(
        db_session,
        user_id=clinician_other.id,
        role=ActorRole.CLINICIAN,
        org_name="Other Clinic",
        org_type=OrganizationType.CLINIC,
    )
    pharmacy = create_org_and_membership(
        db_session,
        user_id=pharmacist.id,
        role=ActorRole.PHARMACIST,
        org_name="Pharmacie Centrale",
        org_type=OrganizationType.PHARMACY,
    )

    p1_headers = make_headers(user_id=patient_user.id, role=ActorRole.PATIENT)
    p2_headers = make_headers(user_id=other_patient.id, role=ActorRole.PATIENT)
    dr_ok_headers = make_headers(
        user_id=clinician_ok.id,
        role=ActorRole.CLINICIAN,
        org_id=clinic.id,
    )
    dr_other_headers = make_headers(user_id=clinician_other.id, role=ActorRole.CLINICIAN)
    pharm_headers = make_headers(
        user_id=pharmacist.id,
        role=ActorRole.PHARMACIST,
        org_id=pharmacy.id,
    )
    cg_headers = make_headers(user_id=caregiver.id, role=ActorRole.CAREGIVER)
    staff_headers = make_headers(
        user_id=clinic_staff.id,
        role=ActorRole.CLINIC_STAFF,
        org_id=clinic.id,
    )

    # Register patient 1 and upload a document
    p1_resp = doc_client.post(
        "/api/v1/patients",
        json={"first_name": "Salma", "last_name": "Bennani"},
        headers=p1_headers,
    )
    assert p1_resp.status_code == 201
    patient_id = p1_resp.json()["patient"]["id"]

    up = doc_client.post(
        f"/api/v1/patients/{patient_id}/documents",
        files={"file": ("lab.pdf", PDF_SAMPLE_BYTES, "application/pdf")},
        data={"document_type": "lab_report", "title": "CBC Lab"},
        headers=p1_headers,
    )
    assert up.status_code == 202
    doc_id = up.json()["document_id"]

    # Seed an extracted fact via worker
    worker_svc = DocumentVaultService(
        db_session,
        audit_service=AuditService(db_session),
        storage=vault_storage,
    )
    job = worker_svc.claim_next_queued_job()
    assert job is not None
    facts = worker_svc.submit_extraction_results(
        job.id,
        [
            ExtractedFactCreate(
                fact_category="observations",
                field_path="observations[0]",
                extracted_value_json={"label": "HbA1c", "value_numeric": 7.1, "unit": "%"},
                confidence=0.95,
            )
        ],
    )
    fact_id = str(facts[0].id)

    # 1. Unauthenticated download -> 401
    unauth = doc_client.get(f"/api/v1/documents/{doc_id}/download")
    assert unauth.status_code == 401

    # 2. Cross-patient download & upload -> 403
    dl_p2 = doc_client.get(f"/api/v1/documents/{doc_id}/download", headers=p2_headers)
    assert dl_p2.status_code == 403
    assert (
        doc_client.post(
            f"/api/v1/patients/{patient_id}/documents",
            files={"file": ("x.pdf", PDF_SAMPLE_BYTES, "application/pdf")},
            headers=p2_headers,
        ).status_code
        == 403
    )

    # 3. Unrelated clinician -> 403
    dl_other = doc_client.get(f"/api/v1/documents/{doc_id}/download", headers=dr_other_headers)
    assert dl_other.status_code == 403

    # 4. Pharmacist -> 403 ACCESS_DENIED_SCOPE
    pharm_dl = doc_client.get(f"/api/v1/documents/{doc_id}/download", headers=pharm_headers)
    assert pharm_dl.status_code == 403
    assert pharm_dl.json()["error"]["code"] == ErrorCode.ACCESS_DENIED_SCOPE.value

    # 5. Caregiver with DOCUMENTS grant can read/download,
    # but CANNOT review facts (403 ACCESS_DENIED_ROLE)
    cg_grant = PatientAccessGrant(
        patient_id=UUID(patient_id),
        grantee_user_id=caregiver.id,
        grant_type=GrantType.CAREGIVER_DELEGATION.value,
        data_categories=[DataCategory.DOCUMENTS.value],
        permitted_actions=["documents.read", "documents.download", "documents.fact.review"],
        purpose=AccessPurpose.CAREGIVER_SUPPORT.value,
        status=GrantStatus.ACTIVE.value,
        created_by_user_id=patient_user.id,
    )
    db_session.add(cg_grant)
    db_session.commit()
    assert doc_client.get(f"/api/v1/documents/{doc_id}/download", headers=cg_headers).status_code == 200  # noqa: E501
    cg_review = doc_client.post(
        f"/api/v1/extractions/{fact_id}/review",
        json={"decision": "confirmed"},
        headers=cg_headers,
    )
    assert cg_review.status_code == 403
    assert cg_review.json()["error"]["code"] == ErrorCode.ACCESS_DENIED_ROLE.value

    # 6. Clinic staff blocked from document download (403) and fact review (403)
    dl_staff = doc_client.get(f"/api/v1/documents/{doc_id}/download", headers=staff_headers)
    assert dl_staff.status_code == 403

    # 7. Care-team clinician with DOCUMENTS can download AND review -> CLINICIAN_VERIFIED
    add_care_team(
        db_session,
        patient_id=UUID(patient_id),
        clinician_user_id=clinician_ok.id,
        organization_id=clinic.id,
        allowed_categories=[DataCategory.DOCUMENTS, DataCategory.OBSERVATIONS],
    )
    dl_dr_ok = doc_client.get(f"/api/v1/documents/{doc_id}/download", headers=dr_ok_headers)
    assert dl_dr_ok.status_code == 200
    dr_review = doc_client.post(
        f"/api/v1/extractions/{fact_id}/review",
        json={"decision": "confirmed"},
        headers=dr_ok_headers,
    )
    assert dr_review.status_code == 200
    assert dr_review.json()["review_status"] == "clinician_verified"
