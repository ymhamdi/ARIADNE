"""Healthcare directory (read side). Centres: any signed-in role; reference lists: public."""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BeforeValidator
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession, PageParams
from app.core.taxonomy import GOVERNORATES, normalize_text
from app.models.directory import Specialty
from app.models.enums import CenterType, CenterVerification, ServiceType
from app.schemas.common import GovernorateName, OptionalSpecialtyCode, Page
from app.schemas.directory import CenterOut, GovernorateOut, SpecialtyOut
from app.services.directory_service import DirectoryFilters, center_to_out, get_center, list_centers

router = APIRouter(prefix="/directory", tags=["directory"])


def _blank_to_none(value: object) -> object:
    """``?governorate=`` (an empty select) means "no filter", not an invalid value."""
    return None if isinstance(value, str) and not value.strip() else value


Blank = BeforeValidator(_blank_to_none)


def center_filters(
    governorate: Annotated[
        GovernorateName, Blank, Query(description="Un des 24 gouvernorats (accents facultatifs)")
    ] = None,
    city: Annotated[str | None, Blank, Query(max_length=80)] = None,
    specialty: Annotated[
        OptionalSpecialtyCode, Blank, Query(description="Code de spécialité")
    ] = None,
    service_type: Annotated[ServiceType | None, Blank, Query()] = None,
    center_type: Annotated[CenterType | None, Blank, Query()] = None,
    wheelchair: Annotated[bool | None, Blank, Query()] = None,
    public_transport: Annotated[bool | None, Blank, Query()] = None,
    telemedicine: Annotated[bool | None, Blank, Query()] = None,
    cnam: Annotated[bool | None, Blank, Query()] = None,
    language: Annotated[Literal["ar", "fr", "en"] | None, Blank, Query()] = None,
    q: Annotated[
        str | None, Blank, Query(max_length=100, description="Nom, adresse ou ville")
    ] = None,
    verification: Annotated[CenterVerification | None, Blank, Query()] = None,
) -> DirectoryFilters:
    """Query parameters shared by ``/directory/centers`` and ``/admin/centers``."""
    return DirectoryFilters(
        governorate=governorate,
        city=city,
        specialty=specialty,
        service_type=service_type,
        center_type=center_type,
        wheelchair=wheelchair,
        public_transport=public_transport,
        telemedicine=telemedicine,
        cnam=cnam,
        language=language,
        q=q,
        verification=verification,
    )


CenterFilters = Annotated[DirectoryFilters, Depends(center_filters)]


@router.get("/centers", response_model=Page[CenterOut], summary="Rechercher dans l'annuaire")
def list_directory_centers(
    _user: CurrentUser, db: DbSession, filters: CenterFilters, page: PageParams
) -> Page[CenterOut]:
    """Active, non-rejected centres with their active services only."""
    if filters.verification == CenterVerification.rejected:  # never listed publicly
        return Page[CenterOut](items=[], total=0, limit=page.limit, offset=page.offset)
    items, total = list_centers(db, filters, limit=page.limit, offset=page.offset)
    return Page[CenterOut](
        items=[center_to_out(c) for c in items], total=total, limit=page.limit, offset=page.offset
    )


@router.get("/centers/{center_id}", response_model=CenterOut, summary="Fiche d'un établissement")
def get_directory_center(center_id: int, _user: CurrentUser, db: DbSession) -> CenterOut:
    return center_to_out(get_center(db, center_id))


@router.get("/specialties", response_model=list[SpecialtyOut], summary="Spécialités (public)")
def list_specialties(db: DbSession) -> list[SpecialtyOut]:
    """Public: the registration form needs it. Active specialties sorted by French name."""
    rows = db.scalars(select(Specialty).where(Specialty.is_active.is_(True))).all()
    rows = sorted(rows, key=lambda s: (normalize_text(s.name_fr), s.code))
    return [SpecialtyOut.model_validate(s) for s in rows]


@router.get("/governorates", response_model=list[GovernorateOut], summary="Gouvernorats (public)")
def list_governorates() -> list[GovernorateOut]:
    """The 24 governorates (official order) with approximate reference coordinates."""
    return [
        GovernorateOut(name=g.name, name_ar=g.name_ar, latitude=g.latitude, longitude=g.longitude)
        for g in GOVERNORATES
    ]
