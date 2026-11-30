"""Care continuity of the signed-in patient: care plans, appointments, reminders, timeline
(docs/API.md §7). WASSEL CARE never books real appointments."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import DbSession, PatientUser
from app.models.records import Appointment, CarePlan, Reminder
from app.schemas.care import (
    AppointmentCreate,
    AppointmentOut,
    AppointmentUpdate,
    CarePlanCreate,
    CarePlanOut,
    CarePlanUpdate,
    ReminderCreate,
    ReminderOut,
    ReminderUpdate,
    TimelineEvent,
)
from app.services import care_service

router = APIRouter(tags=["care"])

# ---- care plans ------------------------------------------------------------------------------


@router.get("/care-plans", response_model=list[CarePlanOut], summary="Consignes de suivi")
def list_care_plans(db: DbSession, patient: PatientUser) -> list[CarePlan]:
    return care_service.list_care_plans(db, patient.id)


@router.post(
    "/care-plans", response_model=CarePlanOut, status_code=201, summary="Noter une consigne"
)
def create_care_plan(data: CarePlanCreate, db: DbSession, patient: PatientUser) -> CarePlan:
    return care_service.create_care_plan(db, patient, data)


@router.patch(
    "/care-plans/{care_plan_id}",
    response_model=CarePlanOut,
    summary="Modifier (consignes d'un médecin : statut uniquement)",
)
def update_care_plan(
    care_plan_id: int, data: CarePlanUpdate, db: DbSession, patient: PatientUser
) -> CarePlan:
    return care_service.update_care_plan(db, patient, care_plan_id, data)


@router.delete(
    "/care-plans/{care_plan_id}", status_code=204, summary="Supprimer une de mes consignes"
)
def delete_care_plan(care_plan_id: int, db: DbSession, patient: PatientUser) -> None:
    care_service.delete_care_plan(db, patient, care_plan_id)


# ---- appointments ----------------------------------------------------------------------------


@router.get("/appointments", response_model=list[AppointmentOut], summary="Mes rendez-vous (notés)")
def list_appointments(
    db: DbSession, patient: PatientUser, upcoming: bool = False
) -> list[Appointment]:
    return care_service.list_appointments(db, patient.id, upcoming=upcoming)


@router.post(
    "/appointments",
    response_model=AppointmentOut,
    status_code=201,
    summary="Noter un rendez-vous (aucune réservation réelle)",
)
def create_appointment(data: AppointmentCreate, db: DbSession, patient: PatientUser) -> Appointment:
    return care_service.create_appointment(db, patient, data)


@router.patch("/appointments/{appointment_id}", response_model=AppointmentOut, summary="Modifier")
def update_appointment(
    appointment_id: int, data: AppointmentUpdate, db: DbSession, patient: PatientUser
) -> Appointment:
    return care_service.update_appointment(db, patient, appointment_id, data)


@router.delete("/appointments/{appointment_id}", status_code=204, summary="Supprimer")
def delete_appointment(appointment_id: int, db: DbSession, patient: PatientUser) -> None:
    care_service.delete_appointment(db, patient, appointment_id)


# ---- reminders -------------------------------------------------------------------------------


@router.get("/reminders", response_model=list[ReminderOut], summary="Mes rappels")
def list_reminders(
    db: DbSession, patient: PatientUser, include_done: bool = False
) -> list[Reminder]:
    return care_service.list_reminders(db, patient.id, include_done=include_done)


@router.post("/reminders", response_model=ReminderOut, status_code=201, summary="Créer un rappel")
def create_reminder(data: ReminderCreate, db: DbSession, patient: PatientUser) -> Reminder:
    return care_service.create_reminder(db, patient, data)


@router.patch("/reminders/{reminder_id}", response_model=ReminderOut, summary="Modifier")
def update_reminder(
    reminder_id: int, data: ReminderUpdate, db: DbSession, patient: PatientUser
) -> Reminder:
    return care_service.update_reminder(db, patient, reminder_id, data)


@router.delete("/reminders/{reminder_id}", status_code=204, summary="Supprimer")
def delete_reminder(reminder_id: int, db: DbSession, patient: PatientUser) -> None:
    care_service.delete_reminder(db, patient, reminder_id)


# ---- timeline --------------------------------------------------------------------------------


@router.get(
    "/care/timeline",
    response_model=list[TimelineEvent],
    summary="Parcours de soins (ordre chronologique)",
)
def care_timeline(db: DbSession, patient: PatientUser) -> list[TimelineEvent]:
    return care_service.timeline(db, patient.id)
