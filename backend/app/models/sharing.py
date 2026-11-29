"""Consent-based sharing: a patient grants a doctor or caregiver access to selected items."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Column, ForeignKey, Index, String, Table
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.time import utcnow
from app.database.base import Base, TimestampMixin, UTCDateTime
from app.models.enums import GrantStatus

if TYPE_CHECKING:
    from app.models.records import ConsultationPreparation, MedicalDocument
    from app.models.user import User

permission_documents = Table(
    "permission_documents",
    Base.metadata,
    Column(
        "permission_id",
        ForeignKey("access_permissions.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "document_id",
        ForeignKey("medical_documents.id", ondelete="CASCADE"),
        primary_key=True,
        index=True,
    ),
)

permission_preparations = Table(
    "permission_preparations",
    Base.metadata,
    Column(
        "permission_id",
        ForeignKey("access_permissions.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "preparation_id",
        ForeignKey("consultation_preparations.id", ondelete="CASCADE"),
        primary_key=True,
        index=True,
    ),
)


class AccessPermission(TimestampMixin, Base):
    """A grant. Active = not revoked and not expired. At most one active grant per pair."""

    __tablename__ = "access_permissions"
    __table_args__ = (Index("ix_access_permissions_pair", "patient_id", "grantee_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    grantee_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    purpose: Mapped[str | None] = mapped_column(String(300))
    share_followup: Mapped[bool] = mapped_column(default=False)
    can_download: Mapped[bool] = mapped_column(default=False)
    can_add_careplan: Mapped[bool] = mapped_column(default=False)
    expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    revoked_at: Mapped[datetime | None] = mapped_column(UTCDateTime())

    patient: Mapped[User] = relationship(foreign_keys=[patient_id], lazy="selectin")
    grantee: Mapped[User] = relationship(foreign_keys=[grantee_id], lazy="selectin")
    documents: Mapped[list[MedicalDocument]] = relationship(
        secondary=permission_documents, lazy="selectin", order_by="MedicalDocument.id"
    )
    preparations: Mapped[list[ConsultationPreparation]] = relationship(
        secondary=permission_preparations, lazy="selectin", order_by="ConsultationPreparation.id"
    )

    def status_at(self, now: datetime | None = None) -> GrantStatus:
        now = now or utcnow()
        if self.revoked_at is not None:
            return GrantStatus.revoked
        if self.expires_at is not None and self.expires_at <= now:
            return GrantStatus.expired
        return GrantStatus.active

    @property
    def status(self) -> GrantStatus:
        return self.status_at()

    @property
    def is_active(self) -> bool:
        return self.status == GrantStatus.active

    @property
    def patient_name(self) -> str:
        return self.patient.full_name

    @property
    def document_ids(self) -> list[int]:
        return [d.id for d in self.documents]

    @property
    def preparation_ids(self) -> list[int]:
        return [p.id for p in self.preparations]
