"""Generate the SYNTHETIC demo documents committed in ``backend/demo_data/documents``.

    .venv\\Scripts\\python scripts\\make_demo_documents.py      (from backend/)

Every person, institution, date and value is fictional. Every page carries the banner
"DOCUMENT FICTIF — DÉMONSTRATION WASSEL CARE — aucune donnée réelle". No real person, institution,
licence number or phone number appears. PDFs are drawn with PyMuPDF (built-in Helvetica, which
covers French accents and the em dash; text is extractable); the prescription is a PNG drawn with
Pillow (image only: it demonstrates the "OCR unavailable" path). Output is deterministic.
"""

from __future__ import annotations

import io
from collections.abc import Sequence
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
OUTPUT_DIR = BACKEND_DIR / "demo_data" / "documents"
BANNER = "DOCUMENT FICTIF — DÉMONSTRATION WASSEL CARE — aucune donnée réelle"
FOOTER = (
    "Document généré pour la démonstration de WASSEL CARE (HackNHeal 2026). Personnes, "
    "établissements, dates et valeurs sont fictifs."
)

CARDIO_REPORT = "compte-rendu-cardiologie-fictif.pdf"
LAB_RESULTS = "analyses-biologiques-fictives.pdf"
PRESCRIPTION = "ordonnance-fictive.png"
GLYCEMIA_FOLLOW_UP = (
    "suivi-glycemie-fictif.pdf"  # Hédi Démo's document (extra, for the 2nd patient)
)

PAGE_W, PAGE_H, MARGIN = 595.0, 842.0, 50.0
AMBER, AMBER_DARK, INK, GREY = (
    (1.0, 0.93, 0.72),
    (0.63, 0.36, 0.03),
    (0.08, 0.15, 0.16),
    (0.42, 0.5, 0.51),
)


class _Pdf:
    """Tiny layout helper: banner, headings, wrapped paragraphs, bullet lists and tables."""

    def __init__(self, title: str) -> None:
        import pymupdf

        self._pymupdf = pymupdf
        self.regular = pymupdf.Font("helv")
        self.bold = pymupdf.Font("hebo")
        self.doc = pymupdf.open()
        self.title = title
        self.y = 0.0
        self.page = self._new_page()  # draws the banners and moves ``y`` below them

    def _new_page(self):
        page = self.doc.new_page(width=PAGE_W, height=PAGE_H)
        for top in (18.0, PAGE_H - 40.0):  # banner at the top AND bottom of every page
            rect = self._pymupdf.Rect(MARGIN - 10, top, PAGE_W - MARGIN + 10, top + 22)
            page.draw_rect(rect, color=AMBER_DARK, fill=AMBER, width=0.8, dashes="[3 2] 0")
            width = self.bold.text_length(BANNER, fontsize=9.5)
            self._write(page, (PAGE_W - width) / 2, top + 15, BANNER, 9.5, True, AMBER_DARK)
        self.y = 70.0
        self.page = page
        return page

    def _write(self, page, x: float, y: float, text: str, size: float, bold: bool, color) -> None:
        writer = self._pymupdf.TextWriter(page.rect)
        writer.append((x, y), text, font=self.bold if bold else self.regular, fontsize=size)
        writer.write_text(page, color=color)

    def _ensure_space(self, height: float) -> None:
        if self.y + height > PAGE_H - 60:
            self._new_page()

    def line(
        self, text: str, *, size: float = 10.5, bold: bool = False, color=INK, x: float = MARGIN
    ) -> None:
        self._ensure_space(size * 1.5)
        self._write(self.page, x, self.y, text, size, bold, color)
        self.y += size * 1.45

    def paragraph(
        self, text: str, *, size: float = 10.5, indent: float = 0.0, bullet: str = ""
    ) -> None:
        width = PAGE_W - 2 * MARGIN - indent - (12 if bullet else 0)
        words, current, lines = text.split(), "", []
        for word in words:
            candidate = f"{current} {word}".strip()
            if self.regular.text_length(candidate, fontsize=size) > width and current:
                lines.append(current)
                current = word
            else:
                current = candidate
        lines.append(current)
        for index, text_line in enumerate(lines):
            if bullet and index == 0:
                self._ensure_space(size * 1.5)
                self._write(self.page, MARGIN + indent, self.y, bullet, size, False, INK)
            self.line(text_line, size=size, x=MARGIN + indent + (12 if bullet else 0))

    def heading(self, text: str) -> None:
        self.y += 6
        self.line(text, size=11.5, bold=True, color=(0.04, 0.24, 0.25))

    def gap(self, height: float = 6.0) -> None:
        self.y += height

    def table(
        self, header: Sequence[str], rows: Sequence[Sequence[str]], widths: Sequence[float]
    ) -> None:
        def draw_row(cells: Sequence[str], bold: bool, shade: bool) -> None:
            self._ensure_space(20)
            if shade:
                rect = self._pymupdf.Rect(MARGIN, self.y - 12, PAGE_W - MARGIN, self.y + 5)
                self.page.draw_rect(rect, color=None, fill=(0.93, 0.95, 0.95))
            x = MARGIN + 4
            for cell, width in zip(cells, widths, strict=True):
                self._write(self.page, x, self.y, cell, 9.5, bold, INK)
                x += width
            self.y += 18

        draw_row(header, True, True)
        for row in rows:
            draw_row(row, False, False)
            self.page.draw_line(
                (MARGIN, self.y - 13),
                (PAGE_W - MARGIN, self.y - 13),
                color=(0.85, 0.89, 0.89),
                width=0.5,
            )

    def save(self, path: Path) -> None:
        self.doc.set_metadata(
            {
                "title": self.title,
                "author": "WASSEL CARE — générateur de documents fictifs",
                "subject": BANNER,
                "keywords": "fictif, démonstration, données synthétiques",
                "creator": "backend/scripts/make_demo_documents.py",
                "producer": "PyMuPDF",
                "creationDate": "D:20261129000000Z",
                "modDate": "D:20261129000000Z",
            }
        )
        path.write_bytes(self.doc.tobytes(garbage=4, deflate=True, no_new_id=True))
        self.doc.close()


def _letterhead(pdf: _Pdf, name: str, subtitle: str) -> None:
    pdf.line(name, size=13, bold=True, color=(0.04, 0.24, 0.25))
    pdf.line(subtitle, size=9.5, color=GREY)
    pdf.gap(8)


def build_cardiology_report(path: Path) -> None:
    pdf = _Pdf("Compte rendu de consultation de cardiologie (fictif)")
    _letterhead(
        pdf,
        "Centre Médical Démo Méridien (fictif)",
        "Cardiologie — Le Bardo, Tunis (adresse fictive)",
    )
    pdf.line("COMPTE RENDU DE CONSULTATION DE CARDIOLOGIE", size=12.5, bold=True)
    pdf.gap(4)
    for text in (
        "Patiente : Salma Démo (personne fictive), née en 1968",
        "Médecin : Dr Karim Démo, cardiologue (médecin fictif)",
        "Date de la consultation : 02/10/2026",
        "Adressée par : médecin généraliste du Centre de santé de base Démo Oasis (fictif), Gafsa",
    ):
        pdf.line(text)
    pdf.heading("Motif de la consultation")
    pdf.paragraph(
        "Avis cardiologique demandé par le médecin généraliste pour le suivi de la tension "
        "artérielle."
    )
    pdf.heading("Observations")
    for text in (
        "Tension artérielle : 142/88 mmHg (bras gauche, au repos).",
        "Fréquence cardiaque : 74 battements par minute, régulière.",
        "Électrocardiogramme de repos : rythme sinusal, pas d'anomalie notée ce jour.",
        "Auscultation cardiaque : sans particularité.",
        "Bilan biologique du 24/09/2026 apporté par la patiente : cholestérol total 2,18 g/L, "
        "LDL-cholestérol 1,42 g/L.",
    ):
        pdf.paragraph(text, bullet="•")
    pdf.heading("Conclusion du médecin")
    pdf.paragraph(
        "Suivi cardiologique à poursuivre, en lien avec le médecin généraliste. "
        "Ordonnance remise ce jour."
    )
    pdf.heading("Consigne de suivi")
    pdf.paragraph(
        "Contrôle dans 4 mois avec bilan lipidique (cholestérol total, LDL-cholestérol). "
        "Apporter ce compte rendu et les derniers résultats d'analyses."
    )
    pdf.gap(18)
    pdf.line("Dr Karim Démo (signature fictive)", bold=True)
    pdf.gap(10)
    pdf.paragraph(FOOTER, size=8.5)
    pdf.save(path)


def build_lab_results(path: Path) -> None:
    pdf = _Pdf("Résultats d'analyses biologiques (fictifs)")
    _letterhead(
        pdf,
        "Laboratoire Démo Turquoise (fictif)",
        "Analyses de biologie médicale — Metlaoui, Gafsa (adresse fictive)",
    )
    pdf.line("RÉSULTATS D'ANALYSES BIOLOGIQUES", size=12.5, bold=True)
    pdf.gap(4)
    for text in (
        "Patiente : Salma Démo (personne fictive), née en 1968",
        "Prescripteur : médecin généraliste, Centre de santé de base Démo Oasis (fictif)",
        "Prélèvement : 24/09/2026 à 08:10, à jeun",
        "Biologiste : Dr Amel Démo (biologiste fictive) — compte rendu validé le 24/09/2026",
    ):
        pdf.line(text)
    pdf.gap(10)
    pdf.table(
        ("Examen", "Résultat", "Unité", "Valeurs de référence"),
        (
            ("Glycémie à jeun", "1,08", "g/L", "0,70 – 1,10"),
            ("Hémoglobine glyquée (HbA1c)", "5,9", "%", "4,0 – 6,0"),
            ("Cholestérol total", "2,18 *", "g/L", "< 2,00"),
            ("LDL-cholestérol", "1,42", "g/L", "< 1,60"),
            ("HDL-cholestérol", "0,52", "g/L", "> 0,40"),
            ("Triglycérides", "1,20", "g/L", "< 1,50"),
            ("Créatinine", "69", "µmol/L", "45 – 90"),
        ),
        (190, 85, 75, 140),
    )
    pdf.gap(6)
    pdf.paragraph("* valeur en dehors de l'intervalle de référence du laboratoire.", size=9)
    pdf.paragraph(
        "Les valeurs de référence dépendent du laboratoire et de la technique utilisée.", size=9
    )
    pdf.gap(10)
    pdf.paragraph(FOOTER, size=8.5)
    pdf.save(path)


def build_glycemia_follow_up(path: Path) -> None:
    pdf = _Pdf("Fiche de suivi glycémique (fictive)")
    _letterhead(
        pdf,
        "Hôpital régional Démo Alfa (fictif)",
        "Consultation de médecine générale — Kasserine (adresse fictive)",
    )
    pdf.line("FICHE DE SUIVI GLYCÉMIQUE", size=12.5, bold=True)
    pdf.gap(4)
    pdf.line("Patient : Hédi Démo (personne fictive), né en 1975")
    pdf.line("Période : septembre à novembre 2026")
    pdf.gap(10)
    pdf.table(
        ("Date", "Glycémie à jeun", "Unité", "Valeurs de référence"),
        (
            ("15/09/2026", "1,32 *", "g/L", "0,70 – 1,10"),
            ("13/10/2026", "1,25 *", "g/L", "0,70 – 1,10"),
            ("10/11/2026", "1,21 *", "g/L", "0,70 – 1,10"),
        ),
        (120, 120, 80, 170),
    )
    pdf.gap(6)
    pdf.paragraph(
        "HbA1c du 10/11/2026 : 6,8 % (valeurs de référence du laboratoire : 4,0 – 6,0 %)."
    )
    pdf.paragraph("* valeur en dehors de l'intervalle de référence du laboratoire.", size=9)
    pdf.heading("Consigne du médecin")
    pdf.paragraph(
        "Avis en endocrinologie-diabétologie demandé. Prochain contrôle de la glycémie dans 3 mois."
    )
    pdf.gap(10)
    pdf.paragraph(FOOTER, size=8.5)
    pdf.save(path)


def build_prescription_png(path: Path) -> None:
    import pymupdf
    from PIL import Image, ImageDraw, ImageFont

    def font(name: str, size: int) -> ImageFont.FreeTypeFont:
        return ImageFont.truetype(io.BytesIO(pymupdf.Font(name).buffer), size)

    width, height = 1240, 1754  # A4 at 150 dpi
    image = Image.new("RGB", (width, height), (252, 250, 244))
    draw = ImageDraw.Draw(image)
    amber, amber_dark, ink, grey = (255, 237, 184), (161, 92, 7), (20, 38, 42), (107, 127, 131)
    banner_font = font("hebo", 26)
    for top in (30, height - 90):
        draw.rectangle((60, top, width - 60, top + 56), fill=amber, outline=amber_dark, width=3)
        text_width = draw.textlength(BANNER, font=banner_font)
        draw.text(((width - text_width) / 2, top + 13), BANNER, font=banner_font, fill=amber_dark)

    y = 150
    for text, size, bold, color in (
        ("Dr Karim Démo — Cardiologue (médecin fictif)", 40, True, ink),
        (
            "Centre Médical Démo Méridien (fictif) — Le Bardo, Tunis (adresse fictive)",
            26,
            False,
            grey,
        ),
    ):
        draw.text((100, y), text, font=font("hebo" if bold else "helv", size), fill=color)
        y += size + 24
    draw.line((100, y + 10, width - 100, y + 10), fill=(200, 210, 210), width=3)
    y += 50
    draw.text((width - 420, y), "Le 02/10/2026", font=font("helv", 30), fill=ink)
    y += 60
    draw.text((100, y), "Patiente : Salma Démo (personne fictive)", font=font("helv", 30), fill=ink)
    y += 110
    title_font = font("hebo", 48)
    draw.text(
        ((width - draw.textlength("ORDONNANCE", font=title_font)) / 2, y),
        "ORDONNANCE",
        font=title_font,
        fill=ink,
    )
    y += 130
    for text in (
        "1. Amlodipine 5 mg — 1 comprimé par jour",
        "2. Atorvastatine 10 mg — 1 comprimé le soir",
        "Durée du traitement : 4 mois",
    ):
        draw.text((140, y), text, font=font("helv", 34), fill=ink)
        y += 80
    y += 120
    draw.text(
        (width - 560, y), "Dr Karim Démo (signature fictive)", font=font("hebo", 28), fill=ink
    )
    draw.text(
        (100, height - 170),
        "Image fictive : aucune ordonnance réelle, aucun médecin réel.",
        font=font("helv", 24),
        fill=grey,
    )
    buffer = io.BytesIO()
    image.save(buffer, format="PNG", optimize=True)
    path.write_bytes(buffer.getvalue())


BUILDERS = {
    CARDIO_REPORT: build_cardiology_report,
    LAB_RESULTS: build_lab_results,
    PRESCRIPTION: build_prescription_png,
    GLYCEMIA_FOLLOW_UP: build_glycemia_follow_up,
}


def generate(output_dir: Path = OUTPUT_DIR) -> list[Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for name, builder in BUILDERS.items():
        path = output_dir / name
        builder(path)
        paths.append(path)
    return paths


def main() -> int:
    for path in generate():
        print(f"{path.relative_to(BACKEND_DIR).as_posix()} ({path.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
