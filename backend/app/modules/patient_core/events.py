"""Domain event subscribers projecting timeline events and promoting confirmed facts."""

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session, sessionmaker

from app.core.db import get_session_factory
from app.events.bus import EventBusProtocol
from app.events.schemas import DomainEvent
from app.modules.audit.service import AuditService
from app.modules.patient_core.schemas import (
    ConfirmedFactPromotionInput,
    TimelineEventCreate,
)
from app.modules.patient_core.service import PatientCoreService
from app.shared.enums import ActorRole, DataCategory, VerificationStatus
from app.shared.schemas import SourceReferenceDTO

_active_event_session: ContextVar[Session | None] = ContextVar(
    "patient_core_active_event_session",
    default=None,
)


@contextmanager
def use_patient_core_event_session(db: Session) -> Iterator[None]:
    """Bind the active request DB session for synchronous in-process event handlers."""
    token = _active_event_session.set(db)
    try:
        yield
    finally:
        try:
            _active_event_session.reset(token)
        except ValueError:
            _active_event_session.set(None)


def _parse_datetime(raw: Any, fallback: datetime) -> datetime:
    if isinstance(raw, datetime):
        return raw
    if isinstance(raw, str) and raw:
        try:
            return datetime.fromisoformat(raw)
        except ValueError:
            return fallback
    return fallback


def _parse_verification_status(raw: Any, default: VerificationStatus) -> VerificationStatus:
    if isinstance(raw, VerificationStatus):
        return raw
    if isinstance(raw, str):
        try:
            return VerificationStatus(raw)
        except ValueError:
            return default
    return default


def _parse_condition_category(module_type: str | None) -> DataCategory:
    if module_type == DataCategory.CANCER.value:
        return DataCategory.CANCER
    if module_type == DataCategory.DIABETES.value:
        return DataCategory.DIABETES
    return DataCategory.GENERAL_CONDITIONS


def register_patient_core_event_handlers(
    event_bus: EventBusProtocol,
    *,
    session_factory: sessionmaker[Session] | None = None,
    fact_loader: Callable[[UUID], ConfirmedFactPromotionInput | None] | None = None,
) -> None:
    """Register idempotent `patient_core` timeline and fact-promotion subscribers."""

    def _run_with_service(fn: Callable[[PatientCoreService], None]) -> None:
        bound_session = _active_event_session.get()
        if bound_session is not None:
            svc = PatientCoreService(
                bound_session,
                audit_service=AuditService(bound_session),
                event_bus=event_bus,
            )
            fn(svc)
            return

        factory = session_factory or get_session_factory()
        db = factory()
        try:
            svc = PatientCoreService(
                db,
                audit_service=AuditService(db),
                event_bus=event_bus,
            )
            fn(svc)
        finally:
            db.close()

    def on_document_uploaded(event: DomainEvent) -> None:
        if event.patient_id is None:
            return
        doc_id = UUID(str(event.payload["document_id"]))
        doc_type = str(event.payload.get("document_type", "document")).replace("_", " ")
        verification = (
            VerificationStatus.CLINICIAN_VERIFIED
            if event.actor_role == ActorRole.CLINICIAN
            else VerificationStatus.SELF_REPORTED
        )
        _run_with_service(
            lambda svc: svc.record_timeline_event(
                TimelineEventCreate(
                    patient_id=event.patient_id,
                    event_time=event.occurred_at,
                    event_type="DocumentUploaded",
                    title=f"Document uploaded ({doc_type})",
                    source_module="documents",
                    source_type="document",
                    source_id=doc_id,
                    data_category=DataCategory.DOCUMENTS,
                    verification_status=verification,
                )
            )
        )

    def on_fact_confirmed(event: DomainEvent) -> None:
        if event.patient_id is None:
            return
        fact_id = UUID(str(event.payload["fact_id"]))
        doc_id = UUID(str(event.payload["document_id"]))
        fact_category = str(event.payload.get("fact_category", "observations"))
        verification = _parse_verification_status(
            event.payload.get("verification_status"),
            VerificationStatus.PATIENT_CONFIRMED,
        )

        def _handle(svc: PatientCoreService) -> None:
            promotion_input: ConfirmedFactPromotionInput | None = None
            if fact_loader is not None:
                promotion_input = fact_loader(fact_id)
            elif "effective_value_json" in event.payload:
                src_ref_raw = event.payload.get("source_reference")
                src_ref = (
                    SourceReferenceDTO.model_validate(src_ref_raw)
                    if isinstance(src_ref_raw, dict)
                    else None
                )
                reviewer_role = (
                    ActorRole(str(event.payload["reviewer_role"]))
                    if event.payload.get("reviewer_role")
                    else (event.actor_role or ActorRole.PATIENT)
                )
                promotion_input = ConfirmedFactPromotionInput(
                    fact_id=fact_id,
                    document_id=doc_id,
                    patient_id=event.patient_id,
                    fact_category=fact_category,
                    field_path=str(event.payload.get("field_path", fact_category)),
                    effective_value_json=dict(event.payload["effective_value_json"]),
                    verification_status=verification,
                    reviewer_user_id=UUID(str(event.payload["reviewer_user_id"])),
                    reviewer_role=reviewer_role,
                    organization_id=(
                        UUID(str(event.payload["organization_id"]))
                        if event.payload.get("organization_id")
                        else None
                    ),
                    source_reference=src_ref,
                )

            if promotion_input is not None:
                svc.promote_confirmed_fact(promotion_input)

            try:
                timeline_cat = DataCategory(fact_category)
            except ValueError:
                timeline_cat = DataCategory.DOCUMENTS

            svc.record_timeline_event(
                TimelineEventCreate(
                    patient_id=event.patient_id,
                    event_time=event.occurred_at,
                    event_type="FactConfirmed",
                    title=f"Extracted {fact_category.replace('_', ' ')} fact confirmed",
                    source_module="documents",
                    source_type="extracted_fact",
                    source_id=fact_id,
                    data_category=timeline_cat,
                    verification_status=verification,
                )
            )

        _run_with_service(_handle)

    def on_encounter_signed(event: DomainEvent) -> None:
        if event.patient_id is None:
            return
        note_id = UUID(str(event.payload["note_id"]))
        _run_with_service(
            lambda svc: svc.record_timeline_event(
                TimelineEventCreate(
                    patient_id=event.patient_id,
                    event_time=event.occurred_at,
                    event_type="EncounterSigned",
                    title="Clinical encounter note signed",
                    source_module="patient_core",
                    source_type="clinical_note",
                    source_id=note_id,
                    data_category=DataCategory.ENCOUNTERS,
                    verification_status=VerificationStatus.CLINICIAN_VERIFIED,
                )
            )
        )

    def on_prescription_issued(event: DomainEvent) -> None:
        if event.patient_id is None:
            return
        rx_id = UUID(str(event.payload["prescription_id"]))
        line_count = event.payload.get("line_count")
        snippet = f"{line_count} medication line(s)" if line_count is not None else None
        _run_with_service(
            lambda svc: svc.record_timeline_event(
                TimelineEventCreate(
                    patient_id=event.patient_id,
                    event_time=event.occurred_at,
                    event_type="PrescriptionIssued",
                    title="Prescription issued",
                    summary_snippet=snippet,
                    source_module="medication",
                    source_type="prescription",
                    source_id=rx_id,
                    data_category=DataCategory.PRESCRIPTIONS,
                    verification_status=VerificationStatus.CLINICIAN_VERIFIED,
                )
            )
        )

    def on_medication_dispensed(event: DomainEvent) -> None:
        if event.patient_id is None:
            return
        dispense_id = UUID(str(event.payload["dispense_id"]))
        dispense_type = event.payload.get("dispense_type", "dispensed")
        _run_with_service(
            lambda svc: svc.record_timeline_event(
                TimelineEventCreate(
                    patient_id=event.patient_id,
                    event_time=event.occurred_at,
                    event_type="MedicationDispensed",
                    title=f"Medication {dispense_type}",
                    source_module="medication",
                    source_type="dispense_event",
                    source_id=dispense_id,
                    data_category=DataCategory.MEDICATIONS,
                    verification_status=VerificationStatus.CLINICIAN_VERIFIED,
                )
            )
        )

    def on_care_task_created(event: DomainEvent) -> None:
        if event.patient_id is None:
            return
        task_id = UUID(str(event.payload["care_task_id"]))
        case_raw = event.payload.get("condition_case_id")
        condition_case_id = UUID(str(case_raw)) if case_raw else None
        _run_with_service(
            lambda svc: svc.record_timeline_event(
                TimelineEventCreate(
                    patient_id=event.patient_id,
                    event_time=event.occurred_at,
                    event_type="CareTaskCreated",
                    title="Follow-up care task created",
                    source_module="coordination",
                    source_type="care_task",
                    source_id=task_id,
                    condition_case_id=condition_case_id,
                    data_category=DataCategory.CARE_TASKS,
                    verification_status=VerificationStatus.CLINICIAN_VERIFIED,
                )
            )
        )

    def on_condition_case_activated(event: DomainEvent) -> None:
        if event.patient_id is None:
            return
        case_id = UUID(str(event.payload["condition_case_id"]))
        module_type = str(event.payload.get("module_type", "condition"))
        _run_with_service(
            lambda svc: svc.record_timeline_event(
                TimelineEventCreate(
                    patient_id=event.patient_id,
                    event_time=event.occurred_at,
                    event_type="ConditionCaseActivated",
                    title=f"{module_type.title()} care case activated",
                    source_module="condition_registry",
                    source_type="condition_case",
                    source_id=case_id,
                    condition_case_id=case_id,
                    data_category=_parse_condition_category(module_type),
                    # Patient-opened cases (confirmed from their own document) must not look
                    # clinician-verified (AGENTS.md rule 2).
                    verification_status=_parse_verification_status(
                        event.payload.get("verification_status"),
                        VerificationStatus.CLINICIAN_VERIFIED,
                    ),
                )
            )
        )

    def on_condition_measurement_recorded(event: DomainEvent) -> None:
        if event.patient_id is None:
            return
        record_id = UUID(str(event.payload["record_id"]))
        case_raw = event.payload.get("condition_case_id")
        condition_case_id = UUID(str(case_raw)) if case_raw else None
        module_type = str(event.payload.get("module_type", "condition_registry"))
        record_type = str(event.payload.get("record_type", "measurement"))
        effective_at = _parse_datetime(event.payload.get("effective_at"), event.occurred_at)
        verification = _parse_verification_status(
            event.payload.get("verification_status"),
            VerificationStatus.SELF_REPORTED,
        )
        _run_with_service(
            lambda svc: svc.record_timeline_event(
                TimelineEventCreate(
                    patient_id=event.patient_id,
                    event_time=effective_at,
                    event_type="ConditionMeasurementRecorded",
                    title=f"{record_type.replace('_', ' ').title()} recorded",
                    source_module=module_type,
                    source_type=record_type,
                    source_id=record_id,
                    condition_case_id=condition_case_id,
                    data_category=_parse_condition_category(module_type),
                    verification_status=verification,
                )
            )
        )

    def on_ai_output_reviewed(event: DomainEvent) -> None:
        if event.patient_id is None:
            return
        generation_id = UUID(str(event.payload["generation_id"]))
        capability = str(event.payload.get("capability_name", "output")).replace("_", " ")
        ai_status = str(event.payload.get("ai_status", "reviewed"))
        verification = (
            VerificationStatus.CLINICIAN_VERIFIED
            if ai_status == "approved"
            else VerificationStatus.REJECTED
        )
        _run_with_service(
            lambda svc: svc.record_timeline_event(
                TimelineEventCreate(
                    patient_id=event.patient_id,
                    event_time=event.occurred_at,
                    event_type="AIOutputReviewed",
                    title=f"AI {capability} {ai_status}",
                    source_module="ai",
                    source_type="ai_output",
                    source_id=generation_id,
                    data_category=DataCategory.ENCOUNTERS,
                    verification_status=verification,
                )
            )
        )

    subscriptions = [
        (
            "DocumentUploaded",
            "patient_core.timeline.document_uploaded",
            on_document_uploaded,
        ),
        ("FactConfirmed", "patient_core.timeline.fact_confirmed", on_fact_confirmed),
        (
            "EncounterSigned",
            "patient_core.timeline.encounter_signed",
            on_encounter_signed,
        ),
        (
            "PrescriptionIssued",
            "patient_core.timeline.prescription_issued",
            on_prescription_issued,
        ),
        (
            "MedicationDispensed",
            "patient_core.timeline.medication_dispensed",
            on_medication_dispensed,
        ),
        ("CareTaskCreated", "patient_core.timeline.care_task_created", on_care_task_created),
        (
            "ConditionCaseActivated",
            "patient_core.timeline.condition_case_activated",
            on_condition_case_activated,
        ),
        (
            "ConditionMeasurementRecorded",
            "patient_core.timeline.condition_measurement",
            on_condition_measurement_recorded,
        ),
        (
            "AIOutputReviewed",
            "patient_core.timeline.ai_output_reviewed",
            on_ai_output_reviewed,
        ),
    ]
    for event_name, handler_name, handler in subscriptions:
        event_bus.subscribe(event_name, handler_name, handler)
