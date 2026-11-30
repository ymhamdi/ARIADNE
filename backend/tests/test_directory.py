"""Directory read API: filters, pagination, visibility rules and public reference lists."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.taxonomy import SPECIALTIES, normalize_text
from app.models import CenterType, CenterVerification, ServiceType, Specialty
from tests.factories import auth_headers, make_center, make_user

CENTERS = "/api/directory/centers"


def test_centres_require_authentication(client: TestClient) -> None:
    assert client.get(CENTERS).status_code == 401
    assert client.get(f"{CENTERS}/1").status_code == 401


def test_centre_filters(client: TestClient, db: Session) -> None:
    beja = make_center(
        db,
        name="Polyclinique Demo Beja (fictif)",
        governorate="Béja",
        specialty_codes=["cardiology"],
        cnam_convention=True,
        wheelchair_accessible=True,
        languages=["ar", "fr", "en"],
    )
    beja.services[0].telemedicine_available = True
    tunis = make_center(
        db,
        name="Hopital Demo Tunis (fictif)",
        governorate="Tunis",
        specialty_codes=["pediatrics"],
        cnam_convention=False,
        public_transport_accessible=True,
        center_type=CenterType.public_hospital,
    )
    lab = make_center(
        db,
        name="Laboratoire Demo Sfax (fictif)",
        governorate="Sfax",
        specialty_codes=["laboratory"],
        service_type=ServiceType.laboratory_test,
        center_type=CenterType.laboratory,
    )
    headers = auth_headers(make_user(db))

    def ids(**params: Any) -> set[int]:
        r = client.get(CENTERS, headers=headers, params=params)
        assert r.status_code == 200, r.text
        return {c["id"] for c in r.json()["items"]}

    everything = {beja.id, tunis.id, lab.id}
    assert ids() == everything
    assert ids(specialty="cardiology") == {beja.id}
    assert ids(governorate="beja") == ids(governorate="BÉJA") == {beja.id}  # accent-insensitive
    assert ids(cnam="true") == {beja.id}
    assert ids(cnam="false") == everything  # boolean filters only narrow when true
    assert ids(language="en") == {beja.id}
    assert ids(q="TUNIS") == {tunis.id}
    assert ids(city="sfax") == {lab.id}
    assert ids(center_type="laboratory") == {lab.id}
    assert ids(service_type="laboratory_test") == {lab.id}
    assert ids(wheelchair="true") == {beja.id}
    assert ids(public_transport="true") == {tunis.id}
    assert ids(telemedicine="true") == {beja.id}
    assert ids(verification="synthetic_demo") == everything
    assert ids(governorate="", specialty="", language="") == everything  # empty select = no filter
    assert ids(specialty="cardiology", governorate="Tunis") == set()


def test_centre_pagination(client: TestClient, db: Session) -> None:
    centres = [make_center(db, name=f"Centre {letter} (fictif)") for letter in "ABC"]
    headers = auth_headers(make_user(db))
    first = client.get(CENTERS, headers=headers, params={"limit": 2}).json()
    second = client.get(CENTERS, headers=headers, params={"limit": 2, "offset": 2}).json()
    assert (first["total"], first["limit"], first["offset"]) == (3, 2, 0)
    assert [c["id"] for c in first["items"] + second["items"]] == [c.id for c in centres]
    for params in ({"limit": 0}, {"limit": 201}, {"offset": -1}):
        assert client.get(CENTERS, headers=headers, params=params).status_code == 422


def test_rejected_and_inactive_centres_and_services_are_hidden(
    client: TestClient, db: Session
) -> None:
    visible = make_center(db, specialty_codes=["cardiology", "dermatology"])
    visible.services[1].is_active = False
    rejected = make_center(db, verification_status=CenterVerification.rejected)
    inactive = make_center(db, is_active=False)
    db.commit()
    headers = auth_headers(make_user(db))

    listing = client.get(CENTERS, headers=headers).json()
    assert [c["id"] for c in listing["items"]] == [visible.id]
    assert [s["specialty_code"] for s in listing["items"][0]["services"]] == ["cardiology"]
    assert client.get(CENTERS, headers=headers, params={"verification": "rejected"}).json() == {
        "items": [],
        "total": 0,
        "limit": 50,
        "offset": 0,
    }
    for hidden_id in (rejected.id, inactive.id, 999_999):
        r = client.get(f"{CENTERS}/{hidden_id}", headers=headers)
        assert r.status_code == 404 and r.json()["error"]["code"] == "center_not_found"
    detail = client.get(f"{CENTERS}/{visible.id}", headers=headers)
    assert detail.status_code == 200
    assert len(detail.json()["services"]) == 1 and detail.json()["source"]
    assert client.get(f"{CENTERS}/abc", headers=headers).status_code == 422


@pytest.mark.parametrize(
    ("params", "field"),
    [
        ({"governorate": "Atlantide"}, "governorate"),
        ({"specialty": "astrologie"}, "specialty"),
        ({"language": "de"}, "language"),
        ({"center_type": "spa"}, "center_type"),
        ({"cnam": "peut-etre"}, "cnam"),
    ],
)
def test_centre_filter_validation(
    client: TestClient, db: Session, params: dict[str, str], field: str
) -> None:
    r = client.get(CENTERS, headers=auth_headers(make_user(db)), params=params)
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "validation_error"
    assert r.json()["error"]["details"][0]["field"] == field


def test_specialties_are_public_active_and_sorted(client: TestClient, db: Session) -> None:
    r = client.get("/api/directory/specialties")
    assert r.status_code == 200
    names = [s["name_fr"] for s in r.json()]
    assert len(names) == len(SPECIALTIES) and names == sorted(names, key=normalize_text)
    assert set(r.json()[0]) == {"code", "name_fr", "name_en", "name_ar"}
    dentistry = db.scalars(select(Specialty).where(Specialty.code == "dentistry")).one()
    dentistry.is_active = False
    db.commit()
    codes = {s["code"] for s in client.get("/api/directory/specialties").json()}
    assert "dentistry" not in codes and len(codes) == len(SPECIALTIES) - 1


def test_governorates_are_public(client: TestClient) -> None:
    r = client.get("/api/directory/governorates")
    assert r.status_code == 200
    governorates = r.json()
    assert len(governorates) == 24 and governorates[0]["name"] == "Tunis"
    beja = next(g for g in governorates if g["name"] == "Béja")
    assert beja["name_ar"] == "باجة" and 36 < beja["latitude"] < 37 and 9 < beja["longitude"] < 10
