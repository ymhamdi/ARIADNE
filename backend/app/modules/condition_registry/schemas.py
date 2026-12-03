"""Pydantic v2 schemas for the shared `condition_registry` module."""

from datetime import datetime
from uuid import UUID

from app.shared.enums import ConditionCaseStatus, ConditionModuleType
from app.shared.schemas import BaseDTO


class ConditionCaseCreate(BaseDTO):
    module_type: ConditionModuleType
    lead_clinician_id: UUID | None = None
    lead_org_id: UUID | None = None


class ConditionCaseStatusUpdate(BaseDTO):
    status: ConditionCaseStatus


class ConditionCaseDTO(BaseDTO):
    id: UUID
    patient_id: UUID
    module_type: ConditionModuleType
    status: ConditionCaseStatus
    lead_clinician_id: UUID | None = None
    lead_org_id: UUID | None = None
    opened_at: datetime
    closed_at: datetime | None = None
