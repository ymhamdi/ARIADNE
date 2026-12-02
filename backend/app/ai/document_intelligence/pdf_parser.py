"""PyMuPDF digital text parser with Gemini Vision & Tesseract OCR fallbacks."""

import base64
import inspect
import io
import json
import os
import urllib.error
import urllib.request
from typing import Any, Protocol

import pymupdf

from app.ai.schemas import ParsedDocumentPage
from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)

MIN_DIGITAL_TEXT_CHARS = 25

_OCR_TRANSCRIPTION_PROMPT = (
    "You are an OCR transcription engine for medical documents. "
    "Transcribe ALL legible printed or handwritten text from this image verbatim, "
    "preserving line breaks and numbers/units exactly as written. "
    "Do NOT summarize, interpret, diagnose, or invent unreadable words. "
    "Return ONLY the raw transcribed plain text."
)


class OCRProviderProtocol(Protocol):
    """Pluggable OCR backend for scanned PDF pages or uploaded medical images."""

    @property
    def method_name(self) -> str: ...

    def extract_text_from_image(
        self,
        image_bytes: bytes,
        *,
        mime_type: str = "image/png",
        language_hint: str = "eng+fra",
    ) -> str:
        """Run OCR over PNG/JPEG bytes and return extracted text."""


class TesseractOCRProvider:
    """Optional Tesseract OCR provider (gracefully unavailable if binary/lib missing)."""

    @property
    def method_name(self) -> str:
        return "ocr_tesseract"

    def extract_text_from_image(
        self,
        image_bytes: bytes,
        *,
        mime_type: str = "image/png",
        language_hint: str = "eng+fra",
    ) -> str:
        try:
            import pytesseract
            from PIL import Image
        except ImportError:
            return ""
        try:
            img = Image.open(io.BytesIO(image_bytes))
            return str(pytesseract.image_to_string(img, lang=language_hint)).strip()
        except Exception as exc:  # noqa: BLE001
            logger.warning("Tesseract OCR failed cleanly: %s", exc)
            return ""


class GeminiVisionOCRProvider:
    """Multimodal Gemini Vision OCR for scanned medical PDFs and phone photos."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        model: str | None = None,
    ) -> None:
        self._api_key = api_key if api_key is not None else os.getenv("GEMINI_API_KEY", "")
        self._model = model or os.getenv("GEMINI_MODEL", "gemini-flash-lite-latest")

    @property
    def method_name(self) -> str:
        return "ocr_gemini_vision"

    def extract_text_from_image(
        self,
        image_bytes: bytes,
        *,
        mime_type: str = "image/png",
        language_hint: str = "eng+fra",
    ) -> str:
        api_key = self._api_key or os.getenv("GEMINI_API_KEY", "")
        if not api_key or not image_bytes:
            return ""

        safe_mime = (
            mime_type
            if mime_type in {"image/png", "image/jpeg", "image/webp"}
            else "image/png"
        )
        b64_data = base64.b64encode(image_bytes).decode("ascii")
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self._model}:generateContent"
        )
        payload: dict[str, Any] = {
            "contents": [
                {
                    "parts": [
                        {"text": f"{_OCR_TRANSCRIPTION_PROMPT}\nLanguage hint: {language_hint}"},
                        {"inlineData": {"mimeType": safe_mime, "data": b64_data}},
                    ]
                }
            ],
            "generationConfig": {"temperature": 0.0},
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            logger.warning("Gemini Vision OCR failed cleanly: %s", exc)
            return ""

        parts = data.get("candidates", [{}])[0].get("content", {}).get("parts", [])
        text = "\n".join(str(p.get("text", "")) for p in parts if p.get("text")).strip()
        return text


def get_default_ocr_provider(*, llm_provider_hint: str | None = None) -> OCRProviderProtocol:
    """Use Gemini Vision OCR when Gemini is active & keyed, else local Tesseract."""
    provider = (
        llm_provider_hint
        or os.getenv("OCR_PROVIDER")
        or os.getenv("LLM_PROVIDER")
        or get_settings().llm_provider
    ).lower()
    if provider == "gemini" and os.getenv("GEMINI_API_KEY", ""):
        return GeminiVisionOCRProvider()
    return TesseractOCRProvider()


class MedicalDocumentParser:
    """Parses PDF or image bytes page-by-page using PyMuPDF and optional OCR fallback."""

    def __init__(self, ocr_provider: OCRProviderProtocol | None = None) -> None:
        self._ocr = ocr_provider or get_default_ocr_provider()

    def _resolve_ocr_method(self, text: str) -> str:
        if not text:
            return "image_empty"
        allowed = {"ocr_mock", "ocr_gemini_vision", "ocr_tesseract"}
        return self._ocr.method_name if self._ocr.method_name in allowed else "ocr_tesseract"

    def _invoke_ocr(self, image_bytes: bytes, *, mime_type: str) -> str:
        sig = inspect.signature(self._ocr.extract_text_from_image)
        if "mime_type" in sig.parameters:
            return self._ocr.extract_text_from_image(image_bytes, mime_type=mime_type).strip()
        return self._ocr.extract_text_from_image(image_bytes).strip()

    def parse(
        self, content_bytes: bytes, *, mime_type: str = "application/pdf"
    ) -> list[ParsedDocumentPage]:
        if not content_bytes:
            return []

        if mime_type.startswith("image/"):
            text = self._invoke_ocr(content_bytes, mime_type=mime_type)
            method = self._resolve_ocr_method(text)
            return [
                ParsedDocumentPage(
                    page_number=1,
                    text=text,
                    extraction_method=method,  # type: ignore[arg-type]
                    char_count=len(text),
                )
            ]

        pages: list[ParsedDocumentPage] = []
        with pymupdf.open(stream=content_bytes, filetype="pdf") as doc:
            for idx, page in enumerate(doc, start=1):
                digital_text = (page.get_text("text") or "").strip()
                if len(digital_text) >= MIN_DIGITAL_TEXT_CHARS:
                    pages.append(
                        ParsedDocumentPage(
                            page_number=idx,
                            text=digital_text,
                            extraction_method="pymupdf_text",
                            char_count=len(digital_text),
                        )
                    )
                    continue

                # Scanned page fallback: render page pixmap and invoke OCR
                pix = page.get_pixmap(dpi=150)
                ocr_text = self._invoke_ocr(pix.tobytes("png"), mime_type="image/png")
                if ocr_text:
                    method = self._resolve_ocr_method(ocr_text)
                    pages.append(
                        ParsedDocumentPage(
                            page_number=idx,
                            text=ocr_text,
                            extraction_method=method,  # type: ignore[arg-type]
                            char_count=len(ocr_text),
                        )
                    )
                else:
                    pages.append(
                        ParsedDocumentPage(
                            page_number=idx,
                            text=digital_text,
                            extraction_method="image_empty",
                            char_count=len(digital_text),
                        )
                    )
        return pages
