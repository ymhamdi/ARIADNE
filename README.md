# ARIADNE · WaselCare

> **One patient, one shared care context, many authorized participants, without giving every participant access to everything.**

WaselCare (*wassel*, "connect") is a patient-centred **care-access and care-coordination platform for Tunisia**.
It helps a patient, and the relative who helps them, **find the right care** and then **keep continuity of
care** from one consultation to the next. AI organises and explains; **people decide**.

We are building it for the **HackNHeal 2026 Medical AI Hackathon** (Android Club INSAT × Symbio INSAT),
**Track 03: Healthcare Access & Care Coordination, areas A and B**.

> [!IMPORTANT]
> **`main` contains only this README and the LICENSE.** The code lives on the branches listed in
> [What is in the repo today](#what-is-in-the-repo-today). Read that section before you start coding:
> the repo holds **two separate codebases**, and the team still has to choose one for the submission.

---

## Contents

1. [The problem](#the-problem)
2. [What we are building](#what-we-are-building)
3. [Safety rules (non-negotiable)](#safety-rules-non-negotiable)
4. [What is in the repo today](#what-is-in-the-repo-today)
5. [Getting started](#getting-started)
6. [How we work](#how-we-work)
7. [Deadlines](#deadlines)
8. [Open decisions for the team](#open-decisions-for-the-team)
9. [Where to read more](#where-to-read-more)

---

## The problem

Our problem statement, from the Annex A draft:

> A person living far from a specialist centre, and the relative who helps them, needs to find an appropriate
> service that is actually available and to keep their results and follow-up instructions together from one
> consultation to the next, because every unclear step costs long journeys, money and continuity of care, but
> today information about services is scattered and unverified, and medical information stays split between
> paper, phones and separate facilities, with no clear way to reach the care team.

The cause we target is **fragmented, unverified information along the care pathway**:

* **Before the consultation:** which service to contact, where it is, and whether it is available.
* **After the consultation:** results, instructions, and whom to contact next.

A student team can act on this inside the existing care pathways, and AI can help with it without making a
single medical decision.

**Primary persona (fictional):** *Salma, 58*, has a chronic condition and lives in a small town in an interior
governorate. Her son *Karim, 31*, works in Tunis and organises her appointments by phone.

> [!NOTE]
> As of the last update of the Annex A draft (29 Nov), **no patient, relative or clinician had been interviewed**
> and no clinician had reviewed the idea. Statements about users are hypotheses until we validate them. The
> sourced figures and the full evidence register are in
> [`docs/ANNEX_A_DRAFT.md`](https://github.com/ymhamdi/ARIADNE/blob/wassel-care/docs/ANNEX_A_DRAFT.md).

---

## What we are building

### Who uses it

| Role | What they do | What they never see |
|---|---|---|
| **Patient** | Owns their record: searches for care, uploads documents, prepares consultations, follows their plan, and decides who sees what | Anyone else's data |
| **Caregiver** (relative) | Helps with what the patient chose to share, through their own account and without the patient's password | Anything not explicitly shared |
| **Doctor** (verified by an admin) | Reads what a patient shared with them and can add follow-up instructions if the patient allowed it | Patients who did not grant access |
| **Admin** | Verifies doctors, manages the healthcare directory, reads audit logs and statistics | **Medical content** (data minimisation) |
| *Pharmacist, clinic, insurer* | *Extended vision on the `dev` branch* (insurance is deferred) | — |

### Hackathon scope: five features (Track 03 A + B)

| # | Feature | Area | In one line |
|---|---|---|---|
| 1 | **AI Care Navigator + verified directory** | A, access | The LLM only turns a free-text request into search criteria from a closed vocabulary. The search itself is plain SQL over a directory where every entry has a source and a verification status. Each result explains which stored field matched which criterion. |
| 2 | **Smart medical records + grounded AI summaries** | B, continuity | PDF and image upload, encrypted at rest, with text extraction. Each AI summary point carries a verbatim quote that is checked against the document, and points that cannot be checked are dropped. |
| 3 | **AI consultation preparation** | A + B | Organises the patient's own reason, symptoms, questions and documents into one page. Every line is tagged *patient*, *document*, *past consultation* or *AI*, and the patient edits it before sharing. |
| 4 | **Care-continuity timeline** | B | Shows follow-up instructions written by clinicians separately from the patient's own appointments, notes and reminders. There is no real booking. |
| 5 | **Consent-based sharing** | B | Per-document grants to verified doctors and caregivers, with expiry and revocation. Every access is logged, and the patient can see the log. |

### Extended platform vision (`dev` branch)

The `dev` branch designs a larger platform around the same principle:

* a longitudinal **Patient Core**;
* pluggable **condition modules**: **Cancer** (built on `feat/m5-cancer-module`) and **Diabetes** (planned);
* **doctor, clinic and pharmacy workspaces**, with prescriptions and dispensing;
* a shared, traceable **AI layer**.

See [`WaselCare_Full_System_Architecture.md`](https://github.com/ymhamdi/ARIADNE/blob/dev/WaselCare_Full_System_Architecture.md).

### How the AI is used

* **The AI extracts, organises and summarises; it never decides.** Its outputs are drafts, tagged by origin, that
  a human reviews.
* **Every important output can be traced.** Outputs follow a JSON schema and are validated with Pydantic, then
  checked by code: quotes must appear in the document, references must exist, and forbidden content is
  removed.
* **The model runs locally.** On `wassel-care` it is Ollama with `llama3.1:8b`, so no medical data goes to a
  cloud AI provider. Under Tunisian law (Organic Law 2004-63), any transfer of personal data abroad needs prior
  authorisation.
* **If the AI is down, the app says so** and offers a non-AI path, such as a structured search. It never shows
  fabricated "AI" results.

---

## Safety rules (non-negotiable)

The jury scores medical relevance and safety above technical sophistication. These rules apply to code, prompts,
UI text, seed data and the demo:

1. **No diagnosis, no triage or urgency decisions, no prescribing, no dose or treatment changes.**
2. **Invent nothing.** No made-up providers, addresses, phone numbers, availability, sources or clinical
   validation. Directory results come only from the database.
3. **Use synthetic data only.** Use fictional names and `@example.com` e-mails, and label demo entries
   *"Données fictives"*. Never commit real patient records.
4. **Always show provenance.** Keep *patient-entered*, *document-extracted*, *clinician-provided* and
   *AI-generated* information visibly separate.
5. **Show a fixed safety notice on every signed-in screen.** It says that this is a prototype, not a medical
   device, and gives the emergency number: **190 (SAMU)**.
6. **Enforce access on the server.** Patients see only their own data, and grantees see only what an active
   grant covers. Grants, revocations, reads and denials are audited.
7. **Keep secrets out of git.** Secrets go only in `.env`, which is gitignored. Never commit `.env`, keys,
   databases or `storage/`.
8. **Report status honestly:** *tested*, *implemented*, *partial*, *simulated* or *not implemented*. Never claim
   a test passed unless it ran.

---

## What is in the repo today

| Branch | Author(s) | What it is | Stack | State |
|---|---|---|---|---|
| `main` | — | This README + LICENSE | — | Entry point only |
| [`wassel-care`](https://github.com/ymhamdi/ARIADNE/tree/wassel-care) | Hamza Achour | **Hackathon build of the five features above**: backend, AI, database, seed data and the PWA for every role (11 commits) | FastAPI · SQLAlchemy 2 · Alembic · PostgreSQL 16 · Ollama (`llama3.1:8b`) · React 19 + Vite + Tailwind 4 PWA · i18n FR (AR/EN prepared) | Most advanced. Its `PROJECT_STATUS.md` reports 221 backend tests passing (SQLite), 53 frontend tests passing and AI evaluated on the real model. Docker Compose is written but has not been run, and full browser E2E has not started. |
| [`dev`](https://github.com/ymhamdi/ARIADNE/tree/dev) | Amir-Bannani | **Platform foundation** for the extended vision: 8 ADRs, contracts, security model, 7-member assignments, and backend and frontend skeletons | FastAPI modular monolith (one PostgreSQL schema per module) · PostgreSQL 16 + pgvector · Next.js 15 (App Router) · AI model gateway (mock provider by default) · GitHub Actions CI | Phases 0–2 implemented (live PostgreSQL / Docker not yet verified); Phase 3 (module development) ready to start |
| [`feat/m5-cancer-module`](https://github.com/ymhamdi/ARIADNE/tree/feat/m5-cancer-module) | mednourbenali5-max | **Cancer module** on top of `dev`: treatment plans, chemo cycles, sessions, symptoms and follow-ups, plus the `<CancerCasePanel />` UI (≈4.3k lines) | Same as `dev` | Built against mocks; not merged into `dev` yet |

> [!WARNING]
> **`wassel-care` and `dev` are two independent codebases.** Their git histories do not share a commit, and both
> have their own `backend/`, `frontend/` and `docker-compose.yml`. They cannot simply be merged: moving work
> from one to the other means porting it by hand. See [Open decisions](#open-decisions-for-the-team).

---

## Getting started

### 1. Get the code

The repository is private, so ask the owner for access first.

```bash
git clone https://github.com/ymhamdi/ARIADNE.git     # or: gh repo clone ymhamdi/ARIADNE
cd ARIADNE
git fetch --all
git switch wassel-care        # or: dev / feat/m5-cancer-module
```

### 2a. Run the `wassel-care` build

**You need:**

* Python 3.11+
* Node.js. The team uses Node 24, and the frontend Docker image uses `node:24-alpine`.
* [Ollama](https://ollama.com) with `llama3.1:8b`, about 4.9 GB. It has been tested on a 6 GB GPU.
* Optional: Docker, and Tesseract for OCR on images.

The commands below are for Windows PowerShell. On macOS or Linux, replace `.venv\Scripts\python` with
`.venv/bin/python`.

**Backend** (from `backend/`):

```powershell
py -3.11 -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python scripts\bootstrap_env.py          # creates ../.env with random secrets (never overwrites)

# Database: pick ONE
.venv\Scripts\python scripts\dev_postgres.py start     # embedded PostgreSQL 16 on 127.0.0.1:54329 (no Docker needed)
#   or: docker compose up -d db                        # from the repo root
#   or: set DATABASE_URL=sqlite:///./wassel_dev.db in .env (zero setup)

.venv\Scripts\python scripts\seed.py                   # applies migrations + synthetic demo data and accounts
.venv\Scripts\python -m uvicorn app.main:app --reload --port 8000   # API docs: http://localhost:8000/api/docs
```

**AI** (in another terminal):

```powershell
ollama pull llama3.1:8b ; ollama serve                 # http://localhost:11434
#   or on Windows: .\scripts\start-ollama.ps1 -Pull     (from the repo root)
```

**Frontend** (from `frontend/`):

```powershell
npm install
npm run dev                                            # http://localhost:5173 (proxies /api -> :8000)
```

**Demo accounts** (all synthetic):

* `patient.demo@example.com` (Salma's story)
* `patient2.demo@example.com`
* `dr.demo@example.com`
* `dr.endo.demo@example.com`
* `dr.pending.demo@example.com` (a doctor not yet verified)
* `aidant.demo@example.com` (caregiver)
* `admin.demo@example.com`

The password is the `DEMO_PASSWORD` value in your `.env`.

**Tests:**

```powershell
.venv\Scripts\python -m pytest -m "not ollama"         # backend (SQLite in-memory)
.venv\Scripts\python -m pytest -m ollama               # real-model AI tests (needs Ollama running)
npm test ; npm run typecheck ; npm run build           # frontend
```

**All in Docker** (written but not yet run by the team):

```powershell
cd backend ; python scripts/bootstrap_env.py ; cd ..
docker compose up --build -d                           # http://localhost:8080 (Ollama still runs on the host)
docker compose exec backend python scripts/seed.py
```

### 2b. Run the `dev` / `feat/m5-cancer-module` foundation

**You need:** Python 3.10+, Node.js 22, and Docker to run PostgreSQL + pgvector live. The commands below
are for bash. On Windows, replace `.venv/bin/` with `.venv\Scripts\`.

```bash
cp .env.example .env                                   # synthetic dev defaults only

# Everything in Docker: postgres (pgvector) + backend + worker + frontend
docker compose up --build                              # web http://localhost:3000 · API http://localhost:8000/api/v1

# Or run locally
cd backend
python -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/pytest                                       # architecture, contract, security and integration tests
.venv/bin/uvicorn app.main:app --reload --port 8000

cd ../frontend
npm install && npm run dev                             # http://localhost:3000
npm run typecheck && npm run lint && npm test && npm run build
```

> The `dev` README says that its Docker Compose and the Alembic migrations against live PostgreSQL still have
> to be checked on a team machine.

---

## How we work

Both branches follow the same core conventions. The rules that are specific to a branch are in its
`CLAUDE.md`, `AGENTS.md`, `TEAM_WORKFLOW.md` or `CONTRIBUTING.md`.

* **Never push directly to `main`.** Work on a feature branch and open a pull request.
* **Name branches `<type>/m<member>-<topic>`**, for example `feat/m7-diabetes-glucose-api` or
  `fix/m1-jwt-refresh`.
* **Write Conventional Commits:** `feat(api): …`, `fix(ui): …`, `docs: …`, `test: …`, `chore: …`. Keep them
  small and meaningful.
* **Edit only the files you own.** Each codebase has an ownership map:
  * `wassel-care`: `docs/ARCHITECTURE.md` §11 and `docs/TEAM_TASKS.md`
  * `dev`: `docs/team/ownership-map.md` and `docs/team/assignments/`
* **Propose contract changes; don't make them yourself.** Models, schemas, `core/`, API docs and
  `docs/contracts/` change only through the lead:
  * `wassel-care`: add a request under *Contract change requests* in `PROJECT_STATUS.md`
  * `dev`: open a *Contract Change Proposal* issue
* **Tests are part of the feature.** Every endpoint needs a happy-path test, an authorization-failure test and a
  validation-failure test. AI code is tested with a fake model plus real-model tests.
* **Work mock-first when you are blocked.** If a teammate's module isn't ready, build against its contract with
  a local mock behind an adapter, and never present mock behaviour as real.
* **Update the status file when you finish:** `PROJECT_STATUS.md` (`wassel-care`) or your module's
  `AGENT_GUIDE.md` §15 (`dev`). Include evidence: the test names and the commands you ran.

---

## Deadlines

All times are Tunisia time (UTC+1), taken from `wassel-care/docs/TEAM_TASKS.md`.

| When | What |
|---|---|
| **Wed 2 Dec 2026, 12:00** | Annex A: idea submission (draft: `docs/ANNEX_A_DRAFT.md` on `wassel-care`) |
| **Fri 4 Dec 2026, 22:00** | Technical submission: pitch deck, GitHub repo, architecture document, 4–5 min demo, Annex B |
| **4–5 Dec 2026** | In-person pitch at INSAT (exact slot to be confirmed) |

---

## Open decisions for the team

These need an answer quickly, ideally before Thursday:

1. **Which codebase do we submit?** Today `wassel-care` covers the Track 03 A + B features end to end with
   tests. `dev` and `feat/m5-cancer-module` hold the multi-condition platform design and the cancer module. The
   two cannot be merged, so we need to choose:
   * submit `wassel-care` and present the condition modules as the roadmap; or
   * port work by hand from one codebase into the other.
2. **One name and spelling:** *WaselCare* (`dev`) or *WASSEL CARE* (`wassel-care`). Also confirm the team name
   for the forms, which is still blank in Annex A.
3. **Roster:** `dev` plans for 7 members and `wassel-care` for 6 core members plus optional roles. Put real names
   against the roles in one place.
4. **Integration branch name:** `TEAM_WORKFLOW.md` refers to `develop`, but the branch on GitHub is `dev`.
5. **User and clinician validation:** none had taken place as of 29 Nov. We need at least a few real
   conversations before the pitch, logged honestly, and the demo condition has to be confirmed with a
   clinician.

---

## Where to read more

| Topic | `wassel-care` | `dev` |
|---|---|---|
| Rules and commands | [`CLAUDE.md`](https://github.com/ymhamdi/ARIADNE/blob/wassel-care/CLAUDE.md) | [`AGENTS.md`](https://github.com/ymhamdi/ARIADNE/blob/dev/AGENTS.md) |
| What actually works | [`PROJECT_STATUS.md`](https://github.com/ymhamdi/ARIADNE/blob/wassel-care/PROJECT_STATUS.md) | [`README.md`](https://github.com/ymhamdi/ARIADNE/blob/dev/README.md) (phase table) |
| Architecture | [`docs/ARCHITECTURE.md`](https://github.com/ymhamdi/ARIADNE/blob/wassel-care/docs/ARCHITECTURE.md) | [`WaselCare_Full_System_Architecture.md`](https://github.com/ymhamdi/ARIADNE/blob/dev/WaselCare_Full_System_Architecture.md), [ADRs](https://github.com/ymhamdi/ARIADNE/tree/dev/docs/architecture/architecture-decisions) |
| API | [`docs/API.md`](https://github.com/ymhamdi/ARIADNE/blob/wassel-care/docs/API.md) | [`docs/contracts/`](https://github.com/ymhamdi/ARIADNE/tree/dev/docs/contracts) |
| Database | [`docs/DATABASE.md`](https://github.com/ymhamdi/ARIADNE/blob/wassel-care/docs/DATABASE.md) | [`docs/architecture/data-architecture.md`](https://github.com/ymhamdi/ARIADNE/blob/dev/docs/architecture/data-architecture.md) |
| AI | [`docs/AI_DOCUMENTATION.md`](https://github.com/ymhamdi/ARIADNE/blob/wassel-care/docs/AI_DOCUMENTATION.md) | [`docs/ai/`](https://github.com/ymhamdi/ARIADNE/tree/dev/docs/ai) |
| Team and tasks | [`docs/TEAM_TASKS.md`](https://github.com/ymhamdi/ARIADNE/blob/wassel-care/docs/TEAM_TASKS.md) | [`docs/team/`](https://github.com/ymhamdi/ARIADNE/tree/dev/docs/team) |
| Idea submission | [`docs/ANNEX_A_DRAFT.md`](https://github.com/ymhamdi/ARIADNE/blob/wassel-care/docs/ANNEX_A_DRAFT.md) | — |
| Workflow | — | [`TEAM_WORKFLOW.md`](https://github.com/ymhamdi/ARIADNE/blob/dev/TEAM_WORKFLOW.md), [`CONTRIBUTING.md`](https://github.com/ymhamdi/ARIADNE/blob/dev/CONTRIBUTING.md) |

---

*WaselCare is a hackathon prototype, not a medical device, and it has not been clinically validated.
Emergency in Tunisia: **190 (SAMU)**.*
