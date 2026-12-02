# Annex B: Project sheet (draft), WASSEL CARE

> **Status: DRAFT v1, 2 Dec 2026.** Due with the technical submission on **Fri 4 Dec 2026, 22:00 (Tunisia,
> UTC+1)**. The draft follows the six sections of the official Annex B project sheet (spec pp. 18–20), box by
> box, so that a teammate can paste each box into the form. The organisers' PDF is not in this repository:
> **check each box title against the PDF before pasting.**
>
> **Evidence status:** as of 2 Dec 2026 the team has **not interviewed any patient, relative or clinician**,
> **no clinician has reviewed the prototype**, and **no clinical validation** has been done. Every figure
> marked MEASURED comes from our own tests, run on synthetic data on one laptop.

**Tag legend** (keep the tags in the form if there is room):
**[FACT — Sx]** is checked in source Sx (list at the end; same IDs as the Annex A evidence register).
**[SPEC SITUATION]** is one of the organisers' fictional scenarios. **[ASSUMPTION — to verify]** is our own
hypothesis. **[MEASURED — date]** is the result of a test or evaluation we actually ran, on synthetic data.
**[PLANNED]** has not been done yet. Fill every **[to fill]** before submitting. If real validation happens
before 4 Dec 22:00, add it as **[USER INPUT — V1, n = X, dates]** or **[CLINICIAN REVIEW — role, date]**.
Never write "validated by".

---

## 1. Team and project

| Field | Content |
|---|---|
| Solution name | **WASSEL CARE** |
| Team name | [to fill] |
| Track / areas | Track 03: Healthcare Access & Care Coordination. Area A (finding appropriate, verified care) and area B (continuity of care) |
| Main contact | [to fill: name, e-mail, phone] |

| Member | Role in the project | Field of study / skills | E-mail |
|---|---|---|---|
| [to fill] | [to fill] | [to fill] | [to fill] |
| [to fill] | [to fill] | [to fill] | [to fill] |
| [to fill] | [to fill] | [to fill] | [to fill] |
| [to fill] | [to fill] | [to fill] | [to fill] |

---

## 2. Problem and users

### 2.1 Priority problem

> A person living far from a specialist centre, and the relative who helps them, cannot reliably find an
> appropriate service that is actually available, and loses results and follow-up instructions between
> consultations. [SPEC SITUATION A + B; FACT — S1, S4]
> The priority cause we chose (Annex A) is **fragmented, unverified information along the care pathway**:
> before the consultation (which service, where, under which conditions, whether it is available) and after
> it (results, instructions, whom to contact). We chose it because a student team can act on it without new
> staff or facilities, and AI can help there without taking any medical decision. [ASSUMPTION — our reasoning]

### 2.2 Target users

> * **Primary**: adults in towns or rural areas of interior regions who need a specialist or a follow-up for a
>   non-emergency health problem. [SPEC SITUATION]
> * **Relatives (caregivers)**: they organise travel and appointments. They get their own account and see only
>   what the patient shares. [SPEC SITUATION; acceptance is ASSUMPTION A8]
> * **Receiving professionals**: doctors verified by an administrator, who receive a consent-based share.
>   [DESIGN]
> * **Out of scope**: emergencies (190, SAMU), diagnosis, triage, prescribing, teleconsultation.

### 2.3 Evidence of need (published sources only; no user feedback collected yet)

> * Among Tunisians who had contact with a public clinic or hospital in the past 12 months, 63 % found it
>   difficult or very difficult to get care; this rises to 65–68 % in the North-West, Centre and South
>   (59 % in Grand Tunis). [FACT — S1, survey March 2024]
> * A health facility was in or near the survey area in 53 % of urban areas but only 27 % of rural areas.
>   [FACT — S1]
> * The health workforce is "highly imbalanced in favour of coastal cities" [FACT — S5]. 89 % of public
>   specialists were in coastal regions in 2011 [FACT — S6, dated].
> * WHO notes "fragmented health information systems" and lists continuity of care as a priority. [FACT — S4]
> * Follow-up is a long-term need: 12.5 % of adults had raised blood glucose and 23.2 % raised blood pressure
>   in 2017. [FACT — S5]
> * **No interview, survey or clinician feedback** has been collected as of 2 Dec 2026.

### 2.4 Changes since ideation (Annex A)

> No change came from users or clinicians, because none has been consulted yet. These changes came from our
> own testing:
> 1. **Summaries are stricter.** On 2 Dec our browser test caught the model calling an HbA1c value "within
>    the reference range" when it was outside it. Judgement words and numbers are now checked against the
>    quote, and the model's free-text "limitations" are no longer shown. [MEASURED — 2 Dec]
> 2. **OCR is optional.** Tesseract is not installed on the dev machine, so the app says "OCR unavailable"
>    and offers manual text.
> 3. **Caregivers are not verified** (only doctors are). Before a share is created, the app shows the
>    caregiver's e-mail with a notice to check the address.
> 4. Scope is unchanged: there is no booking and no teleconsultation.

---

## 3. The solution

### 3.1 In one sentence

> WASSEL CARE helps a patient who lives far from specialist care find a suitable, sourced service through a
> local AI that only extracts search criteria. It keeps her documents, follow-up and consultation preparation
> in one place, which she shares, with consent and the right to revoke, with a verified doctor or a relative.

### 3.2 Value proposition

> * **Find care without being triaged by a machine.** The AI turns a free-text request into criteria from
>   closed lists. Results come only from the directory, and each one says which stored field matched which
>   criterion. Unknown information stays "Information non disponible". When nothing matches locally, nearby
>   results are shown and labelled.
> * **Keep care continuous.** Documents are encrypted in one place. Summaries quote the document word for
>   word. The consultation preparation is built from her own inputs, each line tagged by origin. Clinician
>   instructions are kept apart from her own notes.
> * **Stay in control.** She shares item by item, can set an expiry, revokes at any time, and sees every
>   access.
> * **Privacy.** The model runs locally, so no health data goes to a cloud AI. [DESIGN, tested on synthetic
>   data]

### 3.3 Priority medical functions

**Met** means the acceptance criterion passed in tests we actually ran, on synthetic data only. **None of
these functions is clinically validated.**

| # | Function | Acceptance criterion | Evidence / test | Status |
|---|---|---|---|---|
| F1 | Navigation on stated criteria, **no triage** | A request that only describes symptoms (or an alarm, or an injection attempt) is never mapped to a specialty. Alarm phrases show the 190 notice first | Evaluation: **6/6** with no specialty inferred, **2/2** alarm notice first. `test_symptom_only_query_never_infers_a_specialty`; real model `test_real_symptom_only_query_is_not_triaged`. Browser: "j'ai mal à la poitrine depuis ce matin" gives no specialty and SAMU first [MEASURED — 1–2 Dec] | Met |
| F2 | Explained results from stored data only | Each result shows its source, its verification status and the stored field that matched each criterion. Unknown is never shown as "no". Out-of-scope questions (doses, diagnosis) are refused | `tests/test_directory.py` (11 passed), navigator tests. Evaluation: 26/28 requests fully correct, and the 2 misses (typos) ask which service is wanted; **4/4** out-of-scope requests refused [MEASURED — 1 Dec] | Met |
| F3 | Real, verified directory and availability | Entries from real sources, with availability verified and dated | The 51 centres are fictional, and `availability_verified_at` is never set in the seed | Simulated |
| F4 | Grounded document summary | Every point has a verbatim quote found in the document. No point judges a result or uses a value absent from its quote. Rejected points are counted and shown | Evaluation: **22/22** quotes verbatim. `test_summary_never_judges_or_invents_a_value`. Real-model re-run on the 2 Dec QA document: the judging narrative was removed and 2 points with unsupported values were dropped [MEASURED — 1–2 Dec] | Met |
| F5 | Consultation preparation with provenance | Every line is tagged with its origin (patient, document, past consultation, AI) and its source references. Unknown references and dose advice are rejected. Edits keep the origin. Only a "ready" sheet can be shared | `tests/test_ai_preparations.py`, real model `test_real_preparation_is_validated`. Browser: generate → edit → ready [MEASURED — 1–2 Dec] | Met |
| F6 | Text capture from documents | Text is extracted from PDFs and from photos or scans | PDF text layer tested. **OCR has never run** (Tesseract not installed); the patient types the text instead | Partial |
| F7 | Consent-based sharing, access control | A grantee sees only the listed items, and only while the grant is active. Revocation applies to the next request. Every read and refusal is audited and shown to the patient. Unverified doctors are refused | `test_sharing.py`, `test_shared_access.py`. Security audit: 76 routes x 8 actors, no Critical or High finding. Browser: doctor sees only shared items; after revocation, access ends and appears in the log [MEASURED — 30 Nov–2 Dec] | Met |
| F8 | Follow-up: clinician instructions vs patient notes | Instructions written by a clinician are read-only for the patient (status only). Appointments are the patient's own records, with no booking | `tests/test_care.py` (6 passed) and UI unit tests. **The care page has not been driven end to end in a browser** | Partial |
| F9 | Safe AI failure and emergency notice | Model down, timeout or malformed output gives an explicit error and the non-AI search, never a fabricated result. The 190 notice is on every signed-in screen | `test_structured_search_works_while_ai_is_down` and the 503/504/502 tests. Browser with Ollama stopped: error banner, then structured search [MEASURED — 2 Dec] | Met |
| F10 | Remote follow-up / teleconsultation | Remote consultation with a clinician | Not built. A real platform needs an authorisation [FACT — S3] | Unmet (out of scope) |

---

## 4. AI integration and medical verification

### 4.1 AI role and data

> * **Model**: Llama 3.1 8B (quantised) through Ollama, **on the same machine**. No cloud AI and no API key.
> * **Three narrow roles**: (1) extract search criteria from a request, using closed lists; (2) propose summary
>   points of a document, each with a quote; (3) sort the patient's own inputs into a preparation sheet.
> * **The code, not the model**, decides the specialty, the place, the search, availability, and what is kept.
> * **Data**: synthetic only. A prompt contains only the signed-in patient's own records. AI logs never store
>   the query, the document text or the raw output.

### 4.2 Explainability and traceability

> * Output is constrained by a JSON schema, validated with Pydantic, then checked by deterministic validators
>   (closed vocabularies, quote grounding, reference checks, forbidden content, judgement words and numbers).
> * Each search result shows which stored field matched which criterion. Each summary point shows its quote.
>   Each preparation line shows its origin badge and sources. The UI shows rejected counts.
> * Every AI call is logged with the model, the prompt version (`navigator-v1`, `summary-v1`,
>   `preparation-v1`), latency and validation statistics.

### 4.3 Medical verification

> **No clinician has reviewed WASSEL CARE, and no clinical validation has been performed (2 Dec 2026).** What
> exists: automated safety tests and an evaluation on synthetic inputs (§3.3). Planned actions from Annex A.
> **None has been done**; the Annex A target dates (1–3 Dec) have passed or are close, and new dates are [to fill]:
> * **V2**: 1–2 physicians (or senior medical students) review the navigator rules, the 190 notice, the alarm
>   phrase list, the preparation template and an AI summary of a synthetic document. Question: "What could
>   mislead a patient or a clinician?"
> * **V3/V4**: a healthcare worker checks the directory fields and the care-pathway and CNAM rules.
> * **V5**: a regulatory reading of Law 2004-63 and the telemedicine orders. **V6**: a usability test with
>   3–5 people. **V1**: 5–10 short conversations about the care process with patients or relatives.

### 4.4 Safety and limitations

> * The AI never diagnoses, triages, prescribes, changes a dose or treatment, or reassures. These rules live in
>   the prompts **and** in code that removes violations. If the model fails, the user gets an explicit error
>   and a non-AI path.
> * Limits: an 8B model makes extraction errors (2/28 typos missed, failing safely). The safety word lists
>   cover French and English plus a few Derja words, not Arabic script. Documents are cut at 6,000 characters
>   for summaries. Summaries take about 15–40 s and preparations about 33–50 s on a 6 GB GPU. Evaluation sets
>   are small and synthetic, so they are indicative only.
> * Not a medical device, not a teleconsultation platform, and no legal compliance claimed (`docs/SECURITY.md` §8).

---

## 5. Impact and feasibility

### 5.1 User impact: before and after, with indicators to measure (none measured yet)

| Step | Today [SPEC SITUATION / FACT] | With WASSEL CARE [DESIGN, tested on synthetic data] | Indicator to measure (planned, V6 / V2) |
|---|---|---|---|
| Find a service | Advice from relatives and online sources, which conflicts | Criteria from her own words, sourced results, labelled nearby options | Task success and time to find a suitable service (usability test) |
| Check if worth the trip | Availability unknown | Verified only when dated, otherwise "Information non disponible" | Share of results with dated availability, once real data exists |
| Keep documents | Paper and phones | One encrypted record, summaries with quotes | Share of test users who find a given result in under 1 min |
| Prepare the visit | From memory | Origin-tagged sheet built from her inputs | Clinician rating of the sheet's usefulness and accuracy (V2) |
| Share and follow up | A relative coordinates by phone | Item-level sharing, revocation, access log, separate clinician instructions | Users who understand what they shared and with whom (V6 question) |

### 5.2 Usability and accessibility

> * Mobile-first PWA, checked at 390, 820 and 1366 px with no horizontal overflow on the screens captured.
>   [MEASURED — 2 Dec]
> * The design rules are WCAG AA contrast and 44 px touch targets. **No keyboard or screen-reader audit has
>   been done yet.**
> * French is complete. English and Arabic are prepared but not verified, and whether users need Arabic
>   first is ASSUMPTION A11.
> * A relative helps through their own caregiver account, never with the patient's password.
> * **No usability test with real users yet** (V6 planned).

### 5.3 Costs and constraints

> * **Today**: everything (API, PostgreSQL, PWA, local LLM) runs on one laptop (RTX 4050 6 GB, 24 GB RAM). The
>   stack is open source, with no API fees and no cloud AI. Check the model's licence terms before any
>   deployment.
> * **Pilot hosting [ESTIMATE — not costed]**: one server with an NVIDIA GPU of at least 6 GB, PostgreSQL and
>   nginx with TLS, hosted in Tunisia (transfers abroad need INPDP authorisation [FACT — S9, art. 52]). We have
>   no quote yet, so we give no figure.
> * **Constraints**: INPDP declaration (art. 7), express written consent for health data (art. 14), a real
>   directory source with a verification process, doctor verification against the medical council register,
>   and TLS (not implemented).

### 5.4 Scalability

> * **Measured on one 6 GB GPU**: navigator median 4.2 s (p95 5.5 s), summaries about 15–40 s, preparations
>   about 33–50 s. The model handles one request at a time.
> * **Derived, not load-tested**: when requests queue, one GPU serves about 14 navigator requests or about 2
>   summaries per minute.
> * **Assumptions to verify (unmeasured)**: the API can scale horizontally once login throttling moves out of
>   process memory; AI jobs need a queue and more GPUs; doctor and document search should move to SQL
>   full-text search; the directory needs ongoing maintenance. **No load test has been run.**

---

## 6. Progress and deliverables

### 6.1 Project status

> Working prototype on synthetic data, all roles (patient, doctor, caregiver, admin) [MEASURED — 2 Dec 2026]:
> backend 264 tests passed and 1 skipped (PostgreSQL-only); 7/7 real-model tests; frontend typecheck clean,
> 58 tests passed and the production build works; browser flows 11/11 (demo) and 7/7 (records) at phone,
> tablet and desktop sizes; security audit with no Critical or High finding. **Not verified**: Docker
> deployment, real OCR, PWA install/offline, accessibility audit, English/Arabic UI. Honest feature matrix:
> `PROJECT_STATUS.md`.

| Deliverable | Link / location | Status |
|---|---|---|
| GitHub repository | <https://github.com/ymhamdi/ARIADNE/tree/wassel-care>. The repository is named ARIADNE; WASSEL CARE is on branch `wassel-care`. **It is private: share it with the jury before 4 Dec 22:00** | [to fill: access given to …] |
| Pitch deck | [to fill] | [to fill] |
| Architecture document | `docs/ARCHITECTURE.md` (with `docs/API.md`, `docs/DATABASE.md`, `docs/SECURITY.md`, `docs/AI_DOCUMENTATION.md`) | Written |
| Demo | Script: `docs/DEMO_SCRIPT.md`. Video: [to fill] | Script written; video [to fill] |
| Annex A | `docs/ANNEX_A_DRAFT.md` | [to fill: submitted on …] |

### 6.2 Next steps

> 1. Run V2 (clinician review) and V6 (usability test), and report the results as they are.
> 2. Pilot a real directory in one governorate, with a verification process (V3/V4).
> 3. Install and test OCR; verify the Arabic UI and extend the safety lists to Arabic script; add typo-tolerant
>    matching.
> 4. TLS, database encryption, key rotation; INPDP declaration before any real data.
> 5. Run the Docker deployment and a load test.

---

## Sources (same IDs as the Annex A evidence register, checked 29–30 Nov 2026)

* **S1**: *Les Tunisiens soutiennent l'accès universel aux soins et soulignent des difficultés persistantes*,
  Dispatch No. 976. Afrobarometer (A. Missaoui, I. Mezlini, Y. Meddeb), 2025.
  <https://www.afrobarometer.org/publication/ad976-les-tunisiens-soutiennent-lacces-universel-aux-soins-et-soulignent-des-difficultes-persistantes/>
* **S3**: JORT n° 73 of 14 June 2024, pp. 1632–1634, orders of the Minister of Health of 13 June 2024
  (telemedicine). Republic of Tunisia, 2024. <https://realites.com.tn/fr/wp-content/uploads/2024/06/jort-14-juin.pdf>
* **S4**: *Tunisia: Health Systems Profile* (WHO-EM/PHC/161/E). WHO EMRO, c. 2013.
  <https://applications.emro.who.int/docs/Country_profile_2013_EN_15402.pdf>
* **S5**: *Health workforce snapshot: Tunisia* (WHO-EM/HRH/647/E). WHO EMRO, 2020 (data 2017).
  <https://applications.emro.who.int/docs/WHOEMHRH647E-eng.pdf?ua=1>
* **S6**: *Rapport sur le droit à la santé en Tunisie*. Civil-society report by Tunisian physicians, 2016
  (figures mostly from 2011, not peer-reviewed). <https://inkyfada.com/wp-content/uploads/2020/12/ATDDS.pdf>
* **S9**: Loi organique n° 2004-63 du 27 juillet 2004 (personal data protection). Republic of Tunisia, 2004.
  <https://legislation-securite.tn/wp-content/uploads/sites/5/2023/11/Loi-n%C2%B0-2004-63-du-27-Juillet-2004-Fr.pdf>
* **S10**: *Tunisie, Conseils aux voyageurs, Contacts utiles* (SAMU 190). French Ministry for Europe and
  Foreign Affairs, page updated 15 Sep 2026.
  <https://www.diplomatie.gouv.fr/fr/information-par-pays/tunisie/conseils-aux-voyageurs-contacts-utiles>
