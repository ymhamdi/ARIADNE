# WASSEL CARE: Team task plan (HackNHeal 2026)

> **Plan v1**, written 29–30 Nov 2026. All times are Tunisia time (UTC+1). The plan is built for **6 core members
> plus optional extra members**.
>
> **Deadlines:**
> * Annex A (idea submission): **Wed 2 Dec 12:00**.
> * Technical submission: **Fri 4 Dec 22:00**. It includes the pitch deck, the GitHub repo, the architecture
>   documentation, a 4–5 min demo and Annex B.
> * In-person pitch at INSAT: 4–5 Dec. The exact slot is still to be confirmed.
>
> **Sources of truth:**
> * `CLAUDE.md`: the safety rules and the commands.
> * `docs/ARCHITECTURE.md`: §3 (repository layout), §9.1 (pages) and §11 (who owns which files).
> * `docs/API.md`: the REST contract.
> * `PROJECT_STATUS.md`: what really works.
>
> If this plan disagrees with `ARCHITECTURE.md`, the architecture document wins and Member 1 corrects this plan.

## 0. Starting point

* **Already written:** `CLAUDE.md`, `docs/ARCHITECTURE.md`, `docs/API.md`, `PROJECT_STATUS.md` (all 23 feature
  rows "Not started" on 29 Nov), `.gitignore`, `docs/ANNEX_A_DRAFT.md` and this plan.
* **Code status at the time of writing (29 Nov, 22:30):** `backend/app`, `backend/migrations`, `backend/tests`
  and `backend/scripts` held no source files yet. The backend virtual environment and the frontend
  `package.json` with its installed `node_modules` were present. There are no git commits yet (local branch
  `master`). Check `PROJECT_STATUS.md` for the current state before starting.
* **Dev machine constraints** (from the `PROJECT_STATUS.md` environment table):
  * No Docker, so use `scripts/dev_postgres.py` for a real PostgreSQL.
  * No Tesseract, so the OCR path reports `ocr_status = unavailable`.
  * Ollama with `llama3.1:8b` runs on an RTX 4050 with 6 GB of video memory.
* **No user interview and no clinician review** has taken place yet (see `docs/ANNEX_A_DRAFT.md`). The
  medical-verification workstream (§7) exists to fix that honestly.

## 1. Team and roles

| ID | Role | Skills used | Workstream(s) from ARCHITECTURE §11 | `PROJECT_STATUS.md` rows | Name |
|---|---|---|---|---|---|
| **M1** | Project lead & integration | Python, SQL, Git/GitHub | Lead / integration | 3 (search service), 6 (with M5), 21 (with M4). M1 also keeps the whole file honest. | [name — to fill] |
| **M2** | Frontend & UI/UX (React, PWA, dashboards) | JavaScript/React, TypeScript, HTML/CSS, UI/UX | Frontend foundation + Frontend patient | 18, 19 | [name — to fill] |
| **M3** | Backend (FastAPI, auth, business logic) | Python, SQL | Backend core (except audit) + Backend records (documents, consultations, care) | 1, 2, 3, 4, 7 (API), 11, 15 | [name — to fill] |
| **M4** | Database & security (PostgreSQL, migrations, permissions, audit) | SQL, Python | Database + sharing, shared access and audit (taken from Backend core/records) + security review | 12, 13, 14, 16, 17, 21 | [name — to fill] |
| **M5** | AI/ML (Ollama, prompts, structured outputs, AI tests) | Python, ML/AI | AI | 5, 6, 9, 10 | [name — to fill] |
| **M6** | Document processing & QA (OCR, testing, synthetic data, docs) | Python, testing | Storage and text extraction (from Backend records), demo documents, QA, docs | 7 (storage), 8, 22, 23 | [name — to fill] |
| M7 *(optional)* | Frontend components: care & professional | React, TypeScript, HTML/CSS | Frontend care & professional | 20 | [name — to fill] |
| M8 *(optional)* | Mapping & directory content | JavaScript/React, SQL | `src/components/directory/**` + the directory dataset (delivered to M4) | 19 (map), 17 (directory content) | [name — to fill] |
| M9 *(optional)* | Testing | Any language; a Java-strong member fits well | QA (review-first, as §11 says) | 22 | [name — to fill] |
| M10 *(optional)* | Pitch, demo & user validation | Communication, UI/UX | Docs: demo script, Annex B, deck, video, validation log | 23 | [name — to fill] |

* **If the team has exactly 6 members**, the optional roles fold back as follows:
  * M7's files go to M2, with M1 helping on the admin pages.
  * M8's map goes to M2 and the directory dataset goes to M4.
  * M9's work goes to M6.
  * M10's work is split: M1 takes the deck and the submission; M6 takes the demo script, Annex B and the
    validation coordination.
* **Java:** no Java component is planned, because the PWA covers mobile and there is no native Android app. A
  Java-strong member is most useful on typed backend code (Python with type hints and Pydantic) or on testing
  (M9).

## 2. Ownership: who edits which files

Rules (from `CLAUDE.md` and ARCHITECTURE §11):

* **Edit only the files you own.**
* Contract files (`backend/app/models/`, `schemas/`, `core/` and `docs/API.md`) are changed **by M1 only**. To
  change one, add a request under "Contract change requests" in `PROJECT_STATUS.md`.
* A new file belongs to the workstream of the person who creates it, and M1 records it in ARCHITECTURE §11.
* Where this plan splits a §11 workstream between two people (M3/M4/M6, and M2/M8), M1 confirms the split at
  kick-off.

### M1: Lead & integration

* `backend/app/main.py`, `backend/app/core/*`, `backend/app/database/*`, `backend/app/models/*`,
  `backend/app/schemas/*`, `backend/app/api/deps.py`, `backend/app/api/router.py`
* `backend/app/services/{access.py, audit.py, directory_service.py}`
* `backend/tests/conftest.py`, `backend/tests/factories.py`
* `docs/ARCHITECTURE.md`, `docs/API.md`, `PROJECT_STATUS.md`, `CLAUDE.md`, `.claude/**`, `docker-compose.yml`,
  `.env.example`
* New: `README.md` at the repository root (run instructions for the jury)

### M2: Frontend foundation + patient pages

* **Frontend foundation:**
  * `frontend/` config files
  * `src/main.tsx`, `src/App.tsx`, `src/routes.tsx`, `src/index.css`
  * `src/components/ui/**`, `src/components/layout/**`, `src/contexts/**`
  * `src/services/http.ts`, `src/services/api/**` (initial version)
  * `src/types/**`, `src/i18n/**` (set-up + the `common` and `auth` namespaces)
  * `src/test/**`, `public/**`
* **Pages (§9.1):**

  | Page file | Route(s) |
  |---|---|
  | `public/LandingPage.tsx` | `/` |
  | `auth/LoginPage.tsx`, `auth/RegisterPage.tsx` | `/login`, `/register` |
  | `NotFoundPage.tsx` | `*` |
  | `shared/ProfilePage.tsx` | `/profile` |
  | `patient/PatientDashboardPage.tsx` | `/patient` |
  | `patient/NavigatorPage.tsx` | `/patient/navigator` |
  | `patient/DocumentsPage.tsx`, `patient/DocumentDetailPage.tsx` | `/patient/documents`, `/patient/documents/:documentId` |
  | `patient/PreparationsPage.tsx`, `patient/PreparationEditorPage.tsx` | `/patient/preparations`, `/new`, `/:preparationId` |
  | `shared/DirectoryPage.tsx` | `/directory` |

* **Components, API hooks and translations:**
  * `src/components/{navigator, documents, preparations, dashboard}/**`, plus `directory/**` when there is no M8
  * `src/services/api/{navigator, directory, documents, preparations, ai}.ts`
  * `src/i18n/locales/*/{patient, navigator, documents, preparations, directory}.json`

### M3: Backend

* `backend/app/api/{auth.py, users.py, directory.py, admin.py, documents.py, consultations.py, care.py}`
* `backend/app/services/{auth_service.py, user_service.py, admin_service.py, rate_limit.py, document_service.py, care_service.py}`
* Tests: `test_auth.py`, `test_users.py`, `test_directory.py`, `test_admin.py`, `test_documents.py`, `test_care.py`
* Contract sections in `docs/API.md`: §2, §3, §5 (except `summarize`), §7, §11

### M4: Database & security

* **Database:**
  * `backend/migrations/**`, `backend/alembic.ini`
  * `backend/scripts/{seed.py, seed_data.py, bootstrap_env.py, dev_postgres.py}`
  * `backend/tests/{test_migrations.py, test_seed.py}`
  * `docs/DATABASE.md`, `backend/Dockerfile`
* **Permissions & audit:**
  * `backend/app/api/{sharing.py, shared.py, audit.py}`, `backend/app/services/sharing_service.py`
  * Tests: `test_sharing.py`, `test_shared_access.py`, `test_audit.py`
  * Contract sections in `docs/API.md`: §8, §9, §10
* **Security:**
  * New file: `docs/SECURITY.md`.
  * M4 **reviews** files owned by others: `access.py` and `audit.py` (M1), `storage.py` (M6) and the upload
    validation (M3). Fixes go to the file's owner.

### M5: AI/ML

* `backend/app/ai/**`
* `backend/app/api/{ai.py, navigator.py, preparations.py, document_ai.py}`
* `backend/app/services/{navigator_service.py, preparation_service.py, summary_service.py}`
* Tests: `test_ai_*.py`; script: `backend/scripts/eval_ai.py`; docs: `docs/AI_DOCUMENTATION.md`
* Contract sections in `docs/API.md`: §1 (`/ai/status`), §4, §5 (`summarize`), §6

### M6: Document processing & QA

* `backend/app/services/{storage.py, text_extraction.py}`, with new tests `test_storage.py` and
  `test_text_extraction.py`
* `backend/scripts/make_demo_documents.py` (moved from the §11 Database row; M4 agrees at kick-off)
* Docs: `docs/ANNEX_A_DRAFT.md` and `docs/TEAM_TASKS.md` from 30 Nov onwards, plus new `docs/TESTING.md` (if
  there is no M9) and `docs/VALIDATION_LOG.md` (if there is no M10)
* End-to-end browser checks (`PROJECT_STATUS.md` row 22) when there is no M9

### M7 *(optional)*: Frontend care & professional

* **Pages (§9.1):**

  | Page file | Route(s) |
  |---|---|
  | `patient/CarePage.tsx` | `/patient/care` |
  | `patient/SharingPage.tsx` | `/patient/sharing` |
  | `shared/GranteeDashboardPage.tsx` | `/doctor`, `/caregiver` |
  | `shared/SharedPatientPage.tsx` | `/shared/patients/:patientId` |
  | `shared/SharedDocumentPage.tsx` | `/shared/documents/:documentId` |
  | `admin/**` | `/admin`, `/admin/users`, `/admin/centers`, `/admin/audit` |

* **Components, API hooks and translations:**
  * `src/components/{care, sharing, shared, admin}/**`
  * `src/services/api/{care, sharing, shared, admin, audit}.ts`
  * `src/i18n/locales/*/{care, sharing, shared, admin}.json`

### M8 *(optional)*: Mapping & directory content

* Owns `src/components/directory/**` (taken out of M2's list): the list, the filters and the Leaflet map. The map
  uses OpenStreetMap tiles, plots only coordinates stored in the directory, and labels demo or approximate
  positions.
* Prepares the **synthetic directory dataset** as a reviewed proposal for M4, who owns `seed_data.py`.
* Leads the directory check with a healthcare worker (V3 in §7).

### M9 *(optional)*: Testing

* As §11 says, testing is review-first: M9 owns no source files, and fixes go to each file's owner.
* Owns `docs/TESTING.md` and the end-to-end checklist and results.

### M10 *(optional)*: Pitch, demo & user validation

* New files: `docs/DEMO_SCRIPT.md`, `docs/ANNEX_B_DRAFT.md`, `docs/VALIDATION_LOG.md`.
* The pitch deck (kept outside the repo, with a link in the README) and the demo video.

## 3. Deliverables per member

Each box below is a checklist item with its due time. "Done" means the definition of done in §6 is met.

**M1: Lead & integration**

- [ ] **Contract code compiles by Mon 30 Nov 12:00:**
  - [ ] `get_settings()`.
  - [ ] JWT HS256 and bcrypt (cost 12).
  - [ ] `AppError` and the error envelope (ARCHITECTURE §8).
  - [ ] The taxonomy: specialty codes and the 24 governorates.
  - [ ] `utcnow()` and the `UTCDateTime` column type.
  - [ ] All models and all schemas, matching `docs/API.md`.
  - [ ] `get_current_user`, `require_roles` and the router.
- [ ] `conftest.py` and `factories.py`: SQLite in-memory, plus one factory per role. **Mon 18:00.**
- [ ] `access.py`: a grant is active when it is not revoked and not expired, and the check runs on every request.
  `audit.py`: `record(...)`, never with medical content in `details`. **Tue 1 Dec 12:00.**
- [ ] `directory_service.py`:
  - [ ] A deterministic search.
  - [ ] `match_reasons` built only from stored fields.
  - [ ] Nearby results when nothing matches in the requested place.
  - [ ] `null` shown as "unknown", never as "no".
  **Due Tue 18:00.**
- [ ] Integration builds on **Tue 18:00** and **Wed 20:00**. Contract change requests are processed twice a day,
  at 13:00 and 19:00.
- [ ] `docker-compose.yml`, `.env.example`, a `README.md` tested on a clean clone, and a final honest pass on
  `PROJECT_STATUS.md`. **Fri 14:00.**
- [ ] Submissions: Annex A (**Wed 11:30**) and the technical submission (**Fri 21:00**).

**M2: Frontend & UI/UX**

- [ ] **Foundation, Mon 22:00:**
  - [ ] Design tokens (ARCHITECTURE §9.2).
  - [ ] Layout: a sidebar on desktop; a top bar plus a bottom navigation of at most 5 items on mobile.
  - [ ] UI kit, including the provenance badges: patient = teal, document = blue, clinician = green, AI = violet
    "IA", synthetic data = an amber dashed "Données fictives" badge.
  - [ ] A confirm dialog for destructive actions.
  - [ ] The safety notice with the **190 SAMU** number on every signed-in screen.
  - [ ] `http.ts`: JWT header, error envelope, logout on 401.
  - [ ] `types/api.ts` mirroring `docs/API.md`.
  - [ ] French translations for `common` and `auth`.
  - [ ] An installable PWA that does **not** cache API responses.
  - [ ] Pages: login, register, landing, profile, 404.
- [ ] **Patient pages, Tue–Wed:**
  - [ ] Dashboard.
  - [ ] Navigator: free-text (AI) query and the structured fallback form, the extracted criteria, the
    missing-information questions, the notices, the match reasons and the nearby results.
  - [ ] Directory: filters, list and map (with M8).
  - [ ] Documents: upload, extraction status, an honest "OCR unavailable" message, manual text, and the summary
    with its quotes and grounding counts.
  - [ ] Preparations: inputs, generation, origin badges, editing, "ready".
- [ ] Every asynchronous view has loading, empty and error states. WCAG AA contrast, 44 px touch targets, all
  French strings complete.
- [ ] Vitest tests: login; the navigator, including an AI error that leads to the structured search; upload;
  editing a preparation.
- [ ] Drives the demo (§8).

**M3: Backend**

- [ ] **Auth and users, Mon 22:00:** register, login, logout, `me`, login throttling (429), password change,
  account deletion.
- [ ] **Directory read API, Mon 22:00:** filters; specialties and governorates readable without login.
- [ ] **Documents API, Tue 16:00:**
  - [ ] Multipart upload checked by magic bytes and size, with a SHA-256 hash.
  - [ ] Encrypted storage through M6's `storage.py`.
  - [ ] List, detail, update and delete.
  - [ ] Download with an inline or attachment disposition.
  - [ ] An ownership miss returns 404.
- [ ] **Care continuity, Tue 22:00:**
  - [ ] Consultations.
  - [ ] Care plans: clinician-written items are read-only for patients (`403 clinician_item_readonly`).
  - [ ] Appointments, labelled `patient_recorded` or `simulated_demo`, never booked for real.
  - [ ] Reminders and the timeline.
- [ ] **Admin API, Wed 18:00:**
  - [ ] Users and doctor verification.
  - [ ] Centres and services: create, update and verification.
  - [ ] The audit list and the statistics.
  - [ ] **Admins never receive medical content.**

**M4: Database & security**

- [ ] **Migrations, Mon 22:00:** a first migration generated from the models, running up and down on SQLite and on
  the embedded PostgreSQL, covered by `test_migrations.py`.
- [ ] **Seed data, Mon 22:00:**
  - [ ] Demo accounts for every role, with the password taken from `DEMO_PASSWORD`.
  - [ ] Synthetic centres (`synthetic_demo`, labelled "Données fictives", with `source` filled in).
  - [ ] Some services with `availability_verified_at` set, so the "verified" badge can be shown on fictional data.
  - [ ] Some attributes left `null` (unknown).
  - [ ] Synthetic consultations and care plans.
- [ ] **Sharing grants API, Tue 18:00:**
  - [ ] Create, update and revoke.
  - [ ] At most one active grant per patient–grantee pair.
  - [ ] Only verified doctors can receive grants.
  - [ ] `can_add_careplan` is allowed for doctors only.
- [ ] **Shared endpoints and audit API, Wed 12:00:** every read and every refusal is audited; `/audit/mine` works.
- [ ] **Authorization test matrix, Wed 18:00.** Each case must be refused:
  - [ ] Patient A reading patient B's data (404).
  - [ ] A doctor with no grant.
  - [ ] A revoked grant; an expired grant.
  - [ ] Download when `can_download` is false (403 `download_not_permitted`).
  - [ ] Follow-up data when `share_followup` is false (403).
  - [ ] Writing a care plan when `can_add_careplan` is false (403).
  - [ ] A caregiver trying to write.
  - [ ] An admin trying to read medical content.
- [ ] Security review notes, `docs/SECURITY.md` and `docs/DATABASE.md`. **Thu 18:00.**

**M5: AI/ML**

- [ ] **Ollama client, Mon 22:00:**
  - [ ] Calls `/api/chat` with `stream: false` and `format` set to the JSON schema.
  - [ ] Temperature 0, a fixed seed, `keep_alive`, a timeout.
  - [ ] One generation at a time (semaphore) and one shared HTTP client.
  - [ ] `/ai/status`.
  - [ ] A fake transport for tests.
- [ ] **Navigator, Tue 18:00:**
  - [ ] Prompt v1 with an enum of specialty codes.
  - [ ] Locations resolved against the 24 governorates and the directory's cities.
  - [ ] `missing_information` when something is unclear.
  - [ ] A request that only describes symptoms → **no specialty mapping**, plus the first-line notice.
  - [ ] Alarm phrases → the **fixed** emergency notice is shown prominently. It is not an assessment.
  - [ ] Out-of-scope requests → the `out_of_scope` status.
  - [ ] AI errors → 503, 504 or 502, plus the structured search path.
  - [ ] `ai_interactions` logged without the raw medical text.
- [ ] **Document summary, Tue 22:00:**
  - [ ] Key points with verbatim quotes, checked by the grounding validator.
  - [ ] A count of rejected items, the limitations and the disclaimer.
- [ ] **Consultation preparation, Wed 18:00:**
  - [ ] References R, S1…, Q1…, I1…, D&lt;id&gt; and C&lt;id&gt;, with origins that match the references.
  - [ ] Grounded quotes for items that come from documents.
  - [ ] A forbidden-content filter.
  - [ ] `ai_draft` kept separate from `content`.
- [ ] **Tests and evaluation, Thu 18:00:**
  - [ ] Fake-transport tests for every validator.
  - [ ] `-m ollama` runs on the real model, with their results recorded honestly.
  - [ ] `eval_ai.py` on a synthetic set: symptom-only queries, alarm phrases, out-of-scope requests, misspellings,
    and synthetic documents.
  - [ ] A results table in `docs/AI_DOCUMENTATION.md`.
- [ ] **Review packet for the clinician review (V2, §7), Tue 1 Dec 12:00.**

**M6: Document processing & QA**

- [ ] **`storage.py`, Mon 22:00:** Fernet encryption at rest; random stored names under `STORAGE_DIR`; never
  served by a static route.
- [ ] **`text_extraction.py`, Mon 22:00:** PyMuPDF text layer; Tesseract OCR when it is installed, otherwise
  `ocr_status = unavailable`; a manual-text path. Both files have tests.
- [ ] **`make_demo_documents.py`, Tue 12:00:**
  - [ ] Synthetic PDFs and images, clearly marked "Document fictif — données de démonstration".
  - [ ] No real names or institutions.
  - [ ] One scan-like image, to show the "OCR unavailable" path honestly.
- [ ] **QA:**
  - [ ] Test plan.
  - [ ] End-to-end smoke tests: #1 on Tue at 20:00, #2 on Wed at 21:00.
  - [ ] A full pass at three screen widths on Thu.
  - [ ] Bug list kept as GitHub issues.
- [ ] **Docs:** keep `ANNEX_A_DRAFT.md` up to date until submission, plus `TESTING.md` and `VALIDATION_LOG.md`, and
  Annex B and the demo script when there is no M10.

**M7–M10 (optional)**

- [ ] **M7:**
  - [ ] Care page, **Wed 12:00**: timeline, clinician items read-only, appointments marked "not a real booking",
    reminders.
  - [ ] Sharing page, **Wed 18:00**: search among verified doctors only, expiry date, revoke behind a confirm
    dialog, access log.
  - [ ] Grantee pages, **Wed 22:00**: dashboard, shared patient, shared document, care-plan authoring only when
    the grant permits it.
  - [ ] Admin pages, **Thu 12:00**: statistics with Recharts, users, doctor verification, centres, audit.
  - [ ] The wording "shared information is not monitored in real time — emergency 190" on the sharing and
    grantee views. M5 and the V2 reviewer confirm the wording.
- [ ] **M8:**
  - [ ] Directory dataset proposal, **Mon 22:00**: several governorates, interior ones included; every entry
    "Données fictives"; unknown values left `null`; approximate coordinates flagged.
  - [ ] Map component, **Tue 18:00**.
  - [ ] V3 conversation with a healthcare worker, **Wed**.
- [ ] **M9:**
  - [ ] An end-to-end checklist for each demo flow.
  - [ ] Runs at 1440, 768 and 390 px widths, watching for console and network errors.
  - [ ] A regression run before each integration build.
  - [ ] Only actual results go into `TESTING.md`.
- [ ] **M10:**
  - [ ] Recruit and hold the V1 conversations (Mon–Tue) and keep the validation log.
  - [ ] Demo storyline on **Wed**, demo script on **Thu**.
  - [ ] Deck v1 by **Thu 22:00**, video by **Fri 17:00**, Annex B by **Fri 18:00**.

## 4. Dependencies: what blocks what

| Item | Blocked until | Provider → consumer | Needed by |
|---|---|---|---|
| Every backend endpoint | The contract code exists: core, models, schemas, deps | M1 → M3, M4, M5 | **Mon 30 Nov 12:00** |
| Migrations | The models | M1 → M4 | Mon 14:00 |
| Seed and demo accounts | Migrations, taxonomy, password hashing | M4 (with M1, M3; M8 for the directory content) | Mon 22:00 |
| Any frontend API call | `types/api.ts` and `http.ts` | M2 → M2, M7, M8 | Mon 22:00 |
| Login screens | The `/auth/*` endpoints | M3 → M2 | Mon 22:00 |
| Structured search (fallback) | `directory_service.search` | M1 → M5 | Tue 12:00 |
| AI Care Navigator | Directory search + taxonomy + Ollama client | M1 + M5 | Tue 18:00 |
| Documents API | `storage.py` + `text_extraction.py` | M6 → M3 | Tue 12:00 |
| Grounded summaries | Documents API + extracted text | M3, M6 → M5 | Tue 16:00 |
| Consultation preparation | Documents + consultations APIs | M3 → M5 | Wed 12:00 |
| Shared access (doctor and caregiver) | `access.py` + `audit.py` | M1 → M4 | Tue 12:00 |
| Doctors writing care plans | `care_service` + the `can_add_careplan` check | M3 + M4 | Wed 18:00 |
| Care, sharing, grantee and admin UI | The care, sharing, shared and admin endpoints | M3, M4 → M7 | Wed |
| Map | Directory API + seeded coordinates | M3, M4/M8 → M8/M2 | Tue |
| Clinician review (V2) | Review packet: rules, notice texts, preparation template, synthetic summary | M5 + coordinator | Tue 1 Dec |
| Annex A final text | Team name and members + any genuine validation findings | Humans → M6/M1 | **Wed 10:00** |
| Demo script and video | Seed data + features at least "Implemented" | Everyone → M10 | Thu 18:00 / Fri 17:00 |

```mermaid
flowchart LR
  C["M1 contract code<br/>core, models, schemas, deps<br/>Mon 12:00"] --> MIG["M4 migrations"]
  C --> AUTH["M3 auth + users"]
  C --> AIC["M5 Ollama client + prompts"]
  C --> FT["M2 types + http client"]
  MIG --> SEED["M4 seed + demo accounts<br/>M8 directory data, M6 demo documents"]
  C --> ACC["M1 access, audit,<br/>directory search"]
  ACC --> SH["M4 sharing, shared, audit API"]
  ACC --> NAV["M5 navigator + structured fallback"]
  AIC --> NAV
  EXT["M6 storage + text extraction"] --> DOC["M3 documents API"]
  DOC --> SUM["M5 grounded summaries"]
  DOC --> PREP["M5 consultation preparation"]
  CARE["M3 consultations, care, timeline"] --> PREP
  FT --> UI2["M2 patient pages + M8 map"]
  NAV --> UI2
  SUM --> UI2
  PREP --> UI2
  FT --> UI7["M7 care, sharing, grantee, admin UI"]
  SH --> UI7
  CARE --> UI7
  SEED --> DEMO["M10 demo script + video"]
  UI2 --> DEMO
  UI7 --> DEMO
```

**Critical path:** contract code → access, audit and directory search → navigator and sharing → integration
build #1 (Tue 18:00) → feature freeze (Thu 18:00) → demo video (Fri 17:00). If the contract freeze slips, every
other date slips with it. M1 should therefore spend Monday morning **only** on the contract code.

## 5. Schedule: Sun 29 Nov → Fri 4 Dec 22:00 (UTC+1)

### 5.1 Checkpoints

| ID | When | Checkpoint | Owner | Exit criteria |
|---|---|---|---|---|
| C0 | Sun 29 Nov, evening (if missed, **Mon 09:00**) | Kick-off | M1 | Names and roles filled in §1. Everyone can run `pytest` and `npm run dev`. Ollama and the model are pulled on the AI machine and the demo machine. |
| C1 | **Mon 30 Nov 12:00** | Contract freeze | M1 | Models, schemas, core and deps import cleanly; `pytest` collects tests; `docs/API.md` still matches. |
| C2 | Mon 30 Nov 22:00 | Foundations | M3, M4, M2 | `alembic upgrade head` works on SQLite and PostgreSQL; the seed creates demo accounts; login works from the UI. |
| C3 | Tue 1 Dec 18:00 | Integration build #1 | M1 | Vertical slices work end to end: the navigator (AI and structured), and upload → extract → summarise. |
| C4 | Tue 1 Dec 21:00 | Annex A content freeze | M6 + M1 | Genuine V1 findings, if any, added with their counts; every statement tagged. |
| C5 | **Wed 2 Dec 11:30** | Annex A submitted (deadline 12:00) | M1 (backup: M10) | Confirmation screenshot saved; the submitted text matches `docs/ANNEX_A_DRAFT.md`. |
| C6 | Wed 2 Dec 20:00 | Integration build #2 | M1 | Preparation, sharing + doctor access, care timeline and admin all work. |
| C7 | **Thu 3 Dec 18:00** | Feature freeze | M1 | Every `PROJECT_STATUS.md` row is honest. After this, only fixes, tests and docs. |
| C8 | Thu 3 Dec 22:00 | Pitch rehearsal #1 | M10 | Deck v1, demo script v1, list of likely questions. |
| C9 | **Fri 4 Dec 14:00** | Code freeze | M1 | All suites pass; the README was tested on a clean clone; no secrets or real data in git. |
| C10 | Fri 4 Dec 17:00 | Demo video final | M10 + M2 | 4–5 minutes, synthetic data only, no faked AI output. |
| C11 | **Fri 4 Dec 21:00** | Internal submission deadline (official: 22:00) | M1 | Deck, repo, architecture doc, video and Annex B submitted. |

**If the pitch is scheduled on Fri 4 Dec,** move C9 (code freeze) to Thu 22:00 and C10 (video) to Fri 10:00.

### 5.2 Day by day

| Member | Sun 29 (evening) | Mon 30 | Tue 1 | Wed 2 | Thu 3 | Fri 4 (until 22:00) |
|---|---|---|---|---|---|---|
| **M1** | Kick-off; start the contract code | **Contract freeze 12:00**; `conftest.py`, `factories.py`; `access.py` and `audit.py` drafts | Directory search + match reasons; **integration build #1 at 18:00** | **Submit Annex A at 11:30**; **integration build #2 at 20:00** | **Feature freeze 18:00**; align `ARCHITECTURE.md` and `API.md`; README | **Code freeze 14:00**; clean-clone check; **submit by 21:00** |
| **M2** | Environment set-up; design tokens | Foundation: shell, UI kit, auth pages, `http.ts`, types, i18n, PWA | Navigator + directory pages; documents pages | Preparation editor, dashboard; Vitest key flows | Responsive and accessibility pass; fixes; rehearse the demo flow | Drive the video recording; fixes only |
| **M3** | Environment; read API.md §2, §3, §5, §7, §11 | Auth, users, directory read + tests | Documents, consultations, care, timeline + tests | Admin API + statistics; fixes | Fixes; fill test gaps | Fixes only |
| **M4** | Environment; embedded PostgreSQL | Migrations + `test_migrations.py`; seed v0 | Sharing and shared API + `test_shared_access.py`; audit API | Final seed; authorization matrix; security review | `SECURITY.md`, `DATABASE.md`; matrix re-run; compose check with M1 | Repository hygiene check |
| **M5** | Ollama + model on the AI and demo machines | AI client; navigator prompt v1 + validators (fake-transport tests) | Navigator end to end; grounded summaries; **V2 review packet at 12:00** | Preparation; `-m ollama` runs | `eval_ai.py` results; `AI_DOCUMENTATION.md` | Warm up the model on the demo laptop; prepare Q&A |
| **M6** | Read the Annex A draft; validation plan | `storage.py` + `text_extraction.py` + tests | Demo documents; E2E smoke #1; Annex A v1 | Annex A proofread 09:00–10:00; E2E #2; `TESTING.md` | Full E2E pass; Annex B draft (if no M10); validation log | Final checks |
| M7 | Environment | Care and sharing components against the types | Care page, sharing page | Grantee pages; admin pages | Fixes; accessibility | Fixes only |
| M8 | Environment; Leaflet set-up | Directory dataset for M4; map component | Directory page map + list, with M2 | V3 with a healthcare worker | Fixes | Back-up demo-laptop operator |
| M9 | Environment | Test plan; review of the authorization tests | E2E smoke #1 | E2E #2 | Full regression at 3 widths | Final regression |
| M10 | Recruit V1 participants | V1 conversations; validation log | V1 synthesis for Annex A (by 20:00) | Demo storyline; deck outline | Deck v1, demo script, rehearsal at 22:00 | Video 15:00–17:00; submit by 21:00 |

### 5.3 Daily rhythm

* **09:30**: 15-minute stand-up. Each person says what they did, what they will do next and what blocks them.
* **13:00 and 19:00**: M1 processes contract change requests in one batch.
* **18:00**: integration point; merge to `main` only through reviewed PRs.
* **22:00**: everyone updates their `PROJECT_STATUS.md` rows with evidence (the commands they ran and the date).

## 6. Definition of done

A feature or PR is **done** only when all of the following are true.

1. **Ownership:** it changes only files you own. Any contract change went through a request in `PROJECT_STATUS.md`.
2. **Tests actually ran.** Paste the exact commands and the result summary into the PR.
   * Backend: `pytest` covers each endpoint for the happy path, an authorization failure and a validation failure.
   * Backend lint: `ruff check` and `ruff format` are clean.
   * AI: fake-transport tests, plus `-m ollama` runs where the model is available. If the model was not
     available, say "not run".
   * Frontend: `npm run typecheck`, `npm test` (Vitest + Testing Library for the key flow) and `npm run build`.
3. **UI quality:**
   * Every async view has loading, empty and error states.
   * French strings go through i18next.
   * Provenance badges and the 190 SAMU safety notice are present.
   * WCAG AA contrast and 44 px targets; checked at phone width.
   * No placeholder buttons.
4. **The safety rules are respected.** These are the 8 non-negotiable rules from `CLAUDE.md`, ticked in the PR:
   - [ ] No diagnosis, no triage or urgency decision, no prescribing, no dose or treatment change.
   - [ ] Nothing invented: no providers, availability, sources, studies or validation.
   - [ ] AI output is traceable: closed vocabularies, JSON schema, Pydantic, deterministic validators.
   - [ ] When the AI fails, the user gets an explicit error and a non-AI path, never fake results.
   - [ ] Synthetic data only.
   - [ ] The origin of information is visible: patient, document, clinician or AI.
   - [ ] The safety notice is shown on signed-in screens.
   - [ ] The status is reported honestly.
5. **Security:**
   * Authorization is checked on the server.
   * An ownership miss returns 404.
   * Grantee reads and denials are audited.
   * No medical content appears in logs or in audit `details`.
6. **Docs:**
   * Module docs are updated.
   * `docs/API.md` is updated (by M1) if a data shape changed.
   * **Your `PROJECT_STATUS.md` row** shows a status (Tested / Implemented / Partial / Simulated / Not
     implemented) and its evidence.
7. **Review:** at least one reviewer approved the PR (two for sensitive areas, see §9), and `main` still passes
   its tests after the merge.

## 7. Medical-verification workstream

The organisers require that "domain feedback must be genuine". This workstream gets real feedback and records
it truthfully. It mirrors the planned validation actions V1–V6 listed in `docs/ANNEX_A_DRAFT.md`.

### Who does what

| Role | Who | Responsibility |
|---|---|---|
| Validation coordinator | **M10** (otherwise M6) | Finds the contacts, collects consent, owns `docs/VALIDATION_LOG.md`, feeds Annex A and Annex B. |
| AI safety owner | **M5** | Prepares the review packet and applies changes to prompts, validators and notices through PRs that cite the log ID. |
| Directory reviewer | **M8** (otherwise M4) | Runs V3, the check of the directory data model with a healthcare worker. |
| Approver | **M1** | Approves every change to safety texts or to the contract. |

### Whom to contact (real people only)

* 1–2 **physicians**, ideally in general or family medicine. Someone who has worked in a CSB or a regional
  hospital is best.
* 1–2 **senior medical students or interns/residents**, through team members' networks and Symbio INSAT. Also
  **ask the organisers whether a medical mentor can review the safety rules.**
* 1 **healthcare worker**: a CSB nurse, a regional-hospital staff member or a pharmacist (V3, V4).
* 5–10 **patients or relatives from interior regions** (V1). Ask process questions only; record no medical
  details.

### What we ask clinicians to review

The packet is at most 2 pages, plus a 5-minute demo on synthetic data.

1. The navigation rules:
   * a closed vocabulary of specialties;
   * **no mapping from symptoms to a specialty**;
   * the generic first-line message;
   * how unresolved locations and out-of-scope requests are handled.
2. The exact French wording of the safety notices, the emergency notice (190 SAMU) and the list of alarm phrases.
3. The consultation-preparation template (reason, symptoms with dates, questions, information to share, gaps) and
   the origin tags.
4. An AI summary of a **synthetic** document, with its quotes and its grounding counts.
5. The directory fields: centre type, services, consultation days, availability info with its verification date,
   CNAM convention, accessibility, transport, documents to bring.
6. The care-plan items and the sharing permissions (what a doctor and a caregiver can see or do by default).

Questions to ask them:

* "Could any of this be read as a diagnosis, a triage decision or a reassurance?"
* "Is the first-line message correct for Tunisian care pathways?"
* "What do you need from a patient before a follow-up consultation?"
* "What would make you distrust a summary?"
* "What should never be shared with a relative by default?"

### How we record genuine feedback (`docs/VALIDATION_LOG.md`)

| Log ID | Date | Who: role and setting. A name only if the person agrees in writing. | Channel | What we showed | Feedback: verbatim (with permission) or a paraphrase marked as such | Decision / change | PR | Status |
|---|---|---|---|---|---|---|---|---|

Rules for the log:

* **Record only what was actually said.** Never strengthen a paraphrase, and never merge two people into one.
* Write "reviewed informally by a [role] on [date]". **Never** write "validated by" or "clinically validated".
* Notes stay anonymised. Raw notes that contain personal data are **not committed**.
* No recordings without consent. No patient health data is collected in V1.
* Ask permission before naming anyone, or quoting anyone, in the pitch or in an annex.
* **If no clinician has been reached by Thu 3 Dec 18:00,** the pitch and Annex B say "not yet reviewed by a
  clinician", and we show the review packet as the planned validation.

## 8. Demo-day roles

| Role | Who | Backup | Prepares |
|---|---|---|---|
| Demo driver (hands on the keyboard) | **M2** | M7 | Seeded demo accounts, the click path, browser zoom, tabs opened in advance |
| Narrator / pitch lead | **M10** (otherwise M1) | M1 | The 4–5 min script and its timing |
| **Medical-safety questions** | **M5** + validation coordinator | M1 | The 8 safety rules and the validators; what clinicians actually said (from the log); what is not validated yet |
| Technical questions: architecture and integration | **M1** | M3 | ARCHITECTURE diagrams and the data flows |
| Technical questions: backend, security, data protection | **M3** + **M4** | M1 | The authorization matrix, encryption at rest, the audit log; Law 2004-63 and the telemedicine texts, with **no compliance claims** |
| Technical questions: AI | **M5** | M1 | Prompts, JSON schema, grounding, evaluation results, why the model runs locally |
| Operations: demo laptop | **M8 / M9** | M6 | Ollama running and the model loaded 10 minutes before; `GET /api/ai/status` OK; fresh seed; back-up video stored offline; charger; HDMI adapter |
| Timekeeper | M9 / M6 | none | Signal one minute before the end |

Demo rules:

* Synthetic data only.
* If Ollama fails live, show the explicit error and the structured search: that fallback **is** a safety
  feature. Never fake an AI result.
* Never claim clinical validation, legal certification or tests that did not run.

## 9. Git conventions

* **Branches.** The default branch is `main`. Once the GitHub repository exists, nobody pushes to `main`
  directly; changes arrive through PRs.
  * The local repo is currently on `master` with no commits. M1 decides at the first commit whether to rename it
    to `main`.
  * Per `CLAUDE.md`, only the repo owner creates the GitHub repository and the remote, with explicit
    authorisation.
* **Feature branches:** `feat/<scope>-<topic>`, `fix/<scope>-<topic>`, `docs/<topic>`, `test/<topic>`,
  `chore/<topic>`. Scopes: `api`, `ai`, `db`, `records`, `sharing`, `ui`, `map`, `infra`, `docs`.
* **Conventional commits:** `type(scope): imperative summary` (72 characters or fewer), for example
  `feat(api): add grant revocation endpoint`, `fix(ui): show unknown accessibility as "non disponible"`,
  `test(ai): reject ungrounded summary quotes`, `docs: update annex A sources`. Keep commits small and
  meaningful. **No AI attribution trailers** in commits or PRs.
* **Pull requests:**
  * One feature per PR.
  * The description says what and why, which `PROJECT_STATUS.md` row changes and to what status, the exact test
    commands with their results, phone-width screenshots for UI changes, the safety checklist from §6, and a link
    to any contract change request.
  * **Reviews:**
    * at least 1 reviewer for any PR;
    * contract files need **M1**;
    * AI prompts, validators and safety texts need **M5 plus one other member**;
    * access, sharing and audit code need **M4 + M1**.
  * There is no CI yet, so the reviewer re-runs the relevant tests locally.
  * Rebase on `main` before merging. Never force-push a shared branch.
* **Never commit:**
  * `.env` or `.env.*` (except `.env.example`), `backend/storage/`, `.tools/`, databases (`*.db`, `*.sqlite`);
  * uploaded documents, real patient data, interview notes with personal data, secrets or tokens.
  * Check `git status` and the diff before every commit. `.gitignore` already covers most of these.
* **Shared dev machine:** the repo-local git identity is already configured. Never change it.
* **Tag** the submitted commit (for example `v1.0-hacknheal`). M1 does this on Fri 4 Dec.

## 10. Risks and fallbacks

| Risk | Fallback |
|---|---|
| Ollama is slow or down on the demo laptop | Keep the model warm (`keep_alive`) and run `eval_ai.py` the day before. The structured search is always available. The pre-recorded video is the back-up. Never fake an AI result. |
| No clinician reached in time | Say so plainly in Annex B and in the pitch, show the review packet, and keep the planned validation actions marked PLANNED. |
| A member is missing | Use the fallback ownership in §1. M1 re-assigns files and records the change in ARCHITECTURE §11. |
| The contract keeps changing | Changes go only through requests, processed in the 13:00 and 19:00 batches. M3, M4 and M5 never edit `models/` or `schemas/` themselves. |
| No Docker on the dev machine | Use `scripts/dev_postgres.py`. Test the compose file on a machine with Docker if one exists; otherwise document it as "not executed". |
| Real data leaks into the repo | Synthetic data only; check `.gitignore` and `git status` before each commit; reviewers look for real names and institutions. |
| Scope creep | After C7 (Thu 18:00) nothing new is built. Anything unfinished is marked Partial or Not implemented in `PROJECT_STATUS.md`. |

## 11. Open questions for the human team

1. **Team name** and **member names**. How many members are there (6 or more)? Who takes which ID in §1?
2. Who holds the organisers' platform account, and who submits Annex A on **Wed 2 Dec before 12:00**?
3. **Real validation contacts:** which physician or medical student, which healthcare worker, and which 5–10
   patients or relatives (V1–V4)? Do the organisers provide a medical mentor?
4. **Pitch slot:** 4 or 5 Dec? This decides where the code freeze falls (§5.1).
5. **Demo machine:** which laptop runs Ollama during the pitch, and is there a back-up laptop?
6. **GitHub:** who owns the repository? Is it private until submission? Is the default branch `main` or
   `master`?
7. **Language:** is French-first enough for the target users, or should Arabic come earlier (assumption A11 in
   Annex A)?
8. **Demo example condition** (assumption A12): which chronic follow-up example to use? Choose it with a
   clinician.
9. **Deck tool and format,** and who records and edits the 4–5 min video?
