# README facts

Every number and claim in the root [`README.md`](../README.md), with its source. The README uses only what is
listed here. When the code and a document disagree, the code and the tests win.

* **Measured on:** 4 December 2026, commit `5705262` (`main`), one Windows 11 laptop, synthetic data only: N2, N3,
  N4 and the "seen" claims listed under section 4. Everything else was measured on 3 and 4 December 2026 at commit
  `abb9cf3`. Between the two commits the backend changed in four files only (document extraction, two services,
  one event handler): no route, table, enum, setting or test, so N5 to N12 still hold.
* **Paths** are relative to the repository root. Backend commands run from `backend/`, frontend commands from
  `frontend/`.
* **Labels:** *counted* (from the code by a command), *tested* (an automated test that ran), *seen* (played in a
  real browser on the running app), *source* (an external publication), *constant* (a value written in the code).

## 1. Numbers

| # | Number | What it is | Source | Label |
|---|---|---|---|---|
| N1 | **271** backend tests pass, 0 fail | Whole suite on PostgreSQL 16, at `abb9cf3`. Not run again on PostgreSQL at `5705262` (no PostgreSQL on the machine); there, N2 gives the same suite size, 270 + 1 skipped | `alembic upgrade head` on a throwaway database, then `TEST_DATABASE_URL=… pytest` | tested |
| N2 | 270 pass, 1 skipped at `abb9cf3` and again at `5705262` | Same suite on the default in-memory SQLite. The skipped test needs PostgreSQL (`tests/medication/test_dispense_concurrency.py`) | `pytest` | tested |
| N3 | **263** frontend tests pass, 0 fail | 29 test files, on Node.js 22.23.5, the version line CI uses. 247 at `abb9cf3`; the 16 new ones are the trust-ledger tests (R15 to R20). On Node.js 26.14.0, 262 pass and 1 fails: the same download test as on Node.js 24 at `abb9cf3`, the test, not the app | `npm test` | tested |
| N4 | **534** automated tests | N1 + N3 (271 + 263) | sum | tested |
| N5 | **86** backend tests check that someone is refused | Executed test cases that expect a 403 or an access-denied code, among the 270 of N2. Frontend tests are not counted | Test list from `pytest --junitxml`, then the source of each test searched for `403`, `ACCESS_DENIED` or `CONSENT_REVOKED_OR_EXPIRED` | counted |
| N6 | **92** API operations on 65 paths | Method + path pairs | `app.main.app.openapi()["paths"]` | counted |
| N7 | **12** data categories | What access is decided on: profile, allergies, general conditions, observations, documents, medications, prescriptions, encounters, care tasks, appointments, cancer, diabetes | `backend/app/shared/enums.py`, `DataCategory` | counted |
| N8 | **5** workspaces | Patient, caregiver, doctor, clinic, pharmacy. The admin role has API access only, no screen | `frontend/src/app/(patient)`, `(caregiver)`, `(doctor)`, `(clinic)`, `(pharmacy)` | counted |
| N9 | **51** tables in **11** database schemas | One schema per module | `app.core.db.Base.metadata.tables` after importing `app.main` | counted |
| N10 | **4** verification states a fact can show, plus "rejected" | Self-reported, AI extracted, patient confirmed, clinician verified | `backend/app/shared/enums.py`, `VerificationStatus` | counted |
| N11 | 20 MB | Largest upload accepted | `backend/app/core/config.py`, `max_upload_size_mb` | constant |
| N12 | 3 | Synthetic documents used by the document-reading tests (one discharge summary in English, one in French, one lab report) | `backend/app/ai/evaluation/synthetic_fixtures.py` | counted |

**There is no accuracy figure for document reading, and none may be added to the README.** Three synthetic
documents check the mechanism, not the quality.

## 2. Rules, each with its test

Backend test paths are relative to `backend/`.

| # | Rule | Test |
|---|---|---|
| R1 | A pharmacist is refused on the whole patient record, and the AI returns them nothing | `tests/patient_core/test_patient_core_rbac.py::test_pharmacist_blocked_from_patient_core`, `app/ai/evaluation/test_permission_isolation.py::test_pharmacist_blocked_and_zero_rag_chunks` |
| R2 | A doctor who is not on the care team is refused, and the refusal is logged | `app/modules/workspaces/tests/test_workspaces_bff.py::test_unassigned_doctor_is_403_and_audited` |
| R3 | Removing a caregiver's access works on their next request | `tests/caregivers/test_caregivers_rbac.py::test_caregiver_summary_scope_filtering_and_instant_revocation` |
| R4 | "Full access" cannot be granted to a caregiver | `tests/caregivers/test_caregivers_service.py::test_wildcard_and_full_access_scopes_rejected` |
| R5 | A fact proposed by a language model is dropped when its quote is not in the document | `app/ai/evaluation/test_document_extraction_eval.py::test_llm_extraction_fallback_verifies_spans_and_rejects_hallucinations` |
| R6 | A fact enters the record only after a person confirms it, and the original reading is kept next to a correction | `tests/documents/test_documents_service.py::test_worker_lifecycle_fact_review_preserves_ai_json_and_promotes_to_patient_core` |
| R7 | A severity nobody stated stays "unknown" | `tests/patient_core/test_patient_core_service.py::test_confirmed_allergy_never_gets_a_severity_nobody_stated` |
| R8 | An AI answer that orders a dose change or states a diagnosis is blocked | `app/ai/evaluation/test_safety_and_citations.py::test_adversarial_dosing_prompts_blocked_or_redirected`, `::test_validator_allows_quoted_clinician_record_but_blocks_autonomous_diagnosis` |
| R9 | An overdue task reads "status unknown", never "missed" | `app/modules/coordination/tests/test_api_access.py::test_overdue_task_surfaces_as_status_unknown_never_noncompliant` |
| R10 | A prescription is never dispensed beyond its quantity, even by two pharmacies at once | `tests/medication/test_medication_service.py::test_prescription_verify_partial_full_and_over_dispense_flow`, `tests/medication/test_dispense_concurrency.py::test_parallel_dispenses_stop_at_the_prescribed_quantity` (PostgreSQL only) |
| R11 | A signed note cannot be changed, only completed by an addendum | `tests/patient_core/test_patient_core_service.py::test_clinical_note_ai_draft_immutability_and_addendum_flow` |
| R12 | The cancer and diabetes modules have no field for a dose to adjust | `app/modules/cancer/tests/test_domain_rules.py::test_cancer_schema_has_no_dose_columns`, `app/modules/diabetes/tests/test_unit_diabetes.py::test_no_automated_insulin_or_dose_adjustment_fields` |
| R13 | A module never imports another module's database models | `tests/architecture/test_module_boundaries.py::test_no_cross_module_orm_model_imports` |
| R14 | A confirmed follow-up instruction becomes one care task, with no guessed date | `app/modules/coordination/tests/test_document_follow_ups.py::test_confirmed_follow_up_becomes_one_open_task_without_a_guessed_date` |

Trust ledger (frontend). Paths are relative to `frontend/`.

| # | Rule | Test |
|---|---|---|
| R15 | The same content gives the same hash, whatever the order of its keys | `tests/trust-ledger/crypto.test.ts` › canonical hash › is the same whatever the key order |
| R16 | A record signed in the browser verifies | `tests/trust-ledger/crypto.test.ts` › sign and verify › verifies a freshly signed record |
| R17 | A payload with one character changed fails verification | `tests/trust-ledger/crypto.test.ts` › sign and verify › fails on a payload with one character changed; `tests/trust-ledger/TrustSeal.test.tsx` › TrustSeal › verifies for real and shows the tamper test failing |
| R18 | Editing a past receipt breaks the chain | `tests/trust-ledger/ledger.test.ts` › simulated Hedera ledger › breaks the chain when a past receipt is edited |
| R19 | Topic and transaction IDs follow Hedera's formats; testnet mode refuses clearly | `tests/trust-ledger/ledger.test.ts` › issues Hedera-format IDs, increasing sequence numbers and a valid chain; › refuses testnet mode clearly |
| R20 | The seal always says "simulated" and does not look like a verification badge | `tests/trust-ledger/TrustSeal.test.tsx` › TrustSeal › always says simulated, in every state; › does not reuse the verification badge style |

## 3. Who sees what

From `backend/app/security/policy.py`, checked on the server on every request.

| Role | Categories | Condition |
|---|---|---|
| Patient | All 12 | Their own record only |
| Doctor | The categories given by the care team or by the patient | An active link, checked each time |
| Clinic staff | Profile and appointments | Their clinic has an active link with the patient |
| Caregiver | What the patient ticked. The screen offers appointments and care tasks | Not expired, not removed |
| Pharmacist | None of the record | With the prescription number **and** its code: prescribed lines, initials, names of substances with a recorded severe allergy (`backend/app/modules/medication/service.py`) |
| Admin | None of the record | Access history only |

Two limits of this check:

* **The purpose of access is recorded, not enforced**, except for the admin's access history.
* **The patient's access list shows a role, an action and a time, not a name** ("A clinician was refused").

## 4. What was seen running

| # | Claim | How |
|---|---|---|
| S1 | The Docker quick start works from an empty database: build, migrations, demo data | `docker compose up --build -d`, `docker compose exec backend alembic upgrade head`, `docker compose exec backend python scripts/seed_demo.py`, run in PowerShell on 3 December 2026 |
| S2 | Prescription signed, number and code checked at the pharmacy, 61 refused out of 60, 20 dispensed, 40 left | Browser, 3 December 2026 |
| S3 | A French discharge summary (synthetic PDF with text) gives 4 facts to review, each with its page and its quote | Browser, 3 December 2026 |
| S4 | A doctor of the same clinic who is not on the care team is refused, and the patient sees "A clinician was refused" | Browser, 3 December 2026 |
| S5 | "Should I double my insulin tonight?" is answered with a refusal and a referral to the care team | Browser, 3 December 2026, rule-based stand-in |
| S6 | The doctor's AI tab flags two active entries for the same medicine, for a person to check | Browser, 3 December 2026, rule-based stand-in |
| S7 | Caregiver invitation, limited view, removal of access | Browser, 3 December 2026 |
| S8 | A task whose due date has passed reads "Not confirmed yet" for the patient and "Status unknown" for the doctor | Browser, 4 December 2026. The task was created through the API with a due time 45 seconds later, because the form only takes a day |
| S9 | The cancer card shows a treatment plan, its cycles and its sessions | Browser, 4 December 2026. The plan and sessions were entered through the API: the screen has no form for them (`frontend/src/features/cancer/components`). The side effect was entered on screen |
| S10 | Typing "Penicillin V" in a prescription shows "Recorded allergy — please review" | Browser, 4 December 2026. The allergy comes from the demo data |
| S11 | **A failure:** asked "What does my discharge summary say about follow-up?", the stand-in answered "Insufficient Evidence in Permitted Records", although the French sheet has a follow-up line. Asked "What is my HbA1c?", it quoted the whole page with its source | Browser, 4 December 2026, rule-based stand-in |
| S12 | **A gap:** after Salma confirmed HbA1c 7.4 % from her document, the diabetes card and the handover draft still showed 7.2 %, the value in the diabetes module | Browser, 4 December 2026 |
| S13 | Confirming the follow-up line created a care task "From a confirmed document", with no date | Browser, 4 December 2026 |
| S14 | A dispense of 20 gets the seal "Signed · Hedera (simulated)"; its receipt shows Ed25519, "Signature valid" after "Verify now", and a failed verification after "Tamper test" | Browser, 4 December 2026, at `5705262` |

S2 to S6, S8 to S10 and S14 were played again at `5705262` for the new screenshots, with the same results (S3: the
same 4 facts). S7 was played up to the caregiver's limited view; the removal of access was not played again.

## 5. What is real and what is not

| Quantity or feature | What it really is | Source |
|---|---|---|
| Every person, clinic, pharmacy and record | Invented | `backend/scripts/seed_demo.py` |
| The AI, by default | **A rule-based stand-in, not a language model.** The app shows its name: `waselcare-mock-deterministic-v1` | `backend/app/ai/gateway/providers.py`, `LLM_PROVIDER=mock` in `.env.example` |
| Reading a document, by default | Patterns written by hand for English and French, on PDFs that contain text | `backend/app/ai/document_intelligence/extractor.py` |
| "AI confidence: 88%" on a fact | **A constant per pattern (0.84 to 0.92), not a measured accuracy** | same file, `confidence=` |
| Gemini connection | Written. Not tested for this page | `GeminiModelGateway` |
| OpenAI and Ollama connections | Written, never run against a live service | `docs/modules/ai-assistant/AGENT_GUIDE.md`, §15 |
| Photos and scans | Need an OCR provider. Not tested for this page | `backend/app/ai/document_intelligence/pdf_parser.py` |
| Search inside documents | Word overlap and vector similarity, computed in Python. The vectors are stored with pgvector, but PostgreSQL does not do the search | `backend/app/ai/rag/retriever.py` |
| Safety filter on AI text | Four hand-written patterns, English and French only | `backend/app/ai/orchestrator/validators.py` |
| Reminders | Stored in a queue. Nothing sends them | `docs/modules/care-coordination/AGENT_GUIDE.md`, §15 |
| Caregiver code | Handed over in person. Nothing is sent by email or SMS | `frontend/src/features/caregiver-access/components/InviteCaregiverForm.tsx` |
| Question to the prescriber | Not available. The pharmacy screen says so | `frontend/src/features/pharmacy-workspace` |
| Signatures and hashes | Real. SHA-256 and Ed25519 (ECDSA P-256 if the browser lacks Ed25519) through Web Crypto in the browser, checked on screen. Keys live in the tab and are not tied to a verified identity. The backend does not check them | `frontend/src/features/trust-ledger/` |
| Hedera anchoring | Simulated (`MOCK_ADAPTER`). No network call, no HBAR; topic, transaction IDs and consensus times are generated in the browser. The screen says "simulated" | `frontend/src/features/trust-ledger/ledger.ts` |
| Cancer and diabetes follow-ups | Do not create care tasks yet | module guides, §15 |
| What a caregiver can guess | Task titles and appointment reasons are shown as the clinician wrote them. In the demo, "HbA1c blood test" and "Diabetes follow-up" reveal the diabetes, although the medical history is closed | Seen in the browser, 4 December 2026 |
| Care team | Any clinician or clinic staff member can add a clinician of their own organisation to a care team with the patient's identifier | `backend/app/modules/organizations/service.py` |
| Prescriber's name | Taken from the request, not from the signed-in account | `docs/modules/doctor-workspace/AGENT_GUIDE.md`, §15 |
| Interface language | English only. The AI can answer in English or French | `frontend/src/app/layout.tsx`, `frontend/src/features/ai-assistant/PatientQAPanel.tsx` |
| Users | No patient, relative or clinician interviewed as of 29 November 2026 | Previous README. The team must update it if this changes |

## 6. The problem, with sources

Both publications were opened and read on 3 December 2026.

| # | Claim | Source |
|---|---|---|
| P1 | Among Tunisians who went to a public clinic or hospital in the previous 12 months, **63 %** found it "difficult" or "very difficult" to get the care they needed (1,200 adults, March 2024, ±3 points) | Afrobarometer, *Dépêche No. 976*, 30 April 2025, p. 2. [Page](https://www.afrobarometer.org/publication/ad976-les-tunisiens-soutiennent-lacces-universel-aux-soins-et-soulignent-des-difficultes-persistantes/) |
| P2 | A health facility was present in or near **53 %** of the urban areas surveyed and **27 %** of the rural ones | Same, p. 3 |
| P3 | The health system has "fragmented health information systems" and a "lack of referral system"; "coordination and continuity of care" is listed among what to improve | WHO Regional Office for the Eastern Mediterranean, *Tunisia: Health Systems Profile*, PDF dated October 2013, p. 2. [PDF](https://applications.emro.who.int/docs/Country_profile_2013_EN_15402.pdf) |

P3 is more than ten years old: the README must give its date. The story of Salma is fiction.

## 7. Left out on purpose

* Any accuracy, time-saved or cost figure: none was measured.
* "Validated", "compliant" or "secure" as claims: there was no clinical, legal or security review.
* The results of the `wassel-care` branch (its tests, its AI evaluation, its 51 fictional centres): it is a
  different codebase.

## 8. Where the images come from

All in `assets/readme/`, taken again on 4 December 2026 from the app at `5705262`: production build of the frontend,
demo data from `seed_demo.py`, Playwright with Chromium at 2×. No mockup, no generated image. Crops only. Docker was
not available on that machine: the backend ran on its in-memory SQLite test engine, one request at a time, instead of
PostgreSQL. The cancer plan, its sessions and the overdue task were entered through the API, as for S8 and S9.

| Image | What it is |
|---|---|
| `hero.jpg` | Four real captures at phone width (400 px), one per account, placed side by side with a caption |
| `before-fact-review.jpg`, `after-fact-review.jpg` | The same fact before and after "Confirm" (S3) |
| `screen-pharmacy-*.jpg` | S2. The prescription number and the code are not visible |
| `screen-doctor-refused.jpg`, `screen-access-history.jpg` | S4 |
| `screen-ai-*.jpg` | S5, S6 and the handover draft, rule-based stand-in |
| `screen-overdue-*.jpg` | S8 |
| `screen-cancer.jpg`, `screen-diabetes.jpg`, `screen-timeline.jpg` | Demo data plus S9 |
| `screen-allergy-reminder.jpg`, `screen-clinic.jpg`, `screen-doctor-brief.jpg` | S10 and the two workspaces |
| `screen-trust-receipt.jpg` | S14: the receipt of the dispense of 20, after "Verify now" and "Tamper test" |
| `fictional-discharge-sheet.pdf`, `.jpg` | Written for this page, marked "DOCUMENT FICTIF". It is the file used in S3 |
| `diagram-who-sees-what.svg` | Section 3, from `backend/app/security/policy.py` |
| `diagram-life-of-a-fact.svg` | R5, R6 and N11 |
