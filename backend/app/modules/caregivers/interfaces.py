"""Service interface protocol for `caregivers` delegation and invitation workflows."""

from typing import Protocol, runtime_checkable
from uuid import UUID

from app.modules.caregivers.schemas import (
    CaregiverInvitationAcceptResponseDTO,
    CaregiverInvitationCreate,
    CaregiverInvitationCreatedDTO,
    CaregiverInvitationDTO,
    CaregiverInvitationStatus,
    CaregiverPatientLinkDTO,
    CaregiverPatientSummaryDTO,
)
from app.shared.enums import DataCategory
from app.shared.schemas import ActorContext


@runtime_checkable
class CaregiverServiceProtocol(Protocol):
    """Cross-module service boundary for caregiver invitations and delegated views."""

    def create_invitation(
        self,
        patient_id: UUID,
        payload: CaregiverInvitationCreate,
        *,
        actor: ActorContext,
    ) -> CaregiverInvitationCreatedDTO:
        """Create a single-use, explicitly scoped caregiver invitation."""

    def list_invitations(
        self,
        patient_id: UUID,
        *,
        actor: ActorContext,
        status: CaregiverInvitationStatus | None = None,
    ) -> list[CaregiverInvitationDTO]:
        """List caregiver invitations created for a patient."""

    def accept_invitation(
        self,
        raw_token: str,
        *,
        actor: ActorContext,
    ) -> CaregiverInvitationAcceptResponseDTO:
        """Accept an invitation token and materialize an `iam.PatientAccessGrant`."""

    def list_caregiver_patients(self, *, actor: ActorContext) -> list[CaregiverPatientLinkDTO]:
        """List the patients whose accepted invitation still gives this caregiver access."""

    def get_caregiver_patient_summary(
        self,
        patient_id: UUID,
        *,
        actor: ActorContext,
        category: DataCategory | None = None,
    ) -> CaregiverPatientSummaryDTO:
        """Return a delegated caregiver summary filtered strictly by PolicyEngine scope."""

    def mark_invitation_revoked_for_grant(self, grant_id: UUID) -> int:
        """Mark any invitation linked to a revoked grant as `revoked` idempotently."""
