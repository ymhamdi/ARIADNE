"""Domain service for `documents` private vault, worker queue, and fact review."""

from collections.abc import Callable
from datetime import date
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.events.bus import EventBusProtocol
from app.events.schemas import DomainEvent
from app.modules.audit.interfaces import AuditServiceProtocol
from app.modules.audit.schemas import AuditEventCreate
from app.modules.documents.models import (
    Document,
    DocumentProcessingJob,
    ExtractedFact,
    FactReview,
    SourceReference,
)
from app.modules.documents.schemas import (
    DocumentDTO,
    DocumentProcessingJobDTO,
    DocumentUploadResponseDTO,
    ExtractedFactCreate,
    ExtractedFactDTO,
    ExtractedFactWithValueDTO,
    FactReviewCreate,
    FactReviewDTO,
    SourceReferenceRecordDTO,
)
from app.modules.documents.storage import (
    LocalPrivateObjectStorage,
    ObjectStorageProtocol,
    compute_sha256,
    detect_and_validate_media_type,
)
from app.shared.enums import (
    ActorRole,
    AuditOutcome,
    DocumentType,
    ProcessingJobStatus,
    VerificationStatus,
)
from app.shared.errors import ErrorCode, WaselCareError
from app.shared.ids import new_uuid
from app.shared.schemas import ActorContext, PaginatedResponse, SourceReferenceDTO
from app.shared.time import utc_now

_MIME_TO_EXTENSION: dict[str, str] = {
    "application/pdf": "pdf",
    "image/png": "png",
    "image/jpeg": "jpg",
}

_FACT_REVIEWER_ROLES: frozenset[ActorRole] = frozenset(
    {
        ActorRole.PATIENT,
        ActorRole.CLINICIAN,
    }
)


def _to_job_dto(job: DocumentProcessingJob) -> DocumentProcessingJobDTO:
    return DocumentProcessingJobDTO(
        id=job.id,
        document_id=job.document_id,
        parser_version=job.parser_version,
        status=ProcessingJobStatus(job.status),
        attempts=job.attempts,
        started_at=job.started_at,
        finished_at=job.finished_at,
        error_code=job.error_code,
        error_message=job.error_message,
        created_at=job.created_at,
    )


def _to_document_dto(doc: Document) -> DocumentDTO:
    latest_job = _to_job_dto(doc.jobs[0]) if doc.jobs else None
    return DocumentDTO(
        id=doc.id,
        patient_id=doc.patient_id,
        document_type=DocumentType(doc.document_type),
        title=doc.title,
        mime_type=doc.mime_type,
        byte_size=doc.byte_size,
        sha256_checksum=doc.sha256_checksum,
        uploaded_by_user_id=doc.uploaded_by_user_id,
        uploaded_by_role=ActorRole(doc.uploaded_by_role),
        organization_id=doc.organization_id,
        uploaded_at=doc.uploaded_at,
        document_date=doc.document_date,
        status=doc.status,
        latest_job=latest_job,
    )


def _to_source_ref_dto(ref: SourceReference | None) -> SourceReferenceRecordDTO | None:
    if ref is None:
        return None
    return SourceReferenceRecordDTO(
        id=ref.id,
        document_id=ref.document_id,
        page_number=ref.page_number,
        section_label=ref.section_label,
        text_span=ref.text_span,
        bounding_box=ref.bounding_box,
        created_at=ref.created_at,
    )


def _to_review_dto(review: FactReview) -> FactReviewDTO:
    return FactReviewDTO(
        id=review.id,
        fact_id=review.fact_id,
        reviewer_user_id=review.reviewer_user_id,
        reviewer_role=ActorRole(review.reviewer_role),
        organization_id=review.organization_id,
        decision=review.decision,
        corrected_value_json=review.corrected_value_json,
        comment=review.comment,
        reviewed_at=review.reviewed_at,
    )


def _to_extracted_fact_dto(fact: ExtractedFact) -> ExtractedFactDTO:
    return ExtractedFactDTO(
        id=fact.id,
        document_id=fact.document_id,
        job_id=fact.job_id,
        source_reference_id=fact.source_reference_id,
        source_reference=_to_source_ref_dto(fact.source_reference),
        fact_category=fact.fact_category,
        field_path=fact.field_path,
        extracted_value_json=dict(fact.extracted_value_json),
        confidence=fact.confidence,
        review_status=VerificationStatus(fact.review_status),
        reviews=[_to_review_dto(r) for r in fact.reviews],
        created_at=fact.created_at,
        updated_at=fact.updated_at,
    )


def _compute_effective_value(fact: ExtractedFact) -> dict[str, object]:
    for review in reversed(fact.reviews):
        if review.decision == "corrected" and review.corrected_value_json is not None:
            return dict(review.corrected_value_json)
    return dict(fact.extracted_value_json)


def _to_canonical_source_ref(fact: ExtractedFact) -> SourceReferenceDTO | None:
    if fact.source_reference is None:
        return None
    return SourceReferenceDTO(
        document_id=fact.document_id,
        page_number=fact.source_reference.page_number,
        section=fact.source_reference.section_label,
        text_span=fact.source_reference.text_span,
    )


def _to_extracted_fact_with_value_dto(fact: ExtractedFact) -> ExtractedFactWithValueDTO:
    base = _to_extracted_fact_dto(fact)
    return ExtractedFactWithValueDTO(
        **base.model_dump(),
        effective_value_json=_compute_effective_value(fact),
        canonical_source_reference=_to_canonical_source_ref(fact),
    )


class DocumentVaultService:
    """Manages private document storage, async extraction jobs, and fact reviews."""

    def __init__(
        self,
        db: Session,
        *,
        audit_service: AuditServiceProtocol | None = None,
        event_bus: EventBusProtocol | None = None,
        storage: ObjectStorageProtocol | None = None,
        patient_exists_checker: Callable[[UUID], bool] | None = None,
        max_upload_size_bytes: int | None = None,
    ) -> None:
        self._db = db
        self._audit = audit_service
        self._event_bus = event_bus
        self._storage = storage or LocalPrivateObjectStorage()
        self._patient_exists = patient_exists_checker
        if max_upload_size_bytes is not None:
            self._max_upload_bytes = max_upload_size_bytes
        else:
            self._max_upload_bytes = get_settings().max_upload_size_mb * 1024 * 1024

    def _emit_audit(
        self,
        actor: ActorContext,
        *,
        patient_id: UUID,
        action: str,
        resource_type: str,
        resource_id: str | None,
        metadata_json: dict[str, object] | None = None,
    ) -> None:
        if self._audit is None:
            return
        self._audit.record_event(
            AuditEventCreate(
                actor_user_id=actor.user_id,
                actor_role=actor.active_role,
                organization_id=actor.organization_id,
                patient_id=patient_id,
                action=action,
                resource_type=resource_type,
                resource_id=resource_id,
                purpose=actor.purpose,
                outcome=AuditOutcome.ALLOWED,
                request_id=actor.request_id,
                metadata_json=metadata_json,
            )
        )

    def _emit_event(
        self,
        *,
        event_name: str,
        actor: ActorContext,
        patient_id: UUID,
        payload: dict[str, object],
    ) -> None:
        if self._event_bus is None:
            return
        self._event_bus.publish(
            DomainEvent(
                event_name=event_name,
                producer_module="documents",
                actor_user_id=actor.user_id,
                actor_role=actor.active_role,
                patient_id=patient_id,
                correlation_id=actor.request_id,
                payload=payload,
            )
        )

    def _get_document_or_404(self, document_id: UUID) -> Document:
        stmt = (
            select(Document)
            .where(Document.id == document_id)
            .options(selectinload(Document.jobs))
        )
        doc = self._db.execute(stmt).scalar_one_or_none()
        if doc is None:
            raise WaselCareError(
                status_code=404,
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message="Document not found",
            )
        return doc

    def upload_document(
        self,
        patient_id: UUID,
        *,
        content: bytes,
        declared_mime: str | None,
        title: str,
        document_type: DocumentType,
        document_date: date | None,
        actor: ActorContext,
    ) -> DocumentUploadResponseDTO:
        """Validate, store privately, enqueue extraction job, and emit `DocumentUploaded`."""
        if self._patient_exists is not None and not self._patient_exists(patient_id):
            raise WaselCareError(
                status_code=404,
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message="Patient not found",
            )

        if len(content) == 0:
            raise WaselCareError(
                status_code=400,
                code=ErrorCode.VALIDATION_ERROR,
                message="Uploaded document cannot be empty",
            )

        if len(content) > self._max_upload_bytes:
            raise WaselCareError(
                status_code=413,
                code=ErrorCode.DOCUMENT_TOO_LARGE,
                message=(
                    f"Document size ({len(content)} bytes) exceeds maximum allowed "
                    f"({self._max_upload_bytes} bytes)"
                ),
            )

        mime_type = detect_and_validate_media_type(content, declared_mime)
        checksum = compute_sha256(content)
        doc_id = new_uuid()
        ext = _MIME_TO_EXTENSION[mime_type]
        storage_key = f"patients/{patient_id}/{doc_id}.{ext}"

        self._storage.save_bytes(storage_key, content)

        try:
            doc = Document(
                id=doc_id,
                patient_id=patient_id,
                document_type=document_type.value,
                title=title.strip() or f"document.{ext}",
                storage_key=storage_key,
                mime_type=mime_type,
                byte_size=len(content),
                sha256_checksum=checksum,
                uploaded_by_user_id=actor.user_id,
                uploaded_by_role=actor.active_role.value,
                organization_id=actor.organization_id,
                document_date=document_date,
                status="active",
            )
            self._db.add(doc)
            self._db.flush()

            job = DocumentProcessingJob(
                document_id=doc.id,
                parser_version="v1",
                status=ProcessingJobStatus.QUEUED.value,
                attempts=0,
            )
            self._db.add(job)
            self._db.commit()
        except Exception:
            self._db.rollback()
            self._storage.delete(storage_key)
            raise

        refreshed = self._get_document_or_404(doc.id)
        self._emit_audit(
            actor,
            patient_id=patient_id,
            action="document.upload",
            resource_type="document",
            resource_id=str(doc.id),
            metadata_json={
                "document_type": doc.document_type,
                "mime_type": doc.mime_type,
                "byte_size": doc.byte_size,
            },
        )
        self._emit_event(
            event_name="DocumentUploaded",
            actor=actor,
            patient_id=patient_id,
            payload={
                "document_id": str(doc.id),
                "job_id": str(job.id),
                "document_type": doc.document_type,
                "uploaded_by_user_id": str(actor.user_id),
            },
        )
        return DocumentUploadResponseDTO(
            document_id=doc.id,
            job_id=job.id,
            status=ProcessingJobStatus(job.status),
            document=_to_document_dto(refreshed),
        )

    def get_document(self, document_id: UUID) -> DocumentDTO:
        """Return document metadata DTO or raise 404."""
        return _to_document_dto(self._get_document_or_404(document_id))

    def list_patient_documents(
        self,
        patient_id: UUID,
        *,
        limit: int = 20,
        offset: int = 0,
    ) -> PaginatedResponse[DocumentDTO]:
        """List documents for a patient ordered newest-first."""
        total = self._db.execute(
            select(func.count()).select_from(Document).where(Document.patient_id == patient_id)
        ).scalar_one()

        stmt = (
            select(Document)
            .where(Document.patient_id == patient_id)
            .options(selectinload(Document.jobs))
            .order_by(Document.uploaded_at.desc())
            .limit(limit)
            .offset(offset)
        )
        rows = self._db.execute(stmt).scalars().all()
        items = [_to_document_dto(row) for row in rows]
        return PaginatedResponse[DocumentDTO](
            items=items,
            total=total,
            limit=limit,
            offset=offset,
            has_more=(offset + len(items)) < total,
        )

    def download_document(
        self,
        document_id: UUID,
        *,
        actor: ActorContext,
    ) -> tuple[DocumentDTO, bytes]:
        """Read private document bytes and emit `document.download` audit event."""
        doc = self._get_document_or_404(document_id)
        data = self._storage.read_bytes(doc.storage_key)
        self._emit_audit(
            actor,
            patient_id=doc.patient_id,
            action="document.download",
            resource_type="document",
            resource_id=str(doc.id),
        )
        return _to_document_dto(doc), data

    def list_document_extractions(
        self,
        document_id: UUID,
        *,
        limit: int = 50,
        offset: int = 0,
    ) -> PaginatedResponse[ExtractedFactDTO]:
        """Return paginated candidate extracted facts with source references and reviews."""
        self._get_document_or_404(document_id)

        total = self._db.execute(
            select(func.count())
            .select_from(ExtractedFact)
            .where(ExtractedFact.document_id == document_id)
        ).scalar_one()

        stmt = (
            select(ExtractedFact)
            .where(ExtractedFact.document_id == document_id)
            .options(
                selectinload(ExtractedFact.source_reference),
                selectinload(ExtractedFact.reviews),
            )
            .order_by(ExtractedFact.created_at.asc())
            .limit(limit)
            .offset(offset)
        )
        rows = self._db.execute(stmt).scalars().all()
        items = [_to_extracted_fact_dto(row) for row in rows]
        return PaginatedResponse[ExtractedFactDTO](
            items=items,
            total=total,
            limit=limit,
            offset=offset,
            has_more=(offset + len(items)) < total,
        )

    def get_extracted_fact(self, fact_id: UUID) -> ExtractedFactWithValueDTO:
        """Return an extracted fact with its effective (confirmed/corrected) value."""
        stmt = (
            select(ExtractedFact)
            .where(ExtractedFact.id == fact_id)
            .options(
                selectinload(ExtractedFact.source_reference),
                selectinload(ExtractedFact.reviews),
            )
            .execution_options(populate_existing=True)
        )
        fact = self._db.execute(stmt).scalar_one_or_none()
        if fact is None:
            raise WaselCareError(
                status_code=404,
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message="Extracted fact not found",
            )
        return _to_extracted_fact_with_value_dto(fact)

    def review_extracted_fact(
        self,
        fact_id: UUID,
        payload: FactReviewCreate,
        *,
        actor: ActorContext,
    ) -> ExtractedFactWithValueDTO:
        """Append immutable `FactReview`, preserve original AI JSON, and emit `FactConfirmed`."""
        if actor.active_role not in _FACT_REVIEWER_ROLES:
            raise WaselCareError(
                status_code=403,
                code=ErrorCode.ACCESS_DENIED_ROLE,
                message="Only the patient or an authorized clinician may review extracted facts",
                details={"active_role": actor.active_role.value},
            )

        stmt = (
            select(ExtractedFact)
            .where(ExtractedFact.id == fact_id)
            .options(
                selectinload(ExtractedFact.source_reference),
                selectinload(ExtractedFact.reviews),
                selectinload(ExtractedFact.document),
            )
        )
        fact = self._db.execute(stmt).scalar_one_or_none()
        if fact is None:
            raise WaselCareError(
                status_code=404,
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message="Extracted fact not found",
            )

        if payload.decision == "rejected":
            new_status = VerificationStatus.REJECTED
        elif actor.active_role == ActorRole.PATIENT:
            new_status = VerificationStatus.PATIENT_CONFIRMED
        else:
            new_status = VerificationStatus.CLINICIAN_VERIFIED

        review = FactReview(
            fact_id=fact.id,
            reviewer_user_id=actor.user_id,
            reviewer_role=actor.active_role.value,
            organization_id=actor.organization_id,
            decision=payload.decision,
            corrected_value_json=payload.corrected_value_json,
            comment=payload.comment,
        )
        self._db.add(review)
        fact.review_status = new_status.value
        fact.updated_at = utc_now()
        self._db.commit()
        self._db.expire(fact, ["reviews"])

        refreshed = self.get_extracted_fact(fact.id)
        patient_id = fact.document.patient_id

        self._emit_audit(
            actor,
            patient_id=patient_id,
            action="document.fact.review",
            resource_type="extracted_fact",
            resource_id=str(fact.id),
            metadata_json={
                "decision": payload.decision,
                "review_status": new_status.value,
            },
        )

        if payload.decision in ("confirmed", "corrected"):
            src_ref = (
                refreshed.canonical_source_reference.model_dump(mode="json")
                if refreshed.canonical_source_reference is not None
                else None
            )
            self._emit_event(
                event_name="FactConfirmed",
                actor=actor,
                patient_id=patient_id,
                payload={
                    "fact_id": str(fact.id),
                    "document_id": str(fact.document_id),
                    "fact_category": fact.fact_category,
                    "field_path": fact.field_path,
                    "effective_value_json": refreshed.effective_value_json,
                    "verification_status": new_status.value,
                    "reviewer_user_id": str(actor.user_id),
                    "reviewer_role": actor.active_role.value,
                    "organization_id": (
                        str(actor.organization_id) if actor.organization_id else None
                    ),
                    "source_reference": src_ref,
                },
            )

        return refreshed

    # ------------------------------------------------------------------
    # Worker / Extraction Pipeline Interface (DocumentVaultServiceProtocol)
    # ------------------------------------------------------------------

    def claim_next_queued_job(
        self,
        *,
        parser_version: str | None = None,
    ) -> DocumentProcessingJobDTO | None:
        """Atomically claim the oldest queued extraction job."""
        stmt = select(DocumentProcessingJob).where(
            DocumentProcessingJob.status == ProcessingJobStatus.QUEUED.value
        )
        if parser_version is not None:
            stmt = stmt.where(DocumentProcessingJob.parser_version == parser_version)
        stmt = stmt.order_by(DocumentProcessingJob.created_at.asc()).limit(1)

        bind = self._db.get_bind()
        if bind is not None and bind.dialect.name != "sqlite":
            stmt = stmt.with_for_update(skip_locked=True)

        job = self._db.execute(stmt).scalar_one_or_none()
        if job is None:
            return None

        job.status = ProcessingJobStatus.PROCESSING.value
        job.attempts += 1
        job.started_at = utc_now()
        self._db.commit()
        self._db.refresh(job)
        return _to_job_dto(job)

    def read_document_bytes(self, document_id: UUID) -> tuple[DocumentDTO, bytes]:
        """Read document metadata and raw bytes for worker extraction."""
        doc = self._get_document_or_404(document_id)
        data = self._storage.read_bytes(doc.storage_key)
        return _to_document_dto(doc), data

    def submit_extraction_results(
        self,
        job_id: UUID,
        facts: list[ExtractedFactCreate],
    ) -> list[ExtractedFactDTO]:
        """Persist candidate facts with `review_status='ai_extracted'` and complete job."""
        job = self._db.get(DocumentProcessingJob, job_id)
        if job is None:
            raise WaselCareError(
                status_code=404,
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message="Document processing job not found",
            )
        if job.status not in {
            ProcessingJobStatus.QUEUED.value,
            ProcessingJobStatus.PROCESSING.value,
        }:
            raise WaselCareError(
                status_code=400,
                code=ErrorCode.INVALID_STATE_TRANSITION,
                message=f"Cannot submit results for job in status '{job.status}'",
            )

        created_ids: list[UUID] = []
        for item in facts:
            source_ref_id: UUID | None = None
            if item.source_reference is not None:
                src = SourceReference(
                    document_id=job.document_id,
                    page_number=item.source_reference.page_number,
                    section_label=item.source_reference.section_label,
                    text_span=item.source_reference.text_span,
                    bounding_box=item.source_reference.bounding_box,
                )
                self._db.add(src)
                self._db.flush()
                source_ref_id = src.id

            fact = ExtractedFact(
                document_id=job.document_id,
                job_id=job.id,
                source_reference_id=source_ref_id,
                fact_category=item.fact_category,
                field_path=item.field_path,
                extracted_value_json=dict(item.extracted_value_json),
                confidence=item.confidence,
                review_status=VerificationStatus.AI_EXTRACTED.value,
            )
            self._db.add(fact)
            self._db.flush()
            created_ids.append(fact.id)

        job.status = ProcessingJobStatus.COMPLETED.value
        job.finished_at = utc_now()
        self._db.commit()

        if not created_ids:
            return []

        stmt = (
            select(ExtractedFact)
            .where(ExtractedFact.id.in_(created_ids))
            .options(
                selectinload(ExtractedFact.source_reference),
                selectinload(ExtractedFact.reviews),
            )
            .order_by(ExtractedFact.created_at.asc())
        )
        rows = self._db.execute(stmt).scalars().all()
        return [_to_extracted_fact_dto(row) for row in rows]

    def mark_job_failed(
        self,
        job_id: UUID,
        *,
        error_code: str,
        error_message: str | None = None,
        needs_manual_review: bool = False,
    ) -> DocumentProcessingJobDTO:
        """Mark processing job as failed or needing manual review."""
        job = self._db.get(DocumentProcessingJob, job_id)
        if job is None:
            raise WaselCareError(
                status_code=404,
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message="Document processing job not found",
            )
        job.status = (
            ProcessingJobStatus.NEEDS_MANUAL_REVIEW.value
            if needs_manual_review
            else ProcessingJobStatus.FAILED.value
        )
        job.finished_at = utc_now()
        job.error_code = error_code
        job.error_message = error_message
        self._db.commit()
        self._db.refresh(job)
        return _to_job_dto(job)
