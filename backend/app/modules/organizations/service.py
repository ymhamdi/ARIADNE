"""Organization, membership, and care-team management service."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modules.organizations.models import (
    CareTeamMembership,
    Organization,
    OrganizationMembership,
)
from app.modules.organizations.schemas import (
    CareTeamAssignmentCreate,
    CareTeamMembershipDTO,
    ClinicianPatientLinkDTO,
    OrganizationCreate,
    OrganizationDTO,
    OrganizationMembershipCreate,
    OrganizationMembershipDTO,
)
from app.shared.enums import ActorRole, OrganizationType
from app.shared.errors import ErrorCode, WaselCareError
from app.shared.time import ensure_utc, utc_now


class OrganizationService:
    """Manages organizations, role memberships, and patient care teams."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def create_organization(self, payload: OrganizationCreate) -> OrganizationDTO:
        org = Organization(
            name=payload.name,
            org_type=payload.org_type.value,
            license_ref=payload.license_ref,
            city=payload.city,
        )
        self._db.add(org)
        self._db.commit()
        self._db.refresh(org)
        return OrganizationDTO.model_validate(org)

    def get_organization(self, organization_id: UUID) -> OrganizationDTO | None:
        stmt = select(Organization).where(
            Organization.id == organization_id,
            Organization.status == "active",
        )
        org = self._db.execute(stmt).scalar_one_or_none()
        return OrganizationDTO.model_validate(org) if org else None

    def add_membership(
        self,
        organization_id: UUID,
        payload: OrganizationMembershipCreate,
    ) -> OrganizationMembershipDTO:
        org = self.get_organization(organization_id)
        if org is None:
            raise WaselCareError(
                status_code=404,
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message="Organization not found.",
            )
        if payload.role == ActorRole.PATIENT:
            raise WaselCareError(
                status_code=400,
                code=ErrorCode.VALIDATION_ERROR,
                message="Patient role cannot be assigned as an organization membership.",
            )

        membership = OrganizationMembership(
            user_id=payload.user_id,
            organization_id=organization_id,
            role=payload.role.value,
        )
        self._db.add(membership)
        try:
            self._db.commit()
        except IntegrityError as exc:
            self._db.rollback()
            raise WaselCareError(
                status_code=409,
                code=ErrorCode.DUPLICATE_RESOURCE,
                message="User already holds this role in the organization.",
            ) from exc
        self._db.refresh(membership)
        return OrganizationMembershipDTO(
            id=membership.id,
            user_id=membership.user_id,
            organization_id=membership.organization_id,
            organization_name=org.name,
            organization_type=org.org_type,
            role=ActorRole(membership.role),
            status=membership.status,
            joined_at=membership.joined_at,
        )

    def list_user_memberships(self, user_id: UUID) -> list[OrganizationMembershipDTO]:
        stmt = (
            select(OrganizationMembership, Organization)
            .join(Organization, Organization.id == OrganizationMembership.organization_id)
            .where(
                OrganizationMembership.user_id == user_id,
                OrganizationMembership.status == "active",
                Organization.status == "active",
            )
        )
        rows = self._db.execute(stmt).all()
        return [
            OrganizationMembershipDTO(
                id=m.id,
                user_id=m.user_id,
                organization_id=m.organization_id,
                organization_name=org.name,
                organization_type=OrganizationType(org.org_type),
                role=ActorRole(m.role),
                status=m.status,
                joined_at=m.joined_at,
            )
            for m, org in rows
        ]

    def list_org_memberships(
        self,
        organization_id: UUID,
        *,
        role: ActorRole | None = None,
    ) -> list[OrganizationMembershipDTO]:
        """List active members of an organization, optionally filtered by role."""
        stmt = (
            select(OrganizationMembership, Organization)
            .join(Organization, Organization.id == OrganizationMembership.organization_id)
            .where(
                OrganizationMembership.organization_id == organization_id,
                OrganizationMembership.status == "active",
                Organization.status == "active",
            )
        )
        if role is not None:
            stmt = stmt.where(OrganizationMembership.role == role.value)
        rows = self._db.execute(stmt.order_by(OrganizationMembership.joined_at.asc())).all()
        return [
            OrganizationMembershipDTO(
                id=m.id,
                user_id=m.user_id,
                organization_id=m.organization_id,
                organization_name=org.name,
                organization_type=OrganizationType(org.org_type),
                role=ActorRole(m.role),
                status=m.status,
                joined_at=m.joined_at,
            )
            for m, org in rows
        ]

    def has_active_org_membership(
        self,
        user_id: UUID,
        organization_id: UUID,
        role: ActorRole,
    ) -> bool:
        stmt = (
            select(OrganizationMembership.id)
            .join(Organization, Organization.id == OrganizationMembership.organization_id)
            .where(
                OrganizationMembership.user_id == user_id,
                OrganizationMembership.organization_id == organization_id,
                OrganizationMembership.role == role.value,
                OrganizationMembership.status == "active",
                Organization.status == "active",
            )
        )
        return self._db.execute(stmt).scalar_one_or_none() is not None

    def assign_care_team_member(
        self,
        patient_id: UUID,
        payload: CareTeamAssignmentCreate,
    ) -> CareTeamMembershipDTO:
        if not self.has_active_org_membership(
            payload.clinician_user_id,
            payload.organization_id,
            ActorRole.CLINICIAN,
        ):
            raise WaselCareError(
                status_code=400,
                code=ErrorCode.VALIDATION_ERROR,
                message="Target user must hold an active clinician membership in the organization.",
            )

        assignment = CareTeamMembership(
            patient_id=patient_id,
            clinician_user_id=payload.clinician_user_id,
            organization_id=payload.organization_id,
            relationship_role=payload.relationship_role,
            allowed_categories=[cat.value for cat in payload.allowed_categories],
            end_at=payload.end_at,
        )
        self._db.add(assignment)
        self._db.commit()
        self._db.refresh(assignment)
        return CareTeamMembershipDTO.model_validate(assignment)

    def get_active_care_team_membership(
        self,
        patient_id: UUID,
        clinician_user_id: UUID,
        organization_id: UUID | None,
    ) -> CareTeamMembershipDTO | None:
        if organization_id is None:
            return None
        now = utc_now()
        stmt = (
            select(CareTeamMembership)
            .where(
                CareTeamMembership.patient_id == patient_id,
                CareTeamMembership.clinician_user_id == clinician_user_id,
                CareTeamMembership.organization_id == organization_id,
                CareTeamMembership.status == "active",
            )
            .order_by(CareTeamMembership.start_at.desc())
        )
        rows = self._db.execute(stmt).scalars().all()
        for row in rows:
            if row.end_at is None or ensure_utc(row.end_at) > now:
                return CareTeamMembershipDTO.model_validate(row)
        return None

    def has_active_care_team_in_organization(
        self,
        patient_id: UUID,
        organization_id: UUID | None,
    ) -> bool:
        if organization_id is None:
            return False
        now = utc_now()
        end_dates = self._db.execute(
            select(CareTeamMembership.end_at).where(
                CareTeamMembership.patient_id == patient_id,
                CareTeamMembership.organization_id == organization_id,
                CareTeamMembership.status == "active",
            )
        ).scalars()
        return any(end_at is None or ensure_utc(end_at) > now for end_at in end_dates)

    def list_clinician_patients(
        self,
        clinician_user_id: UUID,
        organization_id: UUID,
    ) -> list[ClinicianPatientLinkDTO]:
        if not self.has_active_org_membership(
            clinician_user_id,
            organization_id,
            ActorRole.CLINICIAN,
        ):
            return []
        now = utc_now()
        stmt = (
            select(CareTeamMembership)
            .where(
                CareTeamMembership.clinician_user_id == clinician_user_id,
                CareTeamMembership.organization_id == organization_id,
                CareTeamMembership.status == "active",
            )
            .order_by(CareTeamMembership.start_at.desc())
        )
        rows = self._db.execute(stmt).scalars().all()
        links: dict[UUID, ClinicianPatientLinkDTO] = {}
        for row in rows:
            if row.end_at is not None and ensure_utc(row.end_at) <= now:
                continue
            if row.patient_id not in links:
                links[row.patient_id] = ClinicianPatientLinkDTO(
                    patient_id=row.patient_id,
                    relationship_role=row.relationship_role,
                    since=row.start_at,
                )
        return list(links.values())
