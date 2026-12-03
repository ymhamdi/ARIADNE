"""Public service interface of the Diabetes module (consumed by Members 4 and 6).

Other modules MUST depend on this Protocol and its DTOs only — never on `diabetes.models`.
"""

from typing import Protocol, runtime_checkable
from uuid import UUID

from app.modules.diabetes.schemas import DiabetesSummaryDTO, GlucoseTrendStatsDTO


@runtime_checkable
class DiabetesServiceProtocol(Protocol):
    """Read interface over a patient's diabetes monitoring journey.

    Authorization precondition: these methods do NOT evaluate caller permissions. Callers must
    first authorize `DataCategory.DIABETES` via `PolicyEngine` for the case's `patient_id`, and
    must never invoke them on behalf of pharmacists or caregivers lacking `diabetes` scope.

    Both methods raise `WaselCareError(404, RESOURCE_NOT_FOUND)` if `condition_case_id` is not a
    registered `diabetes` condition case.
    """

    def get_case_summary(self, condition_case_id: UUID) -> DiabetesSummaryDTO:
        """Return profile, 14-day glycemic trends, latest HbA1c, and pending follow-up count."""

    def compute_glucose_trends(
        self,
        condition_case_id: UUID,
        days: int = 14,
    ) -> GlucoseTrendStatsDTO:
        """Compute deterministic glycemic stats over the trailing `days` (7, 14, or 30)."""
