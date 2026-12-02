"""Non-diagnostic coordination & medication inconsistency flag detector."""

from collections import defaultdict
from uuid import UUID

from app.ai.adapters.interfaces import (
    CareTaskSummaryDTO,
    CoordinationServiceProtocol,
    MedicationItemDTO,
    MedicationServiceProtocol,
)
from app.ai.rag.retriever import PermissionFilteredRetriever
from app.ai.schemas import CitationDTO, CoordinationFlagDTO
from app.shared.enums import CareTaskStatus, DataCategory
from app.shared.ids import new_uuid
from app.shared.schemas import ActorContext
from app.shared.time import ensure_utc, utc_now


def detect_coordination_flags_for_patient(
    *,
    patient_id: UUID,
    actor: ActorContext,
    allowed_categories: set[DataCategory],
    coordination_service: CoordinationServiceProtocol,
    medication_service: MedicationServiceProtocol,
    retriever: PermissionFilteredRetriever,
) -> tuple[list[CoordinationFlagDTO], list[CitationDTO]]:
    """Detect overdue/unknown follow-ups & potential medication duplicates safely."""
    flags: list[CoordinationFlagDTO] = []
    citations: list[CitationDTO] = []
    now = utc_now()

    if DataCategory.CARE_TASKS in allowed_categories:
        tasks: list[CareTaskSummaryDTO] = coordination_service.list_open_tasks(
            patient_id,
            allowed_categories=allowed_categories,
            actor=actor,
        )
        for task in tasks:
            is_overdue = task.due_at is not None and ensure_utc(task.due_at) < now
            if task.status == CareTaskStatus.STATUS_UNKNOWN or is_overdue:
                flags.append(
                    CoordinationFlagDTO(
                        flag_id=new_uuid(),
                        flag_type=(
                            "status_unknown"
                            if task.status == CareTaskStatus.STATUS_UNKNOWN
                            else "missing_followup"
                        ),
                        severity="attention",
                        title=f"Follow-up pending verification: {task.title}",
                        description=(
                            f"Task '{task.title}' has status '{task.status.value}'. "
                            "Follow-up status is unknown or pending confirmation—never assumed "
                            "to be patient non-compliance."
                        ),
                        status_label="Follow-up status unknown / pending human review",
                        data_category=DataCategory.CARE_TASKS,
                        citations=[],
                        requires_human_review=True,
                    )
                )

    if DataCategory.MEDICATIONS in allowed_categories:
        meds: list[MedicationItemDTO] = medication_service.list_medications(
            patient_id,
            allowed_categories=allowed_categories,
            actor=actor,
        )
        by_drug: dict[str, list[MedicationItemDTO]] = defaultdict(list)
        for med in meds:
            if med.status == "active":
                by_drug[med.drug_name.strip().lower()].append(med)

        for drug_key, group in by_drug.items():
            distinct_doses = {(m.dose_text or "").strip().lower() for m in group}
            if len(group) > 1 or len(distinct_doses) > 1:
                med_citations: list[CitationDTO] = []
                for m in group:
                    if m.source_document_id:
                        cit = CitationDTO(
                            document_id=m.source_document_id,
                            page_number=1,
                            section="Medications",
                            text_span=f"{m.drug_name} {m.dose_text or ''}".strip(),
                            source_id=m.medication_id,
                            data_category=DataCategory.MEDICATIONS,
                        )
                        med_citations.append(cit)
                        citations.append(cit)
                flags.append(
                    CoordinationFlagDTO(
                        flag_id=new_uuid(),
                        flag_type="medication_inconsistency",
                        severity="attention",
                        title=f"Potential duplicate or dose discrepancy: {drug_key.title()}",
                        description=(
                            f"Multiple active entries found for {drug_key.title()} across "
                            "records ("
                            f"{', '.join(sorted(d or 'unspecified' for d in distinct_doses))}). "
                            "Flagged for clinician/pharmacist reconciliation only."
                        ),
                        status_label="Medication reconciliation pending clinician review",
                        data_category=DataCategory.MEDICATIONS,
                        citations=med_citations,
                        requires_human_review=True,
                    )
                )

    return flags, citations
