"""`list_open_tasks`: the open-task feed Member 6's AI consultation prep and flags read."""

from datetime import timedelta
from typing import Any, cast
from uuid import UUID

from sqlalchemy.orm import Session

from app.ai.adapters.interfaces import CareTaskSummaryDTO as AICareTaskSummaryDTO
from app.ai.adapters.mock_services import MockMedicationService
from app.ai.capabilities.coord_flags import detect_coordination_flags_for_patient
from app.ai.rag.retriever import PermissionFilteredRetriever
from app.modules.audit.service import AuditService
from app.modules.coordination.models import CareTask
from app.modules.coordination.schemas import CareTaskCreate, CareTaskUpdate
from app.modules.coordination.service import CoordinationService
from app.modules.coordination.tests.conftest import World
from app.shared.enums import CareTaskStatus, DataCategory
from app.shared.schemas import ActorContext
from app.shared.time import utc_now

SCOPE = {DataCategory.PROFILE, DataCategory.CARE_TASKS}


def _task(service: CoordinationService, world: World, title: str, hours: float) -> UUID:
    created = service.create_care_task(
        world.pid,
        CareTaskCreate(title=title, due_at=utc_now() + timedelta(hours=hours)),
        actor=world.doctor.context(),
    )
    return created.id


def _list_open_audits(db: Session, patient_id: UUID) -> list[Any]:
    rows, _ = AuditService(db).list_patient_history(patient_id, limit=100)
    return [r for r in rows if r.action == "care_task.list_open"]


def test_open_tasks_flag_overdue_first_and_leave_out_closed_tasks(
    service: CoordinationService, world: World, db_session: Session
) -> None:
    overdue = _task(service, world, "Synthetic CBC check", hours=1)
    later = _task(service, world, "Synthetic HbA1c draw", hours=100)
    done = _task(service, world, "Synthetic diet leaflet", hours=50)
    cancelled = _task(service, world, "Synthetic duplicate", hours=60)
    service.update_care_task(done, CareTaskUpdate(status=CareTaskStatus.COMPLETED),
                             actor=world.patient.context())
    service.update_care_task(cancelled, CareTaskUpdate(status=CareTaskStatus.CANCELLED),
                             actor=world.doctor.context())
    # Make the first task overdue without waiting (this module's own table).
    row = db_session.get(CareTask, overdue)
    assert row is not None
    row.due_at = utc_now() - timedelta(hours=2)
    db_session.commit()

    tasks = service.list_open_tasks(world.pid, allowed_categories=SCOPE,
                                    actor=world.doctor.context())

    assert [t.care_task_id for t in tasks] == [overdue, later]
    assert [t.status for t in tasks] == [CareTaskStatus.STATUS_UNKNOWN, CareTaskStatus.PENDING]
    assert {t.data_category for t in tasks} == {DataCategory.CARE_TASKS}
    [audit] = _list_open_audits(db_session, world.pid)
    assert audit.actor_user_id == world.doctor.user_id
    assert audit.metadata_json == {"returned": 2}


def test_without_care_tasks_scope_or_as_pharmacist_nothing_is_returned(
    service: CoordinationService, world: World, db_session: Session
) -> None:
    _task(service, world, "Synthetic follow-up", hours=10)

    profile_only = service.list_open_tasks(
        world.pid, allowed_categories={DataCategory.PROFILE}, actor=world.doctor.context()
    )
    # Even a caller that wrongly computed care_tasks for a pharmacist gets nothing.
    pharmacist = service.list_open_tasks(
        world.pid, allowed_categories=SCOPE, actor=world.pharmacist.context()
    )

    assert profile_only == []
    assert pharmacist == []
    assert _list_open_audits(db_session, world.pid) == []


class _MemberSixPort:
    """The conversion Member 6 needs while `app/ai` keeps its own mirror of this interface."""

    def __init__(self, service: CoordinationService) -> None:
        self._service = service

    def list_open_tasks(
        self,
        patient_id: UUID,
        *,
        allowed_categories: set[DataCategory],
        actor: ActorContext,
    ) -> list[AICareTaskSummaryDTO]:
        return [
            AICareTaskSummaryDTO.model_validate(task.model_dump())
            for task in self._service.list_open_tasks(
                patient_id, allowed_categories=allowed_categories, actor=actor
            )
        ]


def test_member_6_coordination_flags_run_on_real_tasks(
    service: CoordinationService, world: World, db_session: Session
) -> None:
    overdue = _task(service, world, "Synthetic CBC check", hours=1)
    _task(service, world, "Synthetic HbA1c draw", hours=100)
    service.detect_overdue_tasks(world.pid, now=utc_now() + timedelta(hours=3))

    flags, citations = detect_coordination_flags_for_patient(
        patient_id=world.pid,
        actor=world.doctor.context(),
        allowed_categories={DataCategory.CARE_TASKS},
        coordination_service=_MemberSixPort(service),
        medication_service=MockMedicationService(),
        # Only used for medication citations, which are out of scope here.
        retriever=cast(PermissionFilteredRetriever, None),
    )

    [flag] = flags
    assert flag.flag_type == "status_unknown"
    assert "Synthetic CBC check" in flag.title
    assert flag.requires_human_review is True
    assert citations == []
    row = db_session.get(CareTask, overdue)
    assert row is not None and row.status == CareTaskStatus.STATUS_UNKNOWN.value
