"""Contract conformance tests for `DocumentVaultServiceProtocol`."""

from uuid import uuid4

from sqlalchemy.orm import Session

from app.events.bus import InProcessEventBus
from app.modules.audit.service import AuditService
from app.modules.documents.interfaces import DocumentVaultServiceProtocol
from app.modules.documents.schemas import ExtractedFactCreate
from app.modules.documents.service import DocumentVaultService
from app.modules.documents.storage import LocalPrivateObjectStorage
from app.shared.enums import AccessPurpose, ActorRole, DocumentType, ProcessingJobStatus
from app.shared.schemas import ActorContext
from tests.documents.conftest import PDF_SAMPLE_BYTES


def test_document_vault_service_satisfies_protocol(
    db_session: Session,
    vault_storage: LocalPrivateObjectStorage,
) -> None:
    service: DocumentVaultServiceProtocol = DocumentVaultService(
        db_session,
        audit_service=AuditService(db_session),
        event_bus=InProcessEventBus(),
        storage=vault_storage,
    )
    actor = ActorContext(
        user_id=uuid4(),
        active_role=ActorRole.PATIENT,
        purpose=AccessPurpose.SELF_MANAGEMENT,
        request_id="req_contract_doc",
    )

    concrete = DocumentVaultService(
        db_session,
        audit_service=AuditService(db_session),
        event_bus=InProcessEventBus(),
        storage=vault_storage,
    )
    uploaded = concrete.upload_document(
        uuid4(),
        content=PDF_SAMPLE_BYTES,
        declared_mime="application/pdf",
        title="Contract PDF",
        document_type=DocumentType.LAB_REPORT,
        document_date=None,
        actor=actor,
    )

    claimed = service.claim_next_queued_job()
    assert claimed is not None
    assert claimed.id == uploaded.job_id

    doc_dto, raw = service.read_document_bytes(uploaded.document_id)
    assert doc_dto.id == uploaded.document_id
    assert raw == PDF_SAMPLE_BYTES

    facts = service.submit_extraction_results(
        claimed.id,
        [
            ExtractedFactCreate(
                fact_category="observations",
                field_path="observations[0]",
                extracted_value_json={"label": "Glucose", "value_numeric": 110, "unit": "mg/dL"},
            )
        ],
    )
    assert len(facts) == 1

    fetched = service.get_extracted_fact(facts[0].id)
    assert fetched.id == facts[0].id
    assert fetched.effective_value_json["value_numeric"] == 110

    failed = service.mark_job_failed(claimed.id, error_code="TEST_FAIL", needs_manual_review=False)
    assert failed.status == ProcessingJobStatus.FAILED
