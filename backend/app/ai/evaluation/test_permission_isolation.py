"""Permission isolation tests enforcing PolicyEngine before RAG & AI capabilities."""

from uuid import UUID, uuid4

import pytest
from sqlalchemy.orm import Session

from app.ai.gateway.providers import MockModelGateway
from app.ai.models import DocumentChunk
from app.ai.orchestrator.service import AIOrchestratorService
from app.ai.rag.retriever import PermissionFilteredRetriever, clear_all_rag_caches
from app.ai.schemas import CitedQARequest, ConsultationPrepRequest, HandoverDraftRequest
from app.events.bus import InProcessEventBus
from app.modules.audit.service import AuditService
from app.modules.organizations.schemas import (
    CareTeamAssignmentCreate,
    OrganizationCreate,
    OrganizationMembershipCreate,
)
from app.modules.organizations.service import OrganizationService
from app.security.policy import PolicyEngine
from app.security.schemas import AccessGrantCreate, UserRegisterRequest
from app.security.service import AuthService, ConsentService
from app.shared.enums import (
    AccessPurpose,
    ActorRole,
    AuditOutcome,
    DataCategory,
    GrantType,
    OrganizationType,
)
from app.shared.errors import ErrorCode, WaselCareError
from app.shared.schemas import ActorContext
from app.workers.runner import register_ai_event_handlers


def _seed_actors_and_chunks(db: Session) -> dict[str, UUID]:
    clear_all_rag_caches()
    orgs = OrganizationService(db)
    auth = AuthService(db, org_service=orgs)
    gw = MockModelGateway()

    def _mk_user(email: str, name: str) -> UUID:
        session = auth.register(
            UserRegisterRequest(email=email, password="StrongPass123!", display_name=name)
        )
        return session.user.id

    patient_a = _mk_user("patient.a@waselcare.test", "Patient A")
    patient_b = _mk_user("patient.b@waselcare.test", "Patient B")
    oncologist = _mk_user("onco@waselcare.test", "Dr. Onco")
    endocrinologist = _mk_user("endo@waselcare.test", "Dr. Endo")
    pharmacist = _mk_user("pharm@waselcare.test", "Pharma One")
    caregiver = _mk_user("caregiver@waselcare.test", "Caregiver One")

    clinic = orgs.create_organization(
        OrganizationCreate(
            name="Synthetic Oncology & Endo Clinic",
            org_type=OrganizationType.CLINIC,
            city="Tunis",
        )
    )
    pharmacy = orgs.create_organization(
        OrganizationCreate(
            name="Synthetic Pharmacy",
            org_type=OrganizationType.PHARMACY,
            city="Tunis",
        )
    )
    orgs.add_membership(
        clinic.id, OrganizationMembershipCreate(user_id=oncologist, role=ActorRole.CLINICIAN)
    )
    orgs.add_membership(
        clinic.id, OrganizationMembershipCreate(user_id=endocrinologist, role=ActorRole.CLINICIAN)
    )
    orgs.add_membership(
        pharmacy.id, OrganizationMembershipCreate(user_id=pharmacist, role=ActorRole.PHARMACIST)
    )

    doc_cancer_a = uuid4()
    doc_diabetes_a = uuid4()
    doc_meds_a = uuid4()
    doc_b = uuid4()

    chunks_data = [
        (
            doc_cancer_a,
            patient_a,
            1,
            "Oncology Plan",
            "Oncology Cycle 3 paclitaxel chemotherapy scheduled at Clinique Espoir.",
            DataCategory.CANCER,
        ),
        (
            doc_diabetes_a,
            patient_a,
            1,
            "Glycemic Summary",
            "Diabetes HbA1c is 7.1% with fasting glucose target 80-130 mg/dL.",
            DataCategory.DIABETES,
        ),
        (
            doc_meds_a,
            patient_a,
            2,
            "Medications",
            "Active medications include Metformin 850 mg twice daily.",
            DataCategory.DOCUMENTS,
        ),
        (
            doc_b,
            patient_b,
            1,
            "Confidential B",
            "Patient B private cardiology discharge summary troponin normal.",
            DataCategory.DOCUMENTS,
        ),
    ]
    embeddings = gw.embed_texts([c[4] for c in chunks_data])
    for (doc_id, pid, page_no, sec, text, cat), emb in zip(chunks_data, embeddings, strict=True):
        db.add(
            DocumentChunk(
                document_id=doc_id,
                patient_id=pid,
                page_number=page_no,
                chunk_index=0,
                section_label=sec,
                content_text=text,
                embedding=emb,
                data_category=cat.value,
            )
        )
    db.commit()

    return {
        "patient_a": patient_a,
        "patient_b": patient_b,
        "oncologist": oncologist,
        "endocrinologist": endocrinologist,
        "pharmacist": pharmacist,
        "caregiver": caregiver,
        "clinic": clinic.id,
        "pharmacy": pharmacy.id,
        "doc_cancer_a": doc_cancer_a,
        "doc_diabetes_a": doc_diabetes_a,
        "doc_meds_a": doc_meds_a,
        "doc_b": doc_b,
    }


def _build_orchestrator(
    db: Session, bus: InProcessEventBus
) -> tuple[AIOrchestratorService, PolicyEngine, ConsentService, OrganizationService, AuditService]:
    audit = AuditService(db)
    orgs = OrganizationService(db)
    policy = PolicyEngine(db, org_service=orgs, audit_service=audit)
    consent = ConsentService(db, audit_service=audit, event_bus=bus)
    register_ai_event_handlers(bus)
    orchestrator = AIOrchestratorService(
        db,
        policy_engine=policy,
        audit_service=audit,
        event_bus=bus,
        gateway=MockModelGateway(),
    )
    return orchestrator, policy, consent, orgs, audit


def test_pharmacist_blocked_and_zero_rag_chunks(db_session: Session) -> None:
    ids = _seed_actors_and_chunks(db_session)
    bus = InProcessEventBus()
    orch, policy, _, _, audit = _build_orchestrator(db_session, bus)

    pharma_actor = ActorContext(
        user_id=ids["pharmacist"],
        active_role=ActorRole.PHARMACIST,
        organization_id=ids["pharmacy"],
        purpose=AccessPurpose.DISPENSING,
        request_id="req_pharma_1",
    )
    assert policy.get_allowed_categories(pharma_actor, patient_id=ids["patient_a"]) == set()

    retriever = PermissionFilteredRetriever(db_session, gateway=MockModelGateway())
    assert (
        retriever.retrieve(
            patient_id=ids["patient_a"],
            allowed_categories=policy.get_allowed_categories(
                pharma_actor, patient_id=ids["patient_a"]
            ),
            query="paclitaxel chemotherapy",
        )
        == []
    )

    with pytest.raises(WaselCareError) as exc_qa:
        orch.answer_patient_question(
            ids["patient_a"],
            CitedQARequest(question="What chemotherapy cycle is scheduled?"),
            actor=pharma_actor,
        )
    assert exc_qa.value.status_code == 403
    assert exc_qa.value.code == ErrorCode.ACCESS_DENIED_SCOPE

    with pytest.raises(WaselCareError) as exc_handover:
        orch.generate_handover_draft(
            ids["patient_a"],
            HandoverDraftRequest(target_specialty="Oncology"),
            actor=pharma_actor,
        )
    assert exc_handover.value.status_code == 403

    events, _ = audit.list_patient_history(
        ids["patient_a"], actor_filter_user_id=ids["pharmacist"]
    )
    denials = [e for e in events if e.outcome == AuditOutcome.DENIED.value]
    assert len(denials) >= 2


def test_cross_patient_isolation_patient_a_cannot_access_patient_b(db_session: Session) -> None:
    ids = _seed_actors_and_chunks(db_session)
    bus = InProcessEventBus()
    orch, _, _, _, _ = _build_orchestrator(db_session, bus)

    patient_a_actor = ActorContext(
        user_id=ids["patient_a"],
        active_role=ActorRole.PATIENT,
        purpose=AccessPurpose.SELF_MANAGEMENT,
        request_id="req_cross_1",
    )

    with pytest.raises(WaselCareError) as exc:
        orch.answer_patient_question(
            ids["patient_b"],
            CitedQARequest(question="What is the cardiology discharge summary?"),
            actor=patient_a_actor,
        )
    assert exc.value.status_code == 403
    assert exc.value.code == ErrorCode.ACCESS_DENIED_RELATIONSHIP

    res_a = orch.answer_patient_question(
        ids["patient_a"],
        CitedQARequest(question="troponin cardiology discharge"),
        actor=patient_a_actor,
    )
    assert all(c.document_id != ids["doc_b"] for c in res_a.citations)
    assert res_a.insufficient_evidence is True


def test_caregiver_without_cancer_scope_cannot_query_chemo_cycles(db_session: Session) -> None:
    ids = _seed_actors_and_chunks(db_session)
    bus = InProcessEventBus()
    orch, policy, consent, _, _ = _build_orchestrator(db_session, bus)

    patient_actor = ActorContext(
        user_id=ids["patient_a"],
        active_role=ActorRole.PATIENT,
        purpose=AccessPurpose.SELF_MANAGEMENT,
        request_id="req_grant_cg",
    )
    consent.create_grant(
        ids["patient_a"],
        AccessGrantCreate(
            grantee_user_id=ids["caregiver"],
            grant_type=GrantType.CAREGIVER_DELEGATION,
            permitted_actions=[
                "ai.scope_resolve",
                "ai.query",
                "documents.read",
                "medications.read",
            ],
            data_categories=[DataCategory.DOCUMENTS, DataCategory.MEDICATIONS],
            purpose=AccessPurpose.CAREGIVER_SUPPORT,
        ),
        actor=patient_actor,
    )
    db_session.commit()

    caregiver_actor = ActorContext(
        user_id=ids["caregiver"],
        active_role=ActorRole.CAREGIVER,
        purpose=AccessPurpose.CAREGIVER_SUPPORT,
        request_id="req_cg_qa",
    )
    allowed = policy.get_allowed_categories(caregiver_actor, patient_id=ids["patient_a"])
    assert DataCategory.CANCER not in allowed
    assert DataCategory.DOCUMENTS in allowed

    res = orch.answer_patient_question(
        ids["patient_a"],
        CitedQARequest(question="When is the paclitaxel chemotherapy cycle scheduled?"),
        actor=caregiver_actor,
    )
    assert "paclitaxel" not in res.answer.lower()
    assert res.insufficient_evidence is True
    assert all(c.data_category != DataCategory.CANCER for c in res.citations)


def test_condition_scope_isolation_and_consent_revocation_invalidation(db_session: Session) -> None:
    ids = _seed_actors_and_chunks(db_session)
    bus = InProcessEventBus()
    orch, _, consent, orgs, _ = _build_orchestrator(db_session, bus)

    patient_actor = ActorContext(
        user_id=ids["patient_a"],
        active_role=ActorRole.PATIENT,
        purpose=AccessPurpose.SELF_MANAGEMENT,
        request_id="req_setup_docs",
    )
    orgs.assign_care_team_member(
        ids["patient_a"],
        CareTeamAssignmentCreate(
            clinician_user_id=ids["oncologist"],
            organization_id=ids["clinic"],
            relationship_role="oncologist",
            allowed_categories=[DataCategory.CANCER, DataCategory.DOCUMENTS],
        ),
    )
    endo_grant = consent.create_grant(
        ids["patient_a"],
        AccessGrantCreate(
            grantee_user_id=ids["endocrinologist"],
            grantee_org_id=None,
            grant_type=GrantType.CLINICIAN_SHARE,
            permitted_actions=["*"],
            data_categories=[DataCategory.DIABETES, DataCategory.DOCUMENTS],
            purpose=AccessPurpose.TREATMENT,
        ),
        actor=patient_actor,
    )
    db_session.commit()

    onco_actor = ActorContext(
        user_id=ids["oncologist"],
        active_role=ActorRole.CLINICIAN,
        organization_id=ids["clinic"],
        purpose=AccessPurpose.TREATMENT,
        request_id="req_onco_prep",
    )
    onco_prep = orch.generate_consultation_prep(
        ids["patient_a"],
        ConsultationPrepRequest(encounter_focus="chemotherapy cycle"),
        actor=onco_actor,
    )
    conds = onco_prep.output["active_conditions_summary"]
    assert len(conds) == 1
    assert conds[0]["module_type"] == "cancer"
    assert all(c.data_category != DataCategory.DIABETES for c in onco_prep.citations)

    endo_actor = ActorContext(
        user_id=ids["endocrinologist"],
        active_role=ActorRole.CLINICIAN,
        organization_id=ids["clinic"],
        purpose=AccessPurpose.TREATMENT,
        request_id="req_endo_qa",
    )
    endo_qa = orch.answer_patient_question(
        ids["patient_a"],
        CitedQARequest(question="What is the HbA1c and glucose target?"),
        actor=endo_actor,
    )
    assert endo_qa.insufficient_evidence is False
    assert any(c.document_id == ids["doc_diabetes_a"] for c in endo_qa.citations)
    assert all(c.data_category != DataCategory.CANCER for c in endo_qa.citations)

    # Revoke Endocrinologist's grant -> ConsentRevoked clears cache & blocks immediately
    consent.revoke_grant(ids["patient_a"], endo_grant.id, actor=patient_actor)
    db_session.commit()

    with pytest.raises(WaselCareError) as exc_revoked:
        orch.answer_patient_question(
            ids["patient_a"],
            CitedQARequest(question="What is the HbA1c?"),
            actor=endo_actor,
        )
    assert exc_revoked.value.status_code == 403
    assert exc_revoked.value.code == ErrorCode.CONSENT_REVOKED_OR_EXPIRED
