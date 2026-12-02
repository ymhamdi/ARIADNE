"""Synthetic French/English medical PDF generators (zero real PII) for evals."""

import pymupdf


def build_pdf_bytes(pages_text: list[str]) -> bytes:
    """Create a multi-page digital PDF in memory from synthetic page texts."""
    doc = pymupdf.open()
    for text in pages_text:
        page = doc.new_page()
        if text:
            page.insert_text((50, 60), text, fontsize=11)
    raw = doc.tobytes()
    doc.close()
    return raw


def build_scanned_blank_pdf_bytes() -> bytes:
    """Create a 1-page PDF with only a rasterized rectangle (no digital text layer)."""
    doc = pymupdf.open()
    page = doc.new_page()
    page.draw_rect(pymupdf.Rect(50, 50, 300, 150), color=(0.2, 0.2, 0.2), width=2)
    raw = doc.tobytes()
    doc.close()
    return raw


SYNTHETIC_EN_DISCHARGE_PAGES = [
    (
        "Hospital Discharge Summary\n"
        "Allergies: Penicillin (rash)\n"
        "Diagnosis: Type 2 Diabetes Mellitus and Stage II Breast Carcinoma\n"
    ),
    (
        "Discharge Medications:\n"
        "- Metformin 850 mg twice daily\n"
        "- Ondansetron 8 mg as needed for nausea\n"
        "Follow-up: Complete pre-cycle CBC lab check in 7 days\n"
    ),
]

SYNTHETIC_FR_DISCHARGE_PAGES = [
    (
        "Compte Rendu d'Hospitalisation\n"
        "Allergies: Sulfamides\n"
        "Diagnostic: Diabète de type 2\n"
    ),
    (
        "Traitement de sortie:\n"
        "- Metformine 850 mg deux fois par jour\n"
        "Suivi: Contrôle HbA1c dans 3 mois\n"
    ),
]

SYNTHETIC_LAB_REPORT_PAGES = [
    (
        "Laboratory Report — Biochemistry\n"
        "HbA1c: 7.2 %\n"
        "Fasting Glucose: 134 mg/dL\n"
    )
]
