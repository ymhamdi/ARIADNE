"""Public service interface of the Cancer module (consumed by Members 4 and 6).

Other modules MUST depend on this Protocol and its DTOs only — never on `cancer.models`.
"""

from typing import Protocol, runtime_checkable
from uuid import UUID

from app.modules.cancer.schemas import CancerSummaryDTO, TreatmentSessionDTO


@runtime_checkable
class CancerServiceProtocol(Protocol):
    """Read interface over a patient's oncology journey.

    Authorization precondition: these methods do NOT evaluate the caller's permissions.
    Callers must first obtain a `PolicyEngine.authorize(..., categories={DataCategory.CANCER})`
    decision (or filter with `get_allowed_categories`) for the case's `patient_id`, and must not
    call them on behalf of pharmacists or caregivers without `cancer` scope.

    Both methods raise `WaselCareError(404, RESOURCE_NOT_FOUND)` if `condition_case_id` is not a
    registered `cancer` condition case.
    """

    def get_case_summary(self, condition_case_id: UUID) -> CancerSummaryDTO:
        """Return profile, plan progress, next session, pending follow-ups, recent symptoms.

        Every record keeps its `verification_status` so self-reported symptoms are never
        presented as clinician-verified facts.
        """

    def list_upcoming_sessions(self, condition_case_id: UUID) -> list[TreatmentSessionDTO]:
        """Return `scheduled`/`postponed` sessions at or after now, soonest first."""
