"""The scheduled overdue sweep (`python -m app.modules.coordination.jobs`)."""

from datetime import timedelta
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.modules.audit.service import AuditService
from app.modules.coordination import jobs
from app.modules.coordination.models import Notification
from app.modules.coordination.notifications import NotificationTemplate
from app.modules.coordination.schemas import CareTaskCreate
from app.modules.coordination.service import CoordinationService
from app.modules.coordination.tests.conftest import World
from app.shared.time import utc_now


def _queued(db: Session, template: NotificationTemplate) -> list[Notification]:
    stmt = select(Notification).where(
        Notification.template_key == template.value, Notification.delivery_status == "queued"
    )
    return list(db.execute(stmt).scalars().all())


def _factory(db: Session) -> sessionmaker[Session]:
    return sessionmaker(bind=db.get_bind(), expire_on_commit=False)


def test_one_pass_flags_overdue_tasks_with_the_real_wiring_and_only_once(
    service: CoordinationService, world: World, db_session: Session
) -> None:
    for title, hours in (("Synthetic CBC check", 1), ("Synthetic HbA1c draw", 100)):
        service.create_care_task(
            world.pid,
            CareTaskCreate(title=title, due_at=utc_now() + timedelta(hours=hours)),
            actor=world.doctor.context(),
        )
    later = utc_now() + timedelta(hours=3)

    assert jobs.run_overdue_sweep(session_factory=_factory(db_session), now=later) == 1
    assert jobs.run_overdue_sweep(session_factory=_factory(db_session), now=later) == 0

    db_session.expire_all()
    [alert] = _queued(db_session, NotificationTemplate.CARE_TASK_STATUS_UNKNOWN)
    assert alert.recipient_user_id == world.doctor.user_id
    # This synthetic patient has no Patient Core record, so the real owner lookup finds nobody
    # to ask; the job never guesses a recipient.
    assert _queued(db_session, NotificationTemplate.CARE_TASK_CONFIRM_OUTCOME) == []
    rows, _ = AuditService(db_session).list_patient_history(world.pid, limit=100)
    assert sum(r.action == "care_task.flag_status_unknown" for r in rows) == 1


def test_the_loop_survives_a_failed_pass(db_session: Session) -> None:
    attempts: list[str] = []

    def flaky_factory() -> Session:
        if not attempts:
            attempts.append("database unavailable")
            raise RuntimeError("database unavailable")
        attempts.append("ok")
        return _factory(db_session)()

    sleeps: list[float] = []
    runs = jobs.run_forever(5, session_factory=flaky_factory, sleep=sleeps.append, max_runs=2)

    assert runs == 2
    assert attempts == ["database unavailable", "ok"]
    assert sleeps == [5]  # no sleep after the last pass


def test_cli_runs_one_pass_and_rejects_bad_intervals(monkeypatch: pytest.MonkeyPatch) -> None:
    passes: list[dict[str, Any]] = []

    def fake_sweep(**kwargs: Any) -> int:
        passes.append(kwargs)
        return 0

    monkeypatch.setattr(jobs, "run_overdue_sweep", fake_sweep)
    monkeypatch.setattr(jobs, "configure_logging", lambda level: None)

    assert jobs.main(["--once"]) == 0
    assert passes == [{}]
    for bad in (["--interval", "0"], ["--interval", "-5"], ["--once", "--interval", "60"]):
        with pytest.raises(SystemExit):
            jobs.main(bad)
