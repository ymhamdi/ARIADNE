"""Professional Workspaces BFF (Member 4) — stateless composition, no tables of its own.

Every endpoint:
1. Role gate (doctor screens: `clinician`; pharmacy screens: `pharmacist` in a pharmacy org)
   -> 403 `ACCESS_DENIED_ROLE` + `denied` AuditEvent.
2. For patient data, `PolicyEngine.authorize(...)` establishes the care relationship (403 +
   audit otherwise) and returns the categories this clinician may see.
3. Each section is loaded ONLY if its category is allowed; otherwise it is `None` and named in
   `withheld_sections`. Out-of-scope condition cases are dropped without a trace.

The BFF never writes clinical data. Writes go to the owning modules (Member 2 encounters/notes/
prescriptions, Member 4 coordination).
"""

from collections.abc import Callable
from datetime import datetime, timezone
from typing import Any, TypeVar
from uuid import UUID

from app.modules.audit.interfaces import AuditServiceProtocol
from app.modules.audit.schemas import AuditEventCreate
from app.modules.coordination.interfaces import CoordinationServiceProtocol
from app.modules.organizations.interfaces import OrganizationServiceProtocol
from app.modules.workspaces.ports import (
    CareTeamDirectoryPort,
    ConditionRegistryPort,
    MedicationPort,
    PatientDirectoryPort,
)
from app.modules.workspaces.schemas import (
    BriefSection,
    ClinicianShareQrCreate,
    ClinicianShareQrDTO,
    ClinicianShareQrResolveDTO,
    DoctorPatientBriefDTO,
    DoctorRosterDTO,
    DoctorRosterItemDTO,
    PharmacyDispenseHistoryDTO,
    PharmacyDispenseRecordDTO,
)
from app.security.interfaces import PolicyEngineProtocol, UserDirectoryProtocol
from app.security.tokens import create_clinician_share_token, decode_clinician_share_token
from app.shared.enums import (
    ActorRole,
    AuditOutcome,
    CareTaskStatus,
    ConditionCaseStatus,
    ConditionModuleType,
    DataCategory,
    OrganizationType,
)
from app.shared.errors import ErrorCode, WaselCareError
from app.shared.schemas import ActorContext
from app.shared.time import utc_now

T = TypeVar("T")

TIMELINE_LIMIT = 10
APPOINTMENT_LIMIT = 5

SECTION_CATEGORY: dict[BriefSection, DataCategory] = {
    BriefSection.PROFILE: DataCategory.PROFILE,
    BriefSection.ALLERGIES: DataCategory.ALLERGIES,
    BriefSection.ACTIVE_MEDICATIONS: DataCategory.MEDICATIONS,
    BriefSection.CARE_TASKS: DataCategory.CARE_TASKS,
    BriefSection.UPCOMING_APPOINTMENTS: DataCategory.APPOINTMENTS,
}
MODULE_CATEGORY: dict[ConditionModuleType, DataCategory] = {
    ConditionModuleType.CANCER: DataCategory.CANCER,
    ConditionModuleType.DIABETES: DataCategory.DIABETES,
}
VISIBLE_CASE_STATUSES = frozenset({ConditionCaseStatus.ACTIVE, ConditionCaseStatus.REMISSION})
OPEN_TASK_STATUSES = frozenset(
    {CareTaskStatus.PENDING, CareTaskStatus.IN_PROGRESS, CareTaskStatus.STATUS_UNKNOWN}
)


class WorkspaceAction:
    DOCTOR_ROSTER_READ = "workspace.doctor_roster.read"
    DOCTOR_BRIEF_READ = "workspace.doctor_brief.read"
    DOCTOR_SHARE_QR_CREATE = "workspace.doctor_share_qr.create"
    DOCTOR_SHARE_QR_RESOLVE = "workspace.doctor_share_qr.resolve"
    PHARMACY_HISTORY_READ = "workspace.pharmacy_dispense_history.read"


class WorkspaceService:
    def __init__(
        self,
        *,
        policy: PolicyEngineProtocol,
        audit: AuditServiceProtocol,
        org_service: OrganizationServiceProtocol,
        coordination: CoordinationServiceProtocol,
        patients: PatientDirectoryPort,
        medication: MedicationPort,
        conditions: ConditionRegistryPort,
        care_team: CareTeamDirectoryPort,
        users: UserDirectoryProtocol | None = None,
    ) -> None:
        self._policy = policy
        self._audit = audit
        self._orgs = org_service
        self._coordination = coordination
        self._patients = patients
        self._medication = medication
        self._conditions = conditions
        self._care_team = care_team
        self._users = users

    # =========================================================================================
    # Doctor workspace
    # =========================================================================================

    def get_doctor_roster(self, *, actor: ActorContext) -> DoctorRosterDTO:
        self._require_role(actor, ActorRole.CLINICIAN, action=WorkspaceAction.DOCTOR_ROSTER_READ,
                           resource_type="doctor_roster")
        org_id = self._require_org(actor)

        items: list[DoctorRosterItemDTO] = []
        for link in self._care_team.list_clinician_patients(actor.user_id, org_id):
            # Re-checked against the live PolicyEngine: revoked / expired links disappear.
            allowed = self._policy.get_allowed_categories(actor, patient_id=link.patient_id)
            if not allowed:
                continue
            profile = (
                self._patients.get_profile(link.patient_id)
                if DataCategory.PROFILE in allowed
                else None
            )
            open_count = unknown_count = None
            if DataCategory.CARE_TASKS in allowed:
                tasks = self._coordination.list_patient_care_tasks(
                    link.patient_id, statuses=set(OPEN_TASK_STATUSES)
                )
                unknown_count = sum(t.status == CareTaskStatus.STATUS_UNKNOWN for t in tasks)
                open_count = len(tasks) - unknown_count
            next_at = None
            if DataCategory.APPOINTMENTS in allowed:
                upcoming = self._coordination.list_upcoming_appointments(link.patient_id, limit=1)
                next_at = upcoming[0].start_at if upcoming else None

            items.append(
                DoctorRosterItemDTO(
                    patient_id=link.patient_id,
                    display_name=profile.display_name if profile else None,
                    date_of_birth=profile.date_of_birth if profile else None,
                    relationship_role=link.relationship_role,
                    linked_since=link.since,
                    open_task_count=open_count,
                    tasks_needing_confirmation=unknown_count,
                    next_appointment_at=next_at,
                )
            )
            self._record(actor, action=WorkspaceAction.DOCTOR_ROSTER_READ,
                         resource_type="doctor_roster", patient_id=link.patient_id)

        # Patients whose follow-up status is unknown come first, then alphabetical.
        items.sort(key=lambda i: (-(i.tasks_needing_confirmation or 0),
                                  (i.display_name or "~").lower()))
        mock = [
            name
            for name, port in (
                ("care_team_directory", self._care_team),
                ("profile", self._patients),
            )
            if _is_mock(port)
        ]
        return DoctorRosterDTO(
            organization_id=org_id, items=items, mock_sections=mock, generated_at=utc_now()
        )

    def get_doctor_brief(self, patient_id: UUID, *, actor: ActorContext) -> DoctorPatientBriefDTO:
        action, resource = WorkspaceAction.DOCTOR_BRIEF_READ, "doctor_brief"
        self._require_role(actor, ActorRole.CLINICIAN, action=action, resource_type=resource,
                           patient_id=patient_id)
        decision = self._policy.authorize(
            actor,
            patient_id=patient_id,
            action=action,
            categories=set(),  # relationship check; per-section scope is applied below
            resource_type=resource,
            resource_id=str(patient_id),
        )
        allowed = decision.allowed_categories
        if not self._patients.patient_exists(patient_id):
            raise WaselCareError(status_code=404, code=ErrorCode.RESOURCE_NOT_FOUND,
                                 message="Patient not found.")

        withheld: list[BriefSection] = []
        served: list[tuple[BriefSection, object]] = []

        def section(name: BriefSection, port: object, load: Callable[[], T]) -> T | None:
            category = SECTION_CATEGORY[name]
            if category not in allowed:
                withheld.append(name)
                return None
            served.append((name, port))
            return load()

        profile = section(BriefSection.PROFILE, self._patients,
                          lambda: self._patients.get_profile(patient_id))
        allergies = section(BriefSection.ALLERGIES, self._patients,
                            lambda: self._patients.list_allergies(patient_id))
        medications = section(BriefSection.ACTIVE_MEDICATIONS, self._medication,
                              lambda: self._medication.list_active_medications(patient_id))

        timeline_categories = allowed - {DataCategory.PROFILE}
        if timeline_categories:
            served.append((BriefSection.RECENT_TIMELINE, self._patients))
            timeline = self._patients.list_recent_timeline(
                patient_id, categories=timeline_categories, limit=TIMELINE_LIMIT
            )
        else:
            withheld.append(BriefSection.RECENT_TIMELINE)
            timeline = None

        served.append((BriefSection.CONDITION_CASES, self._conditions))
        cases = [
            case
            for case in self._conditions.list_condition_cases(patient_id)
            if case.status in VISIBLE_CASE_STATUSES
            and MODULE_CATEGORY.get(case.module_type) in allowed
        ]

        tasks = section(
            BriefSection.CARE_TASKS,
            self._coordination,
            lambda: self._coordination.list_patient_care_tasks(
                patient_id, statuses=set(OPEN_TASK_STATUSES)
            ),
        )
        appointments = section(
            BriefSection.UPCOMING_APPOINTMENTS,
            self._coordination,
            lambda: self._coordination.list_upcoming_appointments(
                patient_id, limit=APPOINTMENT_LIMIT
            ),
        )

        return DoctorPatientBriefDTO(
            patient_id=patient_id,
            allowed_categories=sorted(allowed, key=lambda c: c.value),
            profile=profile,
            allergies=allergies,
            active_medications=medications,
            recent_timeline=timeline,
            active_condition_cases=cases,
            open_care_tasks=(
                [t for t in tasks if t.status != CareTaskStatus.STATUS_UNKNOWN]
                if tasks is not None
                else None
            ),
            tasks_needing_confirmation=(
                [t for t in tasks if t.status == CareTaskStatus.STATUS_UNKNOWN]
                if tasks is not None
                else None
            ),
            upcoming_appointments=appointments,
            withheld_sections=withheld,
            mock_sections=sorted({name for name, port in served if _is_mock(port)},
                                 key=lambda s: s.value),
            generated_at=utc_now(),
        )

    # =========================================================================================
    # Pharmacy workspace
    # =========================================================================================

    def get_pharmacy_dispense_history(
        self, *, actor: ActorContext, limit: int = 20, offset: int = 0
    ) -> PharmacyDispenseHistoryDTO:
        action, resource = WorkspaceAction.PHARMACY_HISTORY_READ, "pharmacy_dispense_history"
        self._require_role(actor, ActorRole.PHARMACIST, action=action, resource_type=resource)
        org_id = self._require_org(actor)
        org = self._orgs.get_organization(org_id)
        if org is None or org.org_type != OrganizationType.PHARMACY:
            self._record(actor, action=action, resource_type=resource,
                         outcome=AuditOutcome.DENIED,
                         metadata={"reason": "organization_not_pharmacy"})
            raise WaselCareError(
                status_code=403,
                code=ErrorCode.ACCESS_DENIED_ROLE,
                message="The active organization is not a pharmacy.",
                details={"active_role": actor.active_role.value},
            )

        rows, total = self._medication.list_dispense_events_for_pharmacy(
            org_id, limit=limit, offset=offset
        )
        self._record(actor, action=action, resource_type=resource,
                     metadata={"returned": len(rows)})
        return PharmacyDispenseHistoryDTO(
            pharmacy_org_id=org_id,
            items=[PharmacyDispenseRecordDTO.model_validate(r.model_dump()) for r in rows],
            total=total,
            limit=limit,
            offset=offset,
            has_more=offset + len(rows) < total,
            is_mock=_is_mock(self._medication),
        )

    def _resolve_clinician_and_org(
        self, clinician_user_id: UUID, organization_id: UUID
    ) -> tuple[str, str]:
        org = self._orgs.get_organization(organization_id)
        if org is None:
            raise WaselCareError(
                status_code=404,
                code=ErrorCode.NOT_FOUND,
                message="Organization not found or inactive.",
            )
        clinician_name = "Clinician"
        if self._users is not None:
            names = self._users.get_display_names([clinician_user_id])
            clinician_name = names.get(clinician_user_id, clinician_name)
        return clinician_name, org.name

    def create_clinician_share_qr(
        self,
        *,
        actor: ActorContext,
        payload: ClinicianShareQrCreate,
    ) -> ClinicianShareQrDTO:
        self._require_role(
            actor,
            ActorRole.CLINICIAN,
            action=WorkspaceAction.DOCTOR_SHARE_QR_CREATE,
            resource_type="clinician_share_qr",
        )
        org_id = self._require_org(actor)
        clinician_name, org_name = self._resolve_clinician_and_org(actor.user_id, org_id)
        categories = [c.value for c in payload.suggested_categories]
        token, expires_at = create_clinician_share_token(
            clinician_user_id=actor.user_id,
            organization_id=org_id,
            suggested_categories=categories,
        )
        self._record(
            actor,
            action=WorkspaceAction.DOCTOR_SHARE_QR_CREATE,
            resource_type="clinician_share_qr",
        )
        return ClinicianShareQrDTO(
            qr_token=token,
            share_path=f"/patient/share?token={token}",
            expires_at=expires_at,
            clinician_user_id=actor.user_id,
            clinician_name=clinician_name,
            organization_id=org_id,
            organization_name=org_name,
            suggested_categories=payload.suggested_categories,
        )

    def resolve_clinician_share_qr(
        self,
        *,
        actor: ActorContext,
        token: str,
    ) -> ClinicianShareQrResolveDTO:
        self._require_role(
            actor,
            ActorRole.PATIENT,
            action=WorkspaceAction.DOCTOR_SHARE_QR_RESOLVE,
            resource_type="clinician_share_qr",
        )
        claims = decode_clinician_share_token(token)
        try:
            clinician_id = UUID(str(claims["sub"]))
            org_id = UUID(str(claims["org_id"]))
            categories = [DataCategory(c) for c in claims.get("categories", [])]
            exp_ts = int(claims["exp"])
        except (ValueError, KeyError, TypeError) as exc:
            raise WaselCareError(
                status_code=400,
                code=ErrorCode.VALIDATION_ERROR,
                message="Malformed doctor share QR token.",
            ) from exc

        if not categories:
            raise WaselCareError(
                status_code=400,
                code=ErrorCode.VALIDATION_ERROR,
                message="Doctor share QR token has no suggested categories.",
            )

        clinician_name, org_name = self._resolve_clinician_and_org(clinician_id, org_id)
        self._record(
            actor,
            action=WorkspaceAction.DOCTOR_SHARE_QR_RESOLVE,
            resource_type="clinician_share_qr",
        )
        return ClinicianShareQrResolveDTO(
            clinician_user_id=clinician_id,
            clinician_name=clinician_name,
            organization_id=org_id,
            organization_name=org_name,
            suggested_categories=categories,
            expires_at=datetime.fromtimestamp(exp_ts, tz=timezone.utc),
        )

    # =========================================================================================
    # Internals
    # =========================================================================================

    def _require_role(
        self,
        actor: ActorContext,
        role: ActorRole,
        *,
        action: str,
        resource_type: str,
        patient_id: UUID | None = None,
    ) -> None:
        if actor.active_role == role:
            return
        self._record(actor, action=action, resource_type=resource_type, patient_id=patient_id,
                     outcome=AuditOutcome.DENIED,
                     metadata={"reason": ErrorCode.ACCESS_DENIED_ROLE.value})
        raise WaselCareError(
            status_code=403,
            code=ErrorCode.ACCESS_DENIED_ROLE,
            message=f"This workspace requires the '{role.value}' role.",
            details={"active_role": actor.active_role.value, "required_role": role.value},
        )

    @staticmethod
    def _require_org(actor: ActorContext) -> UUID:
        # get_actor_context already enforces X-Organization-Id for organizational roles.
        if actor.organization_id is None:
            raise WaselCareError(status_code=403, code=ErrorCode.ACCESS_DENIED_ROLE,
                                 message="An active organization is required.")
        return actor.organization_id

    def _record(
        self,
        actor: ActorContext,
        *,
        action: str,
        resource_type: str,
        patient_id: UUID | None = None,
        outcome: AuditOutcome = AuditOutcome.ALLOWED,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        self._audit.record_event(
            AuditEventCreate(
                actor_user_id=actor.user_id,
                actor_role=actor.active_role,
                organization_id=actor.organization_id,
                patient_id=patient_id,
                action=action,
                resource_type=resource_type,
                purpose=actor.purpose,
                outcome=outcome,
                request_id=actor.request_id,
                metadata_json=metadata,
            )
        )


def _is_mock(port: object) -> bool:
    return bool(getattr(port, "is_mock_adapter", False))
