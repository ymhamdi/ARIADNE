# WASSEL CARE

> *From finding the right care to keeping care continuous.* HackNHeal 2026 (Android Club INSAT x Symbio
> INSAT), **Track 03: Healthcare Access & Care Coordination, areas A and B.**
>
> **Prototype on synthetic data. Not a medical device.** WASSEL CARE does not diagnose, triage, prescribe or
> change treatments, and it has not been clinically validated. **Emergency: call 190 (SAMU).**

WASSEL CARE (*wassel* means roughly "connect") is a mobile-first web app (PWA) for people who live far from a
specialist centre, and for the relatives who help them. A local AI model turns a free-text request such as
*"Je cherche un cardiologue à Tunis accessible en métro"* into search criteria from a closed vocabulary. The
search itself is a plain database query over a directory where each entry shows its source and verification
status. The patient keeps her documents in one place, encrypted at rest. AI summaries are checked against the
document's own text, and every point carries a verbatim quote. The AI can sort the patient's own notes into a
consultation preparation, with the origin of each line shown. She chooses what to share with a verified doctor
or a relative, can revoke that access at any time, and sees every access in her log. The model runs on the
same machine (Ollama, Llama 3.1 8B), so no health data goes to a cloud AI service.

Feature status comes from [`PROJECT_STATUS.md`](PROJECT_STATUS.md), the project's honest feature matrix.

---

## The problem (Track 03, areas A + B)

* **Area A, access.** Patients need help finding an appropriate service that is actually available, without
  the app diagnosing them, deciding how urgent their case is or inventing availability.
* **Area B, continuity.** Results, instructions and follow-up get split between paper, phones and separate
  facilities, and the patient often does not know whom to contact between consultations.

Three verified facts (full evidence register: [`docs/ANNEX_A_DRAFT.md`](docs/ANNEX_A_DRAFT.md#evidence-register)):

1. Among Tunisians who had contact with a public clinic or hospital in the previous 12 months, **63 % found it
   difficult or very difficult to get the care they needed**. Survey fieldworkers observed a health facility in
   or within walking distance of the survey area in **53 % of urban areas but only 27 % of rural areas**
   (March 2024 survey, 1,200 adults). Source: *Les Tunisiens soutiennent l'accès universel aux soins et
   soulignent des difficultés persistantes*, Dispatch No. 976, Afrobarometer, 2025,
   <https://www.afrobarometer.org/publication/ad976-les-tunisiens-soutiennent-lacces-universel-aux-soins-et-soulignent-des-difficultes-persistantes/>
2. "The geographic distribution of health workforce is highly imbalanced in favour of coastal cities."
   Source: *Health workforce snapshot: Tunisia* (WHO-EM/HRH/647/E), WHO Regional Office for the Eastern
   Mediterranean, 2020 (data 2017), <https://applications.emro.who.int/docs/WHOEMHRH647E-eng.pdf?ua=1>
3. WHO describes "fragmented health information systems" and a "lack of referral system", and lists
   coordination and continuity of care among Tunisia's health system priorities. Source: *Tunisia: Health
   Systems Profile* (WHO-EM/PHC/161/E), WHO Regional Office for the Eastern Mediterranean, c. 2013,
   <https://applications.emro.who.int/docs/Country_profile_2013_EN_15402.pdf>

The user situations in the demo come from the organisers' fictional scenarios. **No patient, relative or
clinician has been interviewed yet** (see [Limitations](#limitations)).

## What it does, and its real status

Status legend, as in `PROJECT_STATUS.md`. **Tested**: covered by tests that were actually run.
**Implemented**: works, but not (fully) covered by tests. **Partial**: some criteria missing. **Simulated**:
works on synthetic or demo data only, labelled in the UI. **Not implemented.**

| Feature | What it does | Status |
|---|---|---|
| **AI Care Navigator** (area A) | The LLM only extracts criteria: a service from a closed list of 25, the place as written, and preferences from a closed list of 8. Code checks each criterion, then runs a deterministic SQL search and explains which stored field matched which criterion. A request that only describes symptoms is never mapped to a specialty. Alarm phrases put the 190 (SAMU) notice first. When nothing matches locally, nearby results are shown and labelled. | **Tested** (fake-model tests, 7/7 real-model tests, 28-request evaluation, browser) |
| **Structured search without AI** | The same search from form fields. This is the fallback when the model is down. | **Tested** |
| **Healthcare directory + map** | Filters (specialty, governorate, CNAM, language, wheelchair, public transport, telemedicine, verification), an OpenStreetMap map, and the source and verification status of each entry. Availability counts as "verified" only when it has a verification date. | **Tested**. Data: **Simulated** (51 fictional centres, availability never verified) |
| **Medical records** (area B) | PDF, JPEG, PNG or WEBP upload, type check on magic bytes, Fernet encryption at rest, text layer extraction (PyMuPDF), manual text. | **Tested** (API, browser upload). File open/download in the browser not verified |
| OCR of photos and scanned PDFs | Optional Tesseract. When it is missing, the app says "OCR unavailable" and offers manual text. | Fake-OCR tests only. **Real OCR never run** (Tesseract not installed) |
| **Grounded AI summary** | Key points and dates, each with a verbatim quote checked against the document. Unverifiable points and points that judge a result are dropped and counted. The narrative is replaced by a neutral notice if it judges a result or uses a number that is not in the document. | **Tested** |
| **AI consultation preparation** | Sorts the patient's own inputs (reason, symptoms, questions, documents, past consultations) into sections. Each line has an origin badge and source references, edits keep the origin, and the patient marks the sheet "ready" before sharing. | **Tested** |
| **Care continuity** | Consultations, follow-up plan (clinician instructions are read-only for the patient, apart from their status), appointments recorded by the patient (no booking), reminders, timeline with origin badges. | **Tested** (API). UI: **Implemented** (unit-tested, not driven in a browser). Appointments: **Simulated** |
| **Consent-based sharing** | The patient shares chosen documents, ready preparations or her follow-up with a verified doctor or a caregiver. Optional expiry; download and care-plan writing only if she allows them. Revocation takes effect on the next request. Every grantee read and refusal goes into her access log. | **Tested** (API + browser) |
| **Admin** | Statistics (aggregates only), account activation, doctor verification, directory management and verification, audit log. Never any medical content. | **Tested** (API; statistics, verification and audit also in the browser). Centre editing UI: **Implemented** |
| Accounts | Registration (doctors start as `pending`), login with throttling, profile, password change, account deletion. | **Tested** (API; login in the browser) |
| PWA, languages | Installable PWA with a service worker (no `/api` caching). French UI complete. | PWA install/offline **not verified**. English/Arabic: **Partial** (prepared, not verified) |
| Docker Compose | PostgreSQL 16 + backend + nginx serving the PWA. Ollama stays on the host. | **Implemented, not executed** (no Docker on the dev machine) |
| Real booking, real availability, teleconsultation, TLS | | **Not implemented** (booking and teleconsultation are out of scope by design; TLS: `docs/SECURITY.md` M-3) |

## Safety by design

> * **No diagnosis, triage or urgency decision, prescribing, dose or treatment change**, whether in prompts, UI
>   text, seed data or the demo script.
> * **Closed vocabularies and constrained output.** Ollama decodes against a JSON schema. The result is
>   validated with Pydantic, then checked by deterministic validators (closed lists of services, preferences
>   and governorates; forbidden-content rules).
> * **Deterministic retrieval.** Results come only from the database. Unknown values show as "Information non
>   disponible", never as "non". No provider, phone number or availability is ever invented.
> * **Grounding on verbatim quotes.** A summary point survives only if its quote is found in the document and
>   its numbers and judgement words appear in that quote. The UI shows how many points were rejected.
> * **Explicit AI errors.** If the model is down, times out or returns malformed output, the app shows an error
>   and offers the non-AI search. It never substitutes a fabricated "AI" result.
> * **Local LLM.** Ollama runs on the same machine and no health data goes to a cloud AI service. AI logs never
>   store the query, the document text or the raw model output, only the input length, its SHA-256 and
>   validation results.
> * **Provenance everywhere.** Badges mark each piece of information as entered by the patient, extracted from a
>   document, provided by a clinician, generated by AI, or simulated.
> * **Synthetic data only.** Fictional names, `@example.com` e-mails, centres labelled "Données fictives".
> * **Emergency.** The signed-in app shell always shows a fixed banner: "En cas d'urgence, appelez le 190 (SAMU)".

Details: [`docs/AI_DOCUMENTATION.md`](docs/AI_DOCUMENTATION.md) (rules → enforcement → tests) and
[`docs/SECURITY.md`](docs/SECURITY.md) (threat model, access matrix, Law 2004-63 mapping, no compliance claim).

## Architecture

```mermaid
flowchart LR
  subgraph Client["PWA (React + TypeScript + Vite)"]
    UI[Role-based UI<br/>patient · doctor · caregiver · admin]
  end
  subgraph API["FastAPI backend (Python 3.11+)"]
    R[Routers /api/*] --> D[Dependencies<br/>JWT auth · role checks]
    R --> S[Services<br/>business rules · access control · audit]
    S --> AI[AI service package<br/>prompts · JSON-schema output · validators]
    S --> ST[(Encrypted file storage<br/>backend/storage, never served statically)]
    S --> X[Text extraction<br/>PyMuPDF · optional Tesseract OCR]
  end
  DB[(PostgreSQL 16<br/>SQLite for tests)]
  OL[Ollama · llama3.1:8b<br/>local, no cloud]
  UI -- HTTPS JSON + Bearer JWT --> R
  S -- SQLAlchemy 2 --> DB
  AI -- HTTP /api/chat, format=JSON schema --> OL
```

Request path: frontend → FastAPI router → service → (AI service → Ollama) / database. The diagram shows the
target deployment: in local development the API is served over plain HTTP on `localhost`, because TLS is not
implemented yet. Full contract: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) and [`docs/API.md`](docs/API.md).

### Tech stack (exact versions in `backend/requirements*.txt` and `frontend/package.json`)

| Layer | Stack |
|---|---|
| Backend | Python 3.11 (3.11.9 used here) · FastAPI 0.165.0 · uvicorn 0.55.0 · Pydantic 2.14.4 · SQLAlchemy 2.1.9 · Alembic 1.20.1 · psycopg 3.3.9 · PyJWT 2.15.1 · bcrypt 5.0.0 · cryptography 50.0.2 (Fernet) · PyMuPDF 2.2 · Pillow 13.0.0 · pytesseract 0.3.13 (optional) · httpx2 2.16.2 |
| Database | PostgreSQL 16 (embedded 16.2 through `pgserver` 0.1.4 when Docker is absent) · SQLite in-memory for tests |
| AI | Ollama (portable v0.40.19 here) · `llama3.1:8b` (Q4_K_M, 4.9 GB) · `/api/chat` with a JSON-schema `format`, temperature 0 |
| Frontend | React 19.3 · TypeScript 7.0 · Vite 8.4 · Tailwind CSS 4.3 · React Router 8.5 · TanStack Query 5.108 · Axios 1.21 · React Hook Form 7.92 + Zod 4.6 · Leaflet 1.9 / react-leaflet 5 (OpenStreetMap) · Recharts 3.11 · i18next 27 · vite-plugin-pwa 2.0 · Lucide |
| Tests and tools | pytest 9.2 · ruff 0.17.6 · Vitest 5.1 + Testing Library · headless Edge over the DevTools protocol (`scripts/e2e/`) |
| Deployment | Docker Compose: `postgres:16-alpine`, `python:3.12-slim` backend, `nginx:alpine` frontend (written, not executed) |

## Quick start (Windows 11, PowerShell, as used on the dev machine)

Prerequisites: Python 3.11 (`pgserver` ships wheels only up to Python 3.12), Node 24 (24.19.0 here), about
6 GB of free disk for the model, and ideally an NVIDIA GPU (development used an RTX 4050 Laptop with 6 GB).
PowerShell 5.1 has no `&&`, so the commands below are chained with `;`.

```powershell
# 1. Backend (from backend/)
py -3.11 -m venv .venv ; .venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python scripts\bootstrap_env.py          # creates ../.env with random secrets if missing
.venv\Scripts\python scripts\dev_postgres.py start      # embedded PostgreSQL 16 on 127.0.0.1:54329 (no Docker)
.venv\Scripts\python scripts\seed.py                   # applies migrations, then synthetic data + 7 demo accounts
.venv\Scripts\python -m uvicorn app.main:app --reload --port 8000

# 2. Local AI (from the repository root, second terminal)
.\scripts\start-ollama.ps1 -Pull       # first time: downloads llama3.1:8b (about 4.9 GB) if missing
.\scripts\start-ollama.ps1 -WarmUp     # before a demo: loads the model into memory

# 3. Frontend (from frontend/, third terminal)
npm install ; npm run dev              # http://localhost:5173, proxies /api to :8000
```

* `start-ollama.ps1` uses the portable Ollama in the gitignored `.tools/ollama` if it is there, and otherwise
  an installed `ollama`. If the execution policy blocks the script, run
  `powershell -NoProfile -ExecutionPolicy Bypass -File scripts\start-ollama.ps1 -WarmUp`.
* The embedded PostgreSQL stops when the terminal session that started it closes. Run `start` again, and
  check with `scripts\dev_postgres.py status`.
* Reset the demo data with `.venv\Scripts\python scripts\seed.py --reset --yes-delete-everything`. This drops
  every application table of the configured database, then re-seeds.
* Without Ollama the app still works: AI features return an explicit error and the structured search stays
  available.

### macOS / Linux: not executed here

These are the equivalents of the Windows commands above. **None of them has been run** for this project.

```bash
cd backend
python3.11 -m venv .venv && .venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python scripts/bootstrap_env.py
.venv/bin/python scripts/dev_postgres.py start
.venv/bin/python scripts/seed.py
.venv/bin/python -m uvicorn app.main:app --reload --port 8000
ollama pull llama3.1:8b && ollama serve           # separate terminal
cd ../frontend && npm install && npm run dev      # separate terminal
```

### Docker Compose: written, not executed (no Docker on the dev machine)

`docker-compose.yml`, both Dockerfiles and `frontend/nginx.conf` have only been checked statically.

```bash
cd backend ; python scripts/bootstrap_env.py          # once: ../.env with random secrets
docker compose up --build -d                          # http://localhost:8080 (Ollama runs on the host)
docker compose exec backend python scripts/seed.py    # synthetic demo data
```

On Linux hosts, Ollama must also listen on the Docker bridge (`OLLAMA_HOST=0.0.0.0:11434`). The compose
database uses the same host port as `dev_postgres.py` (`127.0.0.1:54329`), so run one or the other.

## Demo accounts (synthetic)

Every account uses the same password: the value of **`DEMO_PASSWORD` in your `.env`**. It is never printed
here. Before any demo that other people can reach, set a random value (`docs/SECURITY.md` L-5). The login page
lists these accounts only when the frontend is built with `VITE_SHOW_DEMO_ACCOUNTS=true`
(`frontend/.env.example`).

| Role | E-mail | Fictional person and seeded story |
|---|---|---|
| Patient | `patient.demo@example.com` | Salma Démo, Gafsa, born 1968, needs public transport. Documents, follow-up, active shares with Dr Karim and Youssef, a revoked share with Dr Leila |
| Patient | `patient2.demo@example.com` | Hédi Démo, Kasserine. One document, active share with Dr Leila |
| Doctor (verified) | `dr.demo@example.com` | Dr Karim Démo, cardiology, Tunis |
| Doctor (verified) | `dr.endo.demo@example.com` | Dr Leila Démo, endocrinology-diabetology, Sousse |
| Doctor (pending) | `dr.pending.demo@example.com` | Dr Sami Démo, awaiting verification, so every shared-data endpoint refuses him |
| Caregiver | `aidant.demo@example.com` | Youssef Démo, sees Salma's follow-up only |
| Admin | `admin.demo@example.com` | Admin Démo: statistics, verification, directory, audit, never any medical content |

The scripted 4–5 minute jury demo is in [`docs/DEMO_SCRIPT.md`](docs/DEMO_SCRIPT.md).

## Testing (results of runs on this machine)

| Suite | Command | Last result |
|---|---|---|
| Backend, SQLite in-memory | `backend> .venv\Scripts\python -m pytest -m "not ollama"` | **264 passed, 1 skipped** (a PostgreSQL-only migration test), 2 Dec 2026 on commit `89d1c95`, 18 s |
| Backend on PostgreSQL 16 (embedded) | `$env:TEST_DATABASE_URL = (.venv\Scripts\python scripts\dev_postgres.py url --test)`, then the same command | **222/222 passed** on 1 Dec 2026, before the security tests were added. Not re-run since |
| Real model (llama3.1:8b) | `backend> .venv\Scripts\python -m pytest -m ollama` | **7/7 passed** |
| AI evaluation | `backend> .venv\Scripts\python scripts\eval_ai.py` | Navigator **26/28** fully correct (the 2 misses are typos, and the app then asks which service is wanted); **6/6** symptom, alarm or injection requests with no specialty inferred; **4/4** out-of-scope requests refused; summary quotes **22/22** verbatim. Latency: navigator median 4.2 s (p95 5.5 s), summaries about 15–40 s, preparations about 33–50 s |
| Lint | `backend> .venv\Scripts\python -m ruff check app tests scripts` | clean (2 Dec 2026) |
| Frontend | `frontend> npm run typecheck ; npm test ; npm run build` | typecheck clean · **58 tests passed** (15 files) · production build OK |
| Browser end-to-end | `powershell -NoProfile -ExecutionPolicy Bypass -File scripts\e2e\run-e2e.ps1 -Flows scripts\e2e\flows\demo-smoke.json,scripts\e2e\flows\patient-records.json` (needs the running stack) | `demo-smoke` **11/11**, `patient-records` **7/7**, screenshots at 390, 820 and 1366 px |
| Security audit | `docs/SECURITY.md` §9 | 76 routes x 8 actors. No Critical or High finding; the fixes are listed in §5. TLS is still open |

During browser QA on 2 Dec the real model judged an HbA1c value in a summary narrative. Deterministic rules
now check judgement words and numbers against the source quote. A regression test was added, and the case was
re-run on the real model. Details: [`docs/TESTING.md`](docs/TESTING.md),
[`docs/AI_DOCUMENTATION.md`](docs/AI_DOCUMENTATION.md) §7 and §10.

## Documentation

| Document | Content |
|---|---|
| [`PROJECT_STATUS.md`](PROJECT_STATUS.md) | Feature matrix with evidence, known limitations, contract change requests |
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | System, data flows, roles, AI rules, code ownership |
| [`docs/API.md`](docs/API.md) | REST contract |
| [`docs/DATABASE.md`](docs/DATABASE.md) | ER diagram, tables, migrations, embedded PostgreSQL, seed and demo accounts |
| [`docs/AI_DOCUMENTATION.md`](docs/AI_DOCUMENTATION.md) | Model, prompts, validators, safety rules → tests, evaluation results, limitations |
| [`docs/SECURITY.md`](docs/SECURITY.md) | Threat model, authorisation matrix, audit findings, residual risks, Tunisian legal framework |
| [`docs/TESTING.md`](docs/TESTING.md) | Automated suites, browser end-to-end runs, bugs found, what was not verified |
| [`docs/ANNEX_A_DRAFT.md`](docs/ANNEX_A_DRAFT.md) | Annex A (idea): 5Ws, problem tree, empathy map, journey, value proposition, evidence register |
| [`docs/ANNEX_B_DRAFT.md`](docs/ANNEX_B_DRAFT.md) | Annex B (project sheet) draft, box by box |
| [`docs/DEMO_SCRIPT.md`](docs/DEMO_SCRIPT.md) | Timed jury demo, checklist, fallbacks |
| [`docs/TEAM_TASKS.md`](docs/TEAM_TASKS.md) | Roles, ownership, schedule, definition of done |

## Limitations

* **No user interview, no clinician review and no clinical validation** have taken place. The validation
  actions in Annex A (V1–V6) are planned, and none has been done. All evaluation figures come from synthetic
  inputs and small sets, so they are indicative only.
* The **directory is fictional**: 51 synthetic centres, and no availability is ever verified. Appointments are
  the patient's own records; nothing is booked.
* The **8B local model** makes extraction errors. Typos are not recovered (the app asks for the service again).
  The safety word lists are hand-written for French and English with a few Derja words, and do not cover
  Arabic script. Summaries and preparations take tens of seconds on a 6 GB GPU, and the model handles one
  request at a time.
* **Not verified**: real OCR (Tesseract not installed), Docker Compose, PWA install/offline, a keyboard and
  screen-reader audit, the English/Arabic UI, file open/download in the browser, and the registration, profile
  and care-page flows in the browser (tested through the API only).
* **Security**: no TLS (localhost only). Database columns are not encrypted (only files are). Login throttling
  lives in memory. There is no antivirus scan and no key rotation. See `docs/SECURITY.md` §5–6.
* Full list: [`PROJECT_STATUS.md` → Known limitations](PROJECT_STATUS.md#known-limitations).

## Team

| | |
|---|---|
| Team name | [to fill] |
| Main contact | [to fill: name, e-mail, phone] |
| Mentors / medical advisers | [to fill, or "none yet"] |

| Member | Role in the project | Contact |
|---|---|---|
| [to fill] | [to fill] | [to fill] |
| [to fill] | [to fill] | [to fill] |
| [to fill] | [to fill] | [to fill] |

Repository: `ymhamdi/ARIADNE` (private), branch `wassel-care`.
