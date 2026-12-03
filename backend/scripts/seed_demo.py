"""Create the synthetic demo accounts shown on the login page, plus one demo patient story.

Run from `backend/` after `alembic upgrade head`, with the API running for the story part:

    python scripts/seed_demo.py                 # accounts + demo patient story
    python scripts/seed_demo.py --accounts-only # accounts only, the API can be stopped

Safe to run again: existing accounts are kept and the story is created only once.
Everything here is invented. The script refuses to run when APP_ENV is production or staging.
"""

import argparse
import json
import sys
import urllib.error
import urllib.request
from datetime import timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_session_factory
from app.modules.organizations.models import Organization, OrganizationMembership
from app.security.models import User
from app.security.passwords import hash_password
from app.shared.enums import ActorRole, OrganizationType
from app.shared.time import utc_now

PASSWORD = "StrongPass123!"
CLINIC = ("Demo Hope Clinic", OrganizationType.CLINIC)
PHARMACY = ("Demo Med Pharmacy", OrganizationType.PHARMACY)

ORG_ACCOUNTS = [
    ("admin@waselcare.test", "Demo Admin", ActorRole.ADMIN, CLINIC),
    ("dr.amira@waselcare.test", "Dr. Amira Benali", ActorRole.CLINICIAN, CLINIC),
    ("dr.youssef@waselcare.test", "Dr. Youssef Chaabane", ActorRole.CLINICIAN, CLINIC),
    ("clinic.nadia@waselcare.test", "Nadia Clinic Staff", ActorRole.CLINIC_STAFF, CLINIC),
    ("pharm.karim@waselcare.test", "Karim Pharmacist", ActorRole.PHARMACIST, PHARMACY),
]
PATIENT_EMAIL = "patient.salma@waselcare.test"
CAREGIVER_EMAIL = "caregiver.sami@waselcare.test"
PERSONAL_ACCOUNTS = [
    (PATIENT_EMAIL, "Salma Trabelsi (demo)"),
    (CAREGIVER_EMAIL, "Sami Trabelsi (demo)"),
]


def _get_or_create_org(db: Session, name: str, org_type: OrganizationType) -> Organization:
    org = db.execute(select(Organization).where(Organization.name == name)).scalars().first()
    if org is None:
        org = Organization(name=name, org_type=org_type.value, city="Tunis")
        db.add(org)
        db.flush()
    return org


def _get_or_create_user(db: Session, email: str, display_name: str) -> User:
    user = db.execute(select(User).where(User.email == email)).scalar_one_or_none()
    if user is None:
        user = User(
            email=email,
            password_hash=hash_password(PASSWORD),
            display_name=display_name,
        )
        db.add(user)
        db.flush()
    return user


def seed_accounts(db: Session) -> None:
    for email, display_name, role, (org_name, org_type) in ORG_ACCOUNTS:
        org = _get_or_create_org(db, org_name, org_type)
        user = _get_or_create_user(db, email, display_name)
        has_role = db.execute(
            select(OrganizationMembership.id).where(
                OrganizationMembership.user_id == user.id,
                OrganizationMembership.organization_id == org.id,
                OrganizationMembership.role == role.value,
            )
        ).first()
        if has_role is None:
            db.add(
                OrganizationMembership(user_id=user.id, organization_id=org.id, role=role.value)
            )
    for email, display_name in PERSONAL_ACCOUNTS:
        _get_or_create_user(db, email, display_name)
    db.commit()


class Api:
    """Signed-in caller. The story goes through the API so every access check applies."""

    def __init__(self, base_url: str, email: str, role: ActorRole) -> None:
        self._base = base_url.rstrip("/")
        self._headers = {"Content-Type": "application/json"}
        session = self.post("/auth/login", {"email_or_phone": email, "password": PASSWORD})
        self.user_id: str = session["user"]["id"]
        self._headers["Authorization"] = f"Bearer {session['access_token']}"
        self._headers["X-Active-Role"] = role.value
        self.org_id: str | None = None
        for membership in session["memberships"]:
            if membership["role"] == role.value:
                self.org_id = membership["organization_id"]
                self._headers["X-Organization-Id"] = membership["organization_id"]
                break

    def _send(self, method: str, path: str, body: dict[str, Any] | None = None) -> Any:
        request = urllib.request.Request(
            self._base + path,
            method=method,
            headers=self._headers,
            data=None if body is None else json.dumps(body).encode("utf-8"),
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.loads(response.read())
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")
            raise SystemExit(f"{method} {path} failed with {exc.code}: {detail}") from exc

    def get(self, path: str) -> Any:
        return self._send("GET", path)

    def post(self, path: str, body: dict[str, Any]) -> Any:
        return self._send("POST", path, body)

    def patch(self, path: str, body: dict[str, Any]) -> Any:
        return self._send("PATCH", path, body)


def patient_already_seeded(db: Session) -> bool:
    from app.modules.patient_core.models import Patient

    user_id = db.execute(select(User.id).where(User.email == PATIENT_EMAIL)).scalar_one()
    owned = select(Patient.id).where(Patient.user_id == user_id)
    return db.execute(owned).first() is not None


def seed_story(base_url: str) -> str:
    now = utc_now()
    patient = Api(base_url, PATIENT_EMAIL, ActorRole.PATIENT)
    staff = Api(base_url, "clinic.nadia@waselcare.test", ActorRole.CLINIC_STAFF)
    doctor = Api(base_url, "dr.amira@waselcare.test", ActorRole.CLINICIAN)

    record = patient.post(
        "/patients",
        {
            "first_name": "Salma",
            "last_name": "Trabelsi",
            "date_of_birth": "1968-04-12",
            "sex_at_birth": "female",
            "preferred_language": "fr",
        },
    )
    patient_id: str = record["patient"]["id"]
    base = f"/patients/{patient_id}"

    patient.post(
        f"{base}/allergies",
        {"substance": "Penicillin", "reaction": "Skin rash", "severity": "moderate"},
    )
    staff.post(
        f"{base}/care-team",
        {
            "clinician_user_id": doctor.user_id,
            "organization_id": doctor.org_id,
            "relationship_role": "attending_clinician",
            "allowed_categories": [
                "profile",
                "allergies",
                "general_conditions",
                "observations",
                "medications",
                "prescriptions",
                "encounters",
                "documents",
                "cancer",
                "diabetes",
                "care_tasks",
                "appointments",
            ],
        },
    )

    diabetes = doctor.post(f"{base}/condition-cases", {"module_type": "diabetes"})["id"]
    doctor.patch(
        f"/condition-cases/{diabetes}/diabetes/profile",
        {
            "diabetes_type": "type_2",
            "diagnosis_date": "2021-03-15",
            "target_fasting_min": 80,
            "target_fasting_max": 130,
            "frequency_instructions": "Before breakfast every day",
        },
    )
    for days_ago, value in ((6, 142), (5, 128), (4, 135), (3, 121), (2, 138), (1, 126)):
        patient.post(
            f"/condition-cases/{diabetes}/diabetes/glucose-readings",
            {
                "value": value,
                "unit": "mg/dL",
                "context": "fasting",
                "measured_at": (now - timedelta(days=days_ago)).isoformat(),
            },
        )
    doctor.post(
        f"/condition-cases/{diabetes}/diabetes/hba1c",
        {"value_percent": 7.2, "test_date": (now - timedelta(days=40)).date().isoformat()},
    )

    cancer = doctor.post(f"{base}/condition-cases", {"module_type": "cancer"})["id"]
    doctor.patch(
        f"/condition-cases/{cancer}/cancer/profile",
        {
            "diagnosis_label": "Breast carcinoma (demo record)",
            "diagnosis_date": "2026-06-02",
            "stage_summary": "Stage II, recorded by the oncology team",
        },
    )

    doctor.post(
        f"{base}/medications",
        {
            "drug_name": "Metformin",
            "dose_text": "850 mg",
            "route": "oral",
            "frequency": "Twice daily",
            "condition_case_ids": [diabetes],
        },
    )
    doctor.post(
        f"{base}/care-tasks",
        {
            "title": "HbA1c blood test",
            "task_type": "lab_test",
            "due_at": (now + timedelta(days=10)).isoformat(),
            "condition_case_id": diabetes,
        },
    )
    doctor.post(
        f"{base}/appointments",
        {
            "start_at": (now + timedelta(days=14)).isoformat(),
            "duration_minutes": 30,
            "channel": "in_person",
            "location": "Demo Hope Clinic, room 2",
            "reason": "Diabetes follow-up",
            "clinician_user_id": doctor.user_id,
        },
    )
    return patient_id


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed synthetic WaselCare demo data.")
    parser.add_argument("--accounts-only", action="store_true")
    parser.add_argument("--api-url", default="http://localhost:8000/api/v1")
    args = parser.parse_args()

    if get_settings().app_env.lower() in {"production", "staging"}:
        sys.exit("Refusing to seed demo accounts outside development.")

    with get_session_factory()() as db:
        seed_accounts(db)
        seeded = patient_already_seeded(db)
    print(f"Accounts ready. Password for all: {PASSWORD}")
    for email, display_name, role, (org_name, _type) in ORG_ACCOUNTS:
        print(f"  {email:<32} {role.value:<12} {display_name}, {org_name}")
    print(f"  {PATIENT_EMAIL:<32} {'patient':<12} Salma Trabelsi (demo)")
    print(f"  {CAREGIVER_EMAIL:<32} {'caregiver':<12} Sami Trabelsi (demo)")

    if args.accounts_only:
        return
    if seeded:
        print("Demo patient story already there, nothing added.")
        return
    try:
        patient_id = seed_story(args.api_url)
    except urllib.error.URLError as exc:
        sys.exit(f"Accounts were created, but the API at {args.api_url} did not answer: {exc}")
    print(f"Demo patient story created for Salma (patient {patient_id}).")


if __name__ == "__main__":
    main()
