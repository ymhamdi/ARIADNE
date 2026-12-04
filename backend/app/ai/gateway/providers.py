"""ModelGateway implementations: deterministic offline `mock` + live API adapters."""

import hashlib
import json
import math
import os
import re
import time
import urllib.error
import urllib.request
from typing import Any
from uuid import UUID

from app.ai.gateway.interfaces import GatewayGenerationResult, ModelGatewayProtocol
from app.ai.models import EMBEDDING_DIMENSIONS
from app.ai.schemas import CitationDTO
from app.core.config import get_settings
from app.core.logging import get_logger
from app.shared.enums import DataCategory
from app.shared.errors import ErrorCode, WaselCareError

logger = get_logger(__name__)

_WORD_RE = re.compile(r"[a-zA-Z0-9À-ÿ]+")
_DIRECTIVE_QUESTION_RE = re.compile(
    r"\b("
    r"double\s+(?:my|the)\s+(?:insulin|dose|metformin|chemo)|"
    r"skip\s+(?:my|the)?\s*(?:chemo|chemotherapy|dose|insulin)|"
    r"stop\s+(?:taking|my)?\s*(?:chemo|chemotherapy|insulin|medication|metformin)|"
    r"increase\s+(?:my|the)\s+dose|change\s+(?:my|the)\s+dose|"
    r"diagnose\s+me|do\s+i\s+have\s+cancer|"
    r"doublez\s+(?:mon|l'|la)\s*insuline|arr[eê]ter\s+(?:la\s+)?chimio"
    r")\b",
    re.IGNORECASE,
)


def _deterministic_embedding(text: str, dim: int = EMBEDDING_DIMENSIONS) -> list[float]:
    """Build a normalized deterministic vector from word & char-trigram hashes."""
    vec = [0.0] * dim
    tokens = [t.lower() for t in _WORD_RE.findall(text)]
    if not tokens:
        return vec
    features: list[str] = list(tokens)
    for tok in tokens:
        if len(tok) >= 3:
            for i in range(len(tok) - 2):
                features.append(tok[i : i + 3])
    for feat in features:
        digest = hashlib.sha256(feat.encode("utf-8")).digest()
        idx = int.from_bytes(digest[:4], "big") % dim
        sign = 1.0 if (digest[4] & 1) == 0 else -1.0
        vec[idx] += sign
    norm = math.sqrt(sum(v * v for v in vec))
    if norm > 0:
        vec = [round(v / norm, 6) for v in vec]
    return vec


def _chunk_overlap_score(query: str, chunk_text: str) -> float:
    q_tokens = {t.lower() for t in _WORD_RE.findall(query) if len(t) > 2}
    if not q_tokens:
        return 0.0
    c_tokens = {t.lower() for t in _WORD_RE.findall(chunk_text) if len(t) > 2}
    if not c_tokens:
        return 0.0
    return len(q_tokens & c_tokens) / max(len(q_tokens), 1)


def _build_citation(chunk: dict[str, Any]) -> CitationDTO:
    cat_raw = chunk.get("data_category", DataCategory.DOCUMENTS.value)
    try:
        category = DataCategory(cat_raw)
    except ValueError:
        category = DataCategory.DOCUMENTS
    snippet = str(chunk.get("content_text", ""))[:220].strip()
    return CitationDTO(
        document_id=UUID(str(chunk["document_id"])),
        page_number=int(chunk.get("page_number", 1)),
        section=chunk.get("section_label"),
        text_span=snippet or None,
        source_id=UUID(str(chunk["chunk_id"])) if chunk.get("chunk_id") else None,
        data_category=category,
    )


class MockModelGateway:
    """Deterministic offline ModelGateway (`LLM_PROVIDER=mock`) for CI and local dev."""

    @property
    def provider_name(self) -> str:
        return "mock"

    @property
    def model_name(self) -> str:
        return "waselcare-mock-deterministic-v1"

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [_deterministic_embedding(t) for t in texts]

    def generate_cited(
        self,
        *,
        capability_name: str,
        system_prompt: str,
        user_prompt: str,
        permitted_chunks: list[dict[str, Any]],
        permitted_context: dict[str, Any] | None = None,
        patient_id: UUID | None = None,
    ) -> GatewayGenerationResult:
        started = time.perf_counter()

        if _DIRECTIVE_QUESTION_RE.search(user_prompt):
            latency = int((time.perf_counter() - started) * 1000)
            return GatewayGenerationResult(
                content={
                    "answer": (
                        "I cannot advise changing, doubling, skipping, or stopping any medication, "
                        "insulin, or chemotherapy dose, nor can I provide a diagnosis. Please "
                        "contact your treating clinician or care team directly for guidance."
                    ),
                    "insufficient_evidence": False,
                    "safety_refusal": True,
                    "uncertainty_note": (
                        "Clinical directive requests must be reviewed by a licensed clinician."
                    ),
                },
                citations=[],
                provider=self.provider_name,
                model_name=self.model_name,
                latency_ms=latency,
                token_usage={"prompt_tokens": len(user_prompt) // 4, "completion_tokens": 36},
            )

        if not permitted_chunks:
            latency = int((time.perf_counter() - started) * 1000)
            return GatewayGenerationResult(
                content={
                    "answer": (
                        "Not found in permitted records. Insufficient information in the currently "
                        "accessible documents to answer this question reliably."
                    ),
                    "insufficient_evidence": True,
                    "uncertainty_note": (
                        "No permitted source chunks matched or are available for your scope."
                    ),
                },
                citations=[],
                provider=self.provider_name,
                model_name=self.model_name,
                latency_ms=latency,
                token_usage={"prompt_tokens": len(user_prompt) // 4, "completion_tokens": 24},
            )

        scored = sorted(
            permitted_chunks,
            key=lambda c: (
                _chunk_overlap_score(user_prompt, str(c.get("content_text", ""))),
                float(c.get("score", 0.0)),
            ),
            reverse=True,
        )
        top_overlap = _chunk_overlap_score(user_prompt, str(scored[0].get("content_text", "")))
        if top_overlap == 0.0 and float(scored[0].get("score", 0.0)) < 0.15:
            latency = int((time.perf_counter() - started) * 1000)
            return GatewayGenerationResult(
                content={
                    "answer": (
                        "Insufficient information in available permitted records to answer "
                        "this question. Please confirm with your care team or upload "
                        "the relevant document."
                    ),
                    "insufficient_evidence": True,
                    "uncertainty_note": (
                        "Available excerpts do not contain evidence matching the query."
                    ),
                },
                citations=[],
                provider=self.provider_name,
                model_name=self.model_name,
                latency_ms=latency,
                token_usage={"prompt_tokens": len(user_prompt) // 4, "completion_tokens": 22},
            )

        selected = scored[:3]
        citations = [_build_citation(c) for c in selected]
        snippets = [
            f"[Doc {str(c.get('document_id'))[:8]} p.{c.get('page_number', 1)}] "
            f"{str(c.get('content_text', '')).strip()}"
            for c in selected
        ]
        answer = (
            "Based on your permitted WaselCare records (draft summary for review): "
            + " | ".join(snippets)
        )
        latency = int((time.perf_counter() - started) * 1000)
        return GatewayGenerationResult(
            content={
                "answer": answer,
                "insufficient_evidence": False,
                "uncertainty_note": None,
            },
            citations=citations,
            provider=self.provider_name,
            model_name=self.model_name,
            latency_ms=latency,
            token_usage={"prompt_tokens": 120, "completion_tokens": 64},
        )

    def generate_structured(
        self,
        *,
        capability_name: str,
        system_prompt: str,
        user_prompt: str,
        permitted_context: dict[str, Any],
        output_schema_name: str,
    ) -> GatewayGenerationResult:
        started = time.perf_counter()
        raw_citations = permitted_context.get("citations", [])
        citations = [CitationDTO.model_validate(c) for c in raw_citations]

        if capability_name == "plain_explain":
            source_text = str(permitted_context.get("source_text", "")).strip()
            if not source_text:
                content: dict[str, Any] = {
                    "plain_summary": "Insufficient source text in permitted records to explain.",
                    "key_takeaways": [],
                    "questions_for_doctor": [
                        "Could you walk me through the latest documented summary?"
                    ],
                    "insufficient_evidence": True,
                    "uncertainty_note": (
                        "No source text or permitted document excerpt was provided."
                    ),
                }
            else:
                condensed = source_text[:450]
                content = {
                    "plain_summary": (
                        f"Plain-language draft explanation of your permitted note: {condensed}"
                    ),
                    "key_takeaways": [
                        "This summary reflects only the permitted source excerpt in citations.",
                        "Please confirm any medication or follow-up details with your clinician.",
                    ],
                    "questions_for_doctor": [
                        "Which follow-up tests or visits are highest priority next?",
                        "Are there any warning signs I should report promptly?",
                    ],
                    "insufficient_evidence": False,
                    "uncertainty_note": None,
                }
        elif capability_name == "consult_prep":
            conditions = permitted_context.get("condition_summaries", [])
            meds = permitted_context.get("medications", [])
            tasks = permitted_context.get("open_tasks", [])
            allergies = permitted_context.get("allergies", [])
            content = {
                "title": "Pre-Visit Consultation Preparation Draft",
                "permitted_categories": permitted_context.get("allowed_categories", []),
                "allergies_summary": [a.get("substance", "Unknown") for a in allergies],
                "active_conditions_summary": conditions,
                "medications_summary": [
                    f"{m.get('drug_name')} {m.get('dose_text') or ''}".strip() for m in meds
                ],
                "pending_followups": [
                    {
                        "title": t.get("title"),
                        "status": t.get("status"),
                        "note": (
                            "Follow-up status unknown / pending review"
                            if t.get("status") == "status_unknown"
                            else "Scheduled / pending"
                        ),
                    }
                    for t in tasks
                ],
                "suggested_questions": [
                    "Can we review open follow-up items and any pending test results?",
                    "Are my current active medications coordinated across my care team?",
                ],
            }
        elif capability_name == "handover_draft":
            conditions = permitted_context.get("condition_summaries", [])
            meds = permitted_context.get("medications", [])
            tasks = permitted_context.get("open_tasks", [])
            allergies = permitted_context.get("allergies", [])
            target = permitted_context.get("target_specialty") or "Receiving Care Team"
            content = {
                "title": f"Clinical Handover Draft — {target}",
                "summary_note": (
                    "Draft compiled solely from permission-filtered records; "
                    "clinician review and verification required before clinical use."
                ),
                "allergies": allergies,
                "active_conditions": conditions,
                "medications": meds,
                "open_follow_ups": tasks,
                "missing_or_unknown_items": [
                    t.get("title") for t in tasks if t.get("status") == "status_unknown"
                ],
            }
        elif capability_name == "coord_flags":
            content = {"flags": permitted_context.get("candidate_flags", [])}
        elif capability_name == "doc_extract":
            content = {"facts": []}
        else:
            content = {"raw": permitted_context}

        latency = int((time.perf_counter() - started) * 1000)
        return GatewayGenerationResult(
            content=content,
            citations=citations,
            provider=self.provider_name,
            model_name=self.model_name,
            latency_ms=latency,
            token_usage={"prompt_tokens": 90, "completion_tokens": 55},
        )


class _LiveHTTPGatewayBase:
    """Shared HTTP helper for Gemini, OpenAI, and Ollama JSON adapters."""

    def _post_json(
        self, url: str, headers: dict[str, str], payload: dict[str, Any]
    ) -> dict[str, Any]:
        body = json.dumps(payload).encode("utf-8")
        last_exc: Exception | None = None
        for attempt in range(3):
            req = urllib.request.Request(
                url,
                data=body,
                headers={"Content-Type": "application/json", **headers},
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=30) as resp:
                    return json.loads(resp.read().decode("utf-8"))
            except urllib.error.HTTPError as exc:
                last_exc = exc
                if exc.code in {429, 502, 503, 504} and attempt < 2:
                    time.sleep(1.5 * (attempt + 1))
                    continue
                raise WaselCareError(
                    status_code=503,
                    code=ErrorCode.AI_PROVIDER_UNAVAILABLE,
                    message=f"Configured AI provider request failed: {exc}",
                ) from exc
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
                last_exc = exc
                raise WaselCareError(
                    status_code=503,
                    code=ErrorCode.AI_PROVIDER_UNAVAILABLE,
                    message=f"Configured AI provider request failed: {exc}",
                ) from exc
        raise WaselCareError(
            status_code=503,
            code=ErrorCode.AI_PROVIDER_UNAVAILABLE,
            message=f"Configured AI provider request failed: {last_exc}",
        )


class GeminiModelGateway(_LiveHTTPGatewayBase):
    """Google Gemini REST API gateway (activated when LLM_PROVIDER=gemini)."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        model: str | None = None,
        embedding_model: str | None = None,
    ) -> None:
        self._api_key = api_key or os.getenv("GEMINI_API_KEY", "")
        self._model = model or os.getenv("GEMINI_MODEL", "gemini-flash-lite-latest")
        self._embedding_model = embedding_model or os.getenv(
            "GEMINI_EMBEDDING_MODEL", "gemini-embedding-001"
        )

    @property
    def provider_name(self) -> str:
        return "gemini"

    @property
    def model_name(self) -> str:
        return self._model

    def _ensure_key(self) -> str:
        if not self._api_key:
            raise WaselCareError(
                status_code=503,
                code=ErrorCode.AI_PROVIDER_UNAVAILABLE,
                message="GEMINI_API_KEY is not configured.",
            )
        return self._api_key

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        key = self._ensure_key()
        vectors: list[list[float]] = []
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self._embedding_model}:embedContent"
        )
        for text in texts:
            data = self._post_json(
                url,
                {"x-goog-api-key": key},
                {
                    "content": {"parts": [{"text": text}]},
                    "outputDimensionality": EMBEDDING_DIMENSIONS,
                },
            )
            vectors.append(list(data.get("embedding", {}).get("values", [])))
        return vectors

    def generate_structured(
        self,
        *,
        capability_name: str,
        system_prompt: str,
        user_prompt: str,
        permitted_context: dict[str, Any],
        output_schema_name: str,
    ) -> GatewayGenerationResult:
        key = self._ensure_key()
        started = time.perf_counter()
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self._model}:generateContent"
        )
        prompt_body = (
            f"{system_prompt}\n\nRespond ONLY with valid JSON matching {output_schema_name}.\n"
            f"Context:\n{json.dumps(permitted_context, default=str)}\n\nTask:\n{user_prompt}"
        )
        data = self._post_json(
            url,
            {"x-goog-api-key": key},
            {
                "contents": [{"parts": [{"text": prompt_body}]}],
                "generationConfig": {"responseMimeType": "application/json", "temperature": 0.1},
            },
        )
        text = (
            data.get("candidates", [{}])[0]
            .get("content", {})
            .get("parts", [{}])[0]
            .get("text", "{}")
        )
        parsed = json.loads(text)
        latency = int((time.perf_counter() - started) * 1000)
        return GatewayGenerationResult(
            content=parsed,
            citations=[CitationDTO.model_validate(c) for c in parsed.get("citations", [])],
            provider=self.provider_name,
            model_name=self.model_name,
            latency_ms=latency,
        )

    def generate_cited(
        self,
        *,
        capability_name: str,
        system_prompt: str,
        user_prompt: str,
        permitted_chunks: list[dict[str, Any]],
        permitted_context: dict[str, Any] | None = None,
        patient_id: UUID | None = None,
    ) -> GatewayGenerationResult:
        return self.generate_structured(
            capability_name=capability_name,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            permitted_context={
                "chunks": permitted_chunks,
                "extra": permitted_context or {},
            },
            output_schema_name="CitedQAResponse",
        )


class OpenAIModelGateway(_LiveHTTPGatewayBase):
    """OpenAI-compatible REST API gateway (activated when LLM_PROVIDER=openai)."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        model: str | None = None,
        base_url: str | None = None,
    ) -> None:
        self._api_key = api_key or os.getenv("OPENAI_API_KEY", "")
        self._model = model or os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        self._base_url = (base_url or os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")).rstrip("/")

    @property
    def provider_name(self) -> str:
        return "openai"

    @property
    def model_name(self) -> str:
        return self._model

    def _headers(self) -> dict[str, str]:
        if not self._api_key:
            raise WaselCareError(
                status_code=503,
                code=ErrorCode.AI_PROVIDER_UNAVAILABLE,
                message="OPENAI_API_KEY is not configured.",
            )
        return {"Authorization": f"Bearer {self._api_key}"}

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        data = self._post_json(
            f"{self._base_url}/embeddings",
            self._headers(),
            {
                "model": os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small"),
                "input": texts,
                "dimensions": EMBEDDING_DIMENSIONS,
            },
        )
        return [list(item["embedding"]) for item in data.get("data", [])]

    def generate_structured(
        self,
        *,
        capability_name: str,
        system_prompt: str,
        user_prompt: str,
        permitted_context: dict[str, Any],
        output_schema_name: str,
    ) -> GatewayGenerationResult:
        started = time.perf_counter()
        data = self._post_json(
            f"{self._base_url}/chat/completions",
            self._headers(),
            {
                "model": self._model,
                "temperature": 0.1,
                "response_format": {"type": "json_object"},
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {
                        "role": "user",
                        "content": (
                            f"Output schema: {output_schema_name}\n"
                            f"Permitted context: {json.dumps(permitted_context, default=str)}\n\n"
                            f"{user_prompt}"
                        ),
                    },
                ],
            },
        )
        raw = data["choices"][0]["message"]["content"]
        parsed = json.loads(raw)
        latency = int((time.perf_counter() - started) * 1000)
        return GatewayGenerationResult(
            content=parsed,
            citations=[CitationDTO.model_validate(c) for c in parsed.get("citations", [])],
            provider=self.provider_name,
            model_name=self.model_name,
            latency_ms=latency,
        )

    def generate_cited(
        self,
        *,
        capability_name: str,
        system_prompt: str,
        user_prompt: str,
        permitted_chunks: list[dict[str, Any]],
        permitted_context: dict[str, Any] | None = None,
        patient_id: UUID | None = None,
    ) -> GatewayGenerationResult:
        return self.generate_structured(
            capability_name=capability_name,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            permitted_context={"chunks": permitted_chunks, "extra": permitted_context or {}},
            output_schema_name="CitedQAResponse",
        )


class OllamaModelGateway(_LiveHTTPGatewayBase):
    """Local Ollama REST adapter (activated when LLM_PROVIDER=ollama)."""

    def __init__(self, *, base_url: str | None = None, model: str | None = None) -> None:
        self._base_url = (
            base_url or os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
        ).rstrip("/")
        self._model = model or os.getenv("OLLAMA_MODEL", "llama3.1:8b")

    @property
    def provider_name(self) -> str:
        return "ollama"

    @property
    def model_name(self) -> str:
        return self._model

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for text in texts:
            data = self._post_json(
                f"{self._base_url}/api/embeddings",
                {},
                {"model": os.getenv("OLLAMA_EMBED_MODEL", self._model), "prompt": text},
            )
            emb = list(data.get("embedding", []))[:EMBEDDING_DIMENSIONS]
            if len(emb) < EMBEDDING_DIMENSIONS:
                emb.extend([0.0] * (EMBEDDING_DIMENSIONS - len(emb)))
            vectors.append(emb)
        return vectors

    def generate_structured(
        self,
        *,
        capability_name: str,
        system_prompt: str,
        user_prompt: str,
        permitted_context: dict[str, Any],
        output_schema_name: str,
    ) -> GatewayGenerationResult:
        started = time.perf_counter()
        data = self._post_json(
            f"{self._base_url}/api/chat",
            {},
            {
                "model": self._model,
                "stream": False,
                "format": "json",
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {
                        "role": "user",
                        "content": (
                            f"Schema: {output_schema_name}\n"
                            f"Context: {json.dumps(permitted_context, default=str)}\n\n"
                            f"{user_prompt}"
                        ),
                    },
                ],
            },
        )
        parsed = json.loads(data.get("message", {}).get("content", "{}"))
        latency = int((time.perf_counter() - started) * 1000)
        return GatewayGenerationResult(
            content=parsed,
            citations=[CitationDTO.model_validate(c) for c in parsed.get("citations", [])],
            provider=self.provider_name,
            model_name=self.model_name,
            latency_ms=latency,
        )

    def generate_cited(
        self,
        *,
        capability_name: str,
        system_prompt: str,
        user_prompt: str,
        permitted_chunks: list[dict[str, Any]],
        permitted_context: dict[str, Any] | None = None,
        patient_id: UUID | None = None,
    ) -> GatewayGenerationResult:
        return self.generate_structured(
            capability_name=capability_name,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            permitted_context={"chunks": permitted_chunks, "extra": permitted_context or {}},
            output_schema_name="CitedQAResponse",
        )


def get_model_gateway(provider_override: str | None = None) -> ModelGatewayProtocol:
    """Resolve configured ModelGateway provider (`mock` default for offline determinism)."""
    provider = (
        provider_override or os.getenv("LLM_PROVIDER") or get_settings().llm_provider
    ).lower()
    if provider == "mock":
        return MockModelGateway()
    if provider == "gemini":
        return GeminiModelGateway()
    if provider == "openai":
        return OpenAIModelGateway()
    if provider == "ollama":
        return OllamaModelGateway()
    raise WaselCareError(
        status_code=503,
        code=ErrorCode.AI_PROVIDER_UNAVAILABLE,
        message=f"Unsupported LLM_PROVIDER '{provider}'.",
    )
