"""Domain event subscribers for `condition_registry`."""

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


def register_condition_registry_event_handlers(
    event_bus: EventBusProtocol,
    *,
    session_factory: sessionmaker[Session] | None = None,
) -> None:
    """Activate specialty condition cases idempotently on explicit clinician confirmation."""

    def on_fact_confirmed(event: DomainEvent) -> None:
        if event.patient_id is None:
            return
        payload = event.payload
        if str(payload.get("reviewer_role", "")).lower() != ActorRole.CLINICIAN.value:
            return
        value = payload.get("effective_value_json")
        if not isinstance(value, dict) or not payload.get("reviewer_user_id"):
            return

        modules = _infer_modules_from_fact(str(payload.get("fact_category", "")), value)
        if not modules:
            return

        org_raw = payload.get("organization_id")
        actor = ActorContext(
            user_id=UUID(str(payload["reviewer_user_id"])),
            active_role=ActorRole.CLINICIAN,
            organization_id=UUID(str(org_raw)) if org_raw else None,
            purpose=AccessPurpose.TREATMENT,
            request_id=event.correlation_id or str(event.event_id),
        )
        factory = session_factory or get_session_factory()
        db = factory()
        try:
            audit = AuditService(db)
            org_svc = OrganizationService(db)
            policy = PolicyEngine(db, org_service=org_svc, audit_service=audit)
            patient_core = PatientCoreService(
                db,
                audit_service=audit,
                event_bus=event_bus,
                org_service=org_svc,
            )
            svc = ConditionRegistryService(
                db,
                policy=policy,
                audit=audit,
                event_bus=event_bus,
                patient_core=patient_core,
            )
            for mod in modules:
                try:
                    svc.activate_case(
                        event.patient_id,
                        ConditionCaseCreate(module_type=mod),
                        actor=actor,
                    )
                except WaselCareError:
                    # Already open (409) or clinician lacks condition scope (403) — skip cleanly.
                    continue
        finally:
            db.close()

    event_bus.subscribe(
        "FactConfirmed",
        "condition_registry.activate_from_confirmed_fact",
        on_fact_confirmed,
    )
