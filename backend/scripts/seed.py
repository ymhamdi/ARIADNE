"""Idempotent seed of SYNTHETIC demo data (directory, demo accounts, Salma's continuity story).

    .venv\\Scripts\\python scripts\\seed.py                      (from backend/)
    .venv\\Scripts\\python scripts\\seed.py --reset --yes-delete-everything

* Applies pending migrations first (``alembic upgrade head``) unless ``--no-migrate``.
* Running it twice creates no duplicates: specialties are synchronised with the taxonomy, centres
  are matched by name, users by e-mail, each patient story is created only once.
* Refuses to run when ``ENVIRONMENT=production`` or when ``DEMO_PASSWORD`` is missing/weak.
* ``--reset`` drops and recreates the whole schema (and deletes the stored files of the dropped
  documents) - only together with the explicit ``--yes-delete-everything`` flag.
* Nothing pretends to be real: centres are ``synthetic_demo``, availability is never verified,
  consultations are ``is_simulated``, appointments ``simulated_demo``, the consultation
  preparation contains patient-entered items only (no AI output), no audit history is invented.
* Prints a summary (counts + demo e-mails); the password is never printed.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from typing import Any

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import func, inspect, select, text  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

import app.models  # noqa: E402,F401  (registers every table)
from app.core.config import get_settings  # noqa: E402
from app.core.security import hash_password, validate_password_strength  # noqa: E402
from app.core.taxonomy import GOVERNORATES_BY_NAME, SPECIALTIES  # noqa: E402
from app.core.time import TUNIS_TZ, utcnow  # noqa: E402
from app.database.base import Base  # noqa: E402
from app.models import (  # noqa: E402
    AccessPermission,
    AIInteraction,
    Appointment,
    AppointmentKind,
    AppointmentStatus,
    AuditLog,
    CarePlan,
    CarePlanStatus,
    CenterVerification,
    Consultation,
    ConsultationPreparation,
    ConsultationStatus,
    DoctorProfile,
    DoctorVerification,
    HealthcareCenter,
    HealthcareService,
    MedicalDocument,
    OcrStatus,
    PatientProfile,
    PreparationStatus,
    RecordSource,
    Reminder,
    Role,
    Specialty,
    TextSource,
    User,
)
from scripts import seed_data as data  # noqa: E402

DOCUMENTS_DIR = BACKEND_DIR / "demo_data" / "documents"
RESET_FLAG = "--yes-delete-everything"


class SeedRefusedError(RuntimeError):
    """The seed must not run in this configuration."""


@dataclass
class SeedReport:
    created: dict[str, int] = field(default_factory=dict)
    totals: dict[str, int] = field(default_factory=dict)
    emails: list[str] = field(default_factory=list)

    def add(self, key: str, count: int = 1) -> None:
        self.created[key] = self.created.get(key, 0) + count


def check_allowed(environment: str, demo_password: str | None) -> str:
    if environment == "production":
        raise SeedRefusedError(
            "Seed refusé : ENVIRONMENT=production (données fictives interdites)."
        )
    if not demo_password:
        raise SeedRefusedError("Seed refusé : DEMO_PASSWORD est vide (voir .env.example).")
    try:
        return validate_password_strength(demo_password)
    except ValueError as exc:
        raise SeedRefusedError(f"Seed refusé : DEMO_PASSWORD invalide - {exc}") from exc


# --------------------------------------------------------------------------------------------
# Directory
# --------------------------------------------------------------------------------------------


def sync_specialties(db: Session, report: SeedReport) -> None:
    existing = {s.code: s for s in db.scalars(select(Specialty))}
    for spec in SPECIALTIES:
        row = existing.get(spec.code)
        values = dict(name_fr=spec.name_fr, name_en=spec.name_en, name_ar=spec.name_ar)
        if row is None:
            db.add(
                Specialty(code=spec.code, synonyms=list(spec.synonyms), is_active=True, **values)
            )
            report.add("specialties")
        else:
            for key, value in values.items():
                setattr(row, key, value)
            row.synonyms = list(spec.synonyms)
    db.flush()


def seed_centers(db: Session, report: SeedReport) -> dict[str, HealthcareCenter]:
    centers = {c.name: c for c in db.scalars(select(HealthcareCenter))}
    per_governorate: dict[str, int] = {}
    for index, seed in enumerate(data.CENTERS, start=1):
        rank = per_governorate.get(seed.governorate, 0)
        per_governorate[seed.governorate] = rank + 1
        if seed.name in centers:
            continue
        reference = GOVERNORATES_BY_NAME[seed.governorate]
        dlat, dlon = data.OFFSETS[rank % len(data.OFFSETS)]
        availability = data.AVAILABILITY[seed.center_type]
        center = HealthcareCenter(
            name=seed.name,
            center_type=seed.center_type,
            governorate=seed.governorate,
            city=seed.city,
            address=f"Rue Démo n° {index}, {seed.city} (adresse fictive)",
            phone=f"+216 00 000 0{index:02d} (fictif)" if index % 2 else None,
            email=None,
            latitude=round(reference.latitude + dlat, 5),
            longitude=round(reference.longitude + dlon, 5),
            coordinates_are_approximate=True,
            languages=list(seed.languages),
            wheelchair_accessible=seed.wheelchair,
            public_transport_accessible=seed.transport,
            public_transport_info=seed.transport_info,
            parking_available=seed.parking,
            opening_hours=data.HOURS[seed.center_type],
            cnam_convention=seed.cnam,
            cost_info=seed.cost_info,
            source=data.SOURCE,
            source_url=None,
            verification_status=CenterVerification.synthetic_demo,
            verified_at=None,
            verification_note=data.VERIFICATION_NOTE,
            is_active=True,
        )
        for service in seed.services:
            center.services.append(
                HealthcareService(
                    specialty_code=service.specialty_code,
                    name=service.name,
                    service_type=service.service_type,
                    description=service.description,
                    telemedicine_available=service.telemedicine_available,
                    appointment_required=service.appointment_required,
                    availability_info=availability,
                    availability_verified_at=None,  # synthetic availability is never "verified"
                    is_active=True,
                )
            )
        db.add(center)
        centers[seed.name] = center
        report.add("healthcare_centers")
        report.add("healthcare_services", len(seed.services))
    db.flush()
    return centers


# --------------------------------------------------------------------------------------------
# Accounts
# --------------------------------------------------------------------------------------------


def seed_users(
    db: Session,
    report: SeedReport,
    password: str,
    centers: dict[str, HealthcareCenter],
    now: datetime,
) -> dict[str, User]:
    users = {
        u.email: u
        for u in db.scalars(select(User).where(User.email.in_([s.email for s in data.USERS])))
    }
    password_hash: str | None = None
    for seed in data.USERS:
        if seed.email in users:
            continue
        password_hash = password_hash or hash_password(password)
        user = User(
            email=seed.email,
            password_hash=password_hash,
            role=seed.role,
            full_name=seed.full_name,
            is_active=True,
        )
        if seed.role == Role.patient:
            user.patient_profile = PatientProfile(
                birth_year=seed.birth_year,
                governorate=seed.governorate,
                city=seed.city,
                accessibility_needs=list(seed.accessibility_needs),
            )
        if seed.role == Role.doctor:
            admin = users.get(data.ADMIN.email)
            practice = centers.get(seed.practice_center) if seed.practice_center else None
            user.doctor_profile = DoctorProfile(
                specialty_code=seed.specialty_code,
                license_number=seed.license_number,
                practice_center_id=practice.id if practice else None,
                verification_status=(
                    DoctorVerification.verified if seed.verified else DoctorVerification.pending
                ),
                verified_at=now - timedelta(days=30) if seed.verified else None,
                verified_by_id=admin.id if seed.verified and admin else None,
                verification_note=data.DOCTOR_VERIFICATION_NOTE if seed.verified else None,
            )
        db.add(user)
        db.flush()
        users[seed.email] = user
        report.add("users")
    return users


# --------------------------------------------------------------------------------------------
# Documents
# --------------------------------------------------------------------------------------------


def extract_text(
    content: bytes, mime_type: str, *, use_app: bool
) -> tuple[str | None, TextSource, OcrStatus]:
    """Text of a demo file: the app's extractor when available, else PyMuPDF's text layer."""
    if use_app:
        try:
            from app.services.text_extraction import extract_text as app_extract
        except ImportError:
            app_extract = None
        if app_extract is not None:
            result = app_extract(content, mime_type)
            text_value = (result.text or "").strip() or None
            return text_value, TextSource(result.text_source), OcrStatus(result.ocr_status)
    if mime_type == "application/pdf":
        import pymupdf

        with pymupdf.open(stream=content, filetype="pdf") as doc:
            text_value = "\n".join(page.get_text() for page in doc).strip()
        if text_value:
            return text_value, TextSource.pdf_text, OcrStatus.not_needed
        return None, TextSource.none, OcrStatus.no_text_found
    return None, TextSource.none, OcrStatus.unavailable  # images: no OCR in the seed


@dataclass
class _Context:
    db: Session
    report: SeedReport
    now: datetime
    documents_dir: Path
    use_app_extraction: bool
    stored: list[str] = field(default_factory=list)  # files written by this run (cleanup on error)


def add_document(
    ctx: _Context,
    patient: User,
    seed: data.DocumentSeed,
    *,
    consultation: Consultation | None = None,
) -> MedicalDocument:
    from app.services import storage

    content = (ctx.documents_dir / seed.filename).read_bytes()
    stored_filename = storage.save_file(content)
    ctx.stored.append(stored_filename)
    text_value, text_source, ocr_status = extract_text(
        content, seed.mime_type, use_app=ctx.use_app_extraction
    )
    document = MedicalDocument(
        patient_id=patient.id,
        consultation_id=consultation.id if consultation else None,
        title=seed.title,
        category=seed.category,
        document_date=date.fromisoformat(seed.document_date),
        notes=data.DOCUMENT_NOTE,
        original_filename=seed.filename,
        stored_filename=stored_filename,
        mime_type=seed.mime_type,
        size_bytes=len(content),
        sha256=hashlib.sha256(content).hexdigest(),
        is_encrypted=True,
        text_content=text_value,
        text_source=text_source,
        ocr_status=ocr_status,
    )
    ctx.db.add(document)
    ctx.db.flush()
    ctx.report.add("medical_documents")
    return document


# --------------------------------------------------------------------------------------------
# Stories
# --------------------------------------------------------------------------------------------


def _local(day: date, hour: int, minute: int = 0) -> datetime:
    return datetime.combine(day, time(hour, minute), tzinfo=TUNIS_TZ).astimezone(UTC)


def _add_months(day: date, months: int) -> date:
    month_index = day.month - 1 + months
    year, month = day.year + month_index // 12, month_index % 12 + 1
    for candidate in (day.day, 30, 29, 28):
        try:
            return date(year, month, min(day.day, candidate))
        except ValueError:
            continue
    raise ValueError(day)  # pragma: no cover


def story_dates(now: datetime) -> dict[str, date]:
    """Dates of Salma's story. During the hackathon period they are the dates printed on the
    demo documents (GP 03/09/2026, lab 24/09/2026, cardiology 02/10/2026); otherwise the same
    story is shifted relative to ``now`` so that the follow-up stays in the future."""
    cardiology = date(2026, 10, 2)
    if not 20 <= (now.astimezone(TUNIS_TZ).date() - cardiology).days <= 100:
        cardiology = now.astimezone(TUNIS_TZ).date() - timedelta(days=60)
    return {
        "gp": cardiology - timedelta(days=29),
        "cardiology": cardiology,
        "follow_up": _add_months(cardiology, 4),  # "Contrôle dans 4 mois" (cardiology report)
    }


def _item(ref: str, text_value: str) -> dict[str, Any]:
    return {
        "id": ref,
        "text": text_value,
        "origin": "patient",
        "refs": [ref],
        "quote": None,
        "edited": False,
    }


def seed_salma_story(
    ctx: _Context, users: dict[str, User], centers: dict[str, HealthcareCenter]
) -> bool:
    db, now = ctx.db, ctx.now
    salma, karim = users[data.SALMA.email], users[data.KARIM.email]
    leila, youssef = users[data.LEILA.email], users[data.YOUSSEF.email]
    if db.scalar(select(func.count()).where(Consultation.patient_id == salma.id)):
        return False
    dates = story_dates(now)
    gafsa_centre = centers["Centre de santé de base Démo Oasis (fictif)"]
    karim_centre = centers["Centre Médical Démo Méridien (fictif)"]

    gp_visit = Consultation(
        patient_id=salma.id,
        center_id=gafsa_centre.id,
        provider_name="Médecin généraliste du centre (fictif)",
        specialty_code="general_medicine",
        consulted_at=_local(dates["gp"], 9, 30),
        reason="Suivi de la tension artérielle (donnée simulée)",
        notes="Bilan sanguin et avis cardiologique demandés par le médecin (noté par la patiente).",
        status=ConsultationStatus.done,
        source=RecordSource.patient,
        is_simulated=True,
        created_by_id=salma.id,
    )
    cardiology_visit = Consultation(
        patient_id=salma.id,
        doctor_id=karim.id,
        center_id=karim_centre.id,
        provider_name=karim.full_name,
        specialty_code="cardiology",
        consulted_at=_local(dates["cardiology"], 10, 0),
        reason="Avis cardiologique demandé par le médecin généraliste (donnée simulée)",
        notes="Compte rendu et ordonnance ajoutés à mes documents (noté par la patiente).",
        outcome_summary="Contrôle dans 4 mois avec bilan lipidique (voir la consigne du médecin).",
        status=ConsultationStatus.done,
        source=RecordSource.patient,
        is_simulated=True,
        created_by_id=salma.id,
    )
    db.add_all([gp_visit, cardiology_visit])
    db.flush()
    ctx.report.add("consultations", 2)

    report_doc = add_document(ctx, salma, data.CARDIO_REPORT_DOC, consultation=cardiology_visit)
    lab_doc = add_document(ctx, salma, data.LAB_RESULTS_DOC, consultation=gp_visit)
    add_document(ctx, salma, data.PRESCRIPTION_DOC, consultation=cardiology_visit)

    follow_up = dates["follow_up"]
    doctor_plan = CarePlan(
        patient_id=salma.id,
        consultation_id=cardiology_visit.id,
        author_id=karim.id,
        author_role=Role.doctor,
        author_name=karim.full_name,
        title="Contrôle cardiologique",
        instructions=data.CARE_PLAN_INSTRUCTIONS,
        follow_up_date=follow_up,
        status=CarePlanStatus.active,
    )
    patient_plan = CarePlan(
        patient_id=salma.id,
        author_id=salma.id,
        author_role=Role.patient,
        author_name=salma.full_name,
        title="Faire le bilan lipidique avant le contrôle",
        instructions=(
            "Noté par moi : faire la prise de sang à jeun au laboratoire de Metlaoui environ deux "
            "semaines avant le contrôle. (Donnée fictive.)"
        ),
        follow_up_date=follow_up - timedelta(days=14),
        status=CarePlanStatus.active,
    )
    db.add_all([doctor_plan, patient_plan])
    db.flush()
    ctx.report.add("care_plans", 2)

    past = Appointment(
        patient_id=salma.id,
        center_id=karim_centre.id,
        provider_name=karim.full_name,
        specialty_code="cardiology",
        scheduled_at=_local(dates["cardiology"], 10, 0),
        status=AppointmentStatus.done,
        kind=AppointmentKind.simulated_demo,
        notes="Rendez-vous simulé (démonstration).",
    )
    upcoming = Appointment(
        patient_id=salma.id,
        care_plan_id=doctor_plan.id,
        center_id=karim_centre.id,
        provider_name=karim.full_name,
        specialty_code="cardiology",
        scheduled_at=_local(follow_up, 11, 0),
        status=AppointmentStatus.planned,
        kind=AppointmentKind.simulated_demo,
        notes="Rendez-vous simulé : WASSEL CARE ne prend aucun rendez-vous réel.",
    )
    db.add_all([past, upcoming])
    db.flush()
    ctx.report.add("appointments", 2)

    db.add_all(
        [
            Reminder(
                patient_id=salma.id,
                title="Faire le bilan lipidique (à jeun) avant le contrôle",
                remind_at=_local(follow_up - timedelta(days=14), 8, 0),
                care_plan_id=doctor_plan.id,
            ),
            Reminder(
                patient_id=salma.id,
                title="Préparer mes questions pour le Dr Karim Démo",
                remind_at=_local(follow_up - timedelta(days=2), 18, 0),
                appointment_id=upcoming.id,
            ),
        ]
    )
    ctx.report.add("reminders", 2)

    symptom_start = (now.astimezone(TUNIS_TZ).date() - timedelta(days=25)).isoformat()
    preparation = ConsultationPreparation(
        patient_id=salma.id,
        appointment_id=upcoming.id,
        title="Préparation du contrôle cardiologique (démo)",
        status=PreparationStatus.ready,
        inputs={
            "reason": data.PREP_REASON,
            "symptoms": [{"text": data.PREP_SYMPTOM, "started_on": symptom_start, "notes": None}],
            "questions": list(data.PREP_QUESTIONS),
            "info_to_share": [data.PREP_INFO],
            "document_ids": [report_doc.id, lab_doc.id],
            "consultation_ids": [cardiology_visit.id],
        },
        # Patient-entered items only: no AI draft is pretended (ai_draft / ai_meta stay null).
        content={
            "summary": "Préparation rédigée par la patiente (aucun contenu généré par l'IA).",
            "reason": _item("R", data.PREP_REASON),
            "symptoms": [_item("S1", f"{data.PREP_SYMPTOM} (depuis le {symptom_start})")],
            "history": [],
            "questions": [_item(f"Q{i}", q) for i, q in enumerate(data.PREP_QUESTIONS, start=1)],
            "to_communicate": [_item("I1", data.PREP_INFO)],
            "gaps": [],
        },
        ai_draft=None,
        ai_meta=None,
        validation=None,
        generated_at=None,
    )
    db.add(preparation)
    db.flush()
    ctx.report.add("consultation_preparations")

    karim_grant = AccessPermission(
        patient_id=salma.id,
        grantee_id=karim.id,
        purpose="Suivi cardiologique (démo)",
        share_followup=True,
        can_download=False,
        can_add_careplan=True,
        expires_at=now + timedelta(days=30),
        created_at=now - timedelta(days=7),
    )
    karim_grant.documents.extend([report_doc, lab_doc])
    karim_grant.preparations.append(preparation)
    caregiver_grant = AccessPermission(
        patient_id=salma.id,
        grantee_id=youssef.id,
        purpose="Aide pour organiser les rendez-vous (démo)",
        share_followup=True,
        created_at=now - timedelta(days=20),
    )
    revoked_grant = AccessPermission(
        patient_id=salma.id,
        grantee_id=leila.id,
        purpose="Avis en endocrinologie, accès retiré par la patiente (démo)",
        expires_at=now + timedelta(days=10),
        revoked_at=now - timedelta(days=5),
        created_at=now - timedelta(days=20),
    )
    revoked_grant.documents.append(lab_doc)
    db.add_all([karim_grant, caregiver_grant, revoked_grant])
    db.flush()
    ctx.report.add("access_permissions", 3)
    return True


def seed_hedi_story(ctx: _Context, users: dict[str, User]) -> bool:
    hedi, leila = users[data.HEDI.email], users[data.LEILA.email]
    if ctx.db.scalar(select(func.count()).where(MedicalDocument.patient_id == hedi.id)):
        return False
    document = add_document(ctx, hedi, data.GLYCEMIA_DOC)
    grant = AccessPermission(
        patient_id=hedi.id,
        grantee_id=leila.id,
        purpose="Avis en endocrinologie-diabétologie (démo)",
        share_followup=True,
        can_download=True,
        can_add_careplan=True,
        expires_at=ctx.now + timedelta(days=60),
        created_at=ctx.now - timedelta(days=2),
    )
    grant.documents.append(document)
    ctx.db.add(grant)
    ctx.db.flush()
    ctx.report.add("access_permissions")
    return True


# --------------------------------------------------------------------------------------------
# Entry points
# --------------------------------------------------------------------------------------------

COUNTED = {
    "specialties": Specialty,
    "healthcare_centers": HealthcareCenter,
    "healthcare_services": HealthcareService,
    "users": User,
    "consultations": Consultation,
    "medical_documents": MedicalDocument,
    "care_plans": CarePlan,
    "appointments": Appointment,
    "reminders": Reminder,
    "consultation_preparations": ConsultationPreparation,
    "access_permissions": AccessPermission,
    "audit_logs": AuditLog,
    "ai_interactions": AIInteraction,
}


def seed_database(
    db: Session,
    *,
    demo_password: str | None,
    environment: str | None = None,
    now: datetime | None = None,
    documents_dir: Path = DOCUMENTS_DIR,
    use_app_text_extraction: bool = True,
) -> SeedReport:
    """Seed everything in ONE transaction (committed at the end). Safe to run repeatedly."""
    settings = get_settings()
    password = check_allowed(environment or settings.environment, demo_password)
    if not settings.document_encryption_key:
        raise SeedRefusedError(
            "Seed refusé : DOCUMENT_ENCRYPTION_KEY manquante (lancez scripts/bootstrap_env.py)."
        )
    ctx = _Context(db, SeedReport(), now or utcnow(), documents_dir, use_app_text_extraction)
    try:
        sync_specialties(db, ctx.report)
        centers = seed_centers(db, ctx.report)
        users = seed_users(db, ctx.report, password, centers, ctx.now)
        seed_salma_story(ctx, users, centers)
        seed_hedi_story(ctx, users)
        db.commit()
    except BaseException:
        db.rollback()
        from app.services import storage

        for stored_filename in ctx.stored:  # no orphan encrypted files
            storage.delete_file(stored_filename)
        raise
    ctx.report.totals = {
        name: db.scalar(select(func.count()).select_from(model)) or 0
        for name, model in COUNTED.items()
    }
    ctx.report.emails = [u.email for u in data.USERS]
    return ctx.report


def run_migrations(database_url: str) -> None:
    from alembic import command
    from alembic.config import Config

    cfg = Config(
        str(BACKEND_DIR / "alembic.ini"),
        cmd_opts=argparse.Namespace(x=[f"url={database_url}"]),
    )
    cfg.attributes["configure_logger"] = False
    command.upgrade(cfg, "head")


def reset_schema(database_url: str) -> int:
    """Drop every application table (and the stored files of their documents)."""
    from app.database.session import build_engine
    from app.services import storage

    engine = build_engine(database_url)
    deleted = 0
    try:
        if inspect(engine).has_table("medical_documents"):
            with engine.connect() as conn:
                names = conn.execute(
                    text("SELECT stored_filename FROM medical_documents")
                ).scalars()
                for name in names:
                    try:
                        storage.delete_file(name)
                        deleted += 1
                    except Exception:  # noqa: BLE001,S112 - a malformed name must not stop the reset
                        continue
        Base.metadata.drop_all(engine)
        with engine.begin() as conn:
            conn.execute(text("DROP TABLE IF EXISTS alembic_version"))
    finally:
        engine.dispose()
    return deleted


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(description="Synthetic demo data for WASSEL CARE")
    parser.add_argument("--reset", action="store_true", help="drop and recreate the schema first")
    parser.add_argument(
        RESET_FLAG,
        dest="confirm_reset",
        action="store_true",
        help="required with --reset: confirms that ALL data will be deleted",
    )
    parser.add_argument("--no-migrate", action="store_true", help="do not run alembic upgrade head")
    parser.add_argument("--database-url", help="override DATABASE_URL")
    args = parser.parse_args(argv)

    settings = get_settings()
    url = args.database_url or settings.database_url
    try:
        check_allowed(settings.environment, settings.demo_password)
        if args.reset:
            if not args.confirm_reset:
                raise SeedRefusedError(
                    f"--reset supprime TOUTES les données : ajoutez {RESET_FLAG}."
                )
            print(f"reset: schema dropped, {reset_schema(url)} stored file(s) deleted")
        if not args.no_migrate:
            run_migrations(url)
        from app.database.session import build_engine

        engine = build_engine(url)
        try:
            with Session(engine, expire_on_commit=False) as db:
                report = seed_database(db, demo_password=settings.demo_password)
        finally:
            engine.dispose()
    except SeedRefusedError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    print("WASSEL CARE - synthetic demo data (no real person, institution or availability)")
    print(
        "created in this run: "
        + (", ".join(f"{k}={v}" for k, v in report.created.items()) or "nothing (already seeded)")
    )
    print("totals: " + ", ".join(f"{k}={v}" for k, v in report.totals.items()))
    print("demo accounts (password = DEMO_PASSWORD from .env, not displayed):")
    for email in report.emails:
        print(f"  - {email}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
