"""Synthetic seed (scripts/seed.py): content rules, demo storyline, idempotency, refusals.

Most checks run on one module-scoped in-memory SQLite database; ``test_seed_on_the_test_database``
uses the shared ``db`` fixture, i.e. PostgreSQL when ``TEST_DATABASE_URL`` is set. Text extraction
uses the seed's own PyMuPDF reader (``use_app_text_extraction=False``) so these tests do not depend
on another workstream's module.
"""

from __future__ import annotations

import hashlib
import re
from collections import defaultdict
from collections.abc import Iterator
from datetime import UTC, date, datetime
from pathlib import Path

import pymupdf
import pytest
from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import verify_password
from app.core.taxonomy import GOVERNORATE_NAMES, GOVERNORATES_BY_NAME, SPECIALTIES, haversine_km
from app.core.time import utcnow
from app.database.base import Base
from app.database.session import build_engine
from app.models import (
    AccessPermission,
    AppointmentKind,
    AppointmentStatus,
    CenterType,
    CenterVerification,
    DoctorVerification,
    GrantStatus,
    HealthcareCenter,
    OcrStatus,
    PreparationStatus,
    Role,
    ServiceType,
    TextSource,
    User,
)
from app.schemas.preparations import PreparationContent, PreparationInputs
from app.services import storage
from app.services.directory_service import SearchQuery, resolve_location, search
from scripts import bootstrap_env, make_demo_documents, seed_data
from scripts.seed import SeedRefusedError, seed_database, story_dates

DEMO_PASSWORD = "DemoPassword2026"
INTERIOR = (
    "Gafsa", "Kasserine", "Sidi Bouzid", "Tataouine", "Kébili", "Tozeur", "Siliana", "Le Kef",
    "Jendouba",
)  # fmt: skip
REAL_NAMES = (
    "charles nicolle", "rabta", "sahloul", "hedi chaker", "hédi chaker", "bourguiba",
    "farhat hached", "mongi slim", "thameur", "aziza othmana", "taher sfar", "ibn el jazzar",
)  # fmt: skip
FICTIONAL_PHONE = re.compile(r"^\+216 00 000 0\d{2} \(fictif\)$")


@pytest.fixture(scope="module")
def seeded() -> Iterator[tuple[Session, dict[str, int]]]:
    engine = build_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine, expire_on_commit=False) as session:
        report = seed_database(session, demo_password=DEMO_PASSWORD, use_app_text_extraction=False)
        yield session, report.totals
    engine.dispose()


def _centers(db: Session) -> list[HealthcareCenter]:
    return list(db.scalars(select(HealthcareCenter)))


def _specialties_by_governorate(db: Session) -> dict[str, set[str]]:
    found: dict[str, set[str]] = defaultdict(set)
    for center in _centers(db):
        found[center.governorate].update(s.specialty_code for s in center.services)
    return found


def test_directory_is_synthetic_and_covers_every_governorate(seeded) -> None:
    db, totals = seeded
    centers = _centers(db)
    assert len(centers) >= 40 and totals["healthcare_centers"] == len(centers)
    assert totals["specialties"] == len(SPECIALTIES)
    assert {c.governorate for c in centers} == set(GOVERNORATE_NAMES)
    assert len({c.name for c in centers}) == len(centers)
    for c in centers:
        assert c.verification_status == CenterVerification.synthetic_demo and c.verified_at is None
        assert c.source == seed_data.SOURCE and c.coordinates_are_approximate
        assert "Démo" in c.name and re.search(r"\(ficti(?:f|ve)\)", c.name), c.name
        assert not any(real in c.name.lower() for real in REAL_NAMES), c.name
        assert c.phone is None or FICTIONAL_PHONE.match(c.phone), c.phone
        assert c.email is None
        for text_value in (c.opening_hours, c.cost_info, c.public_transport_info):
            assert text_value is None or "(donnée fictive)" in text_value
        reference = GOVERNORATES_BY_NAME[c.governorate]
        assert haversine_km(reference.latitude, reference.longitude, c.latitude, c.longitude) < 5
        assert 2 <= len(c.services) <= 6
        for service in c.services:
            assert service.availability_verified_at is None  # never "verified"
            assert (
                service.availability_info is None or "(donnée fictive)" in service.availability_info
            )
    # realistic mix of known / unknown accessibility flags (None = unknown)
    for attribute in ("wheelchair_accessible", "public_transport_accessible", "cnam_convention"):
        assert {getattr(c, attribute) for c in centers} == {True, False, None}, attribute


def test_directory_supports_the_demo_storyline(seeded) -> None:
    db, _ = seeded
    by_gov = _specialties_by_governorate(db)
    assert not {"cardiology", "neurology"} & by_gov["Gafsa"]
    for governorate in ("Sfax", "Sousse"):
        assert {"cardiology", "endocrinology_diabetology"} <= by_gov[governorate]

    centers = _centers(db)
    tunis_cardio = [
        c
        for c in centers
        if c.governorate == "Tunis" and any(s.specialty_code == "cardiology" for s in c.services)
    ]
    profiles = {
        (
            c.public_transport_accessible,
            c.wheelchair_accessible,
            c.cnam_convention,
            tuple(c.languages),
        )
        for c in tunis_cardio
    }
    assert len(tunis_cardio) >= 3 and len(profiles) == len(tunis_cardio)

    assert any(
        s.specialty_code == "endocrinology_diabetology"
        and s.service_type == ServiceType.follow_up_program
        and s.telemedicine_available is True
        for c in centers
        if c.governorate == "Sousse"
        for s in c.services
    )
    for governorate in INTERIOR:
        assert any(
            c.center_type == CenterType.primary_care_center
            and any(s.specialty_code == "general_medicine" for s in c.services)
            for c in centers
            if c.governorate == governorate
        ), governorate
    assert sum("laboratory" in by_gov[g] and "radiology" in by_gov[g] for g in INTERIOR) >= 4

    # "cardiologue à Gafsa": no local result, nearby centres ranked by distance
    outcome = search(
        db, SearchQuery(specialty_code="cardiology", location=resolve_location(db, "Gafsa"))
    )
    distances = [r.distance_km for r in outcome.nearby_results]
    assert outcome.results == [] and len(distances) >= 3 and distances == sorted(distances)
    assert outcome.nearby_results[0].center.governorate in {"Kasserine", "Sidi Bouzid"}


def test_demo_accounts(seeded) -> None:
    db, _ = seeded
    users = {u.email: u for u in db.scalars(select(User))}
    assert set(users) == {s.email for s in seed_data.USERS}
    assert all(email.endswith("@example.com") for email in users)
    assert verify_password(DEMO_PASSWORD, users["patient.demo@example.com"].password_hash)
    roles = {email: u.role for email, u in users.items()}
    assert roles["admin.demo@example.com"] == Role.admin
    assert roles["aidant.demo@example.com"] == Role.caregiver

    salma = users["patient.demo@example.com"]
    assert salma.full_name == "Salma Démo" and salma.patient_profile.governorate == "Gafsa"
    assert salma.patient_profile.birth_year == 1968
    assert salma.patient_profile.accessibility_needs == ["public_transport"]
    assert users["patient2.demo@example.com"].patient_profile.governorate == "Kasserine"

    karim = users["dr.demo@example.com"].doctor_profile
    assert karim.verification_status == DoctorVerification.verified
    assert karim.specialty_code == "cardiology" and karim.practice_center.governorate == "Tunis"
    leila = users["dr.endo.demo@example.com"].doctor_profile
    assert leila.verification_status == DoctorVerification.verified
    assert leila.specialty_code == "endocrinology_diabetology"
    pending = users["dr.pending.demo@example.com"].doctor_profile
    assert pending.verification_status == DoctorVerification.pending and pending.verified_at is None


def test_salma_story_is_simulated_encrypted_and_patient_authored(seeded) -> None:
    db, totals = seeded
    users = {u.email: u for u in db.scalars(select(User))}
    salma, karim = users["patient.demo@example.com"], users["dr.demo@example.com"]
    now = utcnow()
    today = now.date()

    from app.models import (
        Appointment,
        CarePlan,
        Consultation,
        ConsultationPreparation,
        MedicalDocument,
        Reminder,
    )

    def mine(model):
        return list(db.scalars(select(model).where(model.patient_id == salma.id)))

    consultations = mine(Consultation)
    assert len(consultations) == 2 and all(c.is_simulated for c in consultations)
    assert {c.center.governorate for c in consultations} == {"Gafsa", "Tunis"}
    assert any(c.doctor_id == karim.id for c in consultations)

    documents = mine(MedicalDocument)
    assert len(documents) == 3
    for doc in documents:
        original = (make_demo_documents.OUTPUT_DIR / doc.original_filename).read_bytes()
        on_disk = storage.raw_encrypted_bytes(doc.stored_filename)
        assert original[:64] not in on_disk and b"FICTIF" not in on_disk  # encrypted at rest
        assert storage.read_file(doc.stored_filename) == original
        assert doc.sha256 == hashlib.sha256(original).hexdigest() and doc.is_encrypted
        if doc.mime_type == "application/pdf":
            assert doc.text_source == TextSource.pdf_text
            assert make_demo_documents.BANNER in doc.text_content
        else:
            assert doc.text_content is None and doc.ocr_status == OcrStatus.unavailable

    plans = mine(CarePlan)
    doctor_plan = next(p for p in plans if p.author_role == Role.doctor)
    assert doctor_plan.author_id == karim.id and doctor_plan.follow_up_date > today
    assert "bilan lipidique" in doctor_plan.instructions
    assert any(p.author_role == Role.patient for p in plans)

    appointments = mine(Appointment)
    assert {a.kind for a in appointments} == {AppointmentKind.simulated_demo}
    assert {a.status for a in appointments} == {AppointmentStatus.done, AppointmentStatus.planned}
    assert any(a.scheduled_at > now for a in appointments)
    assert (
        all(r.remind_at > now and not r.is_done for r in mine(Reminder))
        and len(mine(Reminder)) == 2
    )

    (preparation,) = mine(ConsultationPreparation)
    assert preparation.status == PreparationStatus.ready
    assert preparation.ai_draft is None and preparation.ai_meta is None
    PreparationInputs.model_validate(preparation.inputs)
    content = PreparationContent.model_validate(preparation.content)
    items = [content.reason, *content.symptoms, *content.questions, *content.to_communicate]
    assert items and {item.origin for item in items} == {"patient"}

    grants = {(g.patient.email, g.grantee.email): g for g in db.scalars(select(AccessPermission))}
    salma_email = "patient.demo@example.com"
    karim_grant = grants[(salma_email, "dr.demo@example.com")]
    assert karim_grant.status == GrantStatus.active and len(karim_grant.documents) == 2
    assert karim_grant.preparation_ids == [preparation.id]
    assert karim_grant.share_followup and karim_grant.can_add_careplan
    assert not karim_grant.can_download
    caregiver_grant = grants[(salma_email, "aidant.demo@example.com")]
    assert caregiver_grant.status == GrantStatus.active and caregiver_grant.share_followup
    assert grants[(salma_email, "dr.endo.demo@example.com")].status == GrantStatus.revoked
    assert [key for key, g in grants.items() if g.status == GrantStatus.revoked] == [
        (salma_email, "dr.endo.demo@example.com")
    ]
    hedi_grant = grants[("patient2.demo@example.com", "dr.endo.demo@example.com")]
    assert hedi_grant.status == GrantStatus.active and len(hedi_grant.documents) == 1

    # real audit entries come from real use only; no AI output is pretended
    assert totals["audit_logs"] == 0 and totals["ai_interactions"] == 0


def test_seed_is_idempotent(seeded) -> None:
    db, totals = seeded
    report = seed_database(db, demo_password=DEMO_PASSWORD, use_app_text_extraction=False)
    assert report.created == {} and report.totals == totals


def test_seed_refuses_without_password_in_production_or_with_a_weak_password(seeded) -> None:
    db, _ = seeded
    for kwargs in (
        {"demo_password": None},
        {"demo_password": ""},
        {"demo_password": DEMO_PASSWORD, "environment": "production"},
        {"demo_password": "short"},
    ):
        with pytest.raises(SeedRefusedError):
            seed_database(db, **kwargs)


def test_seed_on_the_test_database(db: Session) -> None:
    """Same seed through the shared fixture (PostgreSQL when TEST_DATABASE_URL is set)."""
    first = seed_database(db, demo_password=DEMO_PASSWORD, use_app_text_extraction=False)
    second = seed_database(db, demo_password=DEMO_PASSWORD, use_app_text_extraction=False)
    assert first.created["healthcare_centers"] == len(seed_data.CENTERS)
    assert second.created == {} and second.totals == first.totals
    assert first.totals["medical_documents"] == 4 and first.totals["access_permissions"] == 4


def test_story_dates_keep_the_follow_up_in_the_future() -> None:
    for now in (datetime(2026, 11, 30, 12, tzinfo=UTC), datetime(2027, 6, 1, 12, tzinfo=UTC)):
        dates = story_dates(now)
        assert dates["gp"] < dates["cardiology"] < now.date() < dates["follow_up"]
    assert story_dates(datetime(2026, 12, 4, tzinfo=UTC))["cardiology"] == date(2026, 10, 2)


def test_demo_documents_are_fictional_on_every_page(tmp_path: Path) -> None:
    generated = make_demo_documents.generate(tmp_path)
    for directory in (tmp_path, make_demo_documents.OUTPUT_DIR):
        for path in sorted(directory.glob("*.pdf")):
            with pymupdf.open(path) as doc:
                assert all(make_demo_documents.BANNER in page.get_text() for page in doc), path
    assert {p.name for p in generated} == set(make_demo_documents.BUILDERS)
    with Image.open(make_demo_documents.OUTPUT_DIR / make_demo_documents.PRESCRIPTION) as image:
        assert image.format == "PNG" and image.size == (1240, 1754)


def test_bootstrap_env_fills_placeholders_and_never_overwrites(tmp_path: Path) -> None:
    example = tmp_path / ".env.example"
    example.write_text(
        "ENVIRONMENT=development\nJWT_SECRET_KEY=\nDOCUMENT_ENCRYPTION_KEY=change-me\n",
        encoding="utf-8",
    )
    env = tmp_path / ".env"
    actions = bootstrap_env.bootstrap(env, example)
    values = dict(line.split("=", 1) for line in env.read_text(encoding="utf-8").splitlines())
    assert len(values["JWT_SECRET_KEY"]) >= 32 and values["ENVIRONMENT"] == "development"
    assert values["DOCUMENT_ENCRYPTION_KEY"] != "change-me" and values["POSTGRES_PASSWORD"]
    assert not any(secret in " ".join(actions) for secret in values.values() if len(secret) > 20)

    kept = "a-real-value-chosen-by-the-developer-0123456789"
    env.write_text(env.read_text(encoding="utf-8").replace(values["JWT_SECRET_KEY"], kept), "utf-8")
    bootstrap_env.bootstrap(env, example)
    assert f"JWT_SECRET_KEY={kept}" in env.read_text(encoding="utf-8")
    assert values["DOCUMENT_ENCRYPTION_KEY"] in env.read_text(encoding="utf-8")
