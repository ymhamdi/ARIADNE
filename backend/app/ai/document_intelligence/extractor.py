"""Schema-constrained clinical fact extractor with strict page/text_span provenance."""

import re
from typing import Any
from uuid import UUID

from pydantic import ValidationError

from app.ai.document_intelligence.classifier import classify_document
from app.ai.gateway.interfaces import ModelGatewayProtocol
from app.ai.registry.prompts import PROMPT_TEMPLATES
from app.ai.schemas import (
    DocumentExtractionOutput,
    ExtractedFactCandidate,
    ParsedDocumentPage,
)
from app.core.logging import get_logger
from app.shared.enums import DataCategory, DocumentType, VerificationStatus
from app.shared.errors import WaselCareError

logger = get_logger(__name__)

_ALLERGY_RE = re.compile(
    r"(?:Allerg(?:y|ies)|Allergie(?:s)?)\s*[:\-]\s*(.+)",
    re.IGNORECASE,
)
_MEDICATION_LINE_RE = re.compile(
    r"^(?:[-•*]\s*)?"
    r"([A-Za-zÀ-ÿ][A-Za-z0-9À-ÿ\- ]{1,40}?)\s+"
    r"(\d+(?:[.,]\d+)?\s*(?:mg|g|mcg|ui|iu|units|ml))\b(.*)$",
    re.IGNORECASE,
)
_FOLLOWUP_RE = re.compile(
    r"(?:Follow[\-\s]?up|Suivi|Contr[ôo]le|Rendez-vous|Revoir)\s*[:\-]?\s*(.+)",
    re.IGNORECASE,
)
_OBS_HBA1C_RE = re.compile(
    r"(HbA1c)\s*[:=]?\s*(\d+(?:[.,]\d+)?)\s*%",
    re.IGNORECASE,
)
_OBS_GLUCOSE_RE = re.compile(
    r"(?:Fasting\s+Glucose|Glyc[ée]mie\s+[àa]\s+jeun|Glucose)\s*[:=]?\s*"
    r"(\d+(?:[.,]\d+)?)\s*(mg/dL|mmol/L)",
    re.IGNORECASE,
)
_DIAGNOSIS_RE = re.compile(
    r"(?:Diagnosis|Diagnostic|Condition|Ant[ée]c[ée]dents?)\s*[:\-]\s*(.+)",
    re.IGNORECASE,
)

_DEFAULT_CATEGORY_FOR_FACT: dict[str, DataCategory] = {
    "allergy": DataCategory.ALLERGIES,
    "medication": DataCategory.MEDICATIONS,
    "condition": DataCategory.GENERAL_CONDITIONS,
    "observation": DataCategory.OBSERVATIONS,
    "follow_up": DataCategory.CARE_TASKS,
}

_DEFAULT_FIELD_PATH: dict[str, str] = {
    "allergy": "allergies[].substance",
    "medication": "medications[]",
    "condition": "conditions[].label",
    "observation": "observations[]",
    "follow_up": "follow_ups[].instruction",
}


def _infer_section(line: str, current_section: str | None) -> str | None:
    lower = line.strip().lower().rstrip(":")
    headings = (
        "allergies",
        "discharge medications",
        "traitement de sortie",
        "medications",
        "follow-up",
        "suivi",
        "diagnosis",
        "diagnostic",
        "laboratory results",
        "résultats de laboratoire",
    )
    for h in headings:
        if lower.startswith(h) and len(lower) <= 45:
            return line.strip().rstrip(":")
    return current_section


def _normalize_ws(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _is_span_grounded(text_span: str, page_text: str) -> bool:
    span = text_span.strip()
    if not span:
        return False
    return span in page_text or _normalize_ws(span) in _normalize_ws(page_text)


def _normalize_extracted_value(
    fact_cat: str,
    raw_val: Any,
    span: str,
) -> dict[str, Any]:
    """Normalize LLM-returned extracted_value dicts to canonical downstream promotion keys."""
    val: dict[str, Any] = dict(raw_val) if isinstance(raw_val, dict) else {"value": raw_val}

    if fact_cat == "allergy":
        substance = (
            val.get("substance")
            or val.get("allergen")
            or val.get("name")
            or val.get("medication")
            or val.get("label")
            or val.get("value")
        )
        if substance:
            val["substance"] = str(substance).strip()
        return val

    if fact_cat == "condition":
        label = (
            val.get("label")
            or val.get("condition")
            or val.get("diagnosis")
            or val.get("name")
            or val.get("value")
        )
        if label:
            val["label"] = str(label).strip()
        return val

    if fact_cat == "medication":
        drug_name = (
            val.get("drug_name")
            or val.get("medication")
            or val.get("medication_name")
            or val.get("drug")
            or val.get("medicine")
            or val.get("name")
            or val.get("label")
            or val.get("value")
            or span
        )
        if drug_name:
            val["drug_name"] = str(drug_name).strip()
        dose_text = (
            val.get("dose_text")
            or val.get("dose")
            or val.get("dosage")
            or val.get("strength")
            or val.get("regimen")
        )
        if dose_text:
            val["dose_text"] = str(dose_text).strip()
        return val

    if fact_cat == "follow_up":
        instruction = (
            val.get("instruction")
            or val.get("task")
            or val.get("follow_up")
            or val.get("description")
            or val.get("action")
            or val.get("label")
            or val.get("value")
            or span
        )
        if instruction:
            val["instruction"] = str(instruction).strip()
        return val

    if fact_cat == "observation":
        label = val.get("label") or val.get("name") or val.get("test") or val.get("code")
        if label:
            val["label"] = str(label).strip()
        if not val.get("code") and val.get("label"):
            slug = re.sub(r"[^a-z0-9]+", "_", str(val["label"]).lower()).strip("_")
            val["code"] = slug or "observation"
        if val.get("value_numeric") is None and isinstance(val.get("value"), int | float):
            val["value_numeric"] = float(val["value"])
        elif val.get("value_numeric") is None and isinstance(val.get("value"), str):
            try:
                val["value_numeric"] = float(val["value"].replace(",", "."))
            except ValueError:
                val.setdefault("value_text", val["value"])
        return val

    return val


def _extract_with_llm_fallback(
    *,
    gateway: ModelGatewayProtocol,
    pages: list[ParsedDocumentPage],
    default_data_category: DataCategory,
) -> list[ExtractedFactCandidate]:
    """Ask ModelGateway for structured facts and strictly verify page/span provenance."""
    spec = PROMPT_TEMPLATES["doc_extract"]
    page_text_map = {p.page_number: p.text for p in pages}
    user_prompt = (
        f"{spec.instruction_template}\n"
        "Return JSON: {\"facts\": [{\"fact_category\": "
        "\"allergy|medication|condition|observation|follow_up\", "
        "\"field_path\": string, \"extracted_value\": object, \"confidence\": number, "
        "\"page_number\": int, \"section_label\": string|null, "
        "\"text_span\": \"exact verbatim quote from that page\"}]}.\n"
        "Use these EXACT keys inside extracted_value for each fact_category:\n"
        "- allergy: {\"substance\": string, \"reaction\": string|null, "
        "\"severity\": \"mild\"|\"moderate\"|\"severe\"|null} "
        "(leave severity null if not explicitly stated)\n"
        "- medication: {\"drug_name\": string, \"dose_text\": string, "
        "\"route\": string|null, \"frequency\": string|null}\n"
        "- condition: {\"label\": string, \"icd_or_code\": string|null, "
        "\"clinical_status\": \"active\"|\"resolved\"}\n"
        "- observation: {\"code\": string, \"label\": string, "
        "\"value_numeric\": number|null, \"value_text\": string|null, \"unit\": string|null}\n"
        "- follow_up: {\"instruction\": string}\n"
        "If nothing is clearly stated, return {\"facts\": []}."
    )
    try:
        res = gateway.generate_structured(
            capability_name="doc_extract",
            system_prompt=spec.system_guardrails,
            user_prompt=user_prompt,
            permitted_context={
                "pages": [
                    {"page_number": p.page_number, "text": p.text}
                    for p in pages
                    if p.text.strip()
                ]
            },
            output_schema_name=spec.output_schema_ref,
        )
    except (WaselCareError, ValueError, KeyError) as exc:
        logger.warning("LLM document extraction fallback failed cleanly: %s", exc)
        return []

    raw_facts = res.content.get("facts", [])
    if not isinstance(raw_facts, list):
        return []

    verified: list[ExtractedFactCandidate] = []
    for item in raw_facts:
        if not isinstance(item, dict):
            continue
        fact_cat = str(item.get("fact_category", "")).strip()
        if fact_cat not in _DEFAULT_CATEGORY_FOR_FACT:
            continue
        try:
            page_no = int(item.get("page_number", 0))
        except (TypeError, ValueError):
            continue
        page_text = page_text_map.get(page_no, "")
        span = str(item.get("text_span", "")).strip()[:1000]
        if not page_text or not _is_span_grounded(span, page_text):
            # Reject any candidate whose text_span cannot be verified verbatim on that page
            continue

        data_cat = _DEFAULT_CATEGORY_FOR_FACT[fact_cat]
        if fact_cat == "observation" and default_data_category == DataCategory.DIABETES:
            data_cat = DataCategory.DIABETES

        raw_val = item.get("extracted_value")
        extracted_value = _normalize_extracted_value(fact_cat, raw_val, span)
        try:
            confidence = float(item.get("confidence", 0.78))
        except (TypeError, ValueError):
            confidence = 0.78
        confidence = max(0.0, min(1.0, confidence))

        try:
            verified.append(
                ExtractedFactCandidate(
                    fact_category=fact_cat,  # type: ignore[arg-type]
                    field_path=str(item.get("field_path") or _DEFAULT_FIELD_PATH[fact_cat]),
                    extracted_value=extracted_value,
                    confidence=confidence,
                    page_number=page_no,
                    section_label=item.get("section_label"),
                    text_span=span,
                    data_category=data_cat,
                    verification_status=VerificationStatus.AI_EXTRACTED,
                )
            )
        except ValidationError:
            continue
    return verified


def extract_facts_from_pages(
    *,
    document_id: UUID,
    pages: list[ParsedDocumentPage],
    document_type_hint: DocumentType | None = None,
    default_data_category: DataCategory = DataCategory.DOCUMENTS,
    gateway: ModelGatewayProtocol | None = None,
) -> DocumentExtractionOutput:
    """Extract schema-constrained candidate facts grounded in exact page_number & text_span."""
    classification = classify_document(pages, hint=document_type_hint)
    total_chars = sum(p.char_count for p in pages)
    if total_chars < 20:
        return DocumentExtractionOutput(
            document_id=document_id,
            document_type=classification.document_type,
            classification_confidence=classification.confidence,
            facts=[],
            needs_manual_review=True,
            manual_review_reason=(
                "Document contains insufficient digital or OCR text "
                "for reliable automated extraction."
            ),
        )

    facts: list[ExtractedFactCandidate] = []
    seen_keys: set[tuple[str, int, str]] = set()

    # When a live LLM gateway (e.g., Gemini) is configured, use LLM extraction directly.
    if gateway is not None and gateway.provider_name != "mock":
        llm_facts = _extract_with_llm_fallback(
            gateway=gateway,
            pages=pages,
            default_data_category=default_data_category,
        )
        for cand in llm_facts:
            key = (cand.fact_category, cand.page_number, _normalize_ws(cand.text_span))
            if key not in seen_keys:
                seen_keys.add(key)
                facts.append(cand)
    else:
        for page in pages:
            current_section: str | None = None
            for raw_line in page.text.splitlines():
                line = raw_line.strip()
                if not line:
                    continue
                current_section = _infer_section(line, current_section)

                # 1. Allergies
                allergy_m = _ALLERGY_RE.search(line)
                if allergy_m:
                    substance_raw = allergy_m.group(1).strip()
                    if substance_raw.lower() not in {"none", "aucune", "nkda", "unknown"}:
                        span = line[:300]
                        if _is_span_grounded(span, page.text):
                            key = ("allergy", page.page_number, _normalize_ws(span))
                            if key not in seen_keys:
                                seen_keys.add(key)
                                facts.append(
                                    ExtractedFactCandidate(
                                        fact_category="allergy",
                                        field_path="allergies[].substance",
                                        extracted_value={"substance": substance_raw},
                                        confidence=0.88,
                                        page_number=page.page_number,
                                        section_label=current_section or "Allergies",
                                        text_span=span,
                                        data_category=DataCategory.ALLERGIES,
                                        verification_status=VerificationStatus.AI_EXTRACTED,
                                    )
                                )
                    continue

                # 2. Lab observations (HbA1c / Glucose)
                hba1c_m = _OBS_HBA1C_RE.search(line)
                if hba1c_m:
                    span = line[:300]
                    if _is_span_grounded(span, page.text):
                        val = float(hba1c_m.group(2).replace(",", "."))
                        key = ("observation", page.page_number, _normalize_ws(span))
                        if key not in seen_keys:
                            seen_keys.add(key)
                            facts.append(
                                ExtractedFactCandidate(
                                    fact_category="observation",
                                    field_path="observations[].hba1c_percent",
                                    extracted_value={
                                        "label": "HbA1c",
                                        "value_numeric": val,
                                        "unit": "%",
                                    },
                                    confidence=0.92,
                                    page_number=page.page_number,
                                    section_label=current_section or "Laboratory Results",
                                    text_span=span,
                                    data_category=DataCategory.DIABETES
                                    if default_data_category == DataCategory.DIABETES
                                    else DataCategory.OBSERVATIONS,
                                    verification_status=VerificationStatus.AI_EXTRACTED,
                                )
                            )

                gluc_m = _OBS_GLUCOSE_RE.search(line)
                if gluc_m:
                    span = line[:300]
                    if _is_span_grounded(span, page.text):
                        val = float(gluc_m.group(1).replace(",", "."))
                        unit = gluc_m.group(2)
                        key = ("observation", page.page_number, _normalize_ws(span))
                        if key not in seen_keys:
                            seen_keys.add(key)
                            facts.append(
                                ExtractedFactCandidate(
                                    fact_category="observation",
                                    field_path="observations[].fasting_glucose",
                                    extracted_value={
                                        "label": "Fasting Glucose",
                                        "value_numeric": val,
                                        "unit": unit,
                                    },
                                    confidence=0.9,
                                    page_number=page.page_number,
                                    section_label=current_section or "Laboratory Results",
                                    text_span=span,
                                    data_category=DataCategory.OBSERVATIONS,
                                    verification_status=VerificationStatus.AI_EXTRACTED,
                                )
                            )

                # 3. Medications
                med_m = _MEDICATION_LINE_RE.match(line)
                if med_m and not line.lower().startswith(("hba1c", "glucose", "glyc")):
                    drug_name = med_m.group(1).strip()
                    dose = med_m.group(2).strip()
                    freq = med_m.group(3).strip(" ,;-")
                    span = line[:300]
                    if _is_span_grounded(span, page.text):
                        key = ("medication", page.page_number, _normalize_ws(span))
                        if key not in seen_keys:
                            seen_keys.add(key)
                            facts.append(
                                ExtractedFactCandidate(
                                    fact_category="medication",
                                    field_path="medications[]",
                                    extracted_value={
                                        "drug_name": drug_name,
                                        "dose_text": dose,
                                        "frequency": freq or None,
                                    },
                                    confidence=0.87,
                                    page_number=page.page_number,
                                    section_label=current_section or "Medications",
                                    text_span=span,
                                    data_category=DataCategory.MEDICATIONS,
                                    verification_status=VerificationStatus.AI_EXTRACTED,
                                )
                            )
                    continue

                # 4. Conditions / Diagnoses
                diag_m = _DIAGNOSIS_RE.search(line)
                if diag_m:
                    label = diag_m.group(1).strip()
                    span = line[:300]
                    if label and _is_span_grounded(span, page.text):
                        key = ("condition", page.page_number, _normalize_ws(span))
                        if key not in seen_keys:
                            seen_keys.add(key)
                            facts.append(
                                ExtractedFactCandidate(
                                    fact_category="condition",
                                    field_path="conditions[].label",
                                    extracted_value={"label": label},
                                    confidence=0.84,
                                    page_number=page.page_number,
                                    section_label=current_section or "Diagnosis",
                                    text_span=span,
                                    data_category=DataCategory.GENERAL_CONDITIONS,
                                    verification_status=VerificationStatus.AI_EXTRACTED,
                                )
                            )
                    continue

                # 5. Follow-up recommendations
                fu_m = _FOLLOWUP_RE.search(line)
                if fu_m:
                    task_text = fu_m.group(1).strip()
                    span = line[:300]
                    if task_text and _is_span_grounded(span, page.text):
                        key = ("follow_up", page.page_number, _normalize_ws(span))
                        if key not in seen_keys:
                            seen_keys.add(key)
                            facts.append(
                                ExtractedFactCandidate(
                                    fact_category="follow_up",
                                    field_path="follow_ups[].instruction",
                                    extracted_value={"instruction": task_text},
                                    confidence=0.85,
                                    page_number=page.page_number,
                                    section_label=current_section or "Follow-up",
                                    text_span=span,
                                    data_category=DataCategory.CARE_TASKS,
                                    verification_status=VerificationStatus.AI_EXTRACTED,
                                )
                            )

        if gateway is not None and len(facts) == 0:
            llm_facts = _extract_with_llm_fallback(
                gateway=gateway,
                pages=pages,
                default_data_category=default_data_category,
            )
            for cand in llm_facts:
                key = (cand.fact_category, cand.page_number, _normalize_ws(cand.text_span))
                if key not in seen_keys:
                    seen_keys.add(key)
                    facts.append(cand)

    needs_review = len(facts) == 0 or classification.confidence < 0.4
    reason = (
        "No structured candidate facts matched automated schema rules; manual review recommended."
        if len(facts) == 0
        else None
    )
    return DocumentExtractionOutput(
        document_id=document_id,
        document_type=classification.document_type,
        classification_confidence=classification.confidence,
        facts=facts,
        needs_manual_review=needs_review,
        manual_review_reason=reason,
    )
