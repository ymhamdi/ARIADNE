"""Care continuity for patients: consultations, care plans, appointments, reminders, timeline.

Rules:
* Every function works on one patient's rows; every referenced id (consultation, care plan,
  appointment) must belong to that patient and every centre must exist → 404 otherwise.
* Provenance is preserved: clinician-provided items (care plans authored by a doctor,
  consultations with ``source = clinician``) are read-only for patients except their ``status``
  (403 ``clinician_item_readonly``), and patients may delete only their own items.
* WASSEL CARE never books real appointments: appointments created through the API are always the
  patient's own records (``kind = patient_recorded``); ``simulated_demo`` comes from seed data only.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, time
from typing import Any, Literal

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.taxonomy import specialty_name_fr
from app.core.time import TUNIS_TZ, ensure_utc, utcnow
from app.models.directory import HealthcareCenter
from app.models.enums import AppointmentKind, AppointmentStatus, RecordSource, Role
from app.models.records import Appointment, CarePlan, Consultation, MedicalDocument, Reminder
from app.models.user import User
from app.schemas.care import (
    AppointmentCreate,
    AppointmentUpdate,
    CarePlanCreate,
    CarePlanUpdate,
    ConsultationCreate,
    ConsultationUpdate,
    ReminderCreate,
    ReminderUpdate,
    TimelineEvent,
)

FOLLOW_UP_LOCAL_HOUR = 9  # a follow-up date is placed at 09:00 Africa/Tunis on the timeline

DOCUMENT_CATEGORY_LABELS_FR = {
    "medical_report": "Compte rendu médical",
    "lab_result": "Résultat d'analyse",
    "prescription": "Ordonnance",
    "exam_report": "Compte rendu d'examen",
    "other": "Autre document",
}

_READONLY_MESSAGE = (
    "Cet élément a été fourni par un professionnel de santé : vous pouvez seulement modifier "
    "son statut."
)


# --------------------------------------------------------------------------------------------
# Ownership helpers (also used by document_service and sharing_service)
# --------------------------------------------------------------------------------------------


def get_consultation(db: Session, patient_id: int, consultation_id: int) -> Consultation:
    item = db.get(Consultation, consultation_id)
    if item is None or item.patient_id != patient_id:
        raise AppError(404, "consultation_not_found", "Consultation introuvable.")
    return item


def get_care_plan(db: Session, patient_id: int, care_plan_id: int) -> CarePlan:
    item = db.get(CarePlan, care_plan_id)
    if item is None or item.patient_id != patient_id:
        raise AppError(404, "care_plan_not_found", "Consigne de suivi introuvable.")
    return item


def get_appointment(db: Session, patient_id: int, appointment_id: int) -> Appointment:
    item = db.get(Appointment, appointment_id)
    if item is None or item.patient_id != patient_id:
        raise AppError(404, "appointment_not_found", "Rendez-vous introuvable.")
    return item


def get_reminder(db: Session, patient_id: int, reminder_id: int) -> Reminder:
    item = db.get(Reminder, reminder_id)
    if item is None or item.patient_id != patient_id:
        raise AppError(404, "reminder_not_found", "Rappel introuvable.")
    return item


def ensure_center_exists(db: Session, center_id: int) -> None:
    if db.get(HealthcareCenter, center_id) is None:
        raise AppError(404, "center_not_found", "Établissement introuvable.")


def _changes(item: object, data: BaseModel, required: frozenset[str]) -> dict[str, Any]:
    """PATCH body fields whose value differs from the stored one.

    ``null`` is ignored for required columns; it clears optional ones.
    """
    changes: dict[str, Any] = {}
    for name in data.model_fields_set:
        value = getattr(data, name)
        if value is None and name in required:
            continue
        current = getattr(item, name)
        if isinstance(current, datetime) and isinstance(value, datetime):
            current, value = ensure_utc(current), ensure_utc(value)
        if current != value:
            changes[name] = value
    return changes


def _apply(item: object, changes: dict[str, Any]) -> None:
    for name, value in changes.items():
        setattr(item, name, value)


def _check_references(
    db: Session,
    patient_id: int,
    *,
    consultation_id: int | None = None,
    care_plan_id: int | None = None,
    appointment_id: int | None = None,
    center_id: int | None = None,
) -> None:
    if consultation_id is not None:
        get_consultation(db, patient_id, consultation_id)
    if care_plan_id is not None:
        get_care_plan(db, patient_id, care_plan_id)
    if appointment_id is not None:
        get_appointment(db, patient_id, appointment_id)
    if center_id is not None:
        ensure_center_exists(db, center_id)


def _save(db: Session, item: object) -> None:
    db.add(item)
    db.commit()


def _delete(db: Session, item: object) -> None:
    db.delete(item)
    db.commit()


# --------------------------------------------------------------------------------------------
# Consultations
# --------------------------------------------------------------------------------------------


def list_consultations(db: Session, patient_id: int) -> list[Consultation]:
    stmt = (
        select(Consultation)
        .where(Consultation.patient_id == patient_id)
        .order_by(Consultation.consulted_at.desc(), Consultation.id.desc())
    )
    return list(db.scalars(stmt))


def create_consultation(db: Session, patient: User, data: ConsultationCreate) -> Consultation:
    _check_references(db, patient.id, center_id=data.center_id)
    item = Consultation(
        patient_id=patient.id,
        center_id=data.center_id,
        provider_name=data.provider_name or None,
        specialty_code=data.specialty_code,
        consulted_at=data.consulted_at,
        reason=data.reason,
        notes=data.notes,
        outcome_summary=data.outcome_summary,
        status=data.status,
        source=RecordSource.patient,
        is_simulated=False,
        created_by_id=patient.id,
    )
    _save(db, item)
    return item


def update_consultation(
    db: Session, patient: User, consultation_id: int, data: ConsultationUpdate
) -> Consultation:
    item = get_consultation(db, patient.id, consultation_id)
    changes = _changes(item, data, frozenset({"consulted_at", "status"}))
    if item.source != RecordSource.patient and set(changes) - {"status"}:
        raise AppError(403, "clinician_item_readonly", _READONLY_MESSAGE)
    if "provider_name" in changes:
        changes["provider_name"] = changes["provider_name"] or None
    _check_references(db, patient.id, center_id=changes.get("center_id"))
    _apply(item, changes)
    db.commit()
    return item


def delete_consultation(db: Session, patient: User, consultation_id: int) -> None:
    item = get_consultation(db, patient.id, consultation_id)
    if item.source != RecordSource.patient:
        raise AppError(403, "clinician_item_readonly", _READONLY_MESSAGE)
    _delete(db, item)


# --------------------------------------------------------------------------------------------
# Care plans (follow-up instructions)
# --------------------------------------------------------------------------------------------


def list_care_plans(db: Session, patient_id: int) -> list[CarePlan]:
    stmt = (
        select(CarePlan)
        .where(CarePlan.patient_id == patient_id)
        .order_by(CarePlan.created_at.desc(), CarePlan.id.desc())
    )
    return list(db.scalars(stmt))


def new_care_plan(db: Session, *, patient_id: int, author: User, data: CarePlanCreate) -> CarePlan:
    """Build a care-plan item (added to the session, not committed).

    ``author_role``/``author_name`` record who wrote it: the patient or a doctor.
    """
    _check_references(db, patient_id, consultation_id=data.consultation_id)
    item = CarePlan(
        patient_id=patient_id,
        consultation_id=data.consultation_id,
        author_id=author.id,
        author_role=Role.doctor if author.role == Role.doctor else Role.patient,
        author_name=author.full_name,
        title=data.title,
        instructions=data.instructions,
        follow_up_date=data.follow_up_date,
        status=data.status,
    )
    db.add(item)
    return item


def create_care_plan(db: Session, patient: User, data: CarePlanCreate) -> CarePlan:
    item = new_care_plan(db, patient_id=patient.id, author=patient, data=data)
    db.commit()
    return item


def update_care_plan(
    db: Session, patient: User, care_plan_id: int, data: CarePlanUpdate
) -> CarePlan:
    item = get_care_plan(db, patient.id, care_plan_id)
    changes = _changes(item, data, frozenset({"title", "instructions", "status"}))
    if item.author_role != Role.patient and set(changes) - {"status"}:
        raise AppError(403, "clinician_item_readonly", _READONLY_MESSAGE)
    _check_references(db, patient.id, consultation_id=changes.get("consultation_id"))
    _apply(item, changes)
    db.commit()
    return item


def delete_care_plan(db: Session, patient: User, care_plan_id: int) -> None:
    item = get_care_plan(db, patient.id, care_plan_id)
    if item.author_role != Role.patient or item.author_id != patient.id:
        raise AppError(403, "clinician_item_readonly", _READONLY_MESSAGE)
    _delete(db, item)


# --------------------------------------------------------------------------------------------
# Appointments (the patient's own records — never real bookings)
# --------------------------------------------------------------------------------------------

UPCOMING_STATUSES = (AppointmentStatus.planned, AppointmentStatus.confirmed)


def list_appointments(db: Session, patient_id: int, *, upcoming: bool = False) -> list[Appointment]:
    """All appointments (most recent first) or, with ``upcoming``, the future planned/confirmed
    ones in chronological order."""
    stmt = select(Appointment).where(Appointment.patient_id == patient_id)
    if upcoming:
        stmt = stmt.where(
            Appointment.scheduled_at >= utcnow(), Appointment.status.in_(UPCOMING_STATUSES)
        ).order_by(Appointment.scheduled_at.asc(), Appointment.id.asc())
    else:
        stmt = stmt.order_by(Appointment.scheduled_at.desc(), Appointment.id.desc())
    return list(db.scalars(stmt))


def create_appointment(db: Session, patient: User, data: AppointmentCreate) -> Appointment:
    _check_references(db, patient.id, care_plan_id=data.care_plan_id, center_id=data.center_id)
    item = Appointment(
        patient_id=patient.id,
        care_plan_id=data.care_plan_id,
        center_id=data.center_id,
        provider_name=data.provider_name or None,
        specialty_code=data.specialty_code,
        scheduled_at=data.scheduled_at,
        status=data.status,
        kind=AppointmentKind.patient_recorded,
        notes=data.notes,
    )
    _save(db, item)
    return item


def update_appointment(
    db: Session, patient: User, appointment_id: int, data: AppointmentUpdate
) -> Appointment:
    item = get_appointment(db, patient.id, appointment_id)
    changes = _changes(item, data, frozenset({"scheduled_at", "status"}))
    if "provider_name" in changes:
        changes["provider_name"] = changes["provider_name"] or None
    _check_references(
        db,
        patient.id,
        care_plan_id=changes.get("care_plan_id"),
        center_id=changes.get("center_id"),
    )
    _apply(item, changes)
    db.commit()
    return item


def delete_appointment(db: Session, patient: User, appointment_id: int) -> None:
    _delete(db, get_appointment(db, patient.id, appointment_id))


# --------------------------------------------------------------------------------------------
# Reminders
# --------------------------------------------------------------------------------------------


def list_reminders(db: Session, patient_id: int, *, include_done: bool = False) -> list[Reminder]:
    stmt = select(Reminder).where(Reminder.patient_id == patient_id)
    if not include_done:
        stmt = stmt.where(Reminder.is_done.is_(False))
    return list(db.scalars(stmt.order_by(Reminder.remind_at.asc(), Reminder.id.asc())))


def create_reminder(db: Session, patient: User, data: ReminderCreate) -> Reminder:
    _check_references(
        db, patient.id, appointment_id=data.appointment_id, care_plan_id=data.care_plan_id
    )
    item = Reminder(
        patient_id=patient.id,
        title=data.title,
        remind_at=data.remind_at,
        appointment_id=data.appointment_id,
        care_plan_id=data.care_plan_id,
    )
    _save(db, item)
    return item


def update_reminder(db: Session, patient: User, reminder_id: int, data: ReminderUpdate) -> Reminder:
    item = get_reminder(db, patient.id, reminder_id)
    changes = _changes(item, data, frozenset({"title", "remind_at", "is_done"}))
    _check_references(
        db,
        patient.id,
        appointment_id=changes.get("appointment_id"),
        care_plan_id=changes.get("care_plan_id"),
    )
    _apply(item, changes)
    db.commit()
    return item


def delete_reminder(db: Session, patient: User, reminder_id: int) -> None:
    _delete(db, get_reminder(db, patient.id, reminder_id))


# --------------------------------------------------------------------------------------------
# Timeline
# --------------------------------------------------------------------------------------------

Origin = Literal["patient", "clinician", "simulated"]
_TYPE_ORDER = {"consultation": 0, "follow_up": 1, "appointment": 2, "reminder": 3, "document": 4}


def local_day_to_utc(day: date, hour: int = FOLLOW_UP_LOCAL_HOUR) -> datetime:
    """A calendar date placed at ``hour``:00 Africa/Tunis, as an aware UTC datetime."""
    return datetime.combine(day, time(hour), tzinfo=TUNIS_TZ).astimezone(UTC)


def _join(*parts: str | None) -> str | None:
    return " · ".join(p for p in parts if p) or None


def _consultation_origin(item: Consultation) -> Origin:
    if item.is_simulated:
        return "simulated"
    return "clinician" if item.source == RecordSource.clinician else "patient"


def timeline(db: Session, patient_id: int) -> list[TimelineEvent]:
    """Consultations, follow-up dates, appointments, reminders and documents, oldest first."""
    events: list[TimelineEvent] = []
    for c in list_consultations(db, patient_id):
        events.append(
            TimelineEvent(
                type="consultation",
                id=c.id,
                date=c.consulted_at,
                title=c.provider_name or c.doctor_name or "Consultation",
                subtitle=_join(specialty_name_fr(c.specialty_code), c.center_name),
                status=c.status.value,
                origin=_consultation_origin(c),
            )
        )
    for p in list_care_plans(db, patient_id):
        if p.follow_up_date is None:
            continue
        events.append(
            TimelineEvent(
                type="follow_up",
                id=p.id,
                date=local_day_to_utc(p.follow_up_date),
                title=p.title,
                subtitle=p.author_name,
                status=p.status.value,
                origin="patient" if p.author_role == Role.patient else "clinician",
            )
        )
    for a in list_appointments(db, patient_id):
        events.append(
            TimelineEvent(
                type="appointment",
                id=a.id,
                date=a.scheduled_at,
                title=a.provider_name or a.center_name or "Rendez-vous",
                subtitle=_join(
                    specialty_name_fr(a.specialty_code), a.center_name if a.provider_name else None
                ),
                status=a.status.value,
                origin="simulated" if a.kind == AppointmentKind.simulated_demo else "patient",
            )
        )
    for r in list_reminders(db, patient_id, include_done=True):
        events.append(
            TimelineEvent(
                type="reminder",
                id=r.id,
                date=r.remind_at,
                title=r.title,
                status="done" if r.is_done else "pending",
                origin="patient",
            )
        )
    documents = db.scalars(select(MedicalDocument).where(MedicalDocument.patient_id == patient_id))
    for d in documents:
        events.append(
            TimelineEvent(
                type="document",
                id=d.id,
                date=local_day_to_utc(d.document_date) if d.document_date else d.created_at,
                title=d.title,
                subtitle=DOCUMENT_CATEGORY_LABELS_FR.get(d.category.value),
                origin="patient",
            )
        )
    events.sort(key=lambda e: (ensure_utc(e.date), _TYPE_ORDER[e.type], e.id))
    return events
