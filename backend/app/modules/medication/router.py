"""FastAPI routes for `medication` statements, prescriptions, and pharmacy dispensing."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.core.dependencies import get_actor_context
from app.modules.medication.dependencies import (
    get_medication_policy_engine,
    get_medication_service,
)
from app.modules.medication.schemas import (
    DispenseEventCreate,
    DispenseEventDTO,
    MedicationCaseLinkCreate,
    MedicationStatementCreate,
    MedicationStatementDTO,
    PharmacyPrescriptionDTO,
    PharmacyVerifyRequest,
    PrescriptionCreate,
    PrescriptionCreatedDTO,
    PrescriptionDTO,
)
from app.modules.medication.service import MedicationService
from app.security.interfaces import PolicyEngineProtocol
from app.shared.enums import DataCategory
from app.shared.schemas import ActorContext

router = APIRouter(tags=["medication"])


@router.get("/patients/{patient_id}/medications", response_model=list[MedicationStatementDTO])
def list_patient_medications(
    patient_id: UUID,
    status: str | None = Query(default=None),
    actor: ActorContext = Depends(get_actor_context),
    policy: PolicyEngineProtocol = Depends(get_medication_policy_engine),
    service: MedicationService = Depends(get_medication_service),
) -> list[MedicationStatementDTO]:
    policy.authorize(
        actor,
        patient_id=patient_id,
        action="medications.read",
        categories={DataCategory.MEDICATIONS},
        resource_type="medication_statement",
    )
    return service.list_medications(patient_id, status=status)


@router.post(
    "/patients/{patient_id}/medications",
    response_model=MedicationStatementDTO,
    status_code=201,
)
def add_patient_medication(
    patient_id: UUID,
    payload: MedicationStatementCreate,
    actor: ActorContext = Depends(get_actor_context),
    policy: PolicyEngineProtocol = Depends(get_medication_policy_engine),
    service: MedicationService = Depends(get_medication_service),
) -> MedicationStatementDTO:
    policy.authorize(
        actor,
        patient_id=patient_id,
        action="medications.write",
        categories={DataCategory.MEDICATIONS},
        resource_type="medication_statement",
    )
    return service.add_medication(patient_id, payload, actor=actor)


@router.post(
    "/medications/{medication_id}/case-links",
    response_model=MedicationStatementDTO,
)
def link_medication_to_case(
    medication_id: UUID,
    payload: MedicationCaseLinkCreate,
    actor: ActorContext = Depends(get_actor_context),
    policy: PolicyEngineProtocol = Depends(get_medication_policy_engine),
    service: MedicationService = Depends(get_medication_service),
) -> MedicationStatementDTO:
    patient_id = service.get_medication_patient_id(medication_id)
    policy.authorize(
        actor,
        patient_id=patient_id,
        action="medications.write",
        categories={DataCategory.MEDICATIONS},
        resource_type="medication_statement",
        resource_id=str(medication_id),
    )
    return service.link_medication_to_case(medication_id, payload, actor=actor)


@router.get("/patients/{patient_id}/prescriptions", response_model=list[PrescriptionDTO])
def list_patient_prescriptions(
    patient_id: UUID,
    actor: ActorContext = Depends(get_actor_context),
    policy: PolicyEngineProtocol = Depends(get_medication_policy_engine),
    service: MedicationService = Depends(get_medication_service),
) -> list[PrescriptionDTO]:
    policy.authorize(
        actor,
        patient_id=patient_id,
        action="prescriptions.read",
        categories={DataCategory.PRESCRIPTIONS},
        resource_type="prescription",
    )
    return service.list_prescriptions(patient_id)


@router.post(
    "/patients/{patient_id}/prescriptions",
    response_model=PrescriptionCreatedDTO,
    status_code=201,
)
def create_patient_prescription(
    patient_id: UUID,
    payload: PrescriptionCreate,
    actor: ActorContext = Depends(get_actor_context),
    policy: PolicyEngineProtocol = Depends(get_medication_policy_engine),
    service: MedicationService = Depends(get_medication_service),
) -> PrescriptionCreatedDTO:
    policy.authorize(
        actor,
        patient_id=patient_id,
        action="prescriptions.write",
        categories={DataCategory.PRESCRIPTIONS},
        resource_type="prescription",
    )
    return service.create_signed_prescription(patient_id, payload, actor=actor)


@router.post("/pharmacy/prescriptions/verify", response_model=PharmacyPrescriptionDTO)
def verify_prescription_for_pharmacy(
    payload: PharmacyVerifyRequest,
    actor: ActorContext = Depends(get_actor_context),
    service: MedicationService = Depends(get_medication_service),
) -> PharmacyPrescriptionDTO:
    return service.verify_prescription_for_pharmacy(
        payload.prescription_id,
        payload.verification_code,
        actor=actor,
    )


@router.post(
    "/prescriptions/{prescription_id}/dispense-events",
    response_model=DispenseEventDTO,
    status_code=201,
)
def record_dispense_event(
    prescription_id: UUID,
    payload: DispenseEventCreate,
    actor: ActorContext = Depends(get_actor_context),
    service: MedicationService = Depends(get_medication_service),
) -> DispenseEventDTO:
    return service.record_dispense_event(prescription_id, payload, actor=actor)
