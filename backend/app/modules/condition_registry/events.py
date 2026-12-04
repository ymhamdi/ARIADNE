"""Domain event subscribers for `condition_registry`."""

import logging
import re
from uuid import UUID

from sqlalchemy.orm import Session, sessionmaker

from app.core.db import get_session_factory
from app.events.bus import EventBusProtocol
from app.events.schemas import DomainEvent
from app.modules.audit.service import AuditService
from app.modules.condition_registry.schemas import ConditionCaseCreate
from app.modules.condition_registry.service import ConditionRegistryService
from app.modules.organizations.service import OrganizationService
from app.modules.patient_core.service import PatientCoreService
from app.security.policy import PolicyEngine
from app.shared.enums import AccessPurpose, ActorRole, ConditionModuleType, DataCategory
from app.shared.errors import WaselCareError
from app.shared.schemas import ActorContext

_DIABETES_RE = re.compile(r"\b(diabet\w*|hba1c|e10|e11|insulin[- ]dependent)\b", re.IGNORECASE)
_CANCER_RE = re.compile(
    r"\b(cancer|carcinoma|oncolog\w*|chemotherapy|lymphoma|leukemia|melanoma|sarcoma)\b",
    re.IGNORECASE,
)
# Patient path: only an explicitly written diagnosis, never inferred from a lab value (rule 1).
_PATIENT_DIABETES_RE = re.compile(r"\b(diabet\w*|e1[0134](?:\.\d+)?)\b", re.IGNORECASE)
_NOT_A_PERSONAL_DIAGNOSIS_RE = re.compile(
    r"\b(family\s+history|history\s+of\s+family|mother|father|sister|brother|parent|"
    r"no\s+(?:known\s+)?(?:history|evidence)|denies|negative\s+for|ruled\s+out|"
    r"rule\s+out|r/o|risk\s+of|at\s+risk|screening|suspected|possible|prediabet\w*)\b",
    re.IGNORECASE,
)

logger = logging.getLogger(__name__)


def _infer_modules_from_fact(
    fact_category: str,
    value: dict[str, object],
) -> list[ConditionModuleType]:
    cat = fact_category.lower()
    if cat not in {
        DataCategory.GENERAL_CONDITIONS.value,
        "conditions",
        DataCategory.OBSERVATIONS.value,
        "labs",
    }:
        return []
    text = " ".join(str(v) for v in value.values() if v is not None)
    modules: list[ConditionModuleType] = []
    if _DIABETES_RE.search(text):
        modules.append(ConditionModuleType.DIABETES)
    if _CANCER_RE.search(text) and cat in {DataCategory.GENERAL_CONDITIONS.value, "conditions"}:
        modules.append(ConditionModuleType.CANCER)
    return modules


def _infer_modules_from_patient_confirmed_diagnosis(
    fact_category: str,
    value: dict[str, object],
) -> list[ConditionModuleType]:
    """Modules for a diagnosis the patient confirmed from their own document (conditions only)."""
    if fact_category.lower() not in {DataCategory.GENERAL_CONDITIONS.value, "conditions"}:
        return []
    if str(value.get("clinical_status") or "active").lower() in {"resolved", "inactive", "refuted"}:
        return []
    label = str(value.get("label") or value.get("condition") or "").strip()
    code = str(value.get("icd_or_code") or "").strip()
    if not label or _NOT_A_PERSONAL_DIAGNOSIS_RE.search(label):
        return []
    modules: list[ConditionModuleType] = []
    if _PATIENT_DIABETES_RE.search(f"{label} {code}"):
        modules.append(ConditionModuleType.DIABETES)
    if _CANCER_RE.search(label):
        modules.append(ConditionModuleType.CANCER)
    return modules


def register_condition_registry_event_handlers(
    event_bus: EventBusProtocol,
    *,
    session_factory: sessionmaker[Session] | None = None,
) -> None:
    """Activate specialty condition cases idempotently from confirmed document facts.

    - Clinician confirmation: diagnosis or diabetes-specific lab -> clinician-activated case.
    - Patient confirmation: only an explicit personal diagnosis -> `patient_confirmed` case.
    """

    def on_fact_confirmed(event: DomainEvent) -> None:
        # Never fail the user's fact review (already committed) or block later subscribers.
        try:
            _activate(event)
        except Exception:
            logger.exception(
                "condition_registry activation from FactConfirmed failed event_id=%s",
                event.event_id,
            )

    def _build_service(db: Session) -> ConditionRegistryService:
        audit = AuditService(db)
        org_svc = OrganizationService(db)
        policy = PolicyEngine(db, org_service=org_svc, audit_service=audit)
        patient_core = PatientCoreService(
            db,
            audit_service=audit,
            event_bus=event_bus,
            org_service=org_svc,
        )
        return ConditionRegistryService(
            db,
            policy=policy,
            audit=audit,
            event_bus=event_bus,
            patient_core=patient_core,
        )

    def _activate(event: DomainEvent) -> None:
        if event.patient_id is None:
            return
        payload = event.payload
        value = payload.get("effective_value_json")
        if not isinstance(value, dict) or not payload.get("reviewer_user_id"):
            return
        reviewer_role = str(payload.get("reviewer_role", "")).lower()
        fact_category = str(payload.get("fact_category", ""))
        request_id = event.correlation_id or str(event.event_id)

        if reviewer_role == ActorRole.PATIENT.value:
            patient_modules = _infer_modules_from_patient_confirmed_diagnosis(fact_category, value)
            if not patient_modules:
                return
            factory = session_factory or get_session_factory()
            db = factory()
            try:
                svc = _build_service(db)
                for mod in patient_modules:
                    svc.activate_case_from_patient_confirmation(
                        event.patient_id,
                        mod,
                        patient_user_id=UUID(str(payload["reviewer_user_id"])),
                        request_id=request_id,
                    )
            finally:
                db.close()
            return

        if reviewer_role != ActorRole.CLINICIAN.value:
            return
        modules = _infer_modules_from_fact(fact_category, value)
        if not modules:
            return

        org_raw = payload.get("organization_id")
        actor = ActorContext(
            user_id=UUID(str(payload["reviewer_user_id"])),
            active_role=ActorRole.CLINICIAN,
            organization_id=UUID(str(org_raw)) if org_raw else None,
            purpose=AccessPurpose.TREATMENT,
            request_id=request_id,
        )
        factory = session_factory or get_session_factory()
        db = factory()
        try:
            svc = _build_service(db)
            for mod in modules:
                try:
                    svc.activate_case(
                        event.patient_id,
                        ConditionCaseCreate(module_type=mod),
                        actor=actor,
                    )
                except WaselCareError as exc:
                    # Already open (409) or clinician lacks condition scope (403) — skip, but log.
                    logger.info(
                        "condition case %s not activated for patient=%s: %s",
                        mod.value,
                        event.patient_id,
                        exc.code,
                    )
                    continue
        finally:
            db.close()

    event_bus.subscribe(
        "FactConfirmed",
        "condition_registry.activate_from_confirmed_fact",
        on_fact_confirmed,
    )
