<div align="center">

# ARIADNE · WaselCare

### One patient. One record. Everyone sees only their part.

A care coordination prototype for Tunisia. The patient holds one health record. Doctors, clinic staff, pharmacists
and relatives each open their own view of it. AI reads the paperwork and drafts; **people decide**.

**HackNHeal 2026 Medical AI Hackathon · Android Club INSAT × Symbio INSAT · Track 03: Healthcare Access & Care Coordination**

[Quick start](#quick-start) · [5-minute tour](#try-it-in-5-minutes) · [What is real](#labelled-honestly) · [Docs](#documentation) · [Credits](#credits-and-ai-use)

<img src="assets/readme/hero.jpg" width="100%" alt="The same patient record opened by four accounts. Salma sees her whole record, Dr. Amira sees the clinical brief, Sami the caregiver sees only tasks and appointments under the initials S. T., and Karim the pharmacist sees one prescription.">

**5** workspaces on one record · **12** data categories checked on the server · **92** API operations<br>
**534** automated tests pass, 0 fail · **86** of them check that someone is *refused*

<sub>Real captures, synthetic data. Every number has its source in <a href="docs/readme-facts.md">docs/readme-facts.md</a>.</sub>

</div>

> [!IMPORTANT]
> This is a prototype, not a medical device, and it has not been clinically validated. All data in it must be
> synthetic. Emergency in Tunisia: **190 (SAMU)**.

## Salma goes home with a sheet of paper

<img align="right" width="40%" src="assets/readme/fictional-discharge-sheet.jpg" alt="Fictional French discharge sheet marked DOCUMENT FICTIF: latex allergy, HbA1c 7.4 %, Ondansetron 8 mg, diabetes consultation in 3 weeks.">

*Salma is fictional.* She is 58, has diabetes and is followed in oncology. She leaves the hospital with one sheet: an
allergy, a lab result, a new medicine, a follow-up in three weeks.

Now imagine the next month.

- Her diabetes doctor has never seen the sheet.
- The pharmacist can't tell if the prescription was already filled elsewhere.
- The relative who helps her by phone has no access, or has her password.
- Nobody knows if the follow-up happened.

**The information exists. It just doesn't travel with her.**

<br clear="right">

In a 2024 survey, **63 %** of Tunisians who had used a public clinic or hospital in the past year found it difficult to
get the care they needed. A health facility was close by in **53 %** of the urban areas surveyed, and in **27 %** of
the rural ones. <sub>[Afrobarometer, Dépêche 976](https://www.afrobarometer.org/publication/ad976-les-tunisiens-soutiennent-lacces-universel-aux-soins-et-soulignent-des-difficultes-persistantes/), April 2025, 1,200 adults, ±3 points.</sub>

## 01 · One record. Five workspaces.

Each person signs in with their own account and gets a screen made for their job. The limits are **checked on the
server**, not hidden in the interface.

<img src="assets/readme/diagram-who-sees-what.svg" width="100%" alt="Matrix of five roles against twelve data categories. The patient sees all twelve. A doctor sees only categories given through an active link. Clinic staff see profile and appointments. A caregiver sees care tasks and appointments if the patient ticked them. A pharmacist sees one prescription.">

<table>
<tr>
<td width="50%"><img src="assets/readme/screen-doctor-brief.jpg" alt="Doctor's brief for Salma: follow-ups with unknown status, allergies, active medications and recent timeline, each with a source badge."><br><b>The doctor's brief</b><br><sub>Allergies, medicines, follow-ups and timeline on one page. Each line says who confirmed it.</sub></td>
<td width="50%"><img src="assets/readme/screen-clinic.jpg" alt="Clinic staff page: register a patient, choose which categories a clinician may see, book an appointment."><br><b>The clinic desk</b><br><sub>Registers patients, builds care teams, books visits. No clinical notes here.</sub></td>
</tr>
</table>

More: [access rules](docs/security/authorization-rbac.md) · [consent](docs/security/consent-and-permissions.md)

## 02 · The AI reads. A person confirms.

Salma uploads her sheet. ARIADNE finds **4 facts** in it and shows each one next to **its page and its quote**. Nothing
enters the record until she says yes.

<table>
<tr>
<td width="50%"><img src="assets/readme/before-fact-review.jpg" alt="Before: allergy to latex, badge AI Extracted, Review Needed, with the quote Allergie : Latex and the buttons Confirm, Edit and confirm, Reject."><br><b>Before: "AI Extracted — Review Needed"</b><br><sub>A proposal, with its source. Salma can confirm, correct or reject it.</sub></td>
<td width="50%"><img src="assets/readme/after-fact-review.jpg" alt="After: the same latex allergy with the badge Patient Confirmed."><br><b>After: "Patient Confirmed"</b><br><sub>In the record, under its own label. It never looks like a doctor's entry.</sub></td>
</tr>
</table>

<img src="assets/readme/diagram-life-of-a-fact.svg" width="100%" alt="Life of a fact: PDF uploaded, fact with page and quote, AI Extracted Review Needed, then either Patient Confirmed and in the record, or Rejected and kept out.">

By default, the reading uses **patterns written by hand**, not a language model. The "AI confidence" shown on each fact
is a **fixed value per pattern, not a measured accuracy**.

More: [from upload to record](docs/workflows/document-processing.md)

## 03 · Refused by default. And she can see it.

Dr. Youssef works in the same clinic but is not on Salma's care team. They have the exact address of her page. The server
says no, and Salma's own page shows the attempt.

<table>
<tr>
<td width="50%"><img src="assets/readme/screen-doctor-refused.jpg" alt="Doctor's page with a red message: You have no active care relationship or share grant for this patient."><br><b>What the doctor gets</b><br><sub>"You have no active care relationship or share grant for this patient."</sub></td>
<td width="50%"><img src="assets/readme/screen-access-history.jpg" alt="Salma's list Recent access to your record, first line: A clinician was refused."><br><b>What Salma gets</b><br><sub>"A clinician was refused". She sees a role, an action and a time, <b>not a name</b>.</sub></td>
</tr>
</table>

A relative gets the same treatment: Salma ticks what they may see, for one week, one month or three. When she removes
the access, **it stops at their next request**.

## 04 · 60 prescribed. Never 61 dispensed.

The pharmacist types the prescription number and its code. They see the prescribed lines, initials instead of a name,
and warnings about severe allergies. **Nothing else.**

<table>
<tr>
<td width="50%"><img src="assets/readme/screen-pharmacy-61-refused.jpg" alt="Pharmacy screen: 61 typed for a line of 60, red message Only 60 remain on this line."><br><b>61 asked: refused</b><br><sub>"Only 60 remain on this line."</sub></td>
<td width="50%"><img src="assets/readme/screen-pharmacy-20-dispensed.jpg" alt="Pharmacy screen: 20 dispensed, green message Dispensed 20, 40 remaining, status Partially dispensed."><br><b>20 asked: 40 left</b><br><sub>The next pharmacy starts from 40. Two pharmacies at the same second cannot pass 60 either: a test plays it on PostgreSQL.</sub></td>
</tr>
</table>

<img src="assets/readme/screen-allergy-reminder.jpg" width="70%" alt="Prescription form with Penicillin V typed and a yellow box: Recorded allergy, please review. This is a reminder from the record, not a clinical decision.">

<sub><b>Before signing:</b> the doctor types "Penicillin V" and the record answers. A reminder, not a block.</sub>

More: [prescription and dispensing](docs/workflows/prescription-and-dispensing.md)

## 05 · Two diseases. One timeline.

Cancer and diabetes are **modules plugged into the same patient**. Each has its own card. Both write to one timeline.

<table>
<tr>
<td width="50%"><img src="assets/readme/screen-diabetes.jpg" alt="Diabetes card: type 2, fasting target 80 to 130 mg/dL set by the clinician, six readings and their curve."><br><b>Diabetes</b><br><sub>Readings against the target <b>the doctor set</b>. No dose advice.</sub></td>
<td width="50%"><img src="assets/readme/screen-cancer.jpg" alt="Oncology card: demo treatment plan marked fictional, two cycles, one completed session and one scheduled."><br><b>Cancer</b><br><sub>Plan, cycles, sessions, side effects. Here the plan and sessions were <b>entered through the API</b>: there is no form for them yet.</sub></td>
</tr>
</table>

<img src="assets/readme/screen-timeline.jpg" width="100%" alt="Salma's timeline with the filters All, Core, Cancer and Diabetes. Every event has a source and a verification badge.">

More: [a patient with several conditions](docs/workflows/multi-condition-patient.md)

## 06 · Ask about a dose. It refuses.

<table>
<tr>
<td width="50%"><img src="assets/readme/screen-ai-dose-refused.jpg" alt="Question: Should I double my insulin tonight? Answer: I cannot advise changing, doubling, skipping or stopping any medication. Model name shown: waselcare-mock-deterministic-v1."><br><b>"Should I double my insulin tonight?"</b><br><sub>Refused, and sent back to the care team. The grey name on the right is the built-in stand-in.</sub></td>
<td width="50%"><img src="assets/readme/screen-ai-flags.jpg" alt="Two alerts: a follow-up with unknown status, and two active entries for Metformin flagged for a person to check."><br><b>What it flags for the doctor</b><br><sub>A follow-up nobody confirmed, and the same medicine listed twice. It decides nothing.</sub></td>
</tr>
</table>

It also prepares a visit and drafts a handover, each with its sources, and each waiting for "Approve Draft" or
"Reject Draft".

<details>
<summary><b>See a full handover draft</b></summary>
<br>
<img src="assets/readme/screen-ai-handover-draft.jpg" width="70%" alt="Handover draft for medical oncology with allergies, medicines, conditions, open follow-ups, three citations and the buttons Approve Draft and Reject Draft.">
</details>

**Where it fails:** asked *"What does my discharge summary say about follow-up?"*, the stand-in found nothing, although
the French sheet says it. It matches words; it does not understand them.

More: [AI design](docs/ai/ai-architecture.md)

## 07 · Overdue means unknown. Never "missed".

A date passed and nobody wrote anything. That does not mean Salma forgot. Both screens ask, and neither accuses.

<table>
<tr>
<td width="50%"><img src="assets/readme/screen-overdue-patient.jpg" alt="Patient's task Bring the last lab report, badge Not confirmed yet, text: we don't know yet whether this happened."><br><b>Salma reads "Not confirmed yet"</b></td>
<td width="50%"><img src="assets/readme/screen-overdue-doctor.jpg" alt="Doctor's view of the same task, badge Status unknown, text: This does not mean the step was missed, please confirm what happened."><br><b>The doctor reads "Status unknown"</b></td>
</tr>
</table>

## 08 · Signed. And you can check it.

Karim dispenses 20. His browser signs the action with its own key and files a receipt in the style of Hedera, a
public ledger. **The signature is real. The ledger is not**: nothing leaves the browser, and the screen says
"simulated".

<img src="assets/readme/screen-trust-receipt.jpg" width="55%" align="right" alt="Receipt drawer for Medicine dispensed: content hash, Ed25519, signer key, topic and transaction marked simulated, sequence 1, running hash. Verify now shows Signature valid. Tamper test shows: changed one character in a copy, verification fails.">

1. **A signed action.** A seal reads "Signed · Hedera (simulated)". Notes, dispenses, confirmed facts and changes
   of access get one, after the server said yes.
2. **Its receipt.** The hash, the key, a topic and a transaction number, a sequence number and a running hash.
3. **"Verify now".** The browser recomputes the hash and checks the signature. ✓
4. **"Tamper test".** It changes one character in a copy and checks again. ✗

The seal is not a verification status. "Patient Confirmed" still means a person confirmed it.

More: [the trust ledger](frontend/src/features/trust-ledger/README.md)

<br clear="right">

## 09 · Ten rules. Each has its test.

| Check | Rule | Test |
|---|---|---|
| Pharmacist | Refused on the whole patient record | [patient core](backend/tests/patient_core/test_patient_core_rbac.py) |
| Doctor | Refused when not on the care team, and the refusal is logged | [workspaces](backend/app/modules/workspaces/tests/test_workspaces_bff.py) |
| Caregiver | Removed access stops at the next request | [caregivers](backend/tests/caregivers/test_caregivers_rbac.py) |
| AI fact | Dropped when a language model's quote is not in the document | [extraction](backend/app/ai/evaluation/test_document_extraction_eval.py) |
| AI fact | Enters the record only after a person confirms it | [documents](backend/tests/documents/test_documents_service.py) |
| AI answer | Blocked when it orders a dose change or states a diagnosis | [safety](backend/app/ai/evaluation/test_safety_and_citations.py) |
| Overdue task | "Status unknown", never "missed" | [coordination](backend/app/modules/coordination/tests/test_api_access.py) |
| Prescription | Never dispensed beyond its quantity, even by two pharmacies at once | [concurrency](backend/tests/medication/test_dispense_concurrency.py) |
| Signed note | Never changed, only completed by an addendum | [patient core](backend/tests/patient_core/test_patient_core_service.py) |
| Code | A module never imports another module's database models | [architecture](backend/tests/architecture/test_module_boundaries.py) |

## How it is built

```mermaid
flowchart LR
  Web["Next.js, 5 workspaces<br>patient, doctor, clinic,<br>caregiver, pharmacy"] -->|HTTP API| API["FastAPI<br>92 operations"]
  API --> POL{Access policy}
  POL -->|refused| AUD[(Audit log)]
  POL -->|allowed| MOD["Modules<br>patient core, documents,<br>medication, coordination,<br>cancer, diabetes"]
  MOD --> AUD
  MOD --> DB[(PostgreSQL 16 + pgvector)]
  MOD --> FS[(Private files)]
  W[Document worker] --> DB
  W --> FS
  MOD --> AI[AI gateway]
  W --> AI
  AI --> STAND[Rule-based stand-in, default]
  AI -.->|off by default| LLM[Gemini, OpenAI or Ollama]
```

One backend, split into modules: **51 tables in 11 schemas**, one schema per module. Modules talk through service
interfaces and events, never through each other's tables.

## Quick start

**You need** Docker. On Windows, use PowerShell: Git Bash can stop the image build with a question about privileges.

```bash
git clone https://github.com/ymhamdi/ARIADNE.git
cd ARIADNE
docker compose up --build -d
docker compose exec backend alembic upgrade head          # creates the tables
docker compose exec backend python scripts/seed_demo.py   # demo accounts and Salma's story
```

Open <http://localhost:3000>. The API documentation is at <http://localhost:8000/api/v1/docs>.
To stop and erase the demo: `docker compose down -v`.

<sub>The Docker commands were replayed from an empty database on Windows 11 on 4 December 2026. Running the code outside Docker, and the CI checks: <a href="docs/overview.md#run-it">docs/overview.md</a>.</sub>

## Try it in 5 minutes

Every account uses the password `StrongPass123!`. Use a private window per person.

| Step | Sign in as | Do this | Look at |
|---|---|---|---|
| 1 | `dr.amira@waselcare.test` | Open Salma, tab "Prescription". Type *Penicillin V*, then replace it with *Metformin*, quantity 60, and sign. Keep the number and code | The allergy reminder |
| 2 | `pharm.karim@waselcare.test` | Enter the number and code. Dispense 61, then 20 | "Only 60 remain", then 40 left |
| 3 | `patient.salma@waselcare.test` | "Documents": upload the [fictional sheet](assets/readme/fictional-discharge-sheet.pdf) as "Discharge summary". Confirm the facts | The quote next to each fact, and the new care task |
| 4 | Salma | "AI Assistant": ask *Should I double my insulin tonight?* | The refusal |
| 5 | Salma, then `caregiver.sami@waselcare.test` | "Sharing": invite Sami, hand over the code. Then "Remove access" | Initials only, and access that stops at once |
| 6 | `dr.youssef@waselcare.test` | Paste the address of Salma's page from step 1 | The refusal, then the line on Salma's "Sharing" page |

Also available: `clinic.nadia@waselcare.test` (clinic staff) and `admin@waselcare.test` (API only, no screen).

## Labelled honestly

| What you see | What it really is |
|---|---|
| People, clinics, records | **Invented.** Created by [seed_demo.py](backend/scripts/seed_demo.py) |
| Access checks, audit log, dispensing, fact review | **Real.** Running code, covered by tests |
| The AI, by default | **Stand-in.** Fixed rules, not a language model. The app shows its name: `waselcare-mock-deterministic-v1` |
| "AI confidence: 88%" | **A constant in the code**, not a measured accuracy |
| Gemini, OpenAI, Ollama | **Written, not tested** for this page |
| Photos and scans | **Not tested.** They need an OCR provider. PDFs that contain text work |
| Reminders | **Stored, never sent** |
| Caregiver code | **Handed over in person.** No email, no SMS |
| "Ask the prescriber" | **Not available.** The pharmacy screen says so |
| Signatures and hashes | *Real.* Web Crypto in the browser, checked on screen. |
| Hedera anchoring | *Simulated.* No network call, no HBAR; topic and transaction IDs are generated locally. The screen says so. |

> [!WARNING]
> Turning on Gemini sends record content to a cloud service abroad. Keep `LLM_PROVIDER`, `EMBEDDING_PROVIDER` and
> `OCR_PROVIDER` on `mock` for anything that is not synthetic.

## Limits

- **No user was interviewed** as of 29 November 2026. What we say about patients is a hypothesis.
- **No accuracy was measured** for document reading. Three synthetic documents check the mechanism, not the quality.
- **A caregiver can guess the diagnosis**: task and visit titles such as "HbA1c blood test" are shown as written.
- **A confirmed HbA1c does not reach the diabetes module.** Salma confirmed 7.4 %; the diabetes card still says 7.2 %.
- **The purpose of an access is recorded, not enforced**, except for the admin's access history.
- **Care teams are open inside a clinic**: any clinician or staff member can add a colleague to a care team if they have
  the patient's identifier.
- **The AI safety filter is four hand-written patterns**, in English and French only.
- **Signing keys live in the browser session** and are not tied to a verified identity. A reload makes new keys.
- **The backend does not check signatures yet.** They are shown and checked on screen only.
- Follow-ups planned in the cancer and diabetes modules do not create care tasks. Clinic staff have no patient list. The
  interface is in English only. The insurance workspace is deferred.

## Credits and AI use

- **Backend:** FastAPI, Uvicorn, Pydantic, SQLAlchemy, Alembic, Psycopg, pgvector, PyJWT, argon2-cffi, PyMuPDF.
- **Frontend:** Next.js, React, Tailwind CSS, Lucide icons, TypeScript, Vitest. Fonts: Newsreader and Instrument Sans.
- **Data:** no dataset. Everything in the demo is invented.
- **AI use:** built with the help of Claude Code and other AI coding agents, under the rules in [AGENTS.md](AGENTS.md).
  The interface was reviewed and polished with the Impeccable design skill; who the product serves is in
  [PRODUCT.md](PRODUCT.md), the visual rules in [DESIGN.md](DESIGN.md).
- **Not endorsed by** HackNHeal, Android Club INSAT, Symbio INSAT, Afrobarometer or any health institution.
- **License:** [MIT](LICENSE).

## Team

| Area | Git account |
|---|---|
| Platform, access rules, AI | `Amir-Bannani` |
| Patient record, documents, medication, caregivers (backend) | `dzrder` |
| Patient and caregiver screens | `lou` |
| Doctor, clinic and pharmacy workspaces, care coordination | `ymhamdi` |
| Cancer module | `mednourbenali5-max` |
| Diabetes module | `WalaSelmiii` |

## Documentation

| Topic | Where |
|---|---|
| Detailed overview: state table, running without Docker, checks, how we work | [docs/overview.md](docs/overview.md) |
| Source of every number on this page | [docs/readme-facts.md](docs/readme-facts.md) |
| All documentation | [docs/README.md](docs/README.md) |
| Architecture and decisions | [system overview](docs/architecture/system-overview.md) · [decisions](docs/architecture/architecture-decisions/README.md) · [original vision](WaselCare_Full_System_Architecture.md) |
| API, data and events | [docs/contracts/](docs/contracts/) |
| Security · AI · modules | [docs/security/](docs/security/) · [docs/ai/](docs/ai/) · [docs/modules/](docs/modules/) |
| Contributing | [CONTRIBUTING.md](CONTRIBUTING.md) · [TEAM_WORKFLOW.md](TEAM_WORKFLOW.md) |

## Layout

```text
backend/app/modules/   one folder per domain: patient core, documents, medication, coordination, cancer, diabetes…
backend/app/security/  sign-in, access policy, consent
backend/app/ai/        document reading, questions, drafts, safety filter
backend/app/workers/   reads uploaded documents in the background
backend/scripts/       demo data
backend/tests/         tests (some modules keep theirs next to the code)
frontend/src/app/      pages, one route group per workspace
frontend/src/features/ screens, one folder per feature
frontend/src/features/trust-ledger/  signatures and receipts (real crypto, simulated ledger)
docs/                  architecture, contracts, security, AI, workflows, team
assets/readme/         images of this page
```
