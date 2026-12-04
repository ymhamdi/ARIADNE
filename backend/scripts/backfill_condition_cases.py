"""One-off, idempotent backfill for facts confirmed before condition-case promotion worked.

For every patient:
1. A human-confirmed, active, personal diabetes/cancer diagnosis in Patient Core opens the
   matching condition case (`patient_confirmed` provenance) if none is open yet.
2. Every open diabetes/cancer case is backfilled from Patient Core: diabetes type, HbA1c and
   glucose values (diabetes), diagnosis label (cancer). Existing rows are never duplicated or
   overwritten; clinician targets, stages and plans stay pending.

Run from `backend/` (e.g. `docker exec waselcare-backend python scripts/backfill_condition_cases.py`):

    python scripts/backfill_condition_cases.py            # apply
    python scripts/backfill_condition_cases.py --dry-run  # only list what would be activated

Refuses to run when APP_ENV is production or staging.
"""

import argparse
import sys

from sqlalchemy import select

from app.core.config import get_settings
from app.core.db import get_session_factory
from app.events.bus import InProcessEventBus, get_event_bus
from app.events.schemas import DomainEvent
from app.modules.audit.service import AuditService
from app.modules.cancer.events import register_cancer_event_handlers
from app.modules.caregivers.events import register_caregivers_event_handlers
from app.modules.condition_registry.events import (
    _infer_modules_from_patient_confirmed_diagnosis,
    register_condition_registry_event_handlers,
)
from app.modules.condition_registry.service import ConditionRegistryService
from app.modules.coordination.events import register_coordination_event_handlers
from app.modules.diabetes.events import register_diabetes_event_handlers
from app.modules.medication.events import register_medication_event_handlers
from app.modules.organizations.service import OrganizationService
from app.modules.patient_core.events import register_patient_core_event_handlers
from app.modules.patient_core.models import Patient
from app.modules.patient_core.service import PatientCoreService
from app.security.policy import PolicyEngine
from app.shared.enums import (
    ConditionCaseStatus,
    DataCategory,
    VerificationStatus,
)

_TRUSTED = {VerificationStatus.PATIENT_CONFIRMED, VerificationStatus.CLINICIAN_VERIFIED}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    settings = get_settings()
    if settings.app_env.lower() in {"production", "prod", "staging"}:
        print("Refusing to run in", settings.app_env)
        return 1

    # Same wiring as app.main lifespan, so new activations also reach the timeline.
    bus = get_event_bus()
    register_patient_core_event_handlers(bus)
    register_medication_event_handlers(bus)
    register_caregivers_event_handlers(bus)
    register_condition_registry_event_handlers(bus)
    register_coordination_event_handlers(bus)
    register_diabetes_event_handlers(bus)
    register_cancer_event_handlers(bus)
    # Backfill-only bus for cases that were already open (no duplicate timeline entries).
    backfill_bus = InProcessEventBus()
    register_diabetes_event_handlers(backfill_bus)
    register_cancer_event_handlers(backfill_bus)

    db = get_session_factory()()
    try:
        audit = AuditService(db)
        org_svc = OrganizationService(db)
        patient_core = PatientCoreService(
            db, audit_service=audit, event_bus=bus, org_service=org_svc
        )
        registry = ConditionRegistryService(
            db,
            policy=PolicyEngine(db, org_service=org_svc, audit_service=audit),
            audit=audit,
            event_bus=bus,
            patient_core=patient_core,
        )
        patient_ids = db.execute(select(Patient.id)).scalars().all()
        for pid in patient_ids:
            owner = patient_core.get_patient_owner_user_id(pid)
            summary = patient_core.get_patient_summary(pid, {DataCategory.GENERAL_CONDITIONS})
            for cond in summary.conditions:
                if VerificationStatus(cond.provenance.verification_status) not in _TRUSTED:
                    continue
                modules = _infer_modules_from_patient_confirmed_diagnosis(
                    DataCategory.GENERAL_CONDITIONS.value,
                    {
                        "label": cond.label,
                        "icd_or_code": cond.icd_or_code,
                        "clinical_status": cond.clinical_status,
                    },
                )
                for mod in modules:
                    print(f"patient {pid}: '{cond.label}' -> {mod.value}")
                    if args.dry_run or owner is None:
                        continue
                    created = registry.activate_case_from_patient_confirmation(
                        pid, mod, patient_user_id=owner, request_id="backfill_condition_cases"
                    )
                    if created is not None:
                        print(f"  activated {mod.value} case {created.id}")

            if args.dry_run:
                continue
            for case in registry.list_patient_cases(
                pid, statuses={ConditionCaseStatus.ACTIVE, ConditionCaseStatus.REMISSION}
            ):
                backfill_bus.publish(
                    DomainEvent(
                        event_name="ConditionCaseActivated",
                        producer_module="condition_registry",
                        patient_id=pid,
                        correlation_id="backfill_condition_cases",
                        payload={
                            "condition_case_id": str(case.id),
                            "module_type": case.module_type.value,
                            "lead_clinician_id": None,
                        },
                    )
                )
                print(f"  backfilled {case.module_type.value} case {case.id}")
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
