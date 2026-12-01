"""AI Care Navigator: free text (AI mode) or structured filters → criteria → directory search.

AI mode: ``app.ai.navigator`` extracts and validates criteria (closed vocabularies + anti-triage
rules); structured mode makes NO model call. Both modes share the same deterministic search
(``directory_service.search``) and the same response builder. The emergency notice is always
present (first when the query contains an alarm phrase). Every AI call is logged in
``ai_interactions`` (no raw query) and audited as ``ai.navigator``.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Literal

from sqlalchemy.orm import Session

from app.ai import navigator as ai_navigator
from app.ai.client import AIError
from app.ai.prompts import NAVIGATOR_PROMPT_VERSION
from app.ai.tracking import record_interaction
from app.core.taxonomy import EMERGENCY_NOTICE_FR, contains_alarm_phrase, specialty_name_fr
from app.models.enums import AIKind, AIStatus, AuditOutcome, PreferenceCode, ServiceType
from app.models.user import User
from app.schemas.common import AIMeta, Notice
from app.schemas.navigator import (
    MissingInfo,
    NavigatorResponse,
    NavigatorResult,
    NavigatorSearchIn,
    SearchCriteria,
    SearchStatus,
    StructuredCriteriaIn,
)
from app.services import audit
from app.services.audit import AuditAction
from app.services.directory_service import ResolvedLocation, SearchQuery, resolve_location, search

QUESTION_SERVICE = (
    "Quel type de service ou de professionnel recherchez-vous ? (par exemple : médecin "
    "généraliste, cardiologue, pédiatre, laboratoire d'analyses)"
)
QUESTION_LOCATION = "Dans quelle ville ou quel gouvernorat souhaitez-vous consulter ?"

NOTICE_NO_DIAGNOSIS = Notice(
    code="no_diagnosis",
    level="info",
    message=(
        "WASSEL CARE ne pose pas de diagnostic et ne déduit jamais une spécialité à partir de "
        "symptômes. Indiquez le type de service ou de professionnel que vous cherchez."
    ),
)
NOTICE_FIRST_LINE = Notice(
    code="first_line_suggestion",
    level="info",
    message=(
        "Si vous ne savez pas quel service consulter, le point d'entrée habituel est la médecine "
        "générale : un médecin généraliste ou un centre de santé de base. Cette indication "
        "générale ne dépend pas de votre situation."
    ),
)
NOTICE_OUT_OF_SCOPE = Notice(
    code="out_of_scope",
    level="warning",
    message=(
        "WASSEL CARE aide à trouver un service de soins. Il ne répond pas aux questions de "
        "diagnostic, de gravité, de médicament, de dose ou de traitement : posez-les à un "
        "médecin ou à un pharmacien."
    ),
)
NOTICE_EMERGENCY = Notice(code="emergency_info", level="safety", message=EMERGENCY_NOTICE_FR)


@dataclass
class _Request:
    mode: Literal["ai", "structured"]
    specialty_code: str | None
    service_type: ServiceType | None
    location_text: str | None
    location: ResolvedLocation | None
    preferences: list[PreferenceCode] = field(default_factory=list)
    out_of_scope: bool = False
    alarm: bool = False


@dataclass
class _Built:
    criteria: SearchCriteria
    results: list[NavigatorResult]
    nearby_results: list[NavigatorResult]
    notices: list[Notice]


def _location_notice(location_text: str | None, service_known: bool) -> Notice:
    if location_text:
        message = (
            f"Le lieu « {location_text} » n'a pas été reconnu (gouvernorat, ville ou région de "
            "Tunisie attendus)."
        )
    else:
        message = "Aucun lieu n'a été indiqué ou reconnu : précisez une ville ou un gouvernorat."
    if service_known:
        message += " Les résultats affichés ne sont pas filtrés par lieu."
    return Notice(code="location_unresolved", level="warning", message=message)


def _build(db: Session, req: _Request) -> _Built:
    """Shared by both modes: status, missing information, deterministic search, notices."""
    service_known = bool(req.specialty_code or req.service_type)
    missing: list[MissingInfo] = []
    status: SearchStatus
    if req.out_of_scope and not service_known:
        status = "out_of_scope"
    else:
        if not service_known:
            missing.append(MissingInfo(field="service", question=QUESTION_SERVICE))
        if req.location is None:
            missing.append(MissingInfo(field="location", question=QUESTION_LOCATION))
        status = "needs_more_information" if missing else "ready"

    results: list[NavigatorResult] = []
    nearby: list[NavigatorResult] = []
    notices: list[Notice] = []
    if req.out_of_scope:
        notices.append(NOTICE_OUT_OF_SCOPE)
    if req.mode == "ai" and not service_known:
        notices += [NOTICE_NO_DIAGNOSIS, NOTICE_FIRST_LINE]
    if status != "out_of_scope" and req.location is None:
        notices.append(_location_notice(req.location_text, service_known))
    if status != "out_of_scope" and service_known:
        outcome = search(
            db,
            SearchQuery(
                specialty_code=req.specialty_code,
                location=req.location,
                preferences=req.preferences,
                service_type=req.service_type,
            ),
        )
        results, nearby = outcome.results, outcome.nearby_results
        notices += outcome.notices
    notices = [NOTICE_EMERGENCY, *notices] if req.alarm else [*notices, NOTICE_EMERGENCY]

    criteria = SearchCriteria(
        requested_service=specialty_name_fr(req.specialty_code),
        requested_service_code=req.specialty_code,
        location=req.location.display if req.location else req.location_text,
        location_resolved=req.location is not None,
        governorates=list(req.location.governorates) if req.location else [],
        preferences=req.preferences,
        missing_information=missing,
        search_status=status,
    )
    return _Built(criteria, results, nearby, notices)


def _audit(
    db: Session,
    user: User,
    *,
    mode: str,
    status: str,
    results: int = 0,
    nearby: int = 0,
    interaction_id: int | None = None,
    outcome: AuditOutcome = AuditOutcome.success,
    ip_address: str | None = None,
) -> None:
    details: dict[str, object] = {
        "mode": mode,
        "status": status,
        "results": results,
        "nearby_results": nearby,
    }
    if interaction_id is not None:
        details["interaction_id"] = interaction_id
    audit.record(
        db,
        action=AuditAction.AI_NAVIGATOR,
        actor=user,
        outcome=outcome,
        patient_id=user.id,
        details=details,
        ip_address=ip_address,
    )


def _structured(
    db: Session, user: User, criteria: StructuredCriteriaIn, ip_address: str | None
) -> NavigatorResponse:
    location_text = criteria.location or None
    built = _build(
        db,
        _Request(
            mode="structured",
            specialty_code=criteria.specialty_code,
            service_type=criteria.service_type,
            location_text=location_text,
            location=resolve_location(db, location_text) if location_text else None,
            preferences=list(dict.fromkeys(criteria.preferences)),
        ),
    )
    _audit(
        db,
        user,
        mode="structured",
        status=built.criteria.search_status,
        results=len(built.results),
        nearby=len(built.nearby_results),
        ip_address=ip_address,
    )
    db.commit()
    return NavigatorResponse(
        mode="structured",
        interaction_id=None,
        criteria=built.criteria,
        results=built.results,
        nearby_results=built.nearby_results,
        notices=built.notices,
        ai=None,
    )


async def _ai(db: Session, user: User, query: str, ip_address: str | None) -> NavigatorResponse:
    started = time.perf_counter()
    try:
        extraction, outcome = await ai_navigator.extract_criteria(query)
    except AIError as exc:
        record_interaction(
            db,
            user=user,
            kind=AIKind.navigator,
            prompt_version=NAVIGATOR_PROMPT_VERSION,
            status=exc.ai_status,
            latency_ms=int((time.perf_counter() - started) * 1000),
            input_text=query,
            error_code=exc.code,
        )
        _audit(
            db, user, mode="ai", status=exc.code, outcome=AuditOutcome.error, ip_address=ip_address
        )
        db.commit()
        raise

    location = None
    if extraction.location_span:
        location = resolve_location(db, extraction.location_span)
    if location is None:
        location = resolve_location(db, query)
    built = _build(
        db,
        _Request(
            mode="ai",
            specialty_code=extraction.specialty_code,
            service_type=None,
            location_text=extraction.location_span,
            location=location,
            preferences=extraction.preferences,
            out_of_scope=extraction.out_of_scope is not None,
            alarm=contains_alarm_phrase(query),
        ),
    )
    interaction = record_interaction(
        db,
        user=user,
        kind=AIKind.navigator,
        prompt_version=NAVIGATOR_PROMPT_VERSION,
        status=AIStatus.ok,
        latency_ms=outcome.latency_ms,
        input_text=query,
        output={
            "criteria": built.criteria.model_dump(mode="json"),
            "specialty_basis": extraction.specialty_basis,
            "out_of_scope": extraction.out_of_scope,
            "validator_corrections": extraction.corrections,
            "attempts": outcome.attempts,
        },
        model=outcome.model,
    )
    _audit(
        db,
        user,
        mode="ai",
        status=built.criteria.search_status,
        results=len(built.results),
        nearby=len(built.nearby_results),
        interaction_id=interaction.id,
        ip_address=ip_address,
    )
    db.commit()
    return NavigatorResponse(
        mode="ai",
        interaction_id=interaction.id,
        criteria=built.criteria,
        results=built.results,
        nearby_results=built.nearby_results,
        notices=built.notices,
        ai=AIMeta(
            model=outcome.model,
            prompt_version=NAVIGATOR_PROMPT_VERSION,
            latency_ms=outcome.latency_ms,
        ),
    )


async def navigate(
    db: Session, user: User, payload: NavigatorSearchIn, *, ip_address: str | None = None
) -> NavigatorResponse:
    """Entry point of ``POST /navigator/search`` (exactly one of query / criteria is set)."""
    if payload.criteria is not None:
        return _structured(db, user, payload.criteria, ip_address)
    return await _ai(db, user, payload.query or "", ip_address)
