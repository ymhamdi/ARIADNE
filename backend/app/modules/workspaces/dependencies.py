"""FastAPI dependency providers for the Workspaces BFF.

The four upstream ports return MOCK_ADAPTERs (see `workspaces/mocks.py`) until Members 1 and 2
merge the real services; swap each provider for a thin adapter in Phase 4. `coordination` is
already the real Member 4 service.
"""

from fastapi import Depends

from app.core.dependencies import get_audit_service, get_org_service, get_policy_engine
from app.modules.audit.interfaces import AuditServiceProtocol
from app.modules.coordination.dependencies import get_coordination_service
from app.modules.coordination.service import CoordinationService
from app.modules.organizations.interfaces import OrganizationServiceProtocol
from app.modules.workspaces.mocks import (
    get_mock_care_team_directory,
    get_mock_condition_registry,
    get_mock_medication,
    get_mock_patient_directory,
)
from app.modules.workspaces.ports import (
    CareTeamDirectoryPort,
    ConditionRegistryPort,
    MedicationPort,
    PatientDirectoryPort,
)
from app.modules.workspaces.service import WorkspaceService
from app.security.interfaces import PolicyEngineProtocol


def get_patient_directory() -> PatientDirectoryPort:
    """MOCK_ADAPTER until Member 2's `PatientCoreService` is merged."""
    return get_mock_patient_directory()


def get_medication() -> MedicationPort:
    """MOCK_ADAPTER until Member 2's `MedicationService` is merged."""
    return get_mock_medication()


def get_condition_registry() -> ConditionRegistryPort:
    """MOCK_ADAPTER until Member 1's `ConditionRegistryService` is merged."""
    return get_mock_condition_registry()


def get_care_team_directory() -> CareTeamDirectoryPort:
    """MOCK_ADAPTER until Member 1 adds `list_clinician_patients` to `OrganizationService`."""
    return get_mock_care_team_directory()


def get_workspace_service(
    policy: PolicyEngineProtocol = Depends(get_policy_engine),
    audit: AuditServiceProtocol = Depends(get_audit_service),
    org_service: OrganizationServiceProtocol = Depends(get_org_service),
    coordination: CoordinationService = Depends(get_coordination_service),
    patients: PatientDirectoryPort = Depends(get_patient_directory),
    medication: MedicationPort = Depends(get_medication),
    conditions: ConditionRegistryPort = Depends(get_condition_registry),
    care_team: CareTeamDirectoryPort = Depends(get_care_team_directory),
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
    )
