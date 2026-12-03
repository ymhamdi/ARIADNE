"""Service interface protocols for Security PolicyEngine and Consent management."""

from typing import Protocol
from uuid import UUID

from app.security.schemas import AccessGrantCreate, AccessGrantDTO
from app.shared.enums import AccessPurpose, DataCategory
from app.shared.schemas import ActorContext, PermissionDecision


class UserDirectoryProtocol(Protocol):
    """Resolves user names for other modules, which never query the users table themselves."""

    def get_display_names(self, user_ids: set[UUID]) -> dict[UUID, str]:
        """Map each known user ID to its display name."""


class PolicyEngineProtocol(Protocol):
    """Contract enforced across every patient-scoped API endpoint and AI capability."""

    def authorize(
        self,
        actor: ActorContext,
        *,
        patient_id: UUID,
        action: str,
        categories: set[DataCategory],
        resource_type: str,
        resource_id: str | None = None,
        purpose: AccessPurpose | None = None,
        write_audit: bool = True,
    ) -> PermissionDecision:
        """Evaluate 5-gate access control and emit an AuditEvent."""

    def get_allowed_categories(
        self,
        actor: ActorContext,
        *,
        patient_id: UUID,
    ) -> set[DataCategory]:
        """Return authorized DataCategory set for permission pre-filtering (e.g. RAG)."""


class ConsentServiceProtocol(Protocol):
    """Contract for creating and revoking explicit patient access grants."""

    def create_grant(
        self,
        patient_id: UUID,
        payload: AccessGrantCreate,
        *,
        actor: ActorContext,
    ) -> AccessGrantDTO:
        """Create a scoped PatientAccessGrant and append a ConsentRecord."""

    def revoke_grant(
        self,
        patient_id: UUID,
        grant_id: UUID,
        *,
        actor: ActorContext,
    ) -> AccessGrantDTO:
        """Revoke an active grant, append ConsentRecord, and emit ConsentRevoked."""

    def list_patient_grants(
        self,
        patient_id: UUID,
        *,
        active_only: bool = False,
    ) -> list[AccessGrantDTO]:
        """List grants issued for a patient."""

    def list_clinician_share_grants(
        self,
        clinician_user_id: UUID,
        organization_id: UUID,
    ) -> list[AccessGrantDTO]:
        """List active clinician_share / organization_share grants reaching this clinician."""
