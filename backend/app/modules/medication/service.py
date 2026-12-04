"""Domain service for `medication` statements, multi-condition links, Rx, and dispensing."""

import hmac
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.events.bus import EventBusProtocol
from app.events.schemas import DomainEvent
from app.modules.audit.interfaces import AuditServiceProtocol
from app.modules.audit.schemas import AuditEventCreate
from app.modules.medication.models import (
    DispenseEvent,
    MedicationCaseLink,
    MedicationReviewFlag,
    MedicationStatement,
    Prescription,
    PrescriptionLine,
)
from app.modules.medication.schemas import (
    DispenseEventCreate,
    DispenseEventDTO,
    MedicationCaseLinkCreate,
    MedicationCaseLinkDTO,
    MedicationStatementCreate,
    MedicationStatementDTO,
    PharmacyDispenseRecordDTO,
    PharmacyPrescriptionDTO,
    PharmacyPrescriptionLineDTO,
    PrescriptionCreate,
    PrescriptionCreatedDTO,
    PrescriptionDTO,
    PrescriptionLineDTO,
)
from app.modules.organizations.interfaces import OrganizationServiceProtocol
from app.modules.patient_core.interfaces import PatientCoreServiceProtocol
from app.security.passwords import generate_opaque_token, hash_opaque_token
from app.shared.enums import (
    ActorRole,
    AuditOutcome,
    DataCategory,
    OrganizationType,
    PrescriptionStatus,
    ProvenanceSourceType,
    VerificationStatus,
)
from app.shared.errors import ErrorCode, WaselCareError
from app.shared.schemas import ActorContext, ProvenanceMetadata, SourceReferenceDTO
from app.shared.time import ensure_utc, utc_now


def _build_provenance(row: MedicationStatement) -> ProvenanceMetadata:
    src_ref = (
        SourceReferenceDTO.model_validate(row.source_reference_json)
        if row.source_reference_json is not None
        else None
    )
    return ProvenanceMetadata(
        recorded_by_user_id=row.recorded_by_user_id,
        recorded_by_role=ActorRole(row.recorded_by_role),
        organization_id=row.organization_id,
        source_type=ProvenanceSourceType(row.source_type),
        source_id=row.source_id,
        source_reference=src_ref,
        verification_status=VerificationStatus(row.verification_status),
        data_category=DataCategory(row.data_category),
        created_at=row.created_at,
        updated_at=row.updated_at,
        effective_at=row.effective_at,
    )


def _to_case_link_dto(link: MedicationCaseLink) -> MedicationCaseLinkDTO:
    return MedicationCaseLinkDTO(
        id=link.id,
        medication_id=link.medication_id,
        condition_case_id=link.condition_case_id,
        indication_note=link.indication_note,
        created_at=link.created_at,
    )


def _to_medication_dto(row: MedicationStatement) -> MedicationStatementDTO:
    return MedicationStatementDTO(
        id=row.id,
        patient_id=row.patient_id,
        drug_name=row.drug_name,
        drug_code=row.drug_code,
        dose_text=row.dose_text,
        route=row.route,
        frequency=row.frequency,
        status=row.status,
        prescription_line_id=row.prescription_line_id,
        case_links=[_to_case_link_dto(link) for link in row.case_links],
        provenance=_build_provenance(row),
    )


def _to_dispense_dto(ev: DispenseEvent) -> DispenseEventDTO:
    return DispenseEventDTO(
        id=ev.id,
        prescription_line_id=ev.prescription_line_id,
        pharmacy_org_id=ev.pharmacy_org_id,
        pharmacist_user_id=ev.pharmacist_user_id,
        dispensed_quantity=ev.dispensed_quantity,
        dispense_type=ev.dispense_type,
        dispensed_at=ev.dispensed_at,
        idempotency_key=ev.idempotency_key,
        notes=ev.notes,
    )


def _to_rx_line_dto(line: PrescriptionLine) -> PrescriptionLineDTO:
    return PrescriptionLineDTO(
        id=line.id,
        prescription_id=line.prescription_id,
        drug_name=line.drug_name,
        drug_code=line.drug_code,
        dose_text=line.dose_text,
        route=line.route,
        frequency=line.frequency,
        prescribed_quantity=line.prescribed_quantity,
        dispensed_quantity_total=line.dispensed_quantity_total,
        remaining_quantity=max(0, line.prescribed_quantity - line.dispensed_quantity_total),
        duration_text=line.duration_text,
        instructions=line.instructions,
        dispense_events=[_to_dispense_dto(ev) for ev in line.dispense_events],
    )


def _to_rx_dto(rx: Prescription) -> PrescriptionDTO:
    return PrescriptionDTO(
        id=rx.id,
        patient_id=rx.patient_id,
        prescriber_user_id=rx.prescriber_user_id,
        prescriber_name=rx.prescriber_name,
        organization_id=rx.organization_id,
        organization_name=rx.organization_name,
        encounter_id=rx.encounter_id,
        issued_at=rx.issued_at,
        valid_until=rx.valid_until,
        status=PrescriptionStatus(rx.status),
        signature_ref=rx.signature_ref,
        lines=[_to_rx_line_dto(line) for line in rx.lines],
        created_at=rx.created_at,
        updated_at=rx.updated_at,
    )


class MedicationService:
    """Manages longitudinal medications, multi-condition links, Rx, and dispensing."""

    def __init__(
        self,
        db: Session,
        *,
        audit_service: AuditServiceProtocol | None = None,
        event_bus: EventBusProtocol | None = None,
        org_service: OrganizationServiceProtocol | None = None,
        patient_core_service: PatientCoreServiceProtocol | None = None,
    ) -> None:
        self._db = db
        self._audit = audit_service
        self._event_bus = event_bus
        self._org_service = org_service
        self._patient_core = patient_core_service

    def _emit_audit(
        self,
        actor: ActorContext,
        *,
        patient_id: UUID,
        action: str,
        resource_type: str,
        resource_id: str | None,
        outcome: AuditOutcome = AuditOutcome.ALLOWED,
        metadata_json: dict[str, Any] | None = None,
    ) -> None:
        if self._audit is None:
            return
        self._audit.record_event(
            AuditEventCreate(
                actor_user_id=actor.user_id,
                actor_role=actor.active_role,
                organization_id=actor.organization_id,
                patient_id=patient_id,
                action=action,
                resource_type=resource_type,
                resource_id=resource_id,
                purpose=actor.purpose,
                outcome=outcome,
                request_id=actor.request_id,
                metadata_json=metadata_json,
            )
        )

    def _emit_event(
        self,
        *,
        event_name: str,
        actor: ActorContext | None,
        patient_id: UUID,
        payload: dict[str, Any],
    ) -> None:
        if self._event_bus is None:
            return
        self._event_bus.publish(
            DomainEvent(
                event_name=event_name,
                producer_module="medication",
                actor_user_id=actor.user_id if actor else None,
                actor_role=actor.active_role if actor else None,
                patient_id=patient_id,
                correlation_id=actor.request_id if actor else "",
                payload=payload,
            )
        )

    def _ensure_patient_exists(self, patient_id: UUID) -> None:
        if self._patient_core is not None and not self._patient_core.patient_exists(patient_id):
            raise WaselCareError(
                status_code=404,
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message="Patient not found",
            )

    def _flag_potential_duplicate_if_needed(
        self,
        *,
        patient_id: UUID,
        drug_name: str,
        exclude_medication_id: UUID,
    ) -> None:
        normalized = drug_name.strip().lower()
        existing = self._db.execute(
            select(MedicationStatement).where(
                MedicationStatement.patient_id == patient_id,
                MedicationStatement.status == "active",
                MedicationStatement.id != exclude_medication_id,
            )
        ).scalars().all()
        if any(row.drug_name.strip().lower() == normalized for row in existing):
            flag = MedicationReviewFlag(
                patient_id=patient_id,
                prescription_ids=[],
                flag_type="potential_duplicate_therapy",
                explanation=(
                    f"Multiple active medication statements found for '{drug_name}'. "
                    "Flagged for human clinician/pharmacist review."
                ),
                status="open",
                source_type="system_rule",
            )
            self._db.add(flag)

    def list_medications(
        self,
        patient_id: UUID,
        *,
        status: str | None = None,
    ) -> list[MedicationStatementDTO]:
        """List longitudinal `MedicationStatement` records for a patient."""
        stmt = (
            select(MedicationStatement)
            .where(MedicationStatement.patient_id == patient_id)
            .options(selectinload(MedicationStatement.case_links))
            .order_by(MedicationStatement.created_at.desc())
        )
        if status is not None:
            stmt = stmt.where(MedicationStatement.status == status)
        rows = self._db.execute(stmt).scalars().all()
        return [_to_medication_dto(row) for row in rows]

    def list_active_medications(self, patient_id: UUID) -> list[MedicationStatementDTO]:
        """Return active longitudinal `MedicationStatement` records for a patient."""
        return self.list_medications(patient_id, status="active")

    def list_dispense_events_for_pharmacy(
        self,
        pharmacy_org_id: UUID,
        *,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[PharmacyDispenseRecordDTO], int]:
        """List pharmacy-recorded dispense events newest-first using initials only."""
        total_stmt = (
            select(func.count())
            .select_from(DispenseEvent)
            .where(DispenseEvent.pharmacy_org_id == pharmacy_org_id)
        )
        total = int(self._db.execute(total_stmt).scalar_one() or 0)

        stmt = (
            select(DispenseEvent, PrescriptionLine, Prescription)
            .join(PrescriptionLine, PrescriptionLine.id == DispenseEvent.prescription_line_id)
            .join(Prescription, Prescription.id == PrescriptionLine.prescription_id)
            .where(DispenseEvent.pharmacy_org_id == pharmacy_org_id)
            .order_by(DispenseEvent.dispensed_at.desc())
            .limit(limit)
            .offset(offset)
        )
        rows = self._db.execute(stmt).all()
        initials_cache: dict[UUID, str] = {}
        items: list[PharmacyDispenseRecordDTO] = []
        for ev, line, rx in rows:
            if rx.patient_id not in initials_cache:
                resolved = (
                    self._patient_core.get_patient_initials(rx.patient_id)
                    if self._patient_core is not None
                    else None
                )
                initials_cache[rx.patient_id] = resolved or "P."
            remaining = max(0, line.prescribed_quantity - line.dispensed_quantity_total)
            items.append(
                PharmacyDispenseRecordDTO(
                    dispense_id=ev.id,
                    prescription_id=rx.id,
                    dispensed_at=ev.dispensed_at,
                    drug_name=line.drug_name,
                    dose_text=line.dose_text,
                    quantity_dispensed=ev.dispensed_quantity,
                    remaining_quantity=remaining,
                    dispense_type=ev.dispense_type,
                    dispensed_by_user_id=ev.pharmacist_user_id,
                    patient_reference=initials_cache[rx.patient_id],
                )
            )
        return items, total

    def get_medication_patient_id(self, medication_id: UUID) -> UUID:
        """Return owning `patient_id` for a `MedicationStatement` or raise 404."""
        row = self._db.get(MedicationStatement, medication_id)
        if row is None:
            raise WaselCareError(
                status_code=404,
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message="Medication statement not found",
            )
        return row.patient_id

    def add_medication(
        self,
        patient_id: UUID,
        payload: MedicationStatementCreate,
        *,
        actor: ActorContext,
    ) -> MedicationStatementDTO:
        """Create a single `MedicationStatement` with optional multi-condition case links."""
        self._ensure_patient_exists(patient_id)

        is_clinician = actor.active_role == ActorRole.CLINICIAN
        verification = (
            VerificationStatus.CLINICIAN_VERIFIED
            if is_clinician
            else VerificationStatus.SELF_REPORTED
        )
        source_type = (
            ProvenanceSourceType.CLINICIAN_ENTRY
            if is_clinician
            else ProvenanceSourceType.PATIENT_INPUT
        )

        med = MedicationStatement(
            patient_id=patient_id,
            drug_name=payload.drug_name.strip(),
            drug_code=payload.drug_code,
            dose_text=payload.dose_text.strip(),
            route=payload.route,
            frequency=payload.frequency,
            status=payload.status,
            recorded_by_user_id=actor.user_id,
            recorded_by_role=actor.active_role.value,
            organization_id=actor.organization_id,
            source_type=source_type.value,
            verification_status=verification.value,
            data_category=DataCategory.MEDICATIONS.value,
            effective_at=payload.effective_at or utc_now(),
        )
        self._db.add(med)
        self._db.flush()

        for case_id in dict.fromkeys(payload.condition_case_ids):
            self._db.add(
                MedicationCaseLink(
                    medication_id=med.id,
                    condition_case_id=case_id,
                    indication_note=payload.indication_note,
                )
            )

        if med.status == "active":
            self._flag_potential_duplicate_if_needed(
                patient_id=patient_id,
                drug_name=med.drug_name,
                exclude_medication_id=med.id,
            )

        self._db.commit()
        refreshed = self._db.execute(
            select(MedicationStatement)
            .where(MedicationStatement.id == med.id)
            .options(selectinload(MedicationStatement.case_links))
            .execution_options(populate_existing=True)
        ).scalar_one()

        self._emit_audit(
            actor,
            patient_id=patient_id,
            action="medication.create",
            resource_type="medication_statement",
            resource_id=str(med.id),
        )
        return _to_medication_dto(refreshed)

    def link_medication_to_case(
        self,
        medication_id: UUID,
        payload: MedicationCaseLinkCreate,
        *,
        actor: ActorContext,
    ) -> MedicationStatementDTO:
        """Idempotently link an existing `MedicationStatement` to a condition case."""
        med = self._db.get(MedicationStatement, medication_id)
        if med is None:
            raise WaselCareError(
                status_code=404,
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message="Medication statement not found",
            )

        existing = self._db.execute(
            select(MedicationCaseLink).where(
                MedicationCaseLink.medication_id == medication_id,
                MedicationCaseLink.condition_case_id == payload.condition_case_id,
            )
        ).scalar_one_or_none()
        if existing is None:
            self._db.add(
                MedicationCaseLink(
                    medication_id=medication_id,
                    condition_case_id=payload.condition_case_id,
                    indication_note=payload.indication_note,
                )
            )
        elif payload.indication_note is not None:
            existing.indication_note = payload.indication_note

        self._db.commit()
        refreshed = self._db.execute(
            select(MedicationStatement)
            .where(MedicationStatement.id == medication_id)
            .options(selectinload(MedicationStatement.case_links))
            .execution_options(populate_existing=True)
        ).scalar_one()

        self._emit_audit(
            actor,
            patient_id=med.patient_id,
            action="medication.case_link",
            resource_type="medication_statement",
            resource_id=str(medication_id),
            metadata_json={"condition_case_id": str(payload.condition_case_id)},
        )
        return _to_medication_dto(refreshed)

    def list_prescriptions(self, patient_id: UUID) -> list[PrescriptionDTO]:
        """List prescriptions for a patient ordered newest-first."""
        stmt = (
            select(Prescription)
            .where(Prescription.patient_id == patient_id)
            .options(
                selectinload(Prescription.lines).selectinload(PrescriptionLine.dispense_events)
            )
            .order_by(Prescription.issued_at.desc())
        )
        rows = self._db.execute(stmt).scalars().all()
        return [_to_rx_dto(row) for row in rows]

    def create_signed_prescription(
        self,
        patient_id: UUID,
        payload: PrescriptionCreate,
        *,
        actor: ActorContext,
    ) -> PrescriptionCreatedDTO:
        """Issue a clinician-signed prescription and reconcile `MedicationStatement` rows."""
        if actor.active_role != ActorRole.CLINICIAN:
            raise WaselCareError(
                status_code=403,
                code=ErrorCode.ACCESS_DENIED_ROLE,
                message="Only an authorized clinician can issue and sign a prescription",
                details={"active_role": actor.active_role.value},
            )

        self._ensure_patient_exists(patient_id)

        verification_code = generate_opaque_token()
        code_hash = hash_opaque_token(verification_code, get_settings().token_hash_pepper)

        rx = Prescription(
            patient_id=patient_id,
            prescriber_user_id=actor.user_id,
            prescriber_name=payload.prescriber_name,
            organization_id=actor.organization_id,
            organization_name=payload.organization_name,
            encounter_id=payload.encounter_id,
            verification_code_hash=code_hash,
            valid_until=payload.valid_until,
            status=PrescriptionStatus.SIGNED.value,
            signature_ref=payload.signature_ref or f"sig:{actor.user_id}",
        )
        self._db.add(rx)
        self._db.flush()

        for line_in in payload.lines:
            line = PrescriptionLine(
                prescription_id=rx.id,
                drug_name=line_in.drug_name.strip(),
                drug_code=line_in.drug_code,
                dose_text=line_in.dose_text.strip(),
                route=line_in.route,
                frequency=line_in.frequency,
                prescribed_quantity=line_in.prescribed_quantity,
                dispensed_quantity_total=0,
                duration_text=line_in.duration_text,
                instructions=line_in.instructions,
            )
            self._db.add(line)
            self._db.flush()

            med = MedicationStatement(
                patient_id=patient_id,
                drug_name=line.drug_name,
                drug_code=line.drug_code,
                dose_text=line.dose_text,
                route=line.route,
                frequency=line.frequency,
                status="active",
                prescription_line_id=line.id,
                recorded_by_user_id=actor.user_id,
                recorded_by_role=actor.active_role.value,
                organization_id=actor.organization_id,
                source_type=ProvenanceSourceType.CLINICIAN_ENTRY.value,
                source_id=rx.id,
                verification_status=VerificationStatus.CLINICIAN_VERIFIED.value,
                data_category=DataCategory.MEDICATIONS.value,
                effective_at=rx.issued_at,
            )
            self._db.add(med)
            self._db.flush()

            for case_id in dict.fromkeys(line_in.condition_case_ids):
                self._db.add(
                    MedicationCaseLink(
                        medication_id=med.id,
                        condition_case_id=case_id,
                    )
                )

            self._flag_potential_duplicate_if_needed(
                patient_id=patient_id,
                drug_name=med.drug_name,
                exclude_medication_id=med.id,
            )

        self._db.commit()
        refreshed = self._db.execute(
            select(Prescription)
            .where(Prescription.id == rx.id)
            .options(
                selectinload(Prescription.lines).selectinload(PrescriptionLine.dispense_events)
            )
            .execution_options(populate_existing=True)
        ).scalar_one()

        self._emit_audit(
            actor,
            patient_id=patient_id,
            action="prescription.issue",
            resource_type="prescription",
            resource_id=str(rx.id),
            metadata_json={"line_count": len(refreshed.lines)},
        )
        self._emit_event(
            event_name="PrescriptionIssued",
            actor=actor,
            patient_id=patient_id,
            payload={
                "prescription_id": str(rx.id),
                "prescriber_user_id": str(actor.user_id),
                "organization_id": str(actor.organization_id) if actor.organization_id else None,
                "line_count": len(refreshed.lines),
            },
        )
        return PrescriptionCreatedDTO(
            prescription=_to_rx_dto(refreshed),
            verification_code=verification_code,
        )

    def _verify_pharmacist_and_rx(
        self,
        prescription_id: UUID,
        verification_code: str,
        *,
        actor: ActorContext,
    ) -> Prescription:
        if actor.active_role != ActorRole.PHARMACIST:
            raise WaselCareError(
                status_code=403,
                code=ErrorCode.ACCESS_DENIED_ROLE,
                message="Only an active pharmacist can verify or dispense prescriptions",
                details={"active_role": actor.active_role.value},
            )
        if actor.organization_id is None:
            raise WaselCareError(
                status_code=403,
                code=ErrorCode.ACCESS_DENIED_SCOPE,
                message="Pharmacist must select an active pharmacy organization",
            )
        if self._org_service is not None:
            has_membership = self._org_service.has_active_org_membership(
                actor.user_id,
                actor.organization_id,
                ActorRole.PHARMACIST,
            )
            org = self._org_service.get_organization(actor.organization_id)
            if not has_membership or org is None or org.org_type != OrganizationType.PHARMACY:
                raise WaselCareError(
                    status_code=403,
                    code=ErrorCode.ACCESS_DENIED_SCOPE,
                    message="Caller is not an active member of a pharmacy organization",
                )

        rx = self._db.execute(
            select(Prescription)
            .where(Prescription.id == prescription_id)
            .options(
                selectinload(Prescription.lines).selectinload(PrescriptionLine.dispense_events)
            )
        ).scalar_one_or_none()
        if rx is None:
            raise WaselCareError(
                status_code=404,
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message="Prescription not found",
            )

        expected_hash = rx.verification_code_hash
        provided_hash = hash_opaque_token(verification_code, get_settings().token_hash_pepper)
        if not hmac.compare_digest(expected_hash, provided_hash):
            self._emit_audit(
                actor,
                patient_id=rx.patient_id,
                action="pharmacy.prescription.verify",
                resource_type="prescription",
                resource_id=str(rx.id),
                outcome=AuditOutcome.DENIED,
                metadata_json={"reason": "invalid_verification_code"},
            )
            raise WaselCareError(
                status_code=403,
                code=ErrorCode.ACCESS_DENIED_SCOPE,
                message="Invalid prescription verification code",
            )

        if rx.status in {
            PrescriptionStatus.CANCELLED.value,
            PrescriptionStatus.EXPIRED.value,
        }:
            raise WaselCareError(
                status_code=400,
                code=ErrorCode.INVALID_STATE_TRANSITION,
                message=f"Prescription is {rx.status} and cannot be verified or dispensed",
            )
        if rx.valid_until is not None and ensure_utc(rx.valid_until) <= utc_now():
            raise WaselCareError(
                status_code=400,
                code=ErrorCode.INVALID_STATE_TRANSITION,
                message="Prescription has expired",
            )

        return rx

    def verify_prescription_for_pharmacy(
        self,
        prescription_id: UUID,
        verification_code: str,
        *,
        actor: ActorContext,
    ) -> PharmacyPrescriptionDTO:
        """Verify Rx code for active pharmacy org and return least-privilege DTO."""
        rx = self._verify_pharmacist_and_rx(prescription_id, verification_code, actor=actor)
        self._emit_audit(
            actor,
            patient_id=rx.patient_id,
            action="pharmacy.prescription.verify",
            resource_type="prescription",
            resource_id=str(rx.id),
        )

        initials = (
            self._patient_core.get_patient_initials(rx.patient_id)
            if self._patient_core is not None
            else None
        )
        severe_allergies = (
            self._patient_core.get_severe_allergy_substances(rx.patient_id)
            if self._patient_core is not None
            else []
        )

        return PharmacyPrescriptionDTO(
            prescription_id=rx.id,
            status=PrescriptionStatus(rx.status),
            issued_at=rx.issued_at,
            valid_until=rx.valid_until,
            prescriber_name=rx.prescriber_name,
            organization_name=rx.organization_name,
            patient_initials=initials,
            severe_drug_allergy_warnings=severe_allergies,
            lines=[
                PharmacyPrescriptionLineDTO(
                    id=line.id,
                    drug_name=line.drug_name,
                    drug_code=line.drug_code,
                    dose_text=line.dose_text,
                    route=line.route,
                    frequency=line.frequency,
                    prescribed_quantity=line.prescribed_quantity,
                    dispensed_quantity_total=line.dispensed_quantity_total,
                    remaining_quantity=max(
                        0, line.prescribed_quantity - line.dispensed_quantity_total
                    ),
                    duration_text=line.duration_text,
                    instructions=line.instructions,
                )
                for line in rx.lines
            ],
        )

    def record_dispense_event(
        self,
        prescription_id: UUID,
        payload: DispenseEventCreate,
        *,
        actor: ActorContext,
    ) -> DispenseEventDTO:
        """Record partial/full dispense event with quantity and idempotency validation."""
        rx = self._verify_pharmacist_and_rx(
            prescription_id,
            payload.verification_code,
            actor=actor,
        )

        # Two pharmacies can dispense the same prescription at once: take the row locks first, then
        # read the quantities again, so the check below never uses a stale total.
        self._db.execute(
            select(PrescriptionLine)
            .where(PrescriptionLine.prescription_id == rx.id)
            .order_by(PrescriptionLine.id)
            .with_for_update()
            .execution_options(populate_existing=True)
        ).scalars().all()

        if payload.idempotency_key is not None:
            dup = self._db.execute(
                select(DispenseEvent).where(
                    DispenseEvent.idempotency_key == payload.idempotency_key
                )
            ).scalar_one_or_none()
            if dup is not None:
                raise WaselCareError(
                    status_code=409,
                    code=ErrorCode.DUPLICATE_RESOURCE,
                    message="Duplicate dispense event idempotency key",
                )

        target_line = next(
            (line for line in rx.lines if line.id == payload.prescription_line_id),
            None,
        )
        if target_line is None:
            raise WaselCareError(
                status_code=404,
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message="Prescription line not found on this prescription",
            )

        new_total = target_line.dispensed_quantity_total + payload.dispensed_quantity
        if new_total > target_line.prescribed_quantity:
            raise WaselCareError(
                status_code=400,
                code=ErrorCode.VALIDATION_ERROR,
                message=(
                    f"Cannot dispense {payload.dispensed_quantity}; only "
                    f"{target_line.prescribed_quantity - target_line.dispensed_quantity_total} "
                    "remaining"
                ),
            )

        dispense_type = "full" if new_total == target_line.prescribed_quantity else "partial"
        assert actor.organization_id is not None  # verified in _verify_pharmacist_and_rx

        ev = DispenseEvent(
            prescription_line_id=target_line.id,
            pharmacy_org_id=actor.organization_id,
            pharmacist_user_id=actor.user_id,
            dispensed_quantity=payload.dispensed_quantity,
            dispense_type=dispense_type,
            idempotency_key=payload.idempotency_key,
            notes=payload.notes,
        )
        self._db.add(ev)
        target_line.dispensed_quantity_total = new_total

        all_dispensed = all(
            line.dispensed_quantity_total >= line.prescribed_quantity for line in rx.lines
        )
        rx.status = (
            PrescriptionStatus.DISPENSED.value
            if all_dispensed
            else PrescriptionStatus.PARTIALLY_DISPENSED.value
        )
        rx.updated_at = utc_now()

        self._db.commit()
        self._db.refresh(ev)

        self._emit_audit(
            actor,
            patient_id=rx.patient_id,
            action="prescription.dispense",
            resource_type="dispense_event",
            resource_id=str(ev.id),
            metadata_json={
                "prescription_id": str(rx.id),
                "dispense_type": dispense_type,
                "dispensed_quantity": payload.dispensed_quantity,
            },
        )
        self._emit_event(
            event_name="MedicationDispensed",
            actor=actor,
            patient_id=rx.patient_id,
            payload={
                "prescription_id": str(rx.id),
                "dispense_id": str(ev.id),
                "pharmacy_org_id": str(actor.organization_id),
                "dispense_type": dispense_type,
            },
        )
        return _to_dispense_dto(ev)

    def promote_confirmed_fact_medication(
        self,
        *,
        fact_id: UUID,
        patient_id: UUID,
        effective_value_json: dict[str, Any],
        verification_status: VerificationStatus,
        reviewer_user_id: UUID,
        reviewer_role: ActorRole,
        organization_id: UUID | None,
        source_reference: dict[str, Any] | None,
    ) -> bool:
        """Idempotently promote a confirmed document medication fact into `MedicationStatement`."""
        existing = self._db.execute(
            select(MedicationStatement).where(
                MedicationStatement.patient_id == patient_id,
                MedicationStatement.source_type == ProvenanceSourceType.DOCUMENT_EXTRACTION.value,
                MedicationStatement.source_id == fact_id,
            )
        ).scalar_one_or_none()
        if existing is not None:
            return False

        drug_name = str(
            effective_value_json.get("drug_name")
            or effective_value_json.get("medication")
            or effective_value_json.get("medication_name")
            or effective_value_json.get("drug")
            or effective_value_json.get("medicine")
            or effective_value_json.get("name")
            or effective_value_json.get("label")
            or effective_value_json.get("value")
            or (source_reference.get("text_span") if isinstance(source_reference, dict) else None)
            or "Unknown medication"
        )
        dose_text = str(
            effective_value_json.get("dose_text")
            or effective_value_json.get("dose")
            or effective_value_json.get("dosage")
            or effective_value_json.get("strength")
            or effective_value_json.get("regimen")
            or "Unspecified dose"
        )
        med = MedicationStatement(
            patient_id=patient_id,
            drug_name=drug_name,
            drug_code=effective_value_json.get("drug_code"),
            dose_text=dose_text,
            route=effective_value_json.get("route"),
            frequency=effective_value_json.get("frequency"),
            status="active",
            recorded_by_user_id=reviewer_user_id,
            recorded_by_role=reviewer_role.value,
            organization_id=organization_id,
            source_type=ProvenanceSourceType.DOCUMENT_EXTRACTION.value,
            source_id=fact_id,
            source_reference_json=source_reference,
            verification_status=verification_status.value,
            data_category=DataCategory.MEDICATIONS.value,
            effective_at=utc_now(),
        )
        self._db.add(med)
        self._db.flush()
        self._flag_potential_duplicate_if_needed(
            patient_id=patient_id,
            drug_name=med.drug_name,
            exclude_medication_id=med.id,
        )
        self._db.commit()
        return True
