"""Text extraction from uploaded medical documents: PDF text layer + optional Tesseract OCR.

Contract used by other workstreams (AI summaries, seed script):

* :class:`ExtractionResult` and :func:`extract_text` — ``extract_text`` **never raises**; failures
  are reported through ``ocr_status``.
* PDF → PyMuPDF text layer (page and character caps; ``truncated`` is set when a cap is hit).
* PDF with (almost) no text layer, or an image → OCR with Tesseract when the binary is available
  (``TESSERACT_CMD`` or ``PATH``, languages ``OCR_LANGUAGES``; PDF pages are rendered with PyMuPDF).
  Without Tesseract → ``ocr_status = unavailable`` and the patient can type the text manually.

Status mapping (``text_source`` / ``ocr_status``):

========================================  =============  =================
situation                                 text_source    ocr_status
========================================  =============  =================
PDF with a usable text layer              ``pdf_text``   ``not_needed``
OCR produced text                         ``ocr``        ``done``
OCR needed, Tesseract not installed       ``none`` [1]_  ``unavailable``
OCR ran and found no text                 ``none`` [1]_  ``no_text_found``
unreadable file / OCR error               ``none`` [1]_  ``failed``
========================================  =============  =================

.. [1] ``pdf_text`` when a scanned PDF still has a few characters in its text layer.

Heavy libraries (PyMuPDF, Pillow, pytesseract) are imported lazily: they are slow to import on
Windows with Defender and most requests do not need them. Nothing here logs document content.
"""

from __future__ import annotations

import io
import logging
import math
import re
import shutil
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING, Any

from app.core.config import get_settings
from app.models.enums import OcrStatus, TextSource

if TYPE_CHECKING:
    from PIL.Image import Image

logger = logging.getLogger("wassel.text_extraction")

PDF_MIME = "application/pdf"
IMAGE_MIMES = frozenset({"image/jpeg", "image/png", "image/webp"})

MAX_TEXT_CHARS = 200_000  # same cap as DocumentUpdate.text_content
MAX_PDF_TEXT_PAGES = 100  # pages read from the text layer
MAX_OCR_PAGES = 10  # OCR is slow (seconds per page)
MIN_TEXT_LAYER_CHARS = 20  # below this a PDF is treated as scanned and OCR is attempted
OCR_DPI = 200
MAX_RENDER_PIXELS = 25_000_000  # rendered PDF page size cap (guards against huge page boxes)
OCR_TIMEOUT_SECONDS = 60  # per page / image
# Pillow's default decompression-bomb threshold, enforced as a hard limit (not just a warning).
MAX_IMAGE_PIXELS = 89_478_485


@dataclass
class ExtractionResult:
    text: str | None
    text_source: TextSource
    ocr_status: OcrStatus
    pages: int | None = None
    truncated: bool = False


# --------------------------------------------------------------------------------------------
# Helpers shared with document_service
# --------------------------------------------------------------------------------------------

_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_TRAILING_SPACES = re.compile(r"[ \t]+\n")
_BLANK_LINES = re.compile(r"\n{3,}")


def clean_text(text: str) -> str:
    """Normalise extracted or typed text.

    Removes control characters (PostgreSQL refuses NUL in text columns; Tesseract emits form
    feeds), trailing spaces and runs of blank lines.
    """
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = _CONTROL_CHARS.sub("", text)
    text = _TRAILING_SPACES.sub("\n", text)
    return _BLANK_LINES.sub("\n\n", text).strip()


def import_pymupdf() -> Any:
    """Import PyMuPDF lazily, with MuPDF's own stderr messages silenced (errors still raise)."""
    import pymupdf

    pymupdf.TOOLS.mupdf_display_errors(False)
    return pymupdf


def open_image(content: bytes) -> Image:
    """Open an image with a strict decompression-bomb limit. Raises on any problem."""
    from PIL import Image as PILImage

    image = PILImage.open(io.BytesIO(content))
    width, height = image.size
    if width * height > MAX_IMAGE_PIXELS:
        image.close()
        raise ValueError("image exceeds the pixel limit")
    return image


def _cap(text: str) -> tuple[str, bool]:
    if len(text) > MAX_TEXT_CHARS:
        return text[:MAX_TEXT_CHARS], True
    return text, False


# --------------------------------------------------------------------------------------------
# Tesseract (optional)
# --------------------------------------------------------------------------------------------


@lru_cache(maxsize=4)
def _tesseract_works(cmd: str) -> bool:
    import pytesseract

    pytesseract.pytesseract.tesseract_cmd = cmd
    try:
        pytesseract.get_tesseract_version()
    except Exception:  # noqa: BLE001 - any failure means "not usable"
        return False
    return True


def tesseract_command() -> str | None:
    """Path of a working Tesseract binary (``TESSERACT_CMD`` or ``PATH``), or None."""
    configured = get_settings().tesseract_cmd
    resolved = shutil.which(configured or "tesseract")
    if resolved is None and configured and Path(configured).is_file():
        resolved = configured
    if resolved is None:
        return None
    return resolved if _tesseract_works(resolved) else None


def ocr_available() -> bool:
    return tesseract_command() is not None


def _ocr_image(image: Image, cmd: str) -> str:
    import pytesseract

    pytesseract.pytesseract.tesseract_cmd = cmd
    if image.mode not in ("RGB", "L"):
        image = image.convert("RGB")
    return pytesseract.image_to_string(
        image, lang=get_settings().ocr_languages, timeout=OCR_TIMEOUT_SECONDS
    )


def _render_page(page: Any) -> Image:
    """Render a PDF page for OCR, lowering the resolution for oversized page boxes."""
    from PIL import Image as PILImage

    area_in2 = max(page.rect.width, 1.0) * max(page.rect.height, 1.0) / (72 * 72)
    dpi = max(1, min(OCR_DPI, int(math.sqrt(MAX_RENDER_PIXELS / area_in2))))
    pixmap = page.get_pixmap(dpi=dpi)
    return PILImage.open(io.BytesIO(pixmap.tobytes("png")))


# --------------------------------------------------------------------------------------------
# Extraction
# --------------------------------------------------------------------------------------------


def extract_text(content: bytes, mime_type: str) -> ExtractionResult:
    """Extract the text of a (validated) document. Never raises."""
    try:
        if mime_type == PDF_MIME:
            return _extract_pdf(content)
        if mime_type in IMAGE_MIMES:
            return _extract_image(content)
        return ExtractionResult(None, TextSource.none, OcrStatus.not_needed)
    except Exception as exc:  # noqa: BLE001 - extraction must never break an upload
        logger.warning("Text extraction failed (%s, %s)", type(exc).__name__, mime_type)
        return ExtractionResult(None, TextSource.none, OcrStatus.failed)


def _extract_pdf(content: bytes) -> ExtractionResult:
    pymupdf = import_pymupdf()
    with pymupdf.open(stream=content, filetype="pdf") as doc:
        if doc.needs_pass:
            return ExtractionResult(None, TextSource.none, OcrStatus.failed)
        page_count = doc.page_count
        read_pages = min(page_count, MAX_PDF_TEXT_PAGES)
        layer = clean_text("\n\n".join(doc[i].get_text("text") for i in range(read_pages)))
        layer, cut = _cap(layer)
        truncated = cut or page_count > read_pages
        if len(layer) >= MIN_TEXT_LAYER_CHARS:
            return ExtractionResult(
                layer, TextSource.pdf_text, OcrStatus.not_needed, page_count, truncated
            )

        # Scanned PDF: keep the few characters of the text layer as a fallback.
        fallback = layer or None
        fallback_source = TextSource.pdf_text if fallback else TextSource.none
        cmd = tesseract_command()
        if cmd is None:
            return ExtractionResult(
                fallback, fallback_source, OcrStatus.unavailable, page_count, truncated
            )
        ocr_pages = min(page_count, MAX_OCR_PAGES)
        try:
            texts = [_ocr_image(_render_page(doc[i]), cmd) for i in range(ocr_pages)]
        except Exception as exc:  # noqa: BLE001 - reported as ocr_status=failed
            logger.warning("OCR failed on a PDF (%s)", type(exc).__name__)
            return ExtractionResult(
                fallback, fallback_source, OcrStatus.failed, page_count, truncated
            )
    text, cut = _cap(clean_text("\n\n".join(texts)))
    if not text:
        return ExtractionResult(
            fallback, fallback_source, OcrStatus.no_text_found, page_count, truncated
        )
    return ExtractionResult(
        text, TextSource.ocr, OcrStatus.done, page_count, cut or page_count > ocr_pages
    )


def _extract_image(content: bytes) -> ExtractionResult:
    cmd = tesseract_command()
    if cmd is None:
        return ExtractionResult(None, TextSource.none, OcrStatus.unavailable, pages=1)
    try:
        with open_image(content) as image:
            raw = _ocr_image(image, cmd)
    except Exception as exc:  # noqa: BLE001 - reported as ocr_status=failed
        logger.warning("OCR failed on an image (%s)", type(exc).__name__)
        return ExtractionResult(None, TextSource.none, OcrStatus.failed, pages=1)
    text, cut = _cap(clean_text(raw))
    if not text:
        return ExtractionResult(None, TextSource.none, OcrStatus.no_text_found, pages=1)
    return ExtractionResult(text, TextSource.ocr, OcrStatus.done, pages=1, truncated=cut)
