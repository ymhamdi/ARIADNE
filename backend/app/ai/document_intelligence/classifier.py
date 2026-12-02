"""Bilingual (French / English) deterministic medical document classifier."""

from app.ai.schemas import DocumentClassificationResult, ParsedDocumentPage
from app.shared.enums import DocumentType

_KEYWORDS: list[tuple[DocumentType, tuple[str, ...]]] = [
    (
        DocumentType.DISCHARGE_SUMMARY,
        (
            "discharge summary",
            "compte rendu d'hospitalisation",
            "compte-rendu d'hospitalisation",
            "lettre de sortie",
            "sortie d'hospitalisation",
            "hospital discharge",
            "discharge medications",
            "traitement de sortie",
        ),
    ),
    (
        DocumentType.LAB_REPORT,
        (
            "laboratory report",
            "lab report",
            "hba1c",
            "bilan biologique",
            "résultats de laboratoire",
            "resultats de laboratoire",
            "hemogramme",
            "cbc",
            "glycemie",
            "fasting glucose",
        ),
    ),
    (
        DocumentType.PATHOLOGY_REPORT,
        (
            "pathology",
            "anatomopathologie",
            "biopsy",
            "biopsie",
            "histology",
            "histologie",
        ),
    ),
    (
        DocumentType.IMAGING_REPORT,
        (
            "radiology",
            "imagerie",
            "ct scan",
            "irm",
            "mri",
            "mammography",
            "mammographie",
            "echographie",
            "ultrasound",
        ),
    ),
    (
        DocumentType.PRESCRIPTION,
        (
            "ordonnance",
            "prescription",
            "rx:",
            "dispense",
        ),
    ),
    (
        DocumentType.REFERRAL_LETTER,
        (
            "referral",
            "lettre d'orientation",
            "courrier d'adressage",
            "cher confrere",
            "cher confrère",
        ),
    ),
]

_FRENCH_MARKERS = (
    "compte rendu",
    "traitement",
    "allergie",
    "ordonnance",
    "posologie",
    "suivi",
    "hospitalisation",
    "médecin",
    "patient",
    "sortie",
    "glycémie",
)
_ENGLISH_MARKERS = (
    "discharge",
    "medications",
    "allergies",
    "follow-up",
    "followup",
    "diagnosis",
    "patient",
    "twice daily",
    "laboratory",
)


def classify_document(
    pages: list[ParsedDocumentPage],
    *,
    hint: DocumentType | None = None,
) -> DocumentClassificationResult:
    full_text = "\n".join(p.text for p in pages).lower()
    if not full_text.strip():
        return DocumentClassificationResult(
            document_type=hint or DocumentType.OTHER,
            confidence=0.2 if hint else 0.0,
            language="unknown",
        )

    fr_hits = sum(1 for m in _FRENCH_MARKERS if m in full_text)
    en_hits = sum(1 for m in _ENGLISH_MARKERS if m in full_text)
    if fr_hits > 0 and en_hits > 0:
        lang = "mixed"
    elif fr_hits > en_hits:
        lang = "fr"
    elif en_hits > 0:
        lang = "en"
    else:
        lang = "unknown"

    best_type = hint or DocumentType.OTHER
    best_score = 0
    for doc_type, patterns in _KEYWORDS:
        hits = sum(1 for pat in patterns if pat in full_text)
        if hits > best_score:
            best_score = hits
            best_type = doc_type

    confidence = min(0.96, 0.55 + 0.15 * best_score) if best_score > 0 else (0.5 if hint else 0.35)
    return DocumentClassificationResult(
        document_type=best_type,
        confidence=round(confidence, 2),
        language=lang,  # type: ignore[arg-type]
    )
