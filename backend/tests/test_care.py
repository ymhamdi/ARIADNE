"""Care continuity: consultations, care plans, appointments, reminders, timeline (API §7)."""

from __future__ import annotations

from datetime import UTC, date, datetime

from fastapi.testclient import TestClient

from app.models import (
    Appointment,
    AppointmentKind,
    CarePlan,
    Consultation,
    RecordSource,
    Role,
)
from tests.factories import auth_headers, make_center, make_document, make_user


def _clinician_plan(db, patient, doctor, **attrs) -> CarePlan:
    plan = CarePlan(
        patient_id=patient.id,
        author_id=doctor.id,
        author_role=Role.doctor,
        author_name=doctor.full_name,
        title=attrs.pop("title", "Contrôle (consigne fictive)"),
        instructions="Consigne rédigée par le médecin (fictive).",
        **attrs,
    )
    db.add(plan)
    db.commit()
    return plan


def test_consultations_crud_ownership_and_roles(client: TestClient, db) -> None:
    patient = make_user(db)
    other = make_user(db)
    center = make_center(db)
    h = auth_headers(patient)
    r = client.post(
        "/api/consultations",
        headers=h,
        json={
            "consulted_at": "2026-10-01T10:00:00",  # naive → Africa/Tunis local time
            "provider_name": "Dr Fictif",
            "specialty_code": "cardiology",
            "center_id": center.id,
            "reason": "Contrôle",
        },
    )
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["consulted_at"] == "2026-10-01T09:00:00Z"
    assert body["source"] == "patient" and body["is_simulated"] is False
    assert body["center_name"] == center.name and body["document_ids"] == []
    assert db.get(Consultation, body["id"]).created_by_id == patient.id
    cid = body["id"]

    bad_center = {"consulted_at": "2026-10-01T10:00:00", "center_id": 999_999}
    r = client.post("/api/consultations", headers=h, json=bad_center)
    assert r.status_code == 404 and r.json()["error"]["code"] == "center_not_found"
    r = client.post(
        "/api/consultations",
        headers=h,
        json={"consulted_at": "2026-10-01T10:00:00", "specialty_code": "astrology"},
    )
    assert r.status_code == 422

    r = client.patch(f"/api/consultations/{cid}", headers=h, json={"outcome_summary": "RAS"})
    assert r.status_code == 200 and r.json()["outcome_summary"] == "RAS"
    assert [c["id"] for c in client.get("/api/consultations", headers=h).json()] == [cid]

    oh = auth_headers(other)
    assert client.get("/api/consultations", headers=oh).json() == []
    for method in ("GET", "PATCH", "DELETE"):
        r = client.request(method, f"/api/consultations/{cid}", headers=oh, json={"notes": "x"})
        assert r.status_code == 404 and r.json()["error"]["code"] == "consultation_not_found"
    doctor = make_user(db, role=Role.doctor)
    assert client.get("/api/consultations", headers=auth_headers(doctor)).status_code == 403
    assert client.get("/api/consultations").status_code == 401

    assert client.delete(f"/api/consultations/{cid}", headers=h).status_code == 204
    assert client.get(f"/api/consultations/{cid}", headers=h).status_code == 404


def test_clinician_consultation_is_read_only_except_status(client: TestClient, db) -> None:
    patient = make_user(db)
    consultation = Consultation(
        patient_id=patient.id,
        consulted_at=datetime(2026, 9, 1, 9, 0, tzinfo=UTC),
        provider_name="Dr Démo (fictif)",
        source=RecordSource.clinician,
        is_simulated=True,
    )
    db.add(consultation)
    db.commit()
    h = auth_headers(patient)
    url = f"/api/consultations/{consultation.id}"
    r = client.patch(url, headers=h, json={"provider_name": "Dr Démo (fictif)", "status": "done"})
    assert r.status_code == 200  # unchanged values are not changes
    r = client.patch(url, headers=h, json={"reason": "Réécrit par le patient"})
    assert r.status_code == 403 and r.json()["error"]["code"] == "clinician_item_readonly"
    assert client.delete(url, headers=h).status_code == 403


def test_care_plan_authoring_rules(client: TestClient, db) -> None:
    patient = make_user(db)
    other = make_user(db)
    doctor = make_user(db, role=Role.doctor)
    h = auth_headers(patient)
    r = client.post(
        "/api/care-plans",
        headers=h,
        json={"title": "Ce que le médecin m'a dit", "instructions": "Marcher 30 min (fictif)"},
    )
    assert r.status_code == 201, r.text
    own = r.json()
    assert own["author_role"] == "patient" and own["author_id"] == patient.id
    assert own["author_name"] == patient.full_name and own["status"] == "active"

    foreign = client.post(
        "/api/consultations",
        headers=auth_headers(other),
        json={"consulted_at": "2026-10-01T10:00:00"},
    ).json()
    r = client.post(
        "/api/care-plans",
        headers=h,
        json={"title": "Titre", "instructions": "x", "consultation_id": foreign["id"]},
    )
    assert r.status_code == 404 and r.json()["error"]["code"] == "consultation_not_found"

    clinical = _clinician_plan(db, patient, doctor)
    url = f"/api/care-plans/{clinical.id}"
    r = client.patch(url, headers=h, json={"status": "completed"})
    assert r.status_code == 200 and r.json()["status"] == "completed"
    r = client.patch(url, headers=h, json={"title": clinical.title, "status": "active"})
    assert r.status_code == 200
    for change in ({"title": "Modifié"}, {"instructions": "Autre"}, {"follow_up_date": None}):
        if "follow_up_date" in change:
            clinical.follow_up_date = date(2026, 12, 1)
            db.commit()
        r = client.patch(url, headers=h, json=change)
        assert r.status_code == 403 and r.json()["error"]["code"] == "clinician_item_readonly"
    assert client.delete(url, headers=h).status_code == 403

    r = client.patch(f"/api/care-plans/{own['id']}", headers=h, json={"title": "Nouveau titre"})
    assert r.status_code == 200 and r.json()["title"] == "Nouveau titre"
    assert len(client.get("/api/care-plans", headers=h).json()) == 2
    assert client.patch(url, headers=auth_headers(other), json={}).status_code == 404
    assert client.delete(f"/api/care-plans/{own['id']}", headers=h).status_code == 204


def test_appointments_are_always_patient_records(client: TestClient, db) -> None:
    patient = make_user(db)
    other = make_user(db)
    center = make_center(db)
    h = auth_headers(patient)
    r = client.post(
        "/api/appointments",
        headers=h,
        json={
            "scheduled_at": "2030-01-01T10:00:00+01:00",
            "center_id": center.id,
            "kind": "simulated_demo",  # not part of AppointmentCreate: ignored
        },
    )
    assert r.status_code == 201, r.text
    planned = r.json()
    assert planned["kind"] == "patient_recorded" and planned["status"] == "planned"
    assert planned["center_name"] == center.name

    def create(when: str, **extra: object) -> int:
        resp = client.post("/api/appointments", headers=h, json={"scheduled_at": when, **extra})
        assert resp.status_code == 201, resp.text
        return resp.json()["id"]

    past = create("2020-01-01T10:00:00Z")
    cancelled = create("2030-02-01T10:00:00Z", status="cancelled")
    confirmed = create("2029-06-01T10:00:00Z", status="confirmed")
    upcoming = client.get("/api/appointments?upcoming=true", headers=h).json()
    assert [a["id"] for a in upcoming] == [confirmed, planned["id"]]
    every = [a["id"] for a in client.get("/api/appointments", headers=h).json()]
    assert every == [cancelled, planned["id"], confirmed, past]

    plan = client.post(
        "/api/care-plans",
        headers=auth_headers(other),
        json={"title": "Plan d'un autre", "instructions": "x"},
    ).json()
    r = client.post(
        "/api/appointments",
        headers=h,
        json={"scheduled_at": "2030-01-01T10:00:00Z", "care_plan_id": plan["id"]},
    )
    assert r.status_code == 404 and r.json()["error"]["code"] == "care_plan_not_found"
    r = client.post(
        "/api/appointments", headers=h, json={"scheduled_at": "2030-01-01T10:00Z", "center_id": 0}
    )
    assert r.status_code == 404 and r.json()["error"]["code"] == "center_not_found"

    r = client.patch(f"/api/appointments/{past}", headers=h, json={"status": "done", "notes": "Vu"})
    assert r.status_code == 200 and r.json()["kind"] == "patient_recorded"
    assert (
        client.patch(f"/api/appointments/{past}", headers=auth_headers(other), json={}).status_code
        == 404
    )
    assert client.delete(f"/api/appointments/{past}", headers=h).status_code == 204


def test_reminders_filters_and_references(client: TestClient, db) -> None:
    patient = make_user(db)
    other = make_user(db)
    h = auth_headers(patient)
    appointment = client.post(
        "/api/appointments", headers=h, json={"scheduled_at": "2030-01-01T10:00:00Z"}
    ).json()
    r = client.post(
        "/api/reminders",
        headers=h,
        json={
            "title": "Apporter les résultats",
            "remind_at": "2029-12-31T18:00:00Z",
            "appointment_id": appointment["id"],
        },
    )
    assert r.status_code == 201 and r.json()["is_done"] is False
    reminder_id = r.json()["id"]
    r = client.post(
        "/api/reminders",
        headers=auth_headers(other),
        json={
            "title": "Rappel",
            "remind_at": "2029-12-31T18:00Z",
            "appointment_id": appointment["id"],
        },
    )
    assert r.status_code == 404 and r.json()["error"]["code"] == "appointment_not_found"
    r = client.post("/api/reminders", headers=h, json={"title": "x", "remind_at": "2029-12-31"})
    assert r.status_code == 422

    r = client.patch(f"/api/reminders/{reminder_id}", headers=h, json={"is_done": True})
    assert r.status_code == 200 and r.json()["is_done"] is True
    assert client.get("/api/reminders", headers=h).json() == []
    with_done = client.get("/api/reminders?include_done=true", headers=h).json()
    assert [x["id"] for x in with_done] == [reminder_id]
    assert client.get("/api/reminders", headers=auth_headers(other)).json() == []
    assert client.delete(f"/api/reminders/{reminder_id}", headers=h).status_code == 204


def test_timeline_merges_sources_in_order_with_origins(client: TestClient, db) -> None:
    patient = make_user(db)
    other = make_user(db)
    doctor = make_user(db, role=Role.doctor)
    h = auth_headers(patient)
    db.add_all(
        [
            Consultation(
                patient_id=patient.id,
                consulted_at=datetime(2026, 9, 15, 8, 0, tzinfo=UTC),
                provider_name="Dr Démo (fictif)",
                source=RecordSource.clinician,
                is_simulated=True,
            ),
            Appointment(
                patient_id=patient.id,
                scheduled_at=datetime(2026, 11, 20, 9, 0, tzinfo=UTC),
                kind=AppointmentKind.simulated_demo,
            ),
        ]
    )
    db.commit()
    _clinician_plan(db, patient, doctor, follow_up_date=date(2026, 12, 15))
    _clinician_plan(db, other, doctor, follow_up_date=date(2026, 12, 1))  # not mine
    client.post(  # no follow-up date → not on the timeline
        "/api/care-plans", headers=h, json={"title": "Sans date", "instructions": "x"}
    )
    client.post("/api/consultations", headers=h, json={"consulted_at": "2026-10-01T10:00:00"})
    client.post("/api/appointments", headers=h, json={"scheduled_at": "2026-12-10T14:30:00+01:00"})
    client.post(
        "/api/reminders", headers=h, json={"title": "Rappel", "remind_at": "2026-12-09T18:00:00Z"}
    )
    make_document(db, patient, title="Analyse datée", document_date=date(2026, 11, 2))
    make_document(db, patient, title="Sans date", created_at=datetime(2026, 8, 1, tzinfo=UTC))

    r = client.get("/api/care/timeline", headers=h)
    assert r.status_code == 200
    events = r.json()
    assert [(e["type"], e["origin"]) for e in events] == [
        ("document", "patient"),
        ("consultation", "simulated"),
        ("consultation", "patient"),
        ("document", "patient"),
        ("appointment", "simulated"),
        ("reminder", "patient"),
        ("appointment", "patient"),
        ("follow_up", "clinician"),
    ]
    follow_up = events[-1]
    assert follow_up["date"] == "2026-12-15T08:00:00Z"  # 09:00 Africa/Tunis
    assert follow_up["subtitle"] == doctor.full_name and follow_up["status"] == "active"
    assert events[3]["date"] == "2026-11-02T08:00:00Z"
    assert events[5]["status"] == "pending"
    assert client.get("/api/care/timeline", headers=auth_headers(doctor)).status_code == 403
