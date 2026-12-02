"""FastAPI dependency providers for the Workspaces BFF.

Patient directory (profile, allergies, timeline) is the REAL Member 2 `patient_core` service via
`PatientCoreDirectoryAdapter`. Medication (Member 2), condition registry and the care-team
directory (Member 1) are still MOCK_ADAPTERs (see `workspaces/mocks.py`). The PolicyEngine is
the coordination one, whose patient-owner lookup goes through Patient Core.
"""

from fastapi import Depends

from app.core.dependencies import get_audit_service, get_org_service
from app.modules.audit.interfaces import AuditServiceProtocol
from app.modules.coordination.dependencies import (
    get_coordination_policy_engine,
    get_coordination_service,
    get_patient_core_service,
)
from app.modules.coordination.service import CoordinationService
from app.modules.organizations.interfaces import OrganizationServiceProtocol
from app.modules.patient_core.interfaces import PatientCoreServiceProtocol
from app.modules.workspaces.adapters import PatientCoreDirectoryAdapter
from app.modules.workspaces.mocks import (
    get_mock_care_team_directory,
    get_mock_condition_registry,
    get_mock_medication,
)
from app.modules.workspaces.ports import (
    CareTeamDirectoryPort,
    ConditionRegistryPort,
    MedicationPort,
    PatientDirectoryPort,
)
from app.modules.workspaces.service import WorkspaceService
from app.security.interfaces import PolicyEngineProtocol


def get_patient_directory(
    service: PatientCoreServiceProtocol = Depends(get_patient_core_service),
) -> PatientDirectoryPort:
    """Member 2's real Patient Core (profile, allergies, timeline)."""
    return PatientCoreDirectoryAdapter(service)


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
    policy: PolicyEngineProtocol = Depends(get_coordination_policy_engine),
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
