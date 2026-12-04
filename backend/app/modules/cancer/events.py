"""Domain event subscribers for `cancer`.

Pre-fills only the oncology profile's `diagnosis_label` from a human-confirmed cancer diagnosis,
keeping that confirmation's verification status (e.g. `patient_confirmed`). Stage, team, treatment
plans, sessions and any dosing remain clinician-authored (AGENTS.md rules 1-3). An existing
profile is never overwritten.

- `FactConfirmed` (conditions): an open cancer case without a profile gets the confirmed label.
- `ConditionCaseActivated` (cancer): backfill from conditions confirmed before the case existed,
  read through Patient Core's service interface.
"""

import logging
import re
from collections.abc import Callable
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.db import get_session_factory
from app.events.bus import EventBusProtocol
from app.events.schemas import DomainEvent
from app.modules.audit.schemas import AuditEventCreate
from app.modules.audit.service import AuditService
from app.modules.cancer.models import CancerCase
from app.modules.condition_registry.service import ConditionRegistryService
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

logger = logging.getLogger(__name__)
_Handler = Callable[[DomainEvent], None]

_CANCER_RE = re.compile(
    r"\b(cancer|carcinoma|oncolog\w*|lymphoma|leuka?emia|melanoma|sarcoma|myeloma|"
    r"adenocarcinoma|neoplasm|malignan\w*)\b",
    re.IGNORECASE,
)
_NOT_PERSONAL_RE = re.compile(
    r"\b(family\s+history|mother|father|sister|brother|parent|no\s+(?:known\s+)?history|"
    r"denies|negative\s+for|ruled\s+out|rule\s+out|r/o|risk\s+of|screening|suspected|possible)\b",
    re.IGNORECASE,
)
_CONDITION_CATEGORIES = {DataCategory.GENERAL_CONDITIONS.value, "conditions"}
_TRUSTED = {VerificationStatus.PATIENT_CONFIRMED, VerificationStatus.CLINICIAN_VERIFIED}
_INACTIVE_CLINICAL = {"resolved", "inactive", "refuted"}


def _is_personal_cancer_diagnosis(label: str) -> bool:
    return bool(label) and bool(_CANCER_RE.search(label)) and not _NOT_PERSONAL_RE.search(label)


def register_cancer_event_handlers(
    event_bus: EventBusProtocol,
    *,
    session_factory: sessionmaker[Session] | None = None,
) -> None:
    """Register cancer profile pre-fill subscribers."""

    def _session() -> Session:
        return (session_factory or get_session_factory())()

    def _patient_core(db: Session, audit: AuditService) -> PatientCoreService:
        return PatientCoreService(
            db, audit_service=audit, event_bus=event_bus, org_service=OrganizationService(db)
        )

    def _prefill(
        db: Session,
        audit: AuditService,
        *,
        patient_id: UUID,
        case_id: UUID,
        label: str,
        verification: VerificationStatus,
        user_id: UUID,
        role: ActorRole,
        organization_id: UUID | None,
        correlation_id: str,
    ) -> bool:
        if db.get(CancerCase, case_id) is not None:
            return False
        # One profile per patient's active cancer journey: never compete with another profile.
        other = db.execute(
            select(CancerCase.condition_case_id).where(CancerCase.patient_id == patient_id)
        ).first()
        if other is not None:
            return False
        db.add(
            CancerCase(
                condition_case_id=case_id,
                patient_id=patient_id,
                diagnosis_label=label[:200],
                verification_status=verification.value,
                recorded_by_user_id=user_id,
                recorded_by_role=role.value,
            )
        )
        db.commit()
        audit.record_event(
            AuditEventCreate(
                actor_user_id=user_id,
                actor_role=role,
                organization_id=organization_id,
                patient_id=patient_id,
                action="cancer.profile_prefilled_from_confirmed_fact",
                resource_type="cancer_profile",
                resource_id=str(case_id),
                purpose=(
                    AccessPurpose.SELF_MANAGEMENT
                    if role == ActorRole.PATIENT
                    else AccessPurpose.TREATMENT
                ),
                outcome=AuditOutcome.ALLOWED,
                request_id=correlation_id,
                metadata_json={"verification_status": verification.value},
            )
        )
        return True

    def _on_fact_confirmed(event: DomainEvent) -> None:
        if event.patient_id is None:
            return
        payload = event.payload
        if str(payload.get("fact_category", "")).lower() not in _CONDITION_CATEGORIES:
            return
        value = payload.get("effective_value_json")
        if not isinstance(value, dict) or not payload.get("reviewer_user_id"):
            return
        if str(value.get("clinical_status") or "active").lower() in _INACTIVE_CLINICAL:
            return
        label = str(value.get("label") or value.get("condition") or "").strip()
        if not _is_personal_cancer_diagnosis(label):
            return
        try:
            verification = VerificationStatus(str(payload.get("verification_status")))
        except ValueError:
            return
        if verification not in _TRUSTED:
            return
        role = (
            ActorRole(str(payload["reviewer_role"]))
            if payload.get("reviewer_role")
            else (event.actor_role or ActorRole.PATIENT)
        )

        db = _session()
        try:
            audit = AuditService(db)
            org_svc = OrganizationService(db)
            registry = ConditionRegistryService(
                db,
                policy=PolicyEngine(db, org_service=org_svc, audit_service=audit),
                audit=audit,
                event_bus=event_bus,
                patient_core=_patient_core(db, audit),
            )
            case_id = next(
                (
                    c.id
                    for c in registry.list_patient_cases(
                        event.patient_id,
                        statuses={ConditionCaseStatus.ACTIVE, ConditionCaseStatus.REMISSION},
                    )
                    if c.module_type == ConditionModuleType.CANCER
                ),
                None,
            )
            if case_id is None:
                return
            _prefill(
                db, audit,
                patient_id=event.patient_id,
                case_id=case_id,
                label=label,
                verification=verification,
                user_id=UUID(str(payload["reviewer_user_id"])),
                role=role,
                organization_id=(
                    UUID(str(payload["organization_id"]))
                    if payload.get("organization_id")
                    else None
                ),
                correlation_id=event.correlation_id or str(event.event_id),
            )
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def _on_case_activated(event: DomainEvent) -> None:
        if event.patient_id is None:
            return
        if str(event.payload.get("module_type", "")) != ConditionModuleType.CANCER.value:
            return
        case_id = UUID(str(event.payload["condition_case_id"]))
        db = _session()
        try:
            audit = AuditService(db)
            summary = _patient_core(db, audit).get_patient_summary(
                event.patient_id, {DataCategory.GENERAL_CONDITIONS}
            )
            for cond in summary.conditions:
                status = VerificationStatus(cond.provenance.verification_status)
                if status not in _TRUSTED or cond.clinical_status.lower() in _INACTIVE_CLINICAL:
                    continue
                if not _is_personal_cancer_diagnosis(cond.label):
                    continue
                _prefill(
                    db, audit,
                    patient_id=event.patient_id,
                    case_id=case_id,
                    label=cond.label,
                    verification=status,
                    user_id=cond.provenance.recorded_by_user_id,
                    role=ActorRole(cond.provenance.recorded_by_role),
                    organization_id=cond.provenance.organization_id,
                    correlation_id=event.correlation_id or str(event.event_id),
                )
                break
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def _safe(name: str, fn: _Handler) -> _Handler:
        def wrapper(event: DomainEvent) -> None:
            try:
                fn(event)
            except Exception:
                logger.exception("%s failed event_id=%s", name, event.event_id)

        return wrapper

    event_bus.subscribe(
        "FactConfirmed",
        "cancer.fact_confirmed",
        _safe("cancer.fact_confirmed", _on_fact_confirmed),
    )
    event_bus.subscribe(
        "ConditionCaseActivated",
        "cancer.backfill_on_case_activated",
        _safe("cancer.backfill_on_case_activated", _on_case_activated),
    )
