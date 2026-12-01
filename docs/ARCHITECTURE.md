# WASSEL CARE — Architecture (single source of truth)

> HackNHeal 2026 · Track 03 — Healthcare Access & Care Coordination (areas A **and** B).
> *"From finding the right care to maintaining continuous care."*
>
> This document is the contract every contributor (human or agent) follows. When code and this
> document disagree, fix one of them in the same change and note it in `PROJECT_STATUS.md`.

## 1. Product scope in one page

| Area | Need (spec p. 5) | WASSEL CARE answer |
|---|---|---|
| A — access | "Personalized care navigation based on **verified criteria** … do not diagnose, independently determine urgency or invent availability" | **AI Care Navigator**: an LLM only *extracts search criteria* (closed vocabulary) from a free-text request; the **search itself is deterministic SQL** over a directory whose every entry carries provenance and a verification status. Every result explains *which stored field* matched *which criterion*. |
| B — continuity | "Information continuity, remote support … define responsibilities, access permissions and information-sharing boundaries" | **Smart medical records** (upload, text extraction, grounded AI summaries), **consultation preparation** (AI organises the patient's own inputs, every line tagged with its origin), **care-continuity timeline** (clinician-authored follow-up instructions, patient-recorded appointments and reminders), **consent-based sharing** (per-document grants, expiry, revocation, audit log). |

Non-goals (enforced in code, prompts and tests): no diagnosis, no triage/urgency decisions, no prescribing,
no dose or treatment changes, no invented providers or availability, no real patient data.

## 2. System overview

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

Request path: **Frontend → FastAPI router → service → (AI service → Ollama) / database**. Prompt logic never
lives in React components or ORM models.

## 3. Repository layout

```
.
├── backend/
│   ├── app/
│   │   ├── main.py            # app factory, CORS, error handlers, router mount
│   │   ├── api/               # FastAPI routers (thin: parse → call service → return schema)
│   │   ├── core/              # config, security (JWT, bcrypt), errors, taxonomy, time helpers
│   │   ├── database/          # engine/session, declarative base, custom column types
│   │   ├── models/            # SQLAlchemy ORM models = database contract
│   │   ├── schemas/           # Pydantic request/response models = API contract
│   │   ├── services/          # business logic, access control, audit, directory search, storage
│   │   └── ai/                # Ollama client, prompts, output schemas, validators, safety rules
│   ├── migrations/            # Alembic
│   ├── scripts/               # seed, demo documents, env bootstrap, embedded Postgres, AI eval
│   └── tests/                 # pytest (SQLite in-memory by default, PostgreSQL via TEST_DATABASE_URL)
├── frontend/                  # React PWA (see §9)
├── docs/                      # architecture, API, database, security, AI, testing, annexes, demo
├── docker-compose.yml         # postgres + backend + frontend (nginx); Ollama runs on the host
└── PROJECT_STATUS.md          # honest feature matrix: implemented / tested / partial / simulated / missing
```

There is deliberately **no repository layer**: services use SQLAlchemy 2.0 `select()` directly. At this
size a repository abstraction would duplicate the ORM without adding testability.

## 4. Roles and access rules

| Role | How the account is created | Can do |
|---|---|---|
| `patient` | self-registration | everything on **their own** data; search the directory; grant/revoke access |
| `doctor` | self-registration → `doctor_profiles.verification_status = pending` until an admin verifies | read what patients explicitly shared with them; add follow-up instructions (care-plan items) **only** if the grant has `can_add_careplan`; only **verified** doctors can receive grants |
| `caregiver` | self-registration | read what a patient explicitly shared with them (never writes clinical data) |
| `admin` | seed script / CLI only (no public registration) | manage users, verify doctors, manage the healthcare directory, read audit logs and statistics. **Admins cannot read patients' medical content** (data minimisation). |

Server-side enforcement (never only in the UI):

1. `get_current_user` decodes the JWT, loads the user, rejects inactive accounts.
2. `require_roles(...)` guards each router/endpoint.
3. Ownership checks: every patient-owned row is fetched with `patient_id == current_user.id`;
   a miss returns **404** (not 403) so IDs cannot be probed.
4. Grantee access goes through `services/access.py` only: an **active grant** = not revoked and
   (`expires_at` is null or in the future). Documents/preparations must be listed in the grant;
   follow-up data needs `share_followup`; original file download needs `can_download`;
   writing a care-plan item needs role `doctor` + `can_add_careplan`.
5. Every grantee read and every denied attempt is written to `audit_logs`.

At most **one active grant** exists per (patient, grantee) pair; it can be edited (documents added or
removed, expiry changed) or revoked. Revocation takes effect on the next request (checks are per request).

## 5. Data flows

### 5.1 AI Care Navigator (area A)

```mermaid
sequenceDiagram
  participant P as Patient (PWA)
  participant API as /api/navigator/search
  participant AI as ai.navigator
  participant OL as Ollama
  participant DS as services.directory_service
  P->>API: {query: "cardiologue à Tunis, accessible en métro"}
  API->>AI: extract_criteria(query)
  AI->>OL: /api/chat (system prompt v1, format = JSON schema with enum of specialty codes)
  OL-->>AI: {"requested_service":"cardiology","location":"Tunis","preferences":["public_transport"],...}
  AI->>AI: Pydantic validation + deterministic normalisation (taxonomy) + safety rules
  API->>DS: search(criteria)  -- plain SQL, no LLM
  DS-->>API: centers + services + match_reasons (field-level evidence) + nearby fallback
  API-->>P: criteria · results · notices (synthetic data, no verified match, emergency info)
```

* The LLM output is constrained by a JSON schema whose `requested_service` is an **enum of taxonomy
  codes** → it cannot invent a specialty. `location` is free text, then resolved deterministically
  against the 24 governorates and the directory's cities; unresolved → `missing_information`.
* If the request only describes symptoms, the navigator does **not** map symptoms to a specialty
  (that would be triage). It asks which kind of service is wanted and states the generic,
  symptom-independent first-line entry point (general practitioner / primary care).
* Results come **only** from the database. Explanations (`match_reasons`) are built by code from the
  stored fields, never generated by the LLM. Availability is shown as *verified* only when
  `availability_verified_at` is set; synthetic entries are labelled as such.
* A static safety notice ("WASSEL CARE cannot assess urgency — emergency: 190 SAMU") is always present;
  it is shown prominently when the request contains alarm phrases. This is a fixed message, not an
  assessment.
* Ollama down/timeout/malformed output → explicit 503/504/502 error; the UI offers the **structured
  search** (same endpoint with `criteria` instead of `query`, no LLM). AI results are never faked.

### 5.2 Smart medical records + grounded summaries (area B)

Upload (PDF/JPEG/PNG/WEBP, ≤ `MAX_UPLOAD_MB`) → magic-byte + MIME + size validation → SHA-256 →
**Fernet encryption at rest** → random stored filename under `STORAGE_DIR` → text extraction
(PyMuPDF text layer; Tesseract OCR if installed, otherwise `ocr_status = unavailable`; manual text
always possible). Downloads go through an authenticated endpoint that re-checks ownership/grants.

AI summary (`POST /api/documents/{id}/summarize`): the model returns key points each with a **verbatim
quote**; the validator checks every quote is present in the extracted text (whitespace/case-normalised).
Unverifiable items are dropped and counted (`grounding.items_rejected`). The summary describes what the
document says; it never interprets results or suggests actions.

### 5.3 Consultation preparation

Patient inputs (reason, symptoms with dates, questions, information to share, selected documents and
past consultations) are numbered (`R`, `S1…`, `Q1…`, `I1…`, `D<id>`, `C<id>`). The model must return items
that reference those ids. Validation: unknown refs are rejected; `origin` must match the ref types;
document-origin items need a grounded quote; forbidden content (diagnosis, dose/treatment advice) is
detected and removed. The patient reviews/edits every item before marking the preparation *ready* and
sharing it. Every item keeps its origin badge: **patient**, **document**, **past consultation**, **AI**.

### 5.4 Sharing and doctor access

Patient → `POST /api/sharing/grants` {grantee, documents, preparations, flags, expiry} → doctor sees the
patient in `/api/shared/patients` → each read is checked by `services/access.py` and audited → the patient
sees who accessed what in `/api/audit/mine` and can revoke at any time.

## 6. AI integration rules (summary — details in `docs/AI_DOCUMENTATION.md`)

* Isolated package `backend/app/ai/` with one module per task: criteria extraction (navigator),
  document summarisation, consultation preparation. One prompt per task, versioned (`PROMPT_VERSION`).
* Calls: `POST {OLLAMA_BASE_URL}/api/chat`, `stream: false`, `format: <JSON schema>`, `temperature 0`,
  fixed `seed`, `keep_alive` from config, timeout from config, a process-wide semaphore (1 concurrent
  generation) and one shared HTTP client (the model stays loaded; no reload per request).
* Every output is parsed with Pydantic, then checked by deterministic validators; one retry on
  malformed output, then `502 ai_invalid_output`. Each call is logged in `ai_interactions`
  (kind, model, prompt version, status, latency, input length + SHA-256 — **not** the raw medical text). For
  document summaries and consultation preparations, `output` holds statistics only (counts, grounding), never the
  medical content; the navigator stores the validated criteria.
* Every call uses the same `num_ctx` (4096): changing it makes Ollama reload the model (~30 s on the 6 GB GPU).
* `GET /api/ai/status` reports reachability and whether the configured model is pulled.

## 7. Security boundaries (details in `docs/SECURITY.md`)

* Passwords: bcrypt (cost 12), length 10–72 bytes. JWT HS256, short expiry, secret from env.
* Login throttling (in-process): `LOGIN_MAX_ATTEMPTS` failures per email+IP → lockout window.
* Pydantic validation on every input; upload validation by magic bytes; Pillow decompression-bomb guard.
* CORS restricted to `CORS_ORIGINS`. Security headers on every response.
* Secrets only in `.env` (gitignored); `.env.example` documents them; startup refuses default secrets
  when `ENVIRONMENT=production`.
* Files encrypted at rest (Fernet), stored outside any static route, served only through checked endpoints.
* Audit log is append-only from the API (no update/delete endpoints).
* Only synthetic/fictional data in seeds, tests and demos.
* Legal framework to respect (spec p. 7): Tunisian Organic Law No. 2004-63 (personal data protection),
  telemedicine decree No. 2022-318 cited by the organisers. The prototype claims **no** certification.

## 8. Backend conventions

* Base path `/api`; OpenAPI at `/api/openapi.json`, Swagger UI at `/api/docs`.
* Auth header: `Authorization: Bearer <jwt>`.
* JSON field names `snake_case`; IDs are integers; dates `YYYY-MM-DD`; datetimes ISO-8601 **UTC with offset**.
* Error envelope for every non-2xx response:
  `{"error": {"code": "snake_case_code", "message": "Message en français", "details": <optional>}}`
  (422 validation errors use code `validation_error` and `details: [{field, message}]`).
* Lists return JSON arrays, except admin/audit lists which return `{items, total, limit, offset}`.
* Ownership misses → 404; role/permission failures → 403; unauthenticated → 401.
* Services raise `AppError(status, code, message)`; routers stay thin.
* Time: `app.core.time.utcnow()` everywhere; DB columns use the `UTCDateTime` type (aware UTC in Python
  for both SQLite and PostgreSQL).
* Configuration only through `app.core.config.get_settings()` (pydantic-settings, `.env`).

## 9. Frontend architecture

* React 19 + TypeScript + Vite 8, Tailwind CSS v4 (`@tailwindcss/vite`, tokens in `src/index.css` `@theme`),
  React Router 8 (`react-router` package, declarative routes, lazy-loaded pages), TanStack Query 5,
  Axios (one client with JWT + error-envelope interceptors), React Hook Form + Zod for forms,
  Lucide icons, Recharts (admin statistics), Leaflet + react-leaflet (map; OpenStreetMap tiles; only
  coordinates present in the directory, labelled "démo" for synthetic entries), i18next (French
  complete; English/Arabic prepared: namespaces + `dir` switching), `vite-plugin-pwa` (installable,
  offline shell; API responses are **not** cached by the service worker — medical data stays online-only).
* Dev server proxies `/api` → `http://localhost:8000`.
* Auth token kept in `sessionStorage` (cleared when the browser session ends); 401 → logout + redirect.
  *(Production hardening: httpOnly cookie + refresh rotation — documented, not implemented.)*

### 9.1 Routes and page files (ownership in §11)

| Path | Roles | Page file (`frontend/src/pages/...`) |
|---|---|---|
| `/` | public | `public/LandingPage.tsx` |
| `/login`, `/register` | public | `auth/LoginPage.tsx`, `auth/RegisterPage.tsx` |
| `/patient` | patient | `patient/PatientDashboardPage.tsx` |
| `/patient/navigator` | patient | `patient/NavigatorPage.tsx` |
| `/patient/documents` | patient | `patient/DocumentsPage.tsx` |
| `/patient/documents/:documentId` | patient | `patient/DocumentDetailPage.tsx` |
| `/patient/preparations` | patient | `patient/PreparationsPage.tsx` |
| `/patient/preparations/new`, `/patient/preparations/:preparationId` | patient | `patient/PreparationEditorPage.tsx` |
| `/patient/care` | patient | `patient/CarePage.tsx` (timeline · consultations · care plan · appointments · reminders) |
| `/patient/sharing` | patient | `patient/SharingPage.tsx` (grants · revoke · access log) |
| `/doctor`, `/caregiver` | doctor / caregiver | `shared/GranteeDashboardPage.tsx` |
| `/shared/patients/:patientId` | doctor, caregiver | `shared/SharedPatientPage.tsx` |
| `/shared/documents/:documentId` | doctor, caregiver | `shared/SharedDocumentPage.tsx` |
| `/directory` | any signed-in role | `shared/DirectoryPage.tsx` (filters + list + map) |
| `/profile` | any signed-in role | `shared/ProfilePage.tsx` |
| `/admin` | admin | `admin/AdminDashboardPage.tsx` |
| `/admin/users` | admin | `admin/AdminUsersPage.tsx` |
| `/admin/centers` | admin | `admin/AdminCentersPage.tsx` |
| `/admin/audit` | admin | `admin/AdminAuditPage.tsx` |
| `*` | any | `NotFoundPage.tsx` |

### 9.2 Visual system

Healthcare-professional, calm, high-contrast (WCAG AA), no decorative animation.

| Token | Value | Use |
|---|---|---|
| `brand-900` | `#0A3D40` | deep teal: sidebar, headings, primary dark surfaces |
| `brand-700` | `#10666A` | hover / active states |
| `brand-600` | `#137F80` | primary buttons, links |
| `brand-100` / `brand-50` | `#DCF4EE` / `#F0FAF7` | soft mint backgrounds, selected rows |
| `mint-300` | `#9FE0CB` | accents, focus halos on dark surfaces |
| `ink-900 … ink-50` | `#14262A`, `#3A4F53`, `#6B7F83`, `#B8C6C8`, `#D9E2E3`, `#EDF2F2`, `#F7FAFA` | text and neutral greys |
| semantic | success `#157F54`, warning `#A15C07`, danger `#B42318`, info `#1D5FA8` | status, alerts |

**Provenance colours are a product feature** and must be identical everywhere:
patient-entered = teal (`brand`), extracted from a document = blue (`info`), past consultation /
clinician = green (`success`), AI-generated or AI-organised = violet `#5B47B8` with a "IA" label,
synthetic/demo data = amber dashed badge "Données fictives".

Typography: Inter Variable (bundled via `@fontsource-variable/inter`, works offline). Touch targets ≥ 44 px,
visible focus rings, labels on every field, `aria-live` for async results, `prefers-reduced-motion` respected.
Layout: desktop = dark-teal sidebar + content; mobile = top bar + bottom navigation (≤ 5 items).
A one-line medical disclaimer with the emergency number is present on every signed-in screen.

## 10. Environment variables (see `.env.example`)

`ENVIRONMENT`, `DATABASE_URL`, `JWT_SECRET_KEY`, `JWT_EXPIRE_MINUTES`, `DOCUMENT_ENCRYPTION_KEY`,
`STORAGE_DIR`, `MAX_UPLOAD_MB`, `CORS_ORIGINS`, `OLLAMA_BASE_URL`, `OLLAMA_MODEL`,
`OLLAMA_TIMEOUT_SECONDS`, `OLLAMA_KEEP_ALIVE`, `TESSERACT_CMD`, `OCR_LANGUAGES`, `LOGIN_MAX_ATTEMPTS`,
`LOGIN_LOCKOUT_MINUTES`, `DEMO_PASSWORD` (seed only), `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`
(docker-compose / embedded PostgreSQL). `scripts/bootstrap_env.py` creates `.env` with random secrets.

## 11. Code ownership during the parallel build

Each workstream edits **only** its files. Shared contract files are changed only by the lead
(open a note in `PROJECT_STATUS.md` → "Contract change requests" instead of editing them).

| Workstream | Owns |
|---|---|
| Lead / integration | `backend/app/{main.py, core/*, database/*, models/*, schemas/*, api/deps.py, api/router.py}`, `backend/app/services/{access.py, audit.py, directory_service.py}`, `backend/tests/conftest.py`, `backend/tests/factories.py`, `docs/ARCHITECTURE.md`, `docs/API.md`, `PROJECT_STATUS.md`, `CLAUDE.md`, `.claude/**`, `docker-compose.yml`, `.env.example` |
| Database & infrastructure (also `docker-compose.yml`, `.env.example`, Dockerfiles, `frontend/nginx.conf`, handed over by the lead) | `backend/migrations/**`, `backend/alembic.ini`, `backend/scripts/{seed.py, seed_data.py, make_demo_documents.py, bootstrap_env.py, dev_postgres.py}`, `backend/tests/test_migrations.py`, `backend/tests/test_seed.py`, `docs/DATABASE.md`, `backend/Dockerfile` |
| Backend core | `backend/app/api/{auth.py, users.py, directory.py, admin.py, audit.py}`, `backend/app/services/{auth_service.py, user_service.py, admin_service.py, rate_limit.py}`, tests `test_auth.py`, `test_users.py`, `test_directory.py`, `test_admin.py`, `test_audit.py` |
| Backend records | `backend/app/api/{documents.py, consultations.py, care.py, sharing.py, shared.py}`, `backend/app/services/{document_service.py, storage.py, text_extraction.py, care_service.py, sharing_service.py}`, tests `test_documents.py`, `test_care.py`, `test_sharing.py`, `test_shared_access.py` |
| AI | `backend/app/ai/**`, `backend/app/api/{ai.py, navigator.py, preparations.py, document_ai.py}`, `backend/app/services/{navigator_service.py, preparation_service.py, summary_service.py}`, tests `test_ai_*.py`, `backend/scripts/eval_ai.py`, `docs/AI_DOCUMENTATION.md` |
| Frontend foundation | `frontend/` config files, `src/main.tsx`, `src/App.tsx`, `src/routes.tsx`, `src/index.css`, `src/components/ui/**`, `src/components/layout/**`, `src/contexts/**`, `src/services/http.ts`, `src/services/api/**` (initial version), `src/types/**`, `src/i18n/**` (setup + `common`, `auth`), `src/pages/{public,auth}/**`, `src/pages/NotFoundPage.tsx`, `src/pages/shared/ProfilePage.tsx`, `src/test/**`, `public/**` |
| Frontend patient | `src/pages/patient/{PatientDashboardPage, NavigatorPage, DocumentsPage, DocumentDetailPage, PreparationsPage, PreparationEditorPage}.tsx`, `src/pages/shared/DirectoryPage.tsx`, `src/components/{navigator,directory,documents,preparations,dashboard}/**`, `src/services/api/{navigator,directory,documents,preparations,ai}.ts`, `src/i18n/locales/*/{patient,navigator,documents,preparations,directory}.json` |
| Frontend care & professional | `src/pages/patient/{CarePage, SharingPage}.tsx`, `src/pages/shared/{GranteeDashboardPage, SharedPatientPage, SharedDocumentPage}.tsx`, `src/pages/admin/**`, `src/components/{care,sharing,shared,admin}/**`, `src/services/api/{care,sharing,shared,admin,audit}.ts`, `src/i18n/locales/*/{care,sharing,shared,admin}.json` |
| Security / QA / Docs | review first; fixes go to the owning workstream unless the lead hands the file over |
