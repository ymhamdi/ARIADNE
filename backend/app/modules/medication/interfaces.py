"""Service interface protocol for `medication` consumed by M2/M4/M6."""

from typing import Protocol
from uuid import UUID

from app.modules.medication.schemas import (
    DispenseEventCreate,
    DispenseEventDTO,
    MedicationStatementDTO,
    PharmacyDispenseRecordDTO,
    PharmacyPrescriptionDTO,
    PrescriptionCreate,
    PrescriptionCreatedDTO,
)
from app.shared.schemas import ActorContext


class MedicationServiceProtocol(Protocol):
    """Cross-module service boundary for medication statements, Rx, and dispensing."""

    def create_signed_prescription(
        self,
        patient_id: UUID,
        payload: PrescriptionCreate,
        *,
        actor: ActorContext,
    ) -> PrescriptionCreatedDTO:
        """Create a clinician-signed prescription and return one-time verification code."""

    def verify_prescription_for_pharmacy(
        self,
        prescription_id: UUID,
        verification_code: str,
        *,
        actor: ActorContext,
    ) -> PharmacyPrescriptionDTO:
        """Verify Rx code for active pharmacy org and return least-privilege DTO."""

    def record_dispense_event(
        self,
        prescription_id: UUID,
        payload: DispenseEventCreate,
        *,
        actor: ActorContext,
    ) -> DispenseEventDTO:
        """Record partial/full dispense event with quantity & state validation."""

    def list_active_medications(self, patient_id: UUID) -> list[MedicationStatementDTO]:
        """Return active longitudinal `MedicationStatement` records for a patient."""

    def list_dispense_events_for_pharmacy(
        self,
        pharmacy_org_id: UUID,
        *,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[PharmacyDispenseRecordDTO], int]:
        """List pharmacy-recorded dispense events (initials only, newest first) + total."""
