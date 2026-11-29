"""Tests for the lead-owned contract code: core, taxonomy, directory search, access rules, auth."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.exc import StatementError

from app.api.deps import CurrentUser
from app.core.config import get_settings
from app.core.errors import AppError, register_exception_handlers
from app.core.taxonomy import (
    contains_alarm_phrase,
    find_specialties_in_text,
    normalize_text,
    resolve_specialty_code,
)
from app.core.time import client_datetime_to_utc, utcnow
from app.database.session import get_db
from app.models import AuditLog, AuditOutcome, CenterVerification, PreferenceCode, Role, User
from app.services import access
from app.services.directory_service import (
    DirectoryFilters,
    SearchQuery,
    list_centers,
    resolve_location,
    search,
)
from tests.factories import (
    auth_headers,
    make_center,
    make_document,
    make_grant,
    make_preparation,
    make_user,
)

# ---- core ------------------------------------------------------------------------------------


def test_health_and_error_envelope(client: TestClient) -> None:
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["database"] == "ok"
    assert r.headers["cache-control"] == "no-store"
    missing = client.get("/api/does-not-exist")
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "not_found"


def test_taxonomy_normalisation_and_closed_vocabulary() -> None:
    assert normalize_text("  Médenine — Ksar-Hellal ") == "medenine ksar hellal"
    assert find_specialties_in_text("Je cherche un cardiologue à Tunis") == ["cardiology"]
    assert resolve_specialty_code("Cardiologie") == "cardiology"
    assert resolve_specialty_code("cardiology") == "cardiology"
    # body parts / symptoms are NOT mapped to a specialty (that would be triage)
    assert find_specialties_in_text("j'ai mal au coeur depuis hier") == []
    assert resolve_specialty_code("mal de dos") is None
    assert contains_alarm_phrase("Il a une douleur thoracique depuis 1h")
    assert not contains_alarm_phrase("Je cherche un dentiste à Sfax")


def test_client_datetimes_are_tunis_local_when_naive() -> None:
    naive = datetime(2026, 12, 3, 10, 0)
    assert client_datetime_to_utc(naive) == datetime(2026, 12, 3, 9, 0, tzinfo=UTC)


def test_utc_datetime_roundtrip_and_enum_constraint(db) -> None:
    moment = datetime(2026, 11, 29, 12, 30, tzinfo=UTC)
    db.add(AuditLog(action="test.event", outcome=AuditOutcome.success, created_at=moment))
    db.commit()
    db.expire_all()
    row = db.scalars(select(AuditLog)).one()
    assert row.created_at == moment and row.created_at.tzinfo is not None
    db.add(User(email="bad@example.com", password_hash="x", role="superuser", full_name="X"))
    with pytest.raises((StatementError, LookupError, ValueError)):
        db.commit()
    db.rollback()


# ---- directory search ------------------------------------------------------------------------


def test_resolve_location_variants(db) -> None:
    make_center(db, governorate="Manouba", city="Oued Ellil")
    assert resolve_location(db, "près de La Marsa").governorates == ["Tunis"]
    grand_tunis = resolve_location(db, "dans le Grand Tunis")
    assert grand_tunis.kind == "region_alias" and len(grand_tunis.governorates) == 4
    sfax = resolve_location(db, "à SFAX svp")
    assert sfax.kind == "governorate" and sfax.governorates == ["Sfax"] and sfax.reference
    db_city = resolve_location(db, "Oued Ellil")
    assert db_city.kind == "city" and db_city.governorates == ["Manouba"]
    assert resolve_location(db, "quelque part") is None


def test_search_matches_only_stored_data_and_explains_it(db) -> None:
    tunis = make_center(
        db,
        governorate="Tunis",
        specialty_codes=["cardiology"],
        public_transport_accessible=True,
        public_transport_info="Métro (fictif)",
    )
    make_center(db, governorate="Sfax", specialty_codes=["cardiology"])
    make_center(db, governorate="Tunis", specialty_codes=["dermatology"])
    make_center(
        db,
        governorate="Tunis",
        specialty_codes=["cardiology"],
        verification_status=CenterVerification.rejected,
    )
    make_center(db, governorate="Tunis", specialty_codes=["cardiology"], is_active=False)

    outcome = search(
        db,
        SearchQuery(
            specialty_code="cardiology",
            location=resolve_location(db, "Tunis"),
            preferences=[PreferenceCode.public_transport, PreferenceCode.wheelchair_access],
        ),
    )
    assert [r.center.id for r in outcome.results] == [tunis.id]
    reasons = {r.criterion: r for r in outcome.results[0].match_reasons}
    assert reasons["service"].matched is True
    assert reasons["location"].matched is True
    assert (
        reasons["public_transport"].matched is True
        and "Métro" in reasons["public_transport"].evidence
    )
    assert reasons["wheelchair_access"].matched is None  # unknown, never "no"
    codes = {n.code for n in outcome.notices}
    assert {"synthetic_data", "availability_not_verified"} <= codes


def test_search_nearby_fallback_and_no_match(db) -> None:
    sousse = make_center(db, governorate="Sousse", specialty_codes=["neurology"])
    sfax = make_center(db, governorate="Sfax", specialty_codes=["neurology"])
    outcome = search(
        db, SearchQuery(specialty_code="neurology", location=resolve_location(db, "Kairouan"))
    )
    assert outcome.results == []
    assert [r.center.id for r in outcome.nearby_results] == [sousse.id, sfax.id]  # by distance
    assert "nearby_results" in {n.code for n in outcome.notices}

    none = search(
        db, SearchQuery(specialty_code="oncology", location=resolve_location(db, "Tunis"))
    )
    assert none.results == [] and none.nearby_results == []
    assert "no_verified_match" in {n.code for n in none.notices}


def test_list_centers_filters(db) -> None:
    make_center(
        db,
        governorate="Tunis",
        specialty_codes=["cardiology"],
        cnam_convention=True,
        languages=["ar", "fr", "en"],
    )
    make_center(db, governorate="Tunis", specialty_codes=["pediatrics"])
    items, total = list_centers(
        db, DirectoryFilters(governorate="tunis", specialty="cardiology", cnam=True, language="en")
    )
    assert total == 1 and items[0].services[0].specialty_code == "cardiology"


# ---- access rules ----------------------------------------------------------------------------


def _denials(db) -> list[AuditLog]:
    db.expire_all()
    return list(db.scalars(select(AuditLog).where(AuditLog.outcome == AuditOutcome.denied)))


def test_document_access_requires_listed_document_and_download_flag(db) -> None:
    patient = make_user(db)
    doctor = make_user(db, role=Role.doctor)
    shared_doc = make_document(db, patient, title="Partagé")
    private_doc = make_document(db, patient, title="Privé")
    make_grant(db, patient, doctor, documents=[shared_doc])

    doc, grant = access.require_document_access(db, doctor, shared_doc.id)
    assert doc.id == shared_doc.id and grant.is_active
    with pytest.raises(AppError) as not_listed:
        access.require_document_access(db, doctor, private_doc.id)
    assert not_listed.value.status_code == 404
    with pytest.raises(AppError) as no_download:
        access.require_document_access(db, doctor, shared_doc.id, download=True)
    assert no_download.value.code == "download_not_permitted"
    assert len(_denials(db)) == 2


def test_revoked_expired_and_unverified_grants_are_refused(db) -> None:
    patient = make_user(db)
    doctor = make_user(db, role=Role.doctor)
    doc = make_document(db, patient)
    grant = make_grant(
        db, patient, doctor, documents=[doc], expires_at=utcnow() - timedelta(minutes=1)
    )
    with pytest.raises(AppError) as expired:
        access.require_document_access(db, doctor, doc.id)
    assert expired.value.code == "no_active_grant"

    grant.expires_at = None
    grant.revoked_at = utcnow()
    db.commit()
    with pytest.raises(AppError):
        access.require_grant(db, doctor, patient.id)

    pending = make_user(db, role=Role.doctor, verified=False)
    make_grant(db, patient, pending, documents=[doc])
    with pytest.raises(AppError) as unverified:
        access.require_grant(db, pending, patient.id)
    assert unverified.value.code == "doctor_not_verified"


def test_followup_preparation_and_careplan_rules(db) -> None:
    patient = make_user(db)
    caregiver = make_user(db, role=Role.caregiver)
    ready = make_preparation(db, patient)
    draft = make_preparation(db, patient, status="draft")
    make_grant(db, patient, caregiver, preparations=[ready, draft], can_add_careplan=True)

    access.require_preparation_access(db, caregiver, ready.id)
    with pytest.raises(AppError):
        access.require_preparation_access(db, caregiver, draft.id)  # drafts are never shared
    with pytest.raises(AppError) as followup:
        access.require_followup_access(db, caregiver, patient.id)
    assert followup.value.code == "followup_not_shared"
    with pytest.raises(AppError) as careplan:
        access.require_careplan_write(db, caregiver, patient.id)  # caregivers never write
    assert careplan.value.code == "careplan_not_permitted"


# ---- authentication dependency -----------------------------------------------------------------


@pytest.fixture
def auth_app(engine) -> TestClient:
    from sqlalchemy.orm import Session

    app = FastAPI()
    register_exception_handlers(app)

    @app.get("/me")
    def me(user: CurrentUser) -> dict[str, int]:
        return {"id": user.id}

    def _get_db():
        with Session(engine, expire_on_commit=False) as session:
            yield session

    app.dependency_overrides[get_db] = _get_db
    return TestClient(app)


def test_current_user_token_checks(db, auth_app: TestClient) -> None:
    user = make_user(db)
    assert auth_app.get("/me", headers=auth_headers(user)).json() == {"id": user.id}
    assert auth_app.get("/me").json()["error"]["code"] == "not_authenticated"

    settings = get_settings()
    expired = jwt.encode(
        {"sub": str(user.id), "iss": "wassel-care", "iat": 1, "exp": 2, "ver": 0},
        settings.jwt_secret_key,
        algorithm="HS256",
    )
    r = auth_app.get("/me", headers={"Authorization": f"Bearer {expired}"})
    assert r.status_code == 401 and r.json()["error"]["code"] == "token_expired"

    headers = auth_headers(user)
    user.token_version += 1  # e.g. password changed
    db.commit()
    assert auth_app.get("/me", headers=headers).status_code == 401

    user.is_active = False
    db.commit()
    assert auth_app.get("/me", headers=auth_headers(user)).status_code == 403
