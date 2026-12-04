"""Domain event subscribers for `diabetes`.

- `FactConfirmed`: promote a confirmed HbA1c / glucose observation or diabetes diagnosis into the
  open diabetes case.
- `ConditionCaseActivated` (diabetes): backfill values the patient confirmed *before* the case
  existed, read through Patient Core's service interface (no cross-module table access).

Promotion keeps the original verification status; clinician targets stay pending.
"""

import logging
import re
from collections.abc import Callable
from dataclasses import dataclass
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
    ProvenanceSourceType,
    VerificationStatus,
)
from app.shared.errors import WaselCareError
from app.shared.schemas import ProvenanceMetadata
from app.shared.time import ensure_utc

logger = logging.getLogger(__name__)
_Handler = Callable[[DomainEvent], None]

_HBA1C_RE = re.compile(
    r"\b(hb\s*a1c|a1c|ha?emoglobin\s+a1c|glyc(?:at|osyl)ed\s+ha?emoglobin"
    r"|h[eé]moglobine\s+glyqu[eé]e)\b",
    re.IGNORECASE,
)
_GLUCOSE_RE = re.compile(
    r"\b(glucose|glyc[eé]mi\w*|blood\s+sugar|fbg|fpg)\b",
    re.IGNORECASE,
)
_DIABETES_RE = re.compile(r"\b(diabet\w*)\b", re.IGNORECASE)
_CONDITION_CATEGORIES = {DataCategory.GENERAL_CONDITIONS.value, "conditions"}
_OBSERVATION_CATEGORIES = {
    DataCategory.OBSERVATIONS.value,
    "labs",
    "vitals",
    DataCategory.DIABETES.value,
}
_TRUSTED_STATUSES = {
    VerificationStatus.PATIENT_CONFIRMED,
    VerificationStatus.CLINICIAN_VERIFIED,
}


@dataclass(frozen=True)
class _Provenance:
    """Who confirmed the source value, carried onto the diabetes row."""

    user_id: UUID
    role: ActorRole
    organization_id: UUID | None
    verification: VerificationStatus
    document_id: UUID | None
    source_ref_id: UUID | None  # fact id (live) or Patient Core observation id (backfill)
    correlation_id: str


def _infer_diabetes_type(label: str) -> DiabetesType:
    low = label.lower()
    if "gestational" in low:
        return DiabetesType.GESTATIONAL
    if re.search(r"type\s*-?\s*(1|i)\b", low):
        return DiabetesType.TYPE_1
    if re.search(r"type\s*-?\s*(2|ii)\b", low) or "mellitus" in low:
        return DiabetesType.TYPE_2
    return DiabetesType.OTHER


def _infer_glucose_context(text: str) -> GlucoseContext:
    low = text.lower()
    if "fast" in low or "jeun" in low or "fbg" in low or "fpg" in low:
        return GlucoseContext.FASTING
    if "post" in low:
        return GlucoseContext.POST_MEAL
    if "pre" in low:
        return GlucoseContext.PRE_MEAL
    if "bed" in low or "coucher" in low:
        return GlucoseContext.BEDTIME
    return GlucoseContext.RANDOM


def _parse_numeric(value: dict[str, object]) -> float | None:
    for key in ("value_numeric", "value"):
        raw = value.get(key)
        if isinstance(raw, bool):
            continue
        if isinstance(raw, int | float):
            return float(raw)
        if isinstance(raw, str):
            try:
                return float(raw.replace(",", ".").strip())
            except ValueError:
                continue
    return None


def _parse_datetime(raw: object, fallback: datetime) -> datetime:
    if isinstance(raw, datetime):
        return ensure_utc(raw)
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
    """Register diabetes promotion (`FactConfirmed`) and backfill (`ConditionCaseActivated`)."""

    def _session() -> Session:
        return (session_factory or get_session_factory())()

    def _patient_core(db: Session, audit: AuditService) -> PatientCoreService:
        return PatientCoreService(
            db, audit_service=audit, event_bus=event_bus, org_service=OrganizationService(db)
        )

    def _open_diabetes_case_id(db: Session, audit: AuditService, patient_id: UUID) -> UUID | None:
        org_svc = OrganizationService(db)
        registry = ConditionRegistryService(
            db,
            policy=PolicyEngine(db, org_service=org_svc, audit_service=audit),
            audit=audit,
            event_bus=event_bus,
            patient_core=_patient_core(db, audit),
        )
        cases = registry.list_patient_cases(
            patient_id,
            statuses={ConditionCaseStatus.ACTIVE, ConditionCaseStatus.REMISSION},
        )
        return next(
            (c.id for c in cases if c.module_type == ConditionModuleType.DIABETES),
            None,
        )

    def _audit_write(
        audit: AuditService,
        *,
        patient_id: UUID,
        case_id: UUID,
        prov: _Provenance,
        resource_type: str,
        resource_id: UUID,
    ) -> None:
        audit.record_event(
            AuditEventCreate(
                actor_user_id=prov.user_id,
                actor_role=prov.role,
                organization_id=prov.organization_id,
                patient_id=patient_id,
                action="diabetes.fact_promoted",
                resource_type=resource_type,
                resource_id=str(resource_id),
                purpose=(
                    AccessPurpose.SELF_MANAGEMENT
                    if prov.role == ActorRole.PATIENT
                    else AccessPurpose.TREATMENT
                ),
                outcome=AuditOutcome.ALLOWED,
                request_id=prov.correlation_id,
                metadata_json={
                    "source_ref_id": str(prov.source_ref_id) if prov.source_ref_id else None,
                    "source_document_id": str(prov.document_id) if prov.document_id else None,
                    "condition_case_id": str(case_id),
                },
            )
        )

    def _publish_measurement(
        *,
        patient_id: UUID,
        case_id: UUID,
        prov: _Provenance,
        record_type: DiabetesRecordType,
        record_id: UUID,
        effective_at: datetime,
    ) -> None:
        event_bus.publish(
            DomainEvent(
                event_name="ConditionMeasurementRecorded",
                producer_module="diabetes",
                actor_user_id=prov.user_id,
                actor_role=prov.role,
                patient_id=patient_id,
                correlation_id=prov.correlation_id,
                payload={
                    "condition_case_id": str(case_id),
                    "module_type": ConditionModuleType.DIABETES.value,
                    "data_category": DataCategory.DIABETES.value,
                    "record_type": record_type.value,
                    "record_id": str(record_id),
                    "effective_at": ensure_utc(effective_at).isoformat(),
                    "verification_status": prov.verification.value,
                },
            )
        )

    def _promote_profile(
        db: Session,
        audit: AuditService,
        *,
        patient_id: UUID,
        case_id: UUID,
        label: str,
        prov: _Provenance,
    ) -> bool:
        if not label or not _DIABETES_RE.search(label):
            return False
        if db.get(DiabetesCase, case_id) is not None:
            return False  # never overwrite an existing (possibly clinician-set) profile
        # Clinician targets (target_fasting_min/max) stay unset: pending clinician setup.
        db.add(
            DiabetesCase(
                condition_case_id=case_id,
                patient_id=patient_id,
                diabetes_type=_infer_diabetes_type(label).value,
                verification_status=prov.verification.value,
                recorded_by_user_id=prov.user_id,
                recorded_by_role=prov.role.value,
            )
        )
        db.commit()
        _audit_write(
            audit, patient_id=patient_id, case_id=case_id, prov=prov,
            resource_type="diabetes_case", resource_id=case_id,
        )
        return True

    def _promote_measurement(
        db: Session,
        audit: AuditService,
        *,
        patient_id: UUID,
        case_id: UUID,
        code_and_label: str,
        num: float | None,
        unit_raw: str,
        effective_at: datetime,
        prov: _Provenance,
    ) -> bool:
        if num is None or num <= 0:
            return False

        if _HBA1C_RE.search(code_and_label):
            if num > 30.0:
                return False  # likely mmol/mol or a misread: leave for human review
            value_percent = round(num, 2)
            test_date = date.fromisoformat(effective_at.date().isoformat())
            dup = db.execute(
                select(HbA1cRecord.id).where(
                    HbA1cRecord.condition_case_id == case_id,
                    HbA1cRecord.value_percent == value_percent,
                    HbA1cRecord.test_date == test_date,
                )
            ).first()
            if dup is None and prov.source_ref_id is not None:
                dup = db.execute(
                    select(HbA1cRecord.id).where(
                        HbA1cRecord.condition_case_id == case_id,
                        HbA1cRecord.observation_id == prov.source_ref_id,
                    )
                ).first()
            if dup is not None:
                return False
            rec = HbA1cRecord(
                condition_case_id=case_id,
                patient_id=patient_id,
                value_percent=value_percent,
                test_date=test_date,
                source_document_id=prov.document_id,
                observation_id=prov.source_ref_id,
                verification_status=prov.verification.value,
                recorded_by_user_id=prov.user_id,
                recorded_by_role=prov.role.value,
            )
            db.add(rec)
            db.commit()
            db.refresh(rec)
            _audit_write(
                audit, patient_id=patient_id, case_id=case_id, prov=prov,
                resource_type="hba1c_record", resource_id=rec.id,
            )
            _publish_measurement(
                patient_id=patient_id, case_id=case_id, prov=prov,
                record_type=DiabetesRecordType.HBA1C_RECORD, record_id=rec.id,
                effective_at=effective_at,
            )
            return True

        if _GLUCOSE_RE.search(code_and_label):
            unit = GlucoseUnit.MMOL_L if "mmol" in unit_raw.lower() else GlucoseUnit.MG_DL
            try:
                mg_dl = convert_to_mg_dl(num, unit)
            except WaselCareError:
                return False  # out of physiological bounds: leave for human review
            ctx = _infer_glucose_context(code_and_label)
            # Provenance tag doubles as an idempotency key: re-confirming, correcting or
            # backfilling the same document value must not duplicate readings.
            source_tag = (
                f"Document extraction · doc {str(prov.document_id)[:8]}"
                if prov.document_id
                else "Patient record"
            )
            dup = db.execute(
                select(GlucoseReading.id).where(
                    GlucoseReading.condition_case_id == case_id,
                    GlucoseReading.value_mg_dl == mg_dl,
                    GlucoseReading.context == ctx.value,
                    GlucoseReading.source_device == source_tag,
                )
            ).first()
            if dup is not None:
                return False
            reading = GlucoseReading(
                condition_case_id=case_id,
                patient_id=patient_id,
                value_mg_dl=mg_dl,
                original_value=num,
                original_unit=unit.value,
                measured_at=effective_at,
                context=ctx.value,
                source_device=source_tag,
                verification_status=prov.verification.value,
                recorded_by_user_id=prov.user_id,
                recorded_by_role=prov.role.value,
            )
            db.add(reading)
            db.commit()
            db.refresh(reading)
            _audit_write(
                audit, patient_id=patient_id, case_id=case_id, prov=prov,
                resource_type="glucose_reading", resource_id=reading.id,
            )
            _publish_measurement(
                patient_id=patient_id, case_id=case_id, prov=prov,
                record_type=DiabetesRecordType.GLUCOSE_READING, record_id=reading.id,
                effective_at=reading.measured_at,
            )
            return True
        return False

    # -------------------------------------------------------------- FactConfirmed (live)

    def _on_fact_confirmed(event: DomainEvent) -> None:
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
        if fact_category not in _CONDITION_CATEGORIES | _OBSERVATION_CATEGORIES:
            return

        try:
            verification = VerificationStatus(
                str(payload.get("verification_status", VerificationStatus.PATIENT_CONFIRMED.value))
            )
        except ValueError:
            verification = VerificationStatus.PATIENT_CONFIRMED
        prov = _Provenance(
            user_id=UUID(str(payload["reviewer_user_id"])),
            role=(
                ActorRole(str(payload["reviewer_role"]))
                if payload.get("reviewer_role")
                else (event.actor_role or ActorRole.PATIENT)
            ),
            organization_id=(
                UUID(str(payload["organization_id"])) if payload.get("organization_id") else None
            ),
            verification=verification,
            document_id=UUID(str(payload["document_id"])) if payload.get("document_id") else None,
            source_ref_id=UUID(str(payload["fact_id"])),
            correlation_id=event.correlation_id or str(event.event_id),
        )

        db = _session()
        try:
            audit = AuditService(db)
            case_id = _open_diabetes_case_id(db, audit, event.patient_id)
            if case_id is None:
                return
            if fact_category in _CONDITION_CATEGORIES:
                label = str(value.get("label") or value.get("condition") or "").strip()
                _promote_profile(
                    db, audit, patient_id=event.patient_id, case_id=case_id,
                    label=label, prov=prov,
                )
                return
            _promote_measurement(
                db, audit,
                patient_id=event.patient_id,
                case_id=case_id,
                code_and_label=f"{value.get('code') or ''} {value.get('label') or ''}".strip(),
                num=_parse_numeric(value),
                unit_raw=str(value.get("unit") or ""),
                effective_at=_parse_datetime(value.get("effective_at"), event.occurred_at),
                prov=prov,
            )
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    # ------------------------------------------------- ConditionCaseActivated (backfill)

    def _on_case_activated(event: DomainEvent) -> None:
        if event.patient_id is None:
            return
        if str(event.payload.get("module_type", "")) != ConditionModuleType.DIABETES.value:
            return
        case_id = UUID(str(event.payload["condition_case_id"]))
        correlation = event.correlation_id or str(event.event_id)

        db = _session()
        try:
            audit = AuditService(db)
            summary = _patient_core(db, audit).get_patient_summary(
                event.patient_id,
                {DataCategory.GENERAL_CONDITIONS, DataCategory.OBSERVATIONS},
            )

            def prov_of(item_id: UUID, p: ProvenanceMetadata) -> _Provenance | None:
                status = VerificationStatus(p.verification_status)
                if status not in _TRUSTED_STATUSES:
                    return None  # only human-confirmed values enter the diabetes record
                return _Provenance(
                    user_id=p.recorded_by_user_id,
                    role=ActorRole(p.recorded_by_role),
                    organization_id=p.organization_id,
                    verification=status,
                    document_id=(
                        p.source_id
                        if p.source_type == ProvenanceSourceType.DOCUMENT_EXTRACTION
                        else None
                    ),
                    source_ref_id=item_id,
                    correlation_id=correlation,
                )

            for cond in summary.conditions:
                if cond.clinical_status.lower() in {"resolved", "inactive", "refuted"}:
                    continue
                prov = prov_of(cond.id, cond.provenance)
                if prov is not None and _promote_profile(
                    db, audit, patient_id=event.patient_id, case_id=case_id,
                    label=cond.label, prov=prov,
                ):
                    break

            for obs in summary.recent_observations:
                prov = prov_of(obs.id, obs.provenance)
                if prov is None:
                    continue
                _promote_measurement(
                    db, audit,
                    patient_id=event.patient_id,
                    case_id=case_id,
                    code_and_label=f"{obs.code} {obs.label}".strip(),
                    num=obs.value_numeric,
                    unit_raw=obs.unit or "",
                    effective_at=ensure_utc(obs.effective_at),
                    prov=prov,
                )
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def _safe(name: str, fn: _Handler) -> _Handler:
        def wrapper(event: DomainEvent) -> None:
            # A promotion failure must never fail the request that emitted the event (the
            # source write is already committed) nor stop later subscribers.
            try:
                fn(event)
            except Exception:
                logger.exception("%s failed event_id=%s", name, event.event_id)

        return wrapper

    event_bus.subscribe(
        "FactConfirmed",
        "diabetes.fact_confirmed",
        _safe("diabetes.fact_confirmed", _on_fact_confirmed),
    )
    event_bus.subscribe(
        "ConditionCaseActivated",
        "diabetes.backfill_on_case_activated",
        _safe("diabetes.backfill_on_case_activated", _on_case_activated),
    )

