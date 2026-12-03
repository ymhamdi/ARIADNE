# ARIADNE · WaselCare

> **One patient, one shared care context, many authorized participants, without giving every participant access to everything.**

WaselCare (*wassel*, "connect") is a patient-centred **care coordination platform for Tunisia**. A patient keeps
one health record. Doctors, clinic staff, pharmacists and relatives each get their own workspace on it and see
only the part they are allowed to see. AI reads documents and prepares drafts; **people decide**.

We are building it for the **HackNHeal 2026 Medical AI Hackathon** (Android Club INSAT × Symbio INSAT),
Track 03: Healthcare Access & Care Coordination. *ARIADNE* is the name shown in the app.

> [!IMPORTANT]
> This is a prototype, not a medical device, and it has not been clinically validated. All data in it must be
> synthetic. Emergency in Tunisia: **190 (SAMU)**.

## Contents

1. [The problem](#the-problem)
2. [Who uses it and what they see](#who-uses-it-and-what-they-see)
3. [What works today](#what-works-today)
4. [Run it](#run-it)
5. [Demo accounts and a five-minute tour](#demo-accounts-and-a-five-minute-tour)
6. [How it is built](#how-it-is-built)
7. [Safety rules](#safety-rules)
8. [How we work](#how-we-work)
9. [Where to read more](#where-to-read-more)

---

## The problem

Medical information along the care pathway is scattered between paper, phones and separate facilities. After a
consultation, the patient and the relative who helps them have to keep the results, the instructions and the next
steps together on their own. Every unclear step costs a journey, money or a missed follow-up.

**Who we design for (fictional):** *Salma, 58*, has diabetes and is followed in oncology. She lives in a small
town in an interior governorate, and a relative who lives elsewhere helps her organise appointments by phone.

> [!NOTE]
> As of 29 November 2026 no patient, relative or clinician had been interviewed. What we say about users is a
> hypothesis until we validate it.

## Who uses it and what they see

| Role | What they do | What they never see |
|---|---|---|
| **Patient** | Owns the record: uploads documents, confirms what was read from them, follows medicines and care tasks, decides who helps, sees who opened the record | Anyone else's data |
| **Caregiver** | Helps with appointments and care tasks from their own account, for a limited time | Medical history, documents, medicines, the patient's full name |
| **Doctor** | Reads the brief of patients on their care team, signs notes and prescriptions, plans follow-ups and referrals | Patients who are not linked to them, and any category outside their scope |
| **Clinic staff** | Register patients, assign the care team, book appointments | Clinical notes, documents, condition records |
| **Pharmacist** | Checks a prescription with its number and one-time code, records what was dispensed | Everything else: only the prescribed lines and warnings about severe drug allergies |
| **Admin** | Manages organisations and memberships (API only, no screen yet) | — |

The server checks every request: who is signed in, with which active role and organisation, with which link to the
patient, for which category of data and for which purpose. Reads, writes and refusals are written to an audit log,
and the patient can see who opened their record.

## What works today

Checked on 3 December 2026 on one machine, against PostgreSQL 16 with pgvector, through the API and in a real
browser, with synthetic data.

| Area | State |
|---|---|
| Accounts, roles, organisations, consent, audit log | Works |
| Clinic registers a patient, the patient claims the record with a one-time code | Works |
| Patient record, timeline, medicines, care tasks, appointments | Works |
| Document upload, reading, and review of every extracted fact before it enters the record | Works for PDFs that contain text. Photos and scans need an OCR provider and were **not part of this check** |
| Doctor brief, notes, prescriptions, care plans, care tasks, referrals | Works |
| Diabetes module (glucose, HbA1c, targets) and cancer module (treatment, sessions, side effects) | Works. Follow-ups planned inside these modules **do not create care tasks yet** |
| Pharmacy: verification and partial dispensing | Works. Sending a question to the prescriber is **not available yet** |
| Caregiver invitation, scoped view, removal | Works. The patient hands over the code in person: **nothing is sent by email or SMS** |
| AI: questions on the record, visit preparation, handover draft | Works with a built-in **rule-based stand-in, not a language model**. A Gemini connection exists and was **not part of this check** |
| Reminders | Stored in a queue. **Nothing delivers them yet** |
| Clinic staff: list of the clinic's patients | **Missing.** Staff work with patients registered in the same visit, or paste a patient identifier |
| Insurance workspace | Deferred |

> [!WARNING]
> Turning on Gemini sends record content to a cloud service abroad. Keep `LLM_PROVIDER`, `EMBEDDING_PROVIDER` and
> `OCR_PROVIDER` on `mock` for anything that is not synthetic. Transfers of personal data abroad need prior
> authorisation under Organic Law 2004-63.

## Run it

**You need** Docker. To work on the code outside Docker you also need Python 3.10+ (CI uses 3.11) and Node.js 22.

### Everything in Docker

On Windows, run these in PowerShell: Git Bash can stop the image build with a question about extra privileges.

```bash
git clone https://github.com/ymhamdi/ARIADNE.git
cd ARIADNE
docker compose up --build -d
docker compose exec backend alembic upgrade head            # creates the tables; needed once, and after each new migration
docker compose exec backend python scripts/seed_demo.py     # demo accounts and Salma's story; safe to run again
```

Open <http://localhost:3000>. The API documentation is at <http://localhost:8000/api/v1/docs>.

### Database in Docker, code on your machine

On Windows replace `.venv/bin/` with `.venv\Scripts\`.

```bash
docker compose up -d postgres

cd backend
python -m venv .venv
.venv/bin/python -m pip install -e ".[dev]"
.venv/bin/python -m alembic upgrade head
.venv/bin/python -m uvicorn app.main:app --reload --port 8000     # terminal 1
.venv/bin/python -m app.workers.runner                            # terminal 2: reads uploaded documents
.venv/bin/python scripts/seed_demo.py                             # terminal 3: once the API is up

cd ../frontend
npm ci
npm run dev                                                       # http://localhost:3000
```

The defaults in [.env.example](.env.example) are for local development only. To look at the screens without a
backend, start the frontend with `NEXT_PUBLIC_USE_MOCKS=true`.

### Checks (the same as CI)

```bash
# from backend/
ruff check app tests
mypy app/shared app/events app/security app/modules/organizations app/modules/audit
pytest

# from frontend/
npm run typecheck && npm run lint && npm test && npm run build
```

The backend tests use SQLite in memory. To run them on PostgreSQL, create a **throwaway** database, run
`alembic upgrade head` on it, and point `TEST_DATABASE_URL` at it. The tests delete everything in it.

## Demo accounts and a five-minute tour

All accounts are synthetic and use the password `StrongPass123!`.

| Account | Role |
|---|---|
| `patient.salma@waselcare.test` | Patient, with diabetes and oncology records |
| `caregiver.sami@waselcare.test` | Caregiver, not linked to anyone yet |
| `dr.amira@waselcare.test` | Doctor on Salma's care team, Demo Hope Clinic |
| `dr.youssef@waselcare.test` | Doctor at the same clinic, **not** on Salma's care team |
| `clinic.nadia@waselcare.test` | Clinic staff, Demo Hope Clinic |
| `pharm.karim@waselcare.test` | Pharmacist, Demo Med Pharmacy |
| `admin@waselcare.test` | Organisation admin |

1. **Dr. Amira** opens Salma's brief, adds a care task and signs a prescription. The prescription number and the
   code are shown once.
2. **Karim** enters the number and the code, sees only the prescribed lines, and dispenses part of them.
3. **Salma** sees the prescription as partly collected and the new care task. On *Documents* she uploads a PDF,
   then confirms or rejects each fact that was read from it.
4. **Salma** invites a caregiver on *Sharing* and gives the code to **Sami**, who enters it and sees appointments
   and tasks only. When she removes the access, Sami loses it at once.
5. **Dr. Youssef** is not on the care team: Salma is not in the patient list, and opening her page is refused.

Use a private window, or another browser, for each person.

## How it is built

| Layer | Choice |
|---|---|
| Backend | Python, FastAPI, Pydantic 2, SQLAlchemy 2, Alembic. One application split into modules, one database schema per module |
| Database | PostgreSQL 16 with pgvector |
| Documents | Private storage. Files are served only through the API after an access check |
| Background work | A worker that takes document jobs from PostgreSQL |
| Frontend | Next.js 15 (App Router), React 19, TypeScript, Tailwind CSS |
| AI | A gateway with interchangeable providers; the default one is the rule-based stand-in |

Modules never read each other's tables. They use documented service interfaces and domain events, and a test fails
the build when one module imports another module's database models.

| Member | Area | Assignment |
|---|---|---|
| 1 | Platform: accounts, access rules, organisations, audit, shared frontend | [member-01](docs/team/assignments/member-01-platform.md) |
| 2 | Patient Core: record, timeline, documents, medication, caregivers backend | [member-02](docs/team/assignments/member-02-patient-core.md) |
| 3 | Patient and caregiver screens | [member-03](docs/team/assignments/member-03-patient-frontend.md) |
| 4 | Care coordination, and the doctor, clinic and pharmacy workspaces | [member-04](docs/team/assignments/member-04-professional-workspaces.md) |
| 5 | Cancer module | [member-05](docs/team/assignments/member-05-cancer-module.md) |
| 6 | AI: document reading, questions, drafts | [member-06](docs/team/assignments/member-06-ai-engineering.md) |
| 7 | Diabetes module | [member-07](docs/team/assignments/member-07-diabetes-module.md) |

## Safety rules

They apply to code, prompts, screen text, seed data and the demo. The full list is in [AGENTS.md](AGENTS.md).

1. **No diagnosis, no triage, no prescribing and no dose changes by AI.** AI outputs are drafts until a person
   reviews them.
2. **Invent nothing.** Missing information is shown as unknown. An overdue task reads "status unknown", never
   "missed".
3. **Always show provenance.** Self-reported, read by AI, confirmed by the patient and verified by a clinician
   never look the same.
4. **Synthetic data only.** Never commit real patient records, secrets or `.env`.
5. **Access is enforced on the server.** Hiding a button is not security.
6. **Report status honestly.** Never present a simulation as real, or a test as passed unless it ran.

## How we work

* Work on a feature branch and open a pull request. Nobody pushes directly to `main`.
* Name branches `<type>/m<member>-<topic>` and write Conventional Commits: `feat(api): …`, `fix(ui): …`.
* Edit the files you own: see the [ownership map](docs/team/ownership-map.md). Propose changes to shared contracts
  before making them.
* Every endpoint needs a test that succeeds, one that is refused, and one with invalid input.

The details are in [TEAM_WORKFLOW.md](TEAM_WORKFLOW.md) and [CONTRIBUTING.md](CONTRIBUTING.md).

> [!NOTE]
> The branch [`wassel-care`](https://github.com/ymhamdi/ARIADNE/tree/wassel-care) is a separate codebase with its
> own history. It is not part of this one and cannot be merged into it. It also holds the Annex A draft and the
> sourced evidence behind the problem statement.

**Deadline:** technical submission on **Friday 4 December 2026, 22:00** (Tunisia time): pitch deck, repository,
architecture document, a 4 to 5 minute demo and Annex B.

## Where to read more

| Topic | Document |
|---|---|
| Rules for developers and AI coding agents | [AGENTS.md](AGENTS.md) |
| All documentation | [docs/README.md](docs/README.md) |
| Architecture | [docs/architecture/system-overview.md](docs/architecture/system-overview.md), [decisions](docs/architecture/architecture-decisions/README.md), [original vision](WaselCare_Full_System_Architecture.md) |
| API, data and events | [docs/contracts/](docs/contracts/) |
| Access rules and consent | [docs/security/](docs/security/) |
| AI design and safety | [docs/ai/](docs/ai/) |
| State of each module | `docs/modules/<module>/AGENT_GUIDE.md`, section 15 |
