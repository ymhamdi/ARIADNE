"""Scheduled jobs owned by Care Coordination.

The overdue sweep moves past-due `pending` / `in_progress` care tasks of every patient to
`status_unknown` and queues the safe notifications (clinician: "status unknown"; patient:
"please confirm the outcome"). The same check already runs whenever someone reads a patient's
tasks; the sweep makes sure clinicians hear about it even when nobody opens the list.

Run it from any scheduler (Member 1 owns `docker-compose.yml` and the worker runner):

    python -m app.modules.coordination.jobs --once            # one pass, e.g. from cron
    python -m app.modules.coordination.jobs --interval 3600   # loop until stopped

Each pass uses its own database session and is idempotent: a task is flagged, audited and
notified about once.
"""

import argparse
import time
from collections.abc import Callable
from datetime import datetime

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_session_factory
from app.core.logging import configure_logging, get_logger
from app.events.bus import get_event_bus
from app.modules.audit.service import AuditService
from app.modules.coordination.adapters import PatientCoreAdapter
from app.modules.coordination.service import CoordinationService
from app.modules.organizations.service import OrganizationService
from app.modules.patient_core.service import PatientCoreService
from app.security.policy import PolicyEngine

logger = get_logger(__name__)

DEFAULT_INTERVAL_SECONDS = 3600.0

SessionFactory = Callable[[], Session]


def build_system_service(db: Session) -> CoordinationService:
    """Coordination service for system jobs: same real collaborators as the API, no request."""
    audit = AuditService(db)
    organizations = OrganizationService(db)
    bus = get_event_bus()
    patient_core = PatientCoreAdapter(
        PatientCoreService(db, audit_service=audit, event_bus=bus, org_service=organizations)
    )
    policy = PolicyEngine(
        db,
        org_service=organizations,
        audit_service=audit,
        patient_owner_resolver=patient_core.get_patient_user_id,
    )
    return CoordinationService(
        db, patient_core=patient_core, policy=policy, audit=audit, event_bus=bus
    )


def run_overdue_sweep(
    *,
    session_factory: SessionFactory | None = None,
    now: datetime | None = None,
) -> int:
    """Run one sweep in a fresh session. Returns how many tasks became `status_unknown`."""
    db = (session_factory or get_session_factory())()
    try:
        flagged = build_system_service(db).sweep_overdue_tasks(now=now)
    finally:
        db.close()
    logger.info("Overdue sweep: %d care task(s) moved to status_unknown.", flagged)
    return flagged


def run_forever(
    interval_seconds: float = DEFAULT_INTERVAL_SECONDS,
    *,
    session_factory: SessionFactory | None = None,
    sleep: Callable[[float], None] = time.sleep,
    max_runs: int | None = None,
) -> int:
    """Sweep every `interval_seconds`. A failed pass is logged and retried at the next interval.

    `max_runs` exists for tests; the scheduler leaves it unset. Returns the passes that ran.
    """
    runs = 0
    while max_runs is None or runs < max_runs:
        try:
            run_overdue_sweep(session_factory=session_factory)
        except Exception:  # noqa: BLE001 - a scheduler must survive one bad pass
            logger.exception("Overdue sweep failed; retrying in %.0f s.", interval_seconds)
        runs += 1
        if max_runs is None or runs < max_runs:
            sleep(interval_seconds)
    return runs


def _positive_seconds(value: str) -> float:
    seconds = float(value)
    if seconds <= 0:
        raise argparse.ArgumentTypeError("interval must be a positive number of seconds")
    return seconds


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m app.modules.coordination.jobs",
        description="Flag overdue care tasks as status_unknown and queue the notifications.",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--once", action="store_true", help="run one sweep and exit")
    mode.add_argument(
        "--interval",
        type=_positive_seconds,
        default=DEFAULT_INTERVAL_SECONDS,
        help="seconds between sweeps when looping (default: %(default)s)",
    )
    args = parser.parse_args(argv)

    configure_logging(get_settings().log_level)
    if args.once:
        run_overdue_sweep()
        return 0
    try:
        run_forever(args.interval)
    except KeyboardInterrupt:
        logger.info("Overdue sweep stopped.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
