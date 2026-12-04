"""FastAPI dependency providers for the Workspaces BFF.

Every port is a real service: Patient Core and medication (Member 2), condition registry and the
care-team directory (Member 1), coordination (Member 4). `workspaces/mocks.py` is for unit tests.
The PolicyEngine is the coordination one, whose patient-owner lookup goes through Patient Core.
"""

from fastapi import Depends

from app.core.dependencies import (
    get_audit_service,
    get_consent_service,
    get_org_service,
    get_user_directory,
)
from app.modules.audit.interfaces import AuditServiceProtocol
from app.modules.condition_registry.dependencies import get_condition_registry_service
from app.modules.condition_registry.interfaces import ConditionRegistryServiceProtocol
from app.modules.coordination.dependencies import (
    get_coordination_policy_engine,
    get_coordination_service,
    get_patient_core_service,
)
from app.modules.coordination.service import CoordinationService
from app.modules.medication.dependencies import get_medication_service
from app.modules.medication.interfaces import MedicationServiceProtocol
from app.modules.organizations.interfaces import OrganizationServiceProtocol
from app.modules.patient_core.interfaces import PatientCoreServiceProtocol
from app.modules.workspaces.adapters import (
    CareTeamDirectoryAdapter,
    ConditionRegistryAdapter,
    MedicationAdapter,
    PatientCoreDirectoryAdapter,
)
from app.modules.workspaces.ports import (
    CareTeamDirectoryPort,
    ConditionRegistryPort,
    MedicationPort,
    PatientDirectoryPort,
)
from app.modules.workspaces.service import WorkspaceService
from app.security.interfaces import ConsentServiceProtocol, PolicyEngineProtocol, UserDirectoryProtocol


def get_patient_directory(
    service: PatientCoreServiceProtocol = Depends(get_patient_core_service),
) -> PatientDirectoryPort:
    """Member 2's real Patient Core (profile, allergies, timeline)."""
    return PatientCoreDirectoryAdapter(service)


def get_medication(
    service: MedicationServiceProtocol = Depends(get_medication_service),
) -> MedicationPort:
    """Member 2's real MedicationService (active medications + pharmacy dispense log)."""
    return MedicationAdapter(service)


def get_condition_registry(
    service: ConditionRegistryServiceProtocol = Depends(get_condition_registry_service),
) -> ConditionRegistryPort:
    """Member 1's real ConditionRegistryService."""
    return ConditionRegistryAdapter(service)


def get_care_team_directory(
    org_service: OrganizationServiceProtocol = Depends(get_org_service),
    consent_service: ConsentServiceProtocol = Depends(get_consent_service),
) -> CareTeamDirectoryPort:
    """Member 1's real care-team & share-grant directory."""
    return CareTeamDirectoryAdapter(org_service, consent_service)


def get_workspace_service(
    policy: PolicyEngineProtocol = Depends(get_coordination_policy_engine),
    audit: AuditServiceProtocol = Depends(get_audit_service),
    org_service: OrganizationServiceProtocol = Depends(get_org_service),
    coordination: CoordinationService = Depends(get_coordination_service),
    patients: PatientDirectoryPort = Depends(get_patient_directory),
    medication: MedicationPort = Depends(get_medication),
    conditions: ConditionRegistryPort = Depends(get_condition_registry),
    care_team: CareTeamDirectoryPort = Depends(get_care_team_directory),
    users: UserDirectoryProtocol = Depends(get_user_directory),
) -> WorkspaceService:
    return WorkspaceService(
        policy=policy,
        audit=audit,
        org_service=org_service,
        coordination=coordination,
        patients=patients,
        medication=medication,
        conditions=conditions,
        care_team=care_team,
        users=users,
    )
