# CLAUDE.md — WASSEL CARE

WASSEL CARE is a healthcare **access and care-coordination** platform built for the HackNHeal 2026
Medical AI Hackathon (Android Club INSAT × Symbio INSAT), **Track 03, areas A and B**:
find appropriate, verified care (AI Care Navigator + directory) and keep continuity of care
(medical records, consultation preparation, follow-up, consent-based sharing).

Deadlines (Tunisia, UTC+1): **Annex A idea submission Wed 2 Dec 2026 12:00** · **technical submission
Fri 4 Dec 2026 22:00** (pitch deck, GitHub repo, architecture doc, 4–5 min demo, Annex B) · pitch 4–5 Dec at INSAT.

Read first: `docs/ARCHITECTURE.md` (system, flows, ownership) · `docs/API.md` (REST contract) ·
`PROJECT_STATUS.md` (what really works).

## Non-negotiable medical-safety rules

The jury scores medical relevance and safety above technical sophistication (spec pp. 7–9).

1. **No autonomous diagnosis, triage/urgency decisions, prescribing, dose or treatment changes** — not in
   prompts, not in UI copy, not in seed data, not in demo scripts.
2. **Never invent** providers, addresses, phone numbers, services, availability, sources, studies or
   clinical validation. Directory results come only from the database; availability is "verified" only
   when `availability_verified_at` is set.
3. **Every important AI output is traceable**: closed vocabularies, JSON-schema-constrained output,
   Pydantic validation, deterministic validators (quote grounding, reference checks, forbidden-content
   rules). A generated explanation alone is not evidence.
4. Ollama unavailable / timeout / malformed output → explicit error + non-AI path. **Never** silently
   substitute fabricated "AI" results.
5. **Synthetic data only.** Fictional names, `@example.com` emails, centres labelled "Données fictives".
   No real patient records, no real institution names presented as directory entries.
6. Always distinguish **patient-entered**, **document-extracted**, **clinician-provided** and
   **AI-generated** information (provenance badges, `origin` fields).
7. Show the static safety notice (prototype, not a medical device; emergency **190 SAMU**) on signed-in screens.
8. Report status honestly: implemented / tested / partial / simulated / not implemented. Never claim a
   test passed unless it ran. No claims of clinical validation or legal certification.

## Stack

* Backend: Python ≥ 3.11, FastAPI, Pydantic v2, SQLAlchemy 2 (typed ORM), Alembic, PostgreSQL 16
  (SQLite in-memory for tests), PyJWT, bcrypt, cryptography (Fernet at rest), PyMuPDF, optional Tesseract.
* AI: Ollama (`OLLAMA_MODEL`, default `llama3.1:8b`) via `/api/chat` with JSON-schema `format`, isolated in `backend/app/ai/`.
* Frontend: React 19 + TypeScript + Vite 8, Tailwind CSS v4, React Router 8 (`react-router`), TanStack Query 5,
  Axios, React Hook Form + Zod, Lucide, Recharts, Leaflet/react-leaflet (OSM), i18next, vite-plugin-pwa.
* Infra: Docker Compose (postgres + backend + nginx frontend; Ollama on the host).

## Commands

Windows PowerShell shown; on macOS/Linux replace `.venv\Scripts\python` with `.venv/bin/python`.

```powershell
# backend (from backend/)
py -3.11 -m venv .venv ; .venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python scripts\bootstrap_env.py          # creates ../.env with random secrets if missing
.venv\Scripts\python -m alembic upgrade head            # migrations
.venv\Scripts\python scripts\seed.py                   # synthetic demo data + demo accounts
.venv\Scripts\python -m uvicorn app.main:app --reload --port 8000
.venv\Scripts\python -m pytest                          # all tests (SQLite in-memory)
.venv\Scripts\python -m pytest -m ollama                # real-model tests (needs Ollama + model)
.venv\Scripts\python -m ruff check app tests scripts ; .venv\Scripts\python -m ruff format app tests scripts
.venv\Scripts\python scripts\dev_postgres.py            # embedded PostgreSQL (pgserver) when Docker is absent

# frontend (from frontend/)
npm install ; npm run dev        # http://localhost:5173, proxies /api → :8000
npm run build ; npm test ; npm run typecheck

# AI
ollama pull llama3.1:8b ; ollama serve                  # http://localhost:11434
```

## Coding standards

* **Backend**: type hints everywhere; routers are thin (validate → call service → return schema); business
  rules and authorization live in `app/services/`; raise `AppError(status, code, message)` (French message,
  snake_case code); use `get_settings()`, `utcnow()`, `services.audit.record(...)`,
  `services.access.*` for any cross-user access. Never return ORM objects that include fields the caller may
  not see. Ownership misses → 404. Ruff clean (`line-length 100`).
* **Frontend**: TypeScript strict, no `any`; server state only through TanStack Query hooks in
  `src/services/api/*`; forms with React Hook Form + Zod; user-visible strings through i18next
  (`fr` complete); every async view has loading / empty / error states; destructive actions use the
  confirm dialog; reuse `src/components/ui/*` and provenance badges; mobile-first, WCAG AA, 44 px targets.
* **Tests are part of the feature**: backend pytest for every endpoint (happy path + authz failure +
  validation failure); AI code tested with a fake Ollama transport plus `-m ollama` real-model tests;
  frontend Vitest + Testing Library for key flows.
* No dead code, no placeholder buttons, no fake implementations presented as complete.

## Security requirements

Secrets only in `.env` (gitignored). JWT + role checks on the server. Patients see only their data;
doctors/caregivers only what an **active grant** covers; admins never see medical content. Validate uploads
by magic bytes; encrypt files at rest; never expose `STORAGE_DIR`. Audit grants, revocations, grantee reads
and denials. Respect Tunisian Organic Law 2004-63 (personal data) and the telemedicine framework.

## Git conventions

* Conventional commits (`feat(api): …`, `fix(ui): …`, `docs: …`, `test: …`, `chore: …`), small and meaningful.
* **No AI attribution trailers** in commits or PRs (no `Co-Authored-By: Claude`, no "Generated with").
* Repo-local identity is already configured; never change it. **Never push, force-push, or touch remotes
  without the user's explicit authorization.** Never commit `.env`, `backend/storage/`, `.tools/`, databases.

## Working on this machine (Windows 11, PowerShell 5.1)

* PowerShell 5.1: no `&&`/`||` — use `A; if ($?) { B }`. Pass `-Encoding utf8` when writing files.
* Defender slows Python imports: keep heavy imports lazy; run long pytest runs with output to a file.
* Launch the headless browser (`C:\Program Files (x86)\Microsoft\EdgeCore\<ver>\msedge.exe`) from
  **PowerShell**, not Git Bash. No Docker here: use `scripts/dev_postgres.py` for a real PostgreSQL.
* Portable Ollama lives in the gitignored `.tools/ollama` (models in `.tools/ollama-models`); start it with
  `scripts/start-ollama.ps1` or use a normal Ollama install.
* Ports: backend 8000, frontend 5173, embedded Postgres 54329, Ollama 11434.

## Parallel work (agents)

Ownership map: `docs/ARCHITECTURE.md` §11. Edit only files you own. Contract files (`models/`,
`schemas/`, `core/`, `docs/API.md`) are changed by the lead only — request changes under
"Contract change requests" in `PROJECT_STATUS.md`. Update your rows of the feature matrix in
`PROJECT_STATUS.md` with evidence (test names, commands run) when you finish.
