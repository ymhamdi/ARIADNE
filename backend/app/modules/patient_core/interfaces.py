"""Service interface protocol for `patient_core` consumed by M2/M4/M5/M6/M7."""

from datetime import datetime
from typing import Protocol
from uuid import UUID

from app.modules.patient_core.schemas import (
    ConfirmedFactPromotionInput,
    PatientSummaryDTO,
    TimelineEventCreate,
    TimelineEventDTO,
)
from app.shared.enums import DataCategory
from app.shared.schemas import PaginatedResponse


class PatientCoreServiceProtocol(Protocol):
    """Cross-module service boundary for longitudinal patient core and timeline."""

    def get_patient_owner_user_id(self, patient_id: UUID) -> UUID | None:
        """Return owning `iam.users.id` for an active patient, or None if provisional/missing."""

    def patient_exists(self, patient_id: UUID) -> bool:
        """Return True if a patient anchor exists for `patient_id`."""

    def get_patient_initials(self, patient_id: UUID) -> str | None:
        """Return minimal display initials (e.g. 'S. B.') for pharmacy least-privilege DTOs."""

    def get_severe_allergy_substances(self, patient_id: UUID) -> list[str]:
        """Return severe allergy substance names without exposing broader diagnoses."""

    def get_patient_summary(
        self,
        patient_id: UUID,
        allowed_categories: set[DataCategory],
    ) -> PatientSummaryDTO:
        """Return permission-filtered longitudinal summary DTO."""

    def get_timeline(
        self,
        patient_id: UUID,
        allowed_categories: set[DataCategory],
        *,
        condition_case_id: UUID | None = None,
        category: DataCategory | None = None,
        before: datetime | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> PaginatedResponse[TimelineEventDTO]:
        """Query permission-filtered chronological timeline events."""

    def record_timeline_event(self, payload: TimelineEventCreate) -> TimelineEventDTO:
        """Idempotently upsert a `TimelineEvent` projection row."""

    def promote_confirmed_fact(self, fact: ConfirmedFactPromotionInput) -> bool:
        """Promote a human-confirmed extracted fact into Patient Core records idempotently."""
