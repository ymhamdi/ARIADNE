"""CancerServiceProtocol conformance + service-level state transitions and authorship checks."""

from datetime import timedelta

import pytest

from app.modules.cancer.enums import ChemoCycleStatus, TreatmentSessionStatus
from app.modules.cancer.interfaces import CancerServiceProtocol
from app.modules.cancer.schemas import (
    CancerProfileUpdate,
    CancerSymptomReportCreate,
    ChemoCycleCreate,
    ChemoCycleStatusUpdate,
    OncologyFollowUpCreate,
    TreatmentPlanCreate,
    TreatmentPlanDTO,
    TreatmentSessionCreate,
    TreatmentSessionStatusUpdate,
)
from app.modules.cancer.service import CancerService
from app.modules.cancer.tests.conftest import World
from app.shared.errors import ErrorCode, WaselCareError
from app.shared.ids import new_uuid
from app.shared.time import utc_now

S = TreatmentSessionStatus


def _plan(service: CancerService, world: World, cycles: int = 2) -> TreatmentPlanDTO:
    return service.create_treatment_plan(
        world.case_id,
        TreatmentPlanCreate(
            regimen_name="Synthetic regimen A",
            planned_cycles=cycles,
            cycles=[ChemoCycleCreate(cycle_number=n) for n in range(1, cycles + 1)],
        ),
        actor=world.oncologist.context(),
    )


def _session(service: CancerService, world: World, cycle_id, *, days: float, **kw):  # type: ignore[no-untyped-def]
    return service.create_treatment_session(
        world.case_id,
        TreatmentSessionCreate(cycle_id=cycle_id, scheduled_at=utc_now() + timedelta(days=days),
                               **kw),
        actor=world.oncologist.context(),
    )


def test_service_implements_public_protocol(service: CancerService) -> None:
    assert isinstance(service, CancerServiceProtocol)


def test_summary_for_new_case_reports_pending_profile(service: CancerService, world: World) -> None:
    summary = service.get_case_summary(world.case_id)
    assert summary.profile_status == "pending"
    assert summary.profile is None
    assert summary.treatment_plans == []
    assert summary.next_session_at is None
    assert summary.pending_follow_ups == 0


def test_unknown_case_raises_404_on_protocol_methods(service: CancerService) -> None:
    for call in (service.get_case_summary, service.list_upcoming_sessions):
        with pytest.raises(WaselCareError) as exc:
            call(new_uuid())
        assert exc.value.code == ErrorCode.RESOURCE_NOT_FOUND


def test_summary_and_upcoming_sessions(service: CancerService, world: World) -> None:
    onco = world.oncologist.context()
    service.upsert_profile(world.case_id, CancerProfileUpdate(diagnosis_label="Synthetic dx"),
                           actor=onco)
    plan = _plan(service, world)
    c1, c2 = (c.id for c in plan.cycles)

    later = _session(service, world, c2, days=10)
    sooner = _session(service, world, c1, days=2)
    _session(service, world, c1, days=-3, status=S.COMPLETED, actual_at=utc_now())
    cancelled = _session(service, world, c1, days=5)
    service.update_session_status(world.case_id, cancelled.id,
                                  TreatmentSessionStatusUpdate(status=S.CANCELLED), actor=onco)

    service.update_cycle_status(world.case_id, c1,
                                ChemoCycleStatusUpdate(status=ChemoCycleStatus.IN_PROGRESS),
                                actor=onco)
    service.update_cycle_status(world.case_id, c1,
                                ChemoCycleStatusUpdate(status=ChemoCycleStatus.COMPLETED),
                                actor=onco)
    service.create_follow_up(world.case_id, OncologyFollowUpCreate(due_date=utc_now().date()),
                             actor=onco)
    service.create_follow_up(
        world.case_id, OncologyFollowUpCreate(due_date=utc_now().date(), pending_result=False),
        actor=onco,
    )
    service.create_symptom(world.case_id,
                           CancerSymptomReportCreate(symptom_name="Nausea", severity_grade=2),
                           actor=world.patient.context())

    upcoming = service.list_upcoming_sessions(world.case_id)
    assert [s.id for s in upcoming] == [sooner.id, later.id]

    summary = service.get_case_summary(world.case_id)
    assert summary.profile_status == "recorded"
    assert summary.profile is not None
    assert summary.profile.verification_status.value == "clinician_verified"
    assert summary.next_session_at == sooner.scheduled_at
    assert summary.pending_follow_ups == 1
    assert len(summary.treatment_plans) == 1
    assert summary.treatment_plans[0].completed_cycles == 1
    assert [s.verification_status.value for s in summary.recent_symptom_reports] == [
        "self_reported"
    ]


def test_session_transition_rules_enforced_by_service(service: CancerService, world: World) -> None:
    onco = world.oncologist.context()
    plan = _plan(service, world, cycles=1)
    session = _session(service, world, plan.cycles[0].id, days=1)

    with pytest.raises(WaselCareError) as missing_actual:
        service.update_session_status(world.case_id, session.id,
                                      TreatmentSessionStatusUpdate(status=S.COMPLETED),
                                      actor=onco)
    assert missing_actual.value.code == ErrorCode.VALIDATION_ERROR

    unknown = service.update_session_status(
        world.case_id, session.id, TreatmentSessionStatusUpdate(status=S.STATUS_UNKNOWN),
        actor=onco,
    )
    assert unknown.status == S.STATUS_UNKNOWN

    done = service.update_session_status(
        world.case_id, session.id,
        TreatmentSessionStatusUpdate(status=S.COMPLETED, actual_at=utc_now()), actor=onco,
    )
    assert done.status == S.COMPLETED and done.actual_at is not None

    with pytest.raises(WaselCareError) as terminal:
        service.update_session_status(world.case_id, session.id,
                                      TreatmentSessionStatusUpdate(status=S.SCHEDULED),
                                      actor=onco)
    assert terminal.value.code == ErrorCode.INVALID_STATE_TRANSITION


def test_postponed_session_can_be_rescheduled(service: CancerService, world: World) -> None:
    onco = world.oncologist.context()
    plan = _plan(service, world, cycles=1)
    session = _session(service, world, plan.cycles[0].id, days=1)
    new_time = utc_now() + timedelta(days=8)
    postponed = service.update_session_status(
        world.case_id, session.id,
        TreatmentSessionStatusUpdate(status=S.POSTPONED, scheduled_at=new_time), actor=onco,
    )
    assert postponed.scheduled_at == new_time
    with pytest.raises(WaselCareError) as bad:
        service.update_session_status(
            world.case_id, session.id,
            TreatmentSessionStatusUpdate(status=S.CANCELLED, scheduled_at=new_time), actor=onco,
        )
    assert bad.value.code == ErrorCode.VALIDATION_ERROR


def test_cycle_transition_rules_enforced_by_service(service: CancerService, world: World) -> None:
    onco = world.oncologist.context()
    cycle_id = _plan(service, world, cycles=1).cycles[0].id
    with pytest.raises(WaselCareError) as skip:
        service.update_cycle_status(world.case_id, cycle_id,
                                    ChemoCycleStatusUpdate(status=ChemoCycleStatus.COMPLETED),
                                    actor=onco)
    assert skip.value.code == ErrorCode.INVALID_STATE_TRANSITION
    with pytest.raises(WaselCareError) as foreign:
        service.update_cycle_status(world.case_id, new_uuid(),
                                    ChemoCycleStatusUpdate(status=ChemoCycleStatus.IN_PROGRESS),
                                    actor=onco)
    assert foreign.value.code == ErrorCode.RESOURCE_NOT_FOUND


def test_only_clinicians_author_treatment_plans_and_transitions(
    service: CancerService, world: World
) -> None:
    plan = _plan(service, world, cycles=1)
    session = _session(service, world, plan.cycles[0].id, days=1)
    body = TreatmentPlanCreate(regimen_name="Synthetic regimen B", planned_cycles=1)

    for actor in (world.patient, world.caregiver_symptoms, world.pharmacist):
        ctx = actor.context()
        with pytest.raises(WaselCareError) as plan_exc:
            service.create_treatment_plan(world.case_id, body, actor=ctx)
        assert (plan_exc.value.status_code, plan_exc.value.code) == (
            403, ErrorCode.ACCESS_DENIED_ROLE)
        with pytest.raises(WaselCareError) as session_exc:
            service.update_session_status(world.case_id, session.id,
                                          TreatmentSessionStatusUpdate(status=S.CANCELLED),
                                          actor=ctx)
        assert session_exc.value.status_code == 403
        with pytest.raises(WaselCareError) as cycle_exc:
            service.update_cycle_status(
                world.case_id, plan.cycles[0].id,
                ChemoCycleStatusUpdate(status=ChemoCycleStatus.IN_PROGRESS), actor=ctx,
            )
        assert cycle_exc.value.status_code == 403
