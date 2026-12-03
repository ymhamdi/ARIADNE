"""Service interface protocol for organization & care-team lookups."""

from typing import Protocol
from uuid import UUID

from app.modules.organizations.schemas import (
    CareTeamMembershipDTO,
    ClinicianPatientLinkDTO,
    OrganizationDTO,
    OrganizationMembershipDTO,
)
from app.shared.enums import ActorRole


class OrganizationServiceProtocol(Protocol):
    """Cross-module interface consumed by Security PolicyEngine and Workspaces."""

    def get_organization(self, organization_id: UUID) -> OrganizationDTO | None:
        """Fetch an active organization by ID."""

    def list_user_memberships(self, user_id: UUID) -> list[OrganizationMembershipDTO]:
        """List active organization memberships for a user."""

    def has_active_org_membership(
        self,
        user_id: UUID,
        organization_id: UUID,
        role: ActorRole,
    ) -> bool:
        """Check whether user holds an active role in the given organization."""

    def get_active_care_team_membership(
        self,
        patient_id: UUID,
        clinician_user_id: UUID,
        organization_id: UUID | None,
    ) -> CareTeamMembershipDTO | None:
        """Return active CareTeamMembership for a clinician treating a patient."""

    def has_active_care_team_in_organization(
        self,
        patient_id: UUID,
        organization_id: UUID | None,
    ) -> bool:
        """Check whether any clinician of this organization currently treats the patient."""

    def list_clinician_patients(
        self,
        clinician_user_id: UUID,
        organization_id: UUID,
    ) -> list[ClinicianPatientLinkDTO]:
        """List patients linked to this clinician in an org via active CareTeamMembership."""
