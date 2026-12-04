"""Domain event subscribers for `diabetes` (FactConfirmed promotion)."""

import logging
import re
from datetime import date, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.db import get_session_factory
from app.events.bus import EventBusProtocol
from app.events.schemas import DomainEvent
from app.modules.audit.schemas import AuditEventCreate
from app.modules.audit.service import AuditService
from app.modules.condition_registry.service import ConditionRegistryService
from app.modules.diabetes.enums import (
    DiabetesRecordType,
    DiabetesType,
    GlucoseContext,
    GlucoseUnit,
)
from app.modules.diabetes.models import DiabetesCase, GlucoseReading, HbA1cRecord
from app.modules.diabetes.service import convert_to_mg_dl
from app.modules.organizations.service import OrganizationService
from app.modules.patient_core.service import PatientCoreService
from app.security.policy import PolicyEngine
from app.shared.enums import (
    AccessPurpose,
    ActorRole,
    AuditOutcome,
    ConditionCaseStatus,
    ConditionModuleType,
    DataCategory,
    VerificationStatus,
)
from app.shared.errors import WaselCareError
from app.shared.time import ensure_utc

logger = logging.getLogger(__name__)

_HBA1C_RE = re.compile(
    r"\b(hb\s*a1c|a1c|ha?emoglobin\s+a1c|glyc(?:at|osyl)ed\s+ha?emoglobin|h[eé]moglobine\s+glyqu[eé]e)\b",
    re.IGNORECASE,
)
_GLUCOSE_RE = re.compile(
    r"\b(glucose|glyc[eé]mi\w*|blood\s+sugar|fbg|fpg)\b",
    re.IGNORECASE,
)
_DIABETES_RE = re.compile(r"\b(diabet\w*)\b", re.IGNORECASE)


def _infer_diabetes_type(label: str) -> DiabetesType:
    low = label.lower()
    if "gestational" in low:
        return DiabetesType.GESTATIONAL
    if "type 1" in low or "type i " in low or "type-1" in low:
        return DiabetesType.TYPE_1
    if "type 2" in low or "type ii" in low or "type-2" in low or "mellitus" in low:
        return DiabetesType.TYPE_2
    return DiabetesType.OTHER


def _infer_glucose_context(text: str) -> GlucoseContext:
    low = text.lower()
    if "fast" in low or "jeun" in low:
        return GlucoseContext.FASTING
    if "post" in low:
        return GlucoseContext.POST_MEAL
    if "pre" in low:
        return GlucoseContext.PRE_MEAL
    if "bed" in low or "coucher" in low:
        return GlucoseContext.BEDTIME
    return GlucoseContext.RANDOM


def _parse_numeric(value: dict[str, object]) -> float | None:
    raw = value.get("value_numeric")
    if isinstance(raw, int | float):
        return float(raw)
    if isinstance(raw, str):
        try:
            return float(raw.replace(",", "."))
        except ValueError:
            return None
    raw_alt = value.get("value")
    if isinstance(raw_alt, int | float):
        return float(raw_alt)
    return None


def _parse_datetime(raw: object, fallback: datetime) -> datetime:
    if isinstance(raw, str) and raw.strip():
        try:
            return ensure_utc(datetime.fromisoformat(raw.strip()))
        except ValueError:
            pass
    return ensure_utc(fallback)


def register_diabetes_event_handlers(
    event_bus: EventBusProtocol,
    *,
    session_factory: sessionmaker[Session] | None = None,
) -> None:
    """Promote confirmed HbA1c, glucose, and diabetes condition facts into `diabetes` tables."""

    def on_fact_confirmed(event: DomainEvent) -> None:
        # A promotion failure must never fail the user's fact review (already committed upstream)
        # nor stop later FactConfirmed subscribers; the fact stays in patient_core either way.
        try:
            _promote(event)
        except Exception:
            logger.exception(
                "diabetes.fact_confirmed promotion failed event_id=%s", event.event_id
            )

    def _promote(event: DomainEvent) -> None:
        if event.patient_id is None:
            return
        payload = event.payload
        value = payload.get("effective_value_json")
        if (
            not isinstance(value, dict)
            or not payload.get("fact_id")
            or not payload.get("reviewer_user_id")
        ):
            return

        fact_category = str(payload.get("fact_category", "")).lower()
        if fact_category not in {
            DataCategory.OBSERVATIONS.value,
            "labs",
            "vitals",
            DataCategory.DIABETES.value,
            DataCategory.GENERAL_CONDITIONS.value,
            "conditions",
        }:
            return

        fact_id = UUID(str(payload["fact_id"]))
        doc_id = UUID(str(payload["document_id"])) if payload.get("document_id") else None
        reviewer_id = UUID(str(payload["reviewer_user_id"]))
        org_id = UUID(str(payload["organization_id"])) if payload.get("organization_id") else None
        reviewer_role = (
            ActorRole(str(payload["reviewer_role"]))
            if payload.get("reviewer_role")
            else (event.actor_role or ActorRole.PATIENT)
        )
        raw_status = str(
            payload.get("verification_status", VerificationStatus.PATIENT_CONFIRMED.value)
        )
        try:
            verification = VerificationStatus(raw_status)
        except ValueError:
            verification = VerificationStatus.PATIENT_CONFIRMED

        factory = session_factory or get_session_factory()
        db = factory()
        try:
            audit = AuditService(db)
            org_svc = OrganizationService(db)
            policy = PolicyEngine(db, org_service=org_svc, audit_service=audit)
            patient_core = PatientCoreService(
                db, audit_service=audit, event_bus=event_bus, org_service=org_svc
            )
            registry = ConditionRegistryService(
                db, policy=policy, audit=audit, event_bus=event_bus, patient_core=patient_core
            )
            cases = registry.list_patient_cases(
                event.patient_id,
                statuses={ConditionCaseStatus.ACTIVE, ConditionCaseStatus.REMISSION},
            )
            diabetes_case = next(
                (c for c in cases if c.module_type == ConditionModuleType.DIABETES),
                None,
            )
            if diabetes_case is None:
                return

            def _audit_write(resource_type: str, resource_id: UUID) -> None:
                audit.record_event(
                    AuditEventCreate(
                        actor_user_id=reviewer_id,
                        actor_role=reviewer_role,
                        organization_id=org_id,
                        patient_id=event.patient_id,
                        action="diabetes.fact_promoted",
                        resource_type=resource_type,
                        resource_id=str(resource_id),
                        purpose=(
                            AccessPurpose.SELF_MANAGEMENT
                            if reviewer_role == ActorRole.PATIENT
                            else AccessPurpose.TREATMENT
                        ),
                        outcome=AuditOutcome.ALLOWED,
                        request_id=str(event.correlation_id or event.event_id),
                        metadata_json={
                            "source_fact_id": str(fact_id),
                            "source_document_id": str(doc_id) if doc_id else None,
                            "condition_case_id": str(diabetes_case.id),
                        },
                    )
                )

            if fact_category in {DataCategory.GENERAL_CONDITIONS.value, "conditions"}:
                label = str(value.get("label") or value.get("condition") or "").strip()
                if not label or not _DIABETES_RE.search(label):
                    return
                existing_profile = db.get(DiabetesCase, diabetes_case.id)
                if existing_profile is not None:
                    return
                dtype = _infer_diabetes_type(label)
                profile = DiabetesCase(
                        condition_case_id=diabetes_case.id,
                        patient_id=event.patient_id,
                        diabetes_type=dtype.value,
                        verification_status=verification.value,
                        recorded_by_user_id=reviewer_id,
                        recorded_by_role=reviewer_role.value,
                )
                # Clinician targets (target_fasting_min/max) stay unset: pending clinician setup.
                db.add(profile)
                db.commit()
                _audit_write("diabetes_case", diabetes_case.id)
                return

            # Observations / labs promotion (HbA1c & blood glucose)
            code_and_label = f"{value.get('code') or ''} {value.get('label') or ''}".strip()
            num = _parse_numeric(value)
            if num is None or num <= 0:
                return

            effective_at = _parse_datetime(value.get("effective_at"), event.occurred_at)

            if _HBA1C_RE.search(code_and_label) and num <= 30.0:
                exists = db.execute(
                    select(HbA1cRecord.id).where(HbA1cRecord.observation_id == fact_id)
                ).scalar_one_or_none()
                if exists is not None:
                    return
                rec = HbA1cRecord(
                    condition_case_id=diabetes_case.id,
                    patient_id=event.patient_id,
                    value_percent=round(num, 2),
                    test_date=date.fromisoformat(effective_at.date().isoformat()),
                    source_document_id=doc_id,
                    observation_id=fact_id,
                    verification_status=verification.value,
                    recorded_by_user_id=reviewer_id,
                    recorded_by_role=reviewer_role.value,
                )
                db.add(rec)
                db.commit()
                db.refresh(rec)
                _audit_write("hba1c_record", rec.id)
                event_bus.publish(
                    DomainEvent(
                        event_name="ConditionMeasurementRecorded",
                        producer_module="diabetes",
                        actor_user_id=reviewer_id,
                        actor_role=reviewer_role,
                        patient_id=event.patient_id,
                        correlation_id=event.correlation_id,
                        payload={
                            "condition_case_id": str(diabetes_case.id),
                            "module_type": ConditionModuleType.DIABETES.value,
                            "data_category": DataCategory.DIABETES.value,
                            "record_type": DiabetesRecordType.HBA1C_RECORD.value,
                            "record_id": str(rec.id),
                            "effective_at": ensure_utc(effective_at).isoformat(),
                            "verification_status": verification.value,
                        },
                    )
                )
                return

            if _GLUCOSE_RE.search(code_and_label):
                raw_unit = str(value.get("unit") or "").strip().lower()
                unit = (
                    GlucoseUnit.MMOL_L
                    if "mmol" in raw_unit
                    else GlucoseUnit.MG_DL
                )
                try:
                    mg_dl = convert_to_mg_dl(num, unit)
                except WaselCareError:
                    return  # out of physiological bounds: leave for human review
                ctx = _infer_glucose_context(code_and_label)
                # Provenance tag doubles as an idempotency key: re-confirming / correcting the
                # same document fact must not duplicate readings even when no date was extracted.
                source_tag = (
                    f"Document extraction · doc {str(doc_id)[:8]}"
                    if doc_id
                    else "Document extraction"
                )
                dup = db.execute(
                    select(GlucoseReading.id).where(
                        GlucoseReading.condition_case_id == diabetes_case.id,
                        GlucoseReading.value_mg_dl == mg_dl,
                        GlucoseReading.context == ctx.value,
                        GlucoseReading.source_device == source_tag,
                    )
                ).first()
                if dup is not None:
                    return
                reading = GlucoseReading(
                    condition_case_id=diabetes_case.id,
                    patient_id=event.patient_id,
                    value_mg_dl=mg_dl,
                    original_value=num,
                    original_unit=unit.value,
                    measured_at=effective_at,
                    context=ctx.value,
                    source_device=source_tag,
                    verification_status=verification.value,
                    recorded_by_user_id=reviewer_id,
                    recorded_by_role=reviewer_role.value,
                )
                db.add(reading)
                db.commit()
                db.refresh(reading)
                _audit_write("glucose_reading", reading.id)
                event_bus.publish(
                    DomainEvent(
                        event_name="ConditionMeasurementRecorded",
                        producer_module="diabetes",
                        actor_user_id=reviewer_id,
                        actor_role=reviewer_role,
                        patient_id=event.patient_id,
                        correlation_id=event.correlation_id,
                        payload={
                            "condition_case_id": str(diabetes_case.id),
                            "module_type": ConditionModuleType.DIABETES.value,
                            "data_category": DataCategory.DIABETES.value,
                            "record_type": DiabetesRecordType.GLUCOSE_READING.value,
                            "record_id": str(reading.id),
                            "effective_at": ensure_utc(reading.measured_at).isoformat(),
                            "verification_status": verification.value,
                        },
                    )
                )
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    event_bus.subscribe(
        "FactConfirmed",
        "diabetes.fact_confirmed",
        on_fact_confirmed,
    )
