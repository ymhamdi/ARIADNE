"""SQLAlchemy ORM model for shared ConditionCase directory (`condition_registry` schema)."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.shared.enums import ConditionCaseStatus
from app.shared.ids import new_uuid
from app.shared.time import utc_now


class ConditionCase(Base):
    __tablename__ = "condition_cases"
    __table_args__ = {"schema": "condition_registry"}

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=new_uuid)
    patient_id: Mapped[UUID] = mapped_column(Uuid, nullable=False, index=True)
    module_type: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=ConditionCaseStatus.ACTIVE.value,
    )
    lead_clinician_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    lead_org_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    opened_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by_user_id: Mapped[UUID] = mapped_column(Uuid, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )
