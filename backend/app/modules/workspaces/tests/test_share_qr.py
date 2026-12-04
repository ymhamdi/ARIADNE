"""Tests for clinician-to-patient share QR generation and resolution."""

from datetime import timedelta

from fastapi.testclient import TestClient

from app.modules.workspaces.tests.conftest import World
from app.security.tokens import create_clinician_share_token
from app.shared.enums import DataCategory
from app.shared.errors import ErrorCode

SHARE_QR_CREATE = "/api/v1/workspaces/doctor/share-qr"
SHARE_QR_RESOLVE = "/api/v1/workspaces/share-qr/resolve"


def test_clinician_generates_share_qr_and_patient_resolves_it(
    client: TestClient, world: World
) -> None:
    create_res = client.post(
        SHARE_QR_CREATE,
        headers=world.gp.headers,
        json={"suggested_categories": ["profile", "allergies", "medications"]},
    )
    assert create_res.status_code == 200, create_res.text
    qr_body = create_res.json()
    assert qr_body["clinician_user_id"] == str(world.gp.user_id)
    assert qr_body["organization_id"] == str(world.clinic_id)
    assert qr_body["share_path"] == f"/patient/share?token={qr_body['qr_token']}"
    assert qr_body["suggested_categories"] == ["profile", "allergies", "medications"]
    assert qr_body["clinician_name"]
    assert qr_body["organization_name"]

    resolve_res = client.get(
        SHARE_QR_RESOLVE,
        headers=world.patient.headers,
        params={"token": qr_body["qr_token"]},
    )
    assert resolve_res.status_code == 200, resolve_res.text
    resolved = resolve_res.json()
    assert resolved["clinician_user_id"] == str(world.gp.user_id)
    assert resolved["organization_id"] == str(world.clinic_id)
    assert resolved["clinician_name"] == qr_body["clinician_name"]
    assert resolved["organization_name"] == qr_body["organization_name"]
    assert resolved["suggested_categories"] == ["profile", "allergies", "medications"]


def test_share_qr_role_restrictions(client: TestClient, world: World) -> None:
    patient_create = client.post(SHARE_QR_CREATE, headers=world.patient.headers)
    assert patient_create.status_code == 403
    assert patient_create.json()["error"]["code"] == ErrorCode.ACCESS_DENIED_ROLE.value

    pharm_create = client.post(SHARE_QR_CREATE, headers=world.pharmacist.headers)
    assert pharm_create.status_code == 403
    assert pharm_create.json()["error"]["code"] == ErrorCode.ACCESS_DENIED_ROLE.value

    qr = client.post(SHARE_QR_CREATE, headers=world.gp.headers).json()
    doc_resolve = client.get(
        SHARE_QR_RESOLVE,
        headers=world.gp.headers,
        params={"token": qr["qr_token"]},
    )
    assert doc_resolve.status_code == 403
    assert doc_resolve.json()["error"]["code"] == ErrorCode.ACCESS_DENIED_ROLE.value


def test_share_qr_rejects_expired_or_tampered_token(client: TestClient, world: World) -> None:
    expired_token, _ = create_clinician_share_token(
        clinician_user_id=world.gp.user_id,
        organization_id=world.clinic_id,
        suggested_categories=[DataCategory.PROFILE.value],
        expires_delta=timedelta(seconds=-10),
    )
    expired_res = client.get(
        SHARE_QR_RESOLVE,
        headers=world.patient.headers,
        params={"token": expired_token},
    )
    assert expired_res.status_code == 400
    assert expired_res.json()["error"]["code"] == ErrorCode.VALIDATION_ERROR.value

    tampered_res = client.get(
        SHARE_QR_RESOLVE,
        headers=world.patient.headers,
        params={"token": "not-a-valid-signed-token-at-all"},
    )
    assert tampered_res.status_code == 400
    assert tampered_res.json()["error"]["code"] == ErrorCode.VALIDATION_ERROR.value
