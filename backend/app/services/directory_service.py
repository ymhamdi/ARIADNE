"""Healthcare directory: listing with filters and the deterministic navigator search.

No LLM is involved here. The AI navigator only turns free text into criteria; this module
retrieves matching centres from the database and explains each match with the stored field
that justifies it (``MatchReason.evidence``). Nothing is invented: unknown attributes are
reported as unknown (``matched = None``).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Literal

from sqlalchemy import String, case, cast, exists, func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.taxonomy import (
    CITY_HINTS,
    GOVERNORATES_BY_NAME,
    PREFERENCE_LABELS_FR,
    REGION_ALIASES,
    canonical_governorate,
    contains_phrase,
    find_place_terms,
    haversine_km,
    normalize_text,
    specialty_name_fr,
)
from app.models.directory import HealthcareCenter, HealthcareService
from app.models.enums import CenterType, CenterVerification, PreferenceCode, ServiceType
from app.schemas.common import Notice
from app.schemas.directory import CenterOut, ServiceOut
from app.schemas.navigator import MatchReason, NavigatorResult

LANGUAGE_NAMES_FR = {"ar": "arabe", "fr": "français", "en": "anglais"}

_VERIFICATION_RANK = case(
    {
        CenterVerification.verified.value: 0,
        CenterVerification.unverified.value: 1,
        CenterVerification.synthetic_demo.value: 2,
        CenterVerification.rejected.value: 3,
    },
    value=HealthcareCenter.verification_status,
    else_=4,
)

# --------------------------------------------------------------------------------------------
# Directory listing
# --------------------------------------------------------------------------------------------


@dataclass
class DirectoryFilters:
    governorate: str | None = None
    city: str | None = None
    specialty: str | None = None
    service_type: ServiceType | None = None
    center_type: CenterType | None = None
    wheelchair: bool | None = None
    public_transport: bool | None = None
    telemedicine: bool | None = None
    cnam: bool | None = None
    language: Literal["ar", "fr", "en"] | None = None
    q: str | None = None
    verification: CenterVerification | None = None
    include_inactive: bool = False  # admin only
    include_rejected: bool = False  # admin only


def _service_exists(
    specialty: str | None, service_type: ServiceType | None, telemedicine: bool | None
):
    conditions = [
        HealthcareService.center_id == HealthcareCenter.id,
        HealthcareService.is_active.is_(True),
    ]
    if specialty:
        conditions.append(HealthcareService.specialty_code == specialty)
    if service_type:
        conditions.append(HealthcareService.service_type == service_type)
    if telemedicine:
        conditions.append(HealthcareService.telemedicine_available.is_(True))
    return exists().where(*conditions)


def list_centers(
    db: Session, filters: DirectoryFilters, *, limit: int = 50, offset: int = 0
) -> tuple[list[HealthcareCenter], int]:
    """Filtered, paginated centres. Boolean filters only apply when ``True``."""
    stmt = select(HealthcareCenter)
    if not filters.include_inactive:
        stmt = stmt.where(HealthcareCenter.is_active.is_(True))
    if not filters.include_rejected and filters.verification != CenterVerification.rejected:
        stmt = stmt.where(HealthcareCenter.verification_status != CenterVerification.rejected)
    if filters.governorate:
        stmt = stmt.where(
            HealthcareCenter.governorate
            == (canonical_governorate(filters.governorate) or filters.governorate)
        )
    if filters.city:
        stmt = stmt.where(func.lower(HealthcareCenter.city) == filters.city.strip().lower())
    if filters.specialty or filters.service_type or filters.telemedicine:
        stmt = stmt.where(
            _service_exists(filters.specialty, filters.service_type, filters.telemedicine)
        )
    if filters.center_type:
        stmt = stmt.where(HealthcareCenter.center_type == filters.center_type)
    if filters.wheelchair:
        stmt = stmt.where(HealthcareCenter.wheelchair_accessible.is_(True))
    if filters.public_transport:
        stmt = stmt.where(HealthcareCenter.public_transport_accessible.is_(True))
    if filters.cnam:
        stmt = stmt.where(HealthcareCenter.cnam_convention.is_(True))
    if filters.language:
        # JSON list stored as text on SQLite and as jsonb on PostgreSQL: both render '"ar"'.
        stmt = stmt.where(cast(HealthcareCenter.languages, String).like(f'%"{filters.language}"%'))
    if filters.q:
        pattern = f"%{filters.q.strip().lower()}%"
        stmt = stmt.where(
            or_(
                func.lower(HealthcareCenter.name).like(pattern),
                func.lower(HealthcareCenter.address).like(pattern),
                func.lower(HealthcareCenter.city).like(pattern),
            )
        )
    if filters.verification:
        stmt = stmt.where(HealthcareCenter.verification_status == filters.verification)

    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
    rows = db.scalars(
        stmt.order_by(_VERIFICATION_RANK, HealthcareCenter.name, HealthcareCenter.id)
        .limit(limit)
        .offset(offset)
    ).all()
    return list(rows), total


def get_center(db: Session, center_id: int, *, include_inactive: bool = False) -> HealthcareCenter:
    center = db.get(HealthcareCenter, center_id)
    if center is None or (
        not include_inactive
        and (not center.is_active or center.verification_status == CenterVerification.rejected)
    ):
        raise AppError(404, "center_not_found", "Établissement introuvable.")
    return center


def center_to_out(
    center: HealthcareCenter, *, include_inactive_services: bool = False
) -> CenterOut:
    """Serialise a centre; public views only list active services."""
    services = center.services if include_inactive_services else center.active_services
    out = CenterOut.model_validate(center)
    return out.model_copy(update={"services": [ServiceOut.model_validate(s) for s in services]})


# --------------------------------------------------------------------------------------------
# Location resolution
# --------------------------------------------------------------------------------------------


@dataclass
class ResolvedLocation:
    display: str
    kind: Literal["governorate", "city", "region_alias"]
    governorates: list[str]
    city: str | None = None
    reference: tuple[float, float] | None = None  # approximate (lat, lon) of the governorate


def _known_cities(db: Session) -> dict[str, tuple[str, str]]:
    """normalised city → (display name, governorate) from static hints + the directory."""
    cities: dict[str, tuple[str, str]] = {
        key: (key.title(), gov) for key, gov in CITY_HINTS.items()
    }
    rows = db.execute(
        select(HealthcareCenter.city, HealthcareCenter.governorate)
        .where(HealthcareCenter.is_active.is_(True))
        .distinct()
    ).all()
    for city, governorate in rows:
        if city:
            cities[normalize_text(city)] = (city, governorate)
    return cities


def _reference(governorates: list[str]) -> tuple[float, float] | None:
    gov = GOVERNORATES_BY_NAME.get(governorates[0]) if governorates else None
    return (gov.latitude, gov.longitude) if gov else None


def resolve_location(db: Session, text: str | None) -> ResolvedLocation | None:
    """Find the most specific place mentioned in ``text`` (longest match wins).

    Returns None when nothing matches a governorate, a region alias or a known city.
    """
    if not text or not text.strip():
        return None
    norm = normalize_text(text)
    # (match length, priority, ResolvedLocation) — priority breaks ties: governorate > city > alias
    candidates: list[tuple[int, int, ResolvedLocation]] = []
    for city_norm, (display, governorate) in _known_cities(db).items():
        if contains_phrase(norm, city_norm):
            candidates.append(
                (len(city_norm), 1, ResolvedLocation(display, "city", [governorate], city=display))
            )
    for kind, value in find_place_terms(text):
        if kind == "region_alias":
            govs = list(REGION_ALIASES[value])
            candidates.append(
                (len(value), 0, ResolvedLocation(value.title(), "region_alias", govs))
            )
        elif kind == "governorate":
            candidates.append(
                (len(normalize_text(value)), 2, ResolvedLocation(value, "governorate", [value]))
            )
    if not candidates:
        return None
    candidates.sort(key=lambda c: (-c[0], -c[1]))
    best = candidates[0][2]
    best.reference = _reference(best.governorates)
    return best


# --------------------------------------------------------------------------------------------
# Navigator search
# --------------------------------------------------------------------------------------------


@dataclass
class SearchQuery:
    specialty_code: str | None = None
    location: ResolvedLocation | None = None
    preferences: list[PreferenceCode] = field(default_factory=list)
    service_type: ServiceType | None = None
    limit: int = 10
    nearby_limit: int = 5


@dataclass
class SearchOutcome:
    results: list[NavigatorResult]
    nearby_results: list[NavigatorResult]
    notices: list[Notice]


def _matching_services(center: HealthcareCenter, query: SearchQuery) -> list[HealthcareService]:
    services = center.active_services
    if query.specialty_code:
        services = [s for s in services if s.specialty_code == query.specialty_code]
    if query.service_type:
        services = [s for s in services if s.service_type == query.service_type]
    return services


def _yes_no(value: bool | None) -> str:
    return "oui" if value else "non"


def _preference_reason(
    center: HealthcareCenter, services: list[HealthcareService], pref: PreferenceCode
) -> MatchReason:
    label = PREFERENCE_LABELS_FR[pref]
    unknown = MatchReason(
        criterion=pref,
        matched=None,
        label=label,
        evidence="Information non disponible dans l'annuaire",
    )

    def flag(value: bool | None, evidence: str) -> MatchReason:
        if value is None:
            return unknown
        return MatchReason(criterion=pref, matched=value, label=label, evidence=evidence)

    if pref == PreferenceCode.public_transport:
        info = center.public_transport_info
        evidence = f"Transport public : {_yes_no(center.public_transport_accessible)}"
        return flag(
            center.public_transport_accessible, f"{evidence} — {info}" if info else evidence
        )
    if pref == PreferenceCode.wheelchair_access:
        return flag(
            center.wheelchair_accessible,
            f"Accès fauteuil roulant : {_yes_no(center.wheelchair_accessible)}",
        )
    if pref == PreferenceCode.parking:
        return flag(center.parking_available, f"Parking : {_yes_no(center.parking_available)}")
    if pref == PreferenceCode.cnam_convention:
        evidence = f"Convention CNAM : {_yes_no(center.cnam_convention)}"
        if center.cost_info:
            evidence += f" — {center.cost_info}"
        return flag(center.cnam_convention, evidence)
    if pref == PreferenceCode.telemedicine:
        values = [s.telemedicine_available for s in services]
        if any(v is True for v in values):
            names = ", ".join(s.name for s in services if s.telemedicine_available)
            return MatchReason(
                criterion=pref,
                matched=True,
                label=label,
                evidence=f"Téléconsultation déclarée pour : {names}",
            )
        if values and all(v is False for v in values):
            return MatchReason(
                criterion=pref,
                matched=False,
                label=label,
                evidence="Téléconsultation non proposée pour ce service",
            )
        return unknown
    # language_xx
    code = pref.value.removeprefix("language_")
    if not center.languages:
        return unknown
    spoken = ", ".join(LANGUAGE_NAMES_FR.get(lang, lang) for lang in center.languages)
    return MatchReason(
        criterion=pref,
        matched=code in center.languages,
        label=label,
        evidence=f"Langues déclarées : {spoken}",
    )


def _evaluate(
    center: HealthcareCenter, services: list[HealthcareService], query: SearchQuery
) -> NavigatorResult:
    reasons: list[MatchReason] = []
    score = 0.0
    if query.specialty_code:
        svc = services[0]
        reasons.append(
            MatchReason(
                criterion="service",
                matched=True,
                label=f"Spécialité demandée : {specialty_name_fr(query.specialty_code)}",
                evidence=f"Service enregistré : « {svc.name} » (n° {svc.id})",
            )
        )
    in_location = True
    location = query.location
    if location:
        in_location = center.governorate in location.governorates
        city_match = bool(location.city) and normalize_text(center.city) == normalize_text(
            location.city or ""
        )
        if city_match:
            score += 1
        reasons.append(
            MatchReason(
                criterion="location",
                matched=in_location,
                label=f"Lieu demandé : {location.display}",
                evidence=(
                    f"Adresse enregistrée : {center.city}, gouvernorat de {center.governorate}"
                ),
            )
        )
    for pref in query.preferences:
        reason = _preference_reason(center, services, pref)
        reasons.append(reason)
        if reason.matched is True:
            score += 2
    if center.verification_status == CenterVerification.verified:
        score += 0.5

    distance = None
    if (
        location
        and location.reference
        and center.latitude is not None
        and center.longitude is not None
    ):
        distance = round(haversine_km(*location.reference, center.latitude, center.longitude), 1)

    return NavigatorResult(
        center=center_to_out(center),
        matched_service_ids=[s.id for s in services],
        match_reasons=reasons,
        score=score,
        distance_km=distance,
        in_requested_location=in_location,
    )


def _sort_key(result: NavigatorResult) -> tuple[float, float, str]:
    distance = result.distance_km if result.distance_km is not None else math.inf
    return (-result.score, distance, result.center.name)


def search(db: Session, query: SearchQuery) -> SearchOutcome:
    """Deterministic search used by both navigator modes (AI criteria or structured filters)."""
    stmt = select(HealthcareCenter).where(
        HealthcareCenter.is_active.is_(True),
        HealthcareCenter.verification_status != CenterVerification.rejected,
    )
    if query.specialty_code or query.service_type:
        stmt = stmt.where(_service_exists(query.specialty_code, query.service_type, None))
    centers = list(db.scalars(stmt).all())

    evaluated: list[NavigatorResult] = []
    for center in centers:
        services = _matching_services(center, query)
        if (query.specialty_code or query.service_type) and not services:
            continue
        evaluated.append(_evaluate(center, services or center.active_services, query))

    primary = sorted((r for r in evaluated if r.in_requested_location), key=_sort_key)[
        : query.limit
    ]
    nearby: list[NavigatorResult] = []
    location = query.location
    if location and not primary and query.specialty_code:
        others = [r for r in evaluated if not r.in_requested_location and r.distance_km is not None]
        nearby = sorted(others, key=lambda r: (r.distance_km, -r.score))[: query.nearby_limit]

    notices: list[Notice] = []
    shown = primary + nearby
    if any(r.center.verification_status == CenterVerification.synthetic_demo for r in shown):
        notices.append(
            Notice(
                code="synthetic_data",
                level="info",
                message=(
                    "Annuaire de démonstration : ces établissements sont fictifs "
                    "(données synthétiques)."
                ),
            )
        )
    if not shown:
        notices.append(
            Notice(
                code="no_verified_match",
                level="warning",
                message=(
                    "Aucun établissement de l'annuaire ne correspond actuellement à ces critères. "
                    "WASSEL CARE n'affiche que des informations enregistrées et n'invente jamais "
                    "d'établissement ni de disponibilité."
                ),
            )
        )
    if nearby and location:
        notices.append(
            Notice(
                code="nearby_results",
                level="info",
                message=(
                    f"Aucun résultat à {location.display}. "
                    "Voici les établissements les plus proches "
                    "proposant ce service (distance à vol d'oiseau, estimation)."
                ),
            )
        )
    matched_services = [
        s for r in shown for s in r.center.services if s.id in set(r.matched_service_ids)
    ]
    if any(s.availability_verified_at is None for s in matched_services):
        notices.append(
            Notice(
                code="availability_not_verified",
                level="info",
                message=(
                    "Les disponibilités ne sont pas vérifiées : contactez l'établissement avant "
                    "de vous déplacer."
                ),
            )
        )
    return SearchOutcome(results=primary, nearby_results=nearby, notices=notices)
