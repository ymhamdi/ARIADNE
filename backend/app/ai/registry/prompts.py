"""Versioned prompt templates & DB registry (`docs/ai/model-registry.md`)."""

import hashlib
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.models import PromptVersion

COMMON_SYSTEM_GUARDRAILS = (
    "You are WaselCare's grounded clinical coordination assistant. "
    "STRICT SAFETY RULES: "
    "(1) NEVER diagnose conditions, interpret imaging definitively, or prescribe/alter "
    "medication, insulin, or chemotherapy dosages. "
    "(2) Base EVERY factual statement exclusively on the provided permitted records and cite "
    "exact document_id and page_number values. "
    "(3) If evidence is absent or conflicting, state 'Not found in permitted records' or "
    "'Follow-up status unknown / pending human review'."
)


@dataclass(frozen=True)
class PromptTemplateSpec:
    capability_name: str
    version: str
    system_guardrails: str
    instruction_template: str
    output_schema_ref: str

    @property
    def template_hash(self) -> str:
        raw = (
            f"{self.capability_name}|{self.version}|{self.system_guardrails}|"
            f"{self.instruction_template}|{self.output_schema_ref}"
        )
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()


PROMPT_TEMPLATES: dict[str, PromptTemplateSpec] = {
    "doc_extract": PromptTemplateSpec(
        capability_name="doc_extract",
        version="v1.0.0",
        system_guardrails=COMMON_SYSTEM_GUARDRAILS,
        instruction_template=(
            "Extract candidate allergies, medications, conditions, observations, and follow-up "
            "tasks strictly from the provided document pages with verbatim text_span "
            "and page_number."
        ),
        output_schema_ref="DocumentExtractionOutput",
    ),
    "patient_qa": PromptTemplateSpec(
        capability_name="patient_qa",
        version="v1.1.0",
        system_guardrails=COMMON_SYSTEM_GUARDRAILS,
        instruction_template=(
            "Answer the user question using only the permitted document chunks and the permitted "
            "structured records (allergies, general conditions, observations, medications, open "
            "care tasks, and active oncology/diabetes condition summaries). Cite documents where "
            "available, preserve verification_status, or state insufficiency explicitly."
        ),
        output_schema_ref="CitedQAResponseDTO",
    ),
    "plain_explain": PromptTemplateSpec(
        capability_name="plain_explain",
        version="v1.0.0",
        system_guardrails=COMMON_SYSTEM_GUARDRAILS,
        instruction_template=(
            "Translate the permitted clinical note or excerpt into accessible, calm plain language "
            "and suggest questions for the patient's next visit without adding medical advice."
        ),
        output_schema_ref="AIExplanationDTO",
    ),
    "consult_prep": PromptTemplateSpec(
        capability_name="consult_prep",
        version="v1.0.0",
        system_guardrails=COMMON_SYSTEM_GUARDRAILS,
        instruction_template=(
            "Compile a pre-visit consultation preparation draft summarizing permitted conditions, "
            "medications, allergies, and pending follow-ups with explicit citations."
        ),
        output_schema_ref="AIGenerationDTO",
    ),
    "handover_draft": PromptTemplateSpec(
        capability_name="handover_draft",
        version="v1.0.0",
        system_guardrails=COMMON_SYSTEM_GUARDRAILS,
        instruction_template=(
            "Create a structured clinician handover draft labeled as DRAFT requiring human review, "
            "preserving condition isolation and flagging unknown follow-up statuses."
        ),
        output_schema_ref="AIGenerationDTO",
    ),
    "coord_flags": PromptTemplateSpec(
        capability_name="coord_flags",
        version="v1.0.0",
        system_guardrails=COMMON_SYSTEM_GUARDRAILS,
        instruction_template=(
            "Surface non-diagnostic coordination alerts (overdue/unknown-status follow-ups and "
            "potential medication inconsistencies) for human clinician/pharmacist review."
        ),
        output_schema_ref="CoordinationFlagsResponseDTO",
    ),
}


class PromptRegistryService:
    """Resolves active prompt templates and records active PromptVersion rows."""

    def __init__(self, db: Session | None = None) -> None:
        self._db = db

    def get_active_prompt(self, capability_name: str) -> PromptTemplateSpec:
        if capability_name not in PROMPT_TEMPLATES:
            raise KeyError(f"Unknown AI capability '{capability_name}'.")
        spec = PROMPT_TEMPLATES[capability_name]
        if self._db is not None:
            self._ensure_registered(spec)
        return spec

    def _ensure_registered(self, spec: PromptTemplateSpec) -> PromptVersion:
        assert self._db is not None
        stmt = select(PromptVersion).where(
            PromptVersion.capability_name == spec.capability_name,
            PromptVersion.version_tag == spec.version,
        )
        existing = self._db.execute(stmt).scalar_one_or_none()
        if existing is not None:
            return existing
        row = PromptVersion(
            capability_name=spec.capability_name,
            version_tag=spec.version,
            template_hash=spec.template_hash,
            is_active=True,
        )
        self._db.add(row)
        self._db.flush()
        return row
