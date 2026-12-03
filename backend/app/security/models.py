"""SQLAlchemy ORM models for `iam` authentication and consent tables."""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.shared.ids import new_uuid
from app.shared.time import utc_now


class User(Base):
    __tablename__ = "users"
    __table_args__ = {"schema": "iam"}

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True, unique=True)
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True, unique=True)
    password_hash: Mapped[str] = mapped_column(String(512), nullable=False)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    account_status: Mapped[str] = mapped_column(String(32), nullable=False, default="active")
    memberships_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"
    __table_args__ = {"schema": "iam"}

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    user_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey("iam.users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    token_hash: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )


class PatientAccessGrant(Base):
    """Unified runtime access grant (clinician share, org share, caregiver delegation)."""

    __tablename__ = "patient_access_grants"
    __table_args__ = {"schema": "iam"}

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    patient_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    grantee_user_id: Mapped[UUID | None] = mapped_column(
        Uuid,
        ForeignKey("iam.users.id"),
        nullable=True,
    )
    grantee_org_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    grant_type: Mapped[str] = mapped_column(String(40), nullable=False)
    permitted_actions: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    data_categories: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    purpose: Mapped[str] = mapped_column(String(40), nullable=False)
    valid_from: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )
    valid_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active")
    created_by_user_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ConsentRecord(Base):
    """Immutable append-only consent decision ledger (`ADR-003`)."""

    __tablename__ = "consent_records"
    __table_args__ = {"schema": "iam"}

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    patient_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    grant_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    actor_user_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    decision: Mapped[str] = mapped_column(String(32), nullable=False)
    scope_snapshot: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )
