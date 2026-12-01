"""Consultation preparation API: CRUD, validated AI generation, provenance of edits."""

from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import UTC, datetime

import pytest
from sqlalchemy import select

from app.ai.testing import FAIL_TIMEOUT, FakeOllama, use_fake_ollama
from app.models import (
    AIInteraction,
    AuditLog,
    Consultation,
    DocumentCategory,
    RecordSource,
    Role,
)
from tests.factories import auth_headers, make_document, make_user

LAB_TEXT = "Bilan du 15/11/2026 (fictif). Glycémie à jeun : 1,32 g/L. HbA1c : 7,1 %."
EMPTY_REPLY = {
    "reason": [],
    "symptoms": [],
    "history": [],
    "questions": [],
    "to_communicate": [],
    "gaps": [],
    "summary": "",
}


@pytest.fixture
def fake() -> Iterator[FakeOllama]:
    with use_fake_ollama() as scripted:
        yield scripted


def _setup(db):
    patient = make_user(db)
    doc = make_document(
        db,
        patient,
        title="Bilan sanguin (fictif)",
        category=DocumentCategory.lab_result,
        text_content=LAB_TEXT,
    )
    consultation = Consultation(
        patient_id=patient.id,
        consulted_at=datetime(2026, 10, 2, 9, 0, tzinfo=UTC),
        specialty_code="endocrinology_diabetology",
        provider_name="Dr Fictif",
        reason="Suivi diabète",
        notes="Metformine 850 mg matin et soir.",
        outcome_summary="Contrôle HbA1c dans 3 mois.",
        source=RecordSource.clinician,
    )
    db.add(consultation)
    db.commit()
    inputs = {
        "reason": "Suivi de mon diabète",
        "symptoms": [
            {"text": "Fatigue le soir", "started_on": "2026-11-10"},
            {"text": "Soif fréquente", "started_on": "2026-11-01"},
        ],
        "questions": ["Faut-il changer mon traitement ?", "Quand refaire une prise de sang ?"],
        "info_to_share": ["Je marche 30 minutes par jour"],
        "document_ids": [doc.id],
        "consultation_ids": [consultation.id],
    }
    return patient, doc, consultation, inputs


def _item(refs, origin, text, quote=None) -> dict:
    return {"refs": refs, "origin": origin, "quote": quote, "text": text}


def _model_reply(d_ref: str, c_ref: str) -> dict:
    return {
        "reason": [_item(["R"], "patient", "Suivi du diabète.")],
        "symptoms": [
            _item(["S1"], "patient", "Fatigue le soir depuis le 10/11/2026."),
            _item(["S2"], "patient", "Soif fréquente depuis le 01/11/2026."),
            _item(["S9"], "patient", "Vertiges."),  # unknown ref
        ],
        "history": [
            _item(
                [d_ref],
                "document",
                "Glycémie à jeun de 1,32 g/L au bilan du 15/11/2026.",
                "Glycémie à jeun : 1,32 g/L",
            ),
            _item(["S1"], "document", "Fatigue rapportée.", "Fatigue le soir"),  # wrong origin
            _item([c_ref], "consultation", "Consultation du 02/10/2026 pour suivi du diabète."),
        ],
        "questions": [_item(["Q1"], "patient", "Faut-il changer mon traitement ?")],  # Q2 omitted
        "to_communicate": [
            _item(["I1"], "patient", "Marche 30 minutes par jour."),
            _item([c_ref], "consultation", "Augmentez la metformine à 1000 mg matin et soir."),
        ],
        "gaps": [_item(["S1"], "ai", "Horaires des repas non précisés.")],
        "summary": "Consultation de suivi du diabète avec un bilan du 15/11/2026.",
    }


def test_generate_validates_every_item_and_keeps_provenance(client, db, fake) -> None:
    patient, doc, consultation, inputs = _setup(db)
    headers = auth_headers(patient)
    created = client.post(
        "/api/preparations",
        json={"title": "Consultation (fictive)", "inputs": inputs},
        headers=headers,
    )
    assert created.status_code == 201, created.text
    prep = created.json()
    assert prep["status"] == "draft" and prep["ai_draft"] is None and fake.chat_payloads == []

    d_ref, c_ref = f"D{doc.id}", f"C{consultation.id}"
    fake.reply(_model_reply(d_ref, c_ref))
    r = client.post(f"/api/preparations/{prep['id']}/generate", headers=headers)
    assert r.status_code == 200, r.text
    body = r.json()

    schema = fake.last_payload["format"]["properties"]
    refs_enum = schema["symptoms"]["items"]["properties"]["refs"]["items"]["enum"]
    assert refs_enum == ["R", "S1", "S2", "Q1", "Q2", "I1", d_ref, c_ref]
    assert schema["gaps"]["items"]["properties"]["origin"]["enum"] == ["ai"]
    assert f"{d_ref} : document" in fake.last_message("user")

    assert body["validation"]["items_total"] == 11
    assert body["validation"]["items_rejected"] == 3
    warnings = " ".join(body["validation"]["warnings"])
    assert (
        "référence inconnue (1)" in warnings and "conseil de traitement ou de dose (1)" in warnings
    )
    assert "origine incohérente" in warnings and "Q2" in warnings
    draft = body["ai_draft"]
    assert body["content"] == draft and body["status"] == "draft"
    assert body["ai"]["prompt_version"] == "preparation-v1" and body["generated_at"]
    assert [i["refs"] for i in draft["symptoms"]] == [["S2"], ["S1"]]  # chronological
    assert [i["text"] for i in draft["questions"]] == [
        "Faut-il changer mon traitement ?",
        "Quand refaire une prise de sang ?",  # patient question the model skipped → verbatim
    ]
    history = {i["origin"]: i for i in draft["history"]}
    assert history["document"]["quote"] == "Glycémie à jeun : 1,32 g/L"
    assert history["consultation"]["refs"] == [c_ref]
    all_text = json.dumps(draft, ensure_ascii=False)
    assert "Augmentez" not in all_text and "S9" not in all_text
    assert draft["gaps"][0]["origin"] == "ai"

    db.expire_all()
    row = db.scalars(select(AIInteraction)).one()
    assert row.kind.value == "consultation_prep" and row.output["auto_added"] == ["Q2"]
    assert "Fatigue" not in json.dumps(row.output, ensure_ascii=False)
    entry = db.scalars(select(AuditLog).where(AuditLog.action == "ai.consultation_prep")).one()
    assert entry.details["items_rejected"] == 3 and entry.resource_id == prep["id"]


def test_patient_edits_keep_origin_and_new_items_are_patient(client, db, fake) -> None:
    patient, doc, consultation, inputs = _setup(db)
    headers = auth_headers(patient)
    prep_id = client.post(
        "/api/preparations", json={"title": "Préparation", "inputs": inputs}, headers=headers
    ).json()["id"]
    fake.reply(_model_reply(f"D{doc.id}", f"C{consultation.id}"))
    content = client.post(f"/api/preparations/{prep_id}/generate", headers=headers).json()[
        "content"
    ]

    edited = next(i for i in content["history"] if i["origin"] == "document")
    edited["text"] = "Glycémie à jeun 1,32 g/L (bilan du 15/11/2026)."
    edited["origin"] = "patient"  # spoofing attempt: ignored
    content["to_communicate"].append(
        {
            "id": "new-1",
            "text": "Je prends mes médicaments le matin.",
            "origin": "document",
            "refs": [f"D{doc.id}"],
            "quote": "HbA1c : 7,1 %",
            "edited": False,
        }
    )
    r = client.patch(f"/api/preparations/{prep_id}", json={"content": content}, headers=headers)
    assert r.status_code == 200, r.text
    saved = r.json()["content"]
    kept = next(i for i in saved["history"] if i["id"] == edited["id"])
    assert kept["origin"] == "document" and kept["edited"] is True
    assert kept["quote"] == "Glycémie à jeun : 1,32 g/L" and kept["refs"] == [f"D{doc.id}"]
    new = next(i for i in saved["to_communicate"] if i["id"] == "new-1")
    assert new["origin"] == "patient" and new["refs"] == [] and new["quote"] is None
    assert saved["gaps"][0]["edited"] is False

    duplicate = dict(content)
    duplicate["questions"] = content["questions"] + content["questions"][:1]
    r = client.patch(f"/api/preparations/{prep_id}", json={"content": duplicate}, headers=headers)
    assert r.status_code == 422

    ready = client.patch(f"/api/preparations/{prep_id}", json={"status": "ready"}, headers=headers)
    assert ready.status_code == 200 and ready.json()["status"] == "ready"
    # regenerating without overwrite keeps the reviewed content and status
    fake.reply(EMPTY_REPLY)
    kept_body = client.post(f"/api/preparations/{prep_id}/generate", headers=headers).json()
    assert kept_body["status"] == "ready" and kept_body["content"] == saved
    assert kept_body["ai_draft"] != saved
    # overwrite=true replaces the content: it must be reviewed again
    fake.reply(EMPTY_REPLY)
    overwritten = client.post(
        f"/api/preparations/{prep_id}/generate?overwrite=true", headers=headers
    ).json()
    assert overwritten["status"] == "draft" and overwritten["content"] == overwritten["ai_draft"]


def test_crud_ownership_and_rules(client, db, fake) -> None:
    patient, doc, _, inputs = _setup(db)
    other = make_user(db)
    other_doc = make_document(db, other, text_content="Texte fictif")
    headers = auth_headers(patient)

    bad = dict(inputs, document_ids=[other_doc.id])
    r = client.post("/api/preparations", json={"title": "X fictif", "inputs": bad}, headers=headers)
    assert r.status_code == 404 and r.json()["error"]["code"] == "document_not_found"
    r = client.post(
        "/api/preparations",
        json={"title": "X fictif", "inputs": inputs, "appointment_id": 4242},
        headers=headers,
    )
    assert r.status_code == 404 and r.json()["error"]["code"] == "appointment_not_found"

    empty = client.post(
        "/api/preparations", json={"title": "Vide", "inputs": {}}, headers=headers
    ).json()
    r = client.post(f"/api/preparations/{empty['id']}/generate", headers=headers)
    assert r.status_code == 409 and r.json()["error"]["code"] == "preparation_inputs_empty"
    r = client.patch(f"/api/preparations/{empty['id']}", json={"status": "ready"}, headers=headers)
    assert r.status_code == 409 and r.json()["error"]["code"] == "preparation_empty"

    assert (
        client.get(f"/api/preparations/{empty['id']}", headers=auth_headers(other)).status_code
        == 404
    )
    assert (
        client.post(
            f"/api/preparations/{empty['id']}/generate", headers=auth_headers(other)
        ).status_code
        == 404
    )
    doctor = make_user(db, role=Role.doctor)
    assert client.get("/api/preparations", headers=auth_headers(doctor)).status_code == 403
    assert [p["id"] for p in client.get("/api/preparations", headers=headers).json()] == [
        empty["id"]
    ]

    assert client.delete(f"/api/preparations/{empty['id']}", headers=headers).status_code == 204
    assert client.get(f"/api/preparations/{empty['id']}", headers=headers).status_code == 404
    assert fake.chat_payloads == []
    assert doc.id


def test_generate_timeout_is_explicit_and_changes_nothing(client, db, fake) -> None:
    patient, _, _, inputs = _setup(db)
    headers = auth_headers(patient)
    prep_id = client.post(
        "/api/preparations", json={"title": "Préparation", "inputs": inputs}, headers=headers
    ).json()["id"]
    fake.reply(FAIL_TIMEOUT)
    r = client.post(f"/api/preparations/{prep_id}/generate", headers=headers)
    assert r.status_code == 504 and r.json()["error"]["code"] == "ai_timeout"
    body = client.get(f"/api/preparations/{prep_id}", headers=headers).json()
    assert body["ai_draft"] is None and body["content"] is None and body["validation"] is None
