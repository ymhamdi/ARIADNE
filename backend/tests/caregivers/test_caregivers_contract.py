"""Contract conformance tests for `CaregiverServiceProtocol`."""

from sqlalchemy.orm import Session

from app.events.bus import InProcessEventBus
from app.modules.audit.service import AuditService
from app.modules.caregivers.interfaces import CaregiverServiceProtocol
from app.modules.caregivers.schemas import CaregiverInvitationCreate
from app.modules.caregivers.service import CaregiverService
from app.modules.organizations.service import OrganizationService
from app.modules.patient_core.schemas import PatientCreateRequest
from app.modules.patient_core.service import PatientCoreService
from app.security.policy import PolicyEngine
from app.security.service import ConsentService
from app.shared.enums import AccessPurpose, ActorRole, DataCategory
from app.shared.schemas import ActorContext
from tests.caregivers.conftest import create_user


def test_caregiver_service_satisfies_protocol(db_session: Session) -> None:
    bus = InProcessEventBus()
    audit = AuditService(db_session)
    org = OrganizationService(db_session)
    patient_core = PatientCoreService(
        db_session,
        audit_service=audit,
        event_bus=bus,
        org_service=org,
    )
    policy = PolicyEngine(
        db_session,
        org_service=org,
        audit_service=audit,
        patient_owner_resolver=patient_core.get_patient_owner_user_id,
    )
    consent = ConsentService(
        db_session,
        audit_service=audit,
        event_bus=bus,
        patient_owner_resolver=patient_core.get_patient_owner_user_id,
    )
    service: CaregiverServiceProtocol = CaregiverService(
        db_session,
        policy=policy,
        consent_service=consent,
        patient_core=patient_core,
        audit_service=audit,
    )
    assert isinstance(service, CaregiverServiceProtocol)

    pat_user = create_user(db_session, email="pat.contract@waselcare.test", display_name="Pat")
    cg_user = create_user(db_session, email="cg.contract@waselcare.test", display_name="CG")

    pat_actor = ActorContext(
        user_id=pat_user.id,
        active_role=ActorRole.PATIENT,
        purpose=AccessPurpose.SELF_MANAGEMENT,
        request_id="req_cg_contract_1",
    )
    cg_actor = ActorContext(
        user_id=cg_user.id,
        active_role=ActorRole.CAREGIVER,
        purpose=AccessPurpose.CAREGIVER_SUPPORT,
        request_id="req_cg_contract_2",
    )

    patient = patient_core.create_patient(
        PatientCreateRequest(first_name="Sonia", last_name="Ben Amor"),
        actor=pat_actor,
    )
    pid = patient.patient.id

    created = service.create_invitation(
        pid,
        CaregiverInvitationCreate(
            invited_contact="cg.contract@waselcare.test",
            requested_actions=["caregiver.summary.read"],
            requested_categories=[DataCategory.PROFILE.value],
        ),
        actor=pat_actor,
    )
    assert created.invitation.patient_id == pid

    listed = service.list_invitations(pid, actor=pat_actor)
    assert len(listed) == 1

    accepted = service.accept_invitation(created.invitation_token, actor=cg_actor)
    assert accepted.grant.patient_id == pid

    summary = service.get_caregiver_patient_summary(pid, actor=cg_actor)
    assert summary.patient_id == pid
    assert summary.patient_summary is not None
    assert summary.patient_summary.profile is not None

    revoked_count = service.mark_invitation_revoked_for_grant(accepted.grant.id)
    assert revoked_count == 1
