# PROJECT_STATUS — WASSEL CARE

Honest, evidence-based status. Legend:
**Tested** = implemented and covered by tests that were actually run (command + date in Evidence) ·
**Implemented** = works when run manually, not (fully) covered by tests · **Partial** = some acceptance criteria missing ·
**Simulated** = works on synthetic/demo data or fakes only, clearly labelled in the UI · **Not implemented**.

_Last updated: 2026-12-02. Statuses below were checked against the 2 Dec runs: backend `pytest -m "not ollama"`
**264 passed / 1 skipped** on the final commit `89d1c95` (re-run by Docs; earlier runs reported 263, before the
B1 regression test was added), `-m ollama` 7/7, frontend typecheck + 58 tests + build OK, browser replays 11/11 + 7/7, security audit, and
git history up to `89d1c95`._

## Feature matrix

| # | Module / feature | Status | Evidence | Owner |
|---|---|---|---|---|
| 1 | Registration, login, JWT, roles, login throttling | Tested (API; in the browser only the login was checked) | 2026-11-30, `tests/test_auth.py` **26 passed**: register patient / doctor (→ `pending`, not an eligible grantee) / caregiver; duplicate e-mail 409 (case-insensitive); 8 validation cases (weak / short / >72-byte password, doctor without specialty, unknown specialty, `role=admin` refused, bad e-mail, short name); inactive specialty 422; login success + `last_login_at` + audit; unknown e-mail and wrong password give the same 401 body and `dummy_verify` runs; disabled account 403 only after a correct password; lockout 429 + `Retry-After` (`test_login_lockout_returns_429_with_retry_after`); success resets the e-mail counter; per-IP spraying lock; limiter window/expiry unit tests; logout 204 + audit; `/auth/me` 401 on missing/invalid token. Command: `.venv\Scripts\python -m pytest -m "not ollama" -q` (full suite 2026-11-30: 100 passed, 1 skipped). | Backend core |
| 2 | Profile management, password change, account deletion | Tested (API; not checked in a browser) | 2026-11-30, `tests/test_users.py` **15 passed**: PATCH semantics (governorate `beja` → `Béja`, de-duplicated accessibility needs, null clears optional fields, audit stores field names only); `profile_not_applicable` for doctors; 6 validation cases incl. unknown governorate; `test_password_change_invalidates_previous_tokens` (old token 401, old password refused); wrong current password 400 + denied audit; password re-confirmation throttled (429); `test_patient_account_deletion_removes_data_and_files` (documents, preparations, grants, encrypted file removed; AI logs anonymised; audit entry kept with `resource_id`); caregiver deletion removes grants to them; doctor/admin 403. | Backend core |
| 3 | Healthcare directory read API + filters | Tested | 2026-11-30, `tests/test_directory.py` **11 passed**: 401 without token; filters specialty, governorate (accent-insensitive `beja`/`BÉJA`), cnam, language, q, city, centre/service type, wheelchair, public transport, telemedicine, verification; blank parameters ignored; pagination and limit/offset bounds; rejected / inactive centres and inactive services hidden (list, detail 404 `center_not_found`, `verification=rejected` → empty page); unknown governorate / specialty / language / type → 422; public specialties (active, sorted by French name) and 24 governorates without token. | Backend core / Lead |
| 4 | Directory administration (CRUD, verification, deactivation) | Tested | 2026-11-30, `tests/test_admin.py` **28 passed** (shared with rows 14–15): 401 + 403 (patient, doctor, caregiver) on all 13 admin endpoints; admin list shows rejected centres and inactive services (+ inactive centres with `include_inactive`) while `/directory` hides them; centre create / PUT (full replacement) / soft DELETE with audit; 5 validation cases; centre verification (`verified_at`/`verified_by_id`, note, source kept when absent; rejected → hidden publicly); service create / PUT / soft DELETE with `availability_verified_at` set and cleared; doctor verification makes a pending doctor an eligible grantee and rejection removes it; account (de)activation (`cannot_modify_self`, token revoked, login 403). | Backend core |
| 5 | AI Care Navigator (criteria extraction → DB search → match reasons) | Tested | 2026-12-01 — fake Ollama: `pytest tests/test_ai_navigator.py tests/test_ai_client.py tests/test_ai_validators.py` (65 passed: FR/EN brief example, no match, missing/unknown place, symptom-only + alarm, out-of-scope dose, hallucinated specialty, injection, 503/504/502, model missing, no raw query in logs). Real llama3.1:8b: `pytest -m ollama` 7/7 passed. `scripts/eval_ai.py`: 26/28 labelled FR/EN/Derja requests fully correct (93 %; 2 typo misses, safe), 6/6 symptom/alarm/injection with no specialty inferred, 4/4 out-of-scope refused, median 4.2 s / p95 5.5 s (docs/AI_DOCUMENTATION.md §10) | AI |
| 6 | Structured (non-AI) search fallback | Tested | 2026-12-01 — same endpoint with `criteria`, no model call, same builder/notices: `test_structured_search_works_while_ai_is_down` (Ollama down → AI mode 503, structured 200); full suite `pytest -m "not ollama"` 221 passed, 1 skipped (PostgreSQL-only migration test) | AI / Lead |
| 7 | Document upload, validation, encryption at rest, download | Tested (API; browser upload checked; opening or downloading files in the browser not checked) | 2026-11-30, `tests/test_documents.py` **17 passed**: `test_pdf_upload_extracts_text_encrypts_and_downloads` (sha256, sanitised name `../../Résultat analyse.exe` → `Résultat analyse.pdf`, bytes on disk ≠ plaintext and contain neither `%PDF` nor the text, download = original bytes, RFC 6266 `filename*`, inline/attachment, audit upload + download); `test_type_is_detected_from_magic_bytes` (MZ executable named `.pdf` → 415; real PDF declared `image/jpeg` stored as PDF); `test_oversized_upload_is_refused` (chunked read → 413 `file_too_large`; declared Content-Length refused before parsing and before authentication); `test_invalid_files_are_refused` ×3 (corrupt PDF, empty file, corrupt PNG → 422 `invalid_file`); `test_password_protected_pdf_is_refused`; `test_upload_roles_and_form_validation` (doctor/admin/caregiver 403, no token 401, 422, foreign `consultation_id` 404); `test_documents_are_private_to_their_owner` (404 on GET/PATCH/DELETE/file/extract-text); `test_list_filters_and_order`; `test_patch_text_marks_manual_and_clears_summary`; `test_delete_removes_file_and_grant_links`; `test_filename_sanitising_and_content_disposition`. No antivirus scan. | Backend records |
| 8 | Text extraction (PDF text layer) / OCR (Tesseract, optional) | Tested (text layer); OCR not verified with a real Tesseract | 2026-11-30: PDF text layer via PyMuPDF tested on generated PDFs (`test_pdf_upload_…`, `test_extract_text_reruns_without_wiping_manual_text`); PNG → `ocr_status = unavailable` (`test_png_upload_reports_ocr_unavailable`, Tesseract not installed here); manual text wins (`test_manual_text_wins_over_extraction`); `test_extract_text_never_raises_and_maps_statuses` checks garbage → `failed`, scanned PDF → `unavailable`, and with a **fake** OCR function `done` / `no_text_found` / `failed`, plus the page cap (`truncated`). Caps: 100 text pages, 10 OCR pages, 200 000 characters. The real pytesseract → Tesseract call has never run on this machine. | Backend records |
| 9 | Grounded AI document summary | Tested | 2026-12-01 — `tests/test_ai_summary.py` (5 passed: fabricated quote dropped and counted, injected document → no diagnosis, truncation note, 409/404/403, 503 writes nothing) + validator unit tests; real model: `test_real_summary_is_grounded`, `test_real_injection_in_document_produces_no_diagnosis` passed; eval: 4 synthetic documents, 22/22 quotes verbatim, 0 violations after validation, median 27.5 s / p95 38.6 s. **2026-12-02 (commit `a500835`)**: browser QA bug B1 fixed. The real model had judged an HbA1c value in the narrative. Now a key point may only use judgement words and numbers found in its own quote, and the narrative may use no judgement word and only numbers present in the document; otherwise it is replaced by a neutral notice. The model's free-text limitations are no longer shown. Tests: `test_summary_never_judges_or_invents_a_value`. Real-model re-run on `suivi-glycemie-fictif.pdf`: narrative removed, 2 items with unsupported values dropped, 6 quoted points kept (`docs/AI_DOCUMENTATION.md` §7) | AI |
| 10 | AI consultation preparation (origin-tagged, validated, editable) | Tested | 2026-12-01 — `tests/test_ai_preparations.py` (4 passed: unknown ref / wrong origin / dose advice rejected and counted, skipped patient question re-added verbatim, PATCH keeps origin + `edited`, ready/overwrite rules, ownership 404s, 504 writes nothing) + validator unit tests; real model: `test_real_preparation_is_validated` passed; eval: 2 cases, 15 items, 0 rejected, median 38.5 s / max 49.4 s. 2026-12-02 (commit `a500835`): bug B5 fixed. `ungrounded_gap` now has a French label, and unused sources are described without internal ids | AI |
| 11 | Consultations, care plans, appointments, reminders, timeline | Tested (API; UI status in row 20; appointments are Simulated, no booking) | 2026-11-30, `tests/test_care.py` **6 passed**: `test_consultations_crud_ownership_and_roles` (naive time = Africa/Tunis → UTC, `source=patient`, `created_by_id`, unknown centre 404, other patient 404, doctor 403, 401); `test_clinician_consultation_is_read_only_except_status`; `test_care_plan_authoring_rules` (patient items `author_role=patient`; clinician items: status only, other fields / delete → 403 `clinician_item_readonly`; foreign `consultation_id` 404); `test_appointments_are_always_patient_records` (`kind` forced to `patient_recorded`, `upcoming=true` order, foreign care plan / unknown centre 404); `test_reminders_filters_and_references` (`include_done`); `test_timeline_merges_sources_in_order_with_origins` (8 events ascending, follow-up date at 09:00 Tunis = 08:00Z, origins patient / clinician / simulated). | Backend records |
| 12 | Consent-based sharing (grants, expiry, revocation) | Tested | 2026-11-30, `tests/test_sharing.py` **6 passed**: `test_doctor_search_lists_verified_active_doctors_only` (accent-insensitive name, specialty synonym, pending/inactive doctors hidden, q < 2 → 422); `test_create_grant_by_email_with_items_flags_and_audit` (audit details = counts + flags only); `test_grantee_must_be_an_eligible_other_user` (pending / inactive doctor, patient, admin, inactive caregiver, self, unknown id / e-mail → same 404 `grantee_not_found`); `test_grant_content_rules` (foreign document / preparation 404, draft 409 `preparation_not_ready`, caregiver + `can_add_careplan` 422 `careplan_permission_doctor_only`, past expiry 422); `test_one_active_grant_per_pair_revocation_and_status_filter` (409 `grant_already_active`, revoke, 409 `grant_not_active` on revoked / expired, `?status=`); `test_update_grant_replaces_items_and_validates`. | Backend records |
| 13 | Doctor / caregiver access to shared data + care-plan authoring | Tested | 2026-11-30, `tests/test_shared_access.py` **8 passed**: `test_doctor_sees_only_listed_documents_and_reads_are_audited` (exact audit trail: views + 2 denials); `test_download_needs_can_download_and_returns_original_bytes`; `test_revocation_and_expiry_take_effect_on_the_next_request` (same token → 404); `test_unverified_doctor_is_refused_on_every_shared_endpoint` (11 calls → 403 `doctor_not_verified`, 11 denial rows; patient → 403 `forbidden_role`, audited); `test_only_ready_preparations_are_shared_without_inputs_or_ai_draft`; `test_followup_requires_share_followup`; `test_care_plan_authoring_needs_doctor_and_can_add_careplan` (`author_role=doctor`, audit with the new id; caregiver / doctor without flag 403); `test_access_history_lists_only_my_entries_newest_first`. All grant checks go through `services/access.py`. | Backend records |
| 14 | Audit log (patient view, admin view) | Tested (both views) | 2026-11-30: `/audit/mine` in `tests/test_audit.py` **2 passed** (`test_audit_mine_returns_only_my_events`: only `patient_id = me` or `actor_id = me`, newest first; pagination, 401, 422; IP address never exposed). `/admin/audit` in `test_admin_audit_log_filters` (action / actor / patient / outcome filters, pagination, newest first). Grantee reads and denials are written by `services/access.py` (lead) and wired into `/shared/*` by Backend records. Records part (2026-11-30): every `/shared/*` read and refusal produces an audit row (`test_doctor_sees_only_listed_documents_and_reads_are_audited`, `test_unverified_doctor_is_refused_on_every_shared_endpoint`); `/shared/access-history` returns only my own entries, newest first, max 200 (`test_access_history_lists_only_my_entries_newest_first`); document upload / download / update / delete and grant create / update / revoke entries are checked in `test_documents.py` and `test_sharing.py`. The `/shared/patients` list itself is not audited (per-patient views are). Full suite: `.venv\Scripts\python -m pytest -m "not ollama"` → 202 passed, 1 skipped. | Backend core / records |
| 15 | Admin dashboard statistics | Tested | 2026-11-30, `test_stats_on_a_small_fixture`: every `AdminStats` number checked (users by role, pending doctors, active centres by verification, active services, documents, active grants, AI ok / failed / average latency per kind, 7 Tunisia-local audit days with denied counts) and no document text in the response. | Backend core |
| 16 | Database migrations (Alembic) on SQLite and PostgreSQL | Tested | 2026-12-01: `migrations/versions/0001_initial_schema.py` (17 tables, autogenerated + hand-reviewed). `tests/test_migrations.py`: upgrade head → `compare_metadata` (types + server defaults) = `[]` and reflected schema (columns, PK, FK/ON DELETE, indexes, unique + CHECK constraints) identical to `create_all`, downgrade base, re-upgrade — passed on SQLite and on PostgreSQL 16.2 (embedded `scripts/dev_postgres.py`). Manual: `alembic upgrade head` / `downgrade base` / `upgrade head` on PostgreSQL with the `.env` URL → 17 tables, no diff. Full suite `pytest -m "not ollama"`: SQLite **221 passed, 1 skipped (PG-only), 7 deselected**; PostgreSQL (`TEST_DATABASE_URL` = embedded `wassel_test`) **222 passed, 7 deselected** | Database |
| 17 | Synthetic seed data + demo accounts + demo documents | Tested (data is Simulated by design) | 2026-12-01: `scripts/seed.py` + `seed_data.py`: 25 specialties, 51 fictional `synthetic_demo` centres in the 24 governorates (155 services, availability never verified), 7 demo accounts (`*.demo@example.com`), Salma's simulated story (2 consultations, 3 encrypted documents, care plans, 2 `simulated_demo` appointments, 2 reminders, patient-only `ready` preparation, active/active/revoked grants) + Hédi (1 document, 1 grant); no audit/AI rows seeded. `scripts/make_demo_documents.py` → `backend/demo_data/documents/` (3 PDFs + 1 PNG, banner on every page). `tests/test_seed.py` (10 tests: content rules, storyline incl. Gafsa nearby fallback via `directory_service.search`, encryption at rest, idempotency, refusals, bootstrap_env) passed on SQLite and PostgreSQL. CLI on PostgreSQL: run 1 created all rows, run 2 "nothing", `--reset` refused without `--yes-delete-everything`, confirmed reset deleted 4 stored files and re-seeded; PDFs got `pdf_text` from `app.services.text_extraction` | Database |
| 18 | Frontend foundation (design system, shell, auth, API layer, i18n, PWA) | Tested (shell, auth, API layer, French UI; run against the real backend in row 22). Not verified: PWA install/offline, English/Arabic UI, keyboard/screen-reader audit | 2026-12-01, `frontend/`: `npm run typecheck` exit 0 · `npm test` 5 files / 34 tests passed (`src/test/{http,RequireAuth,LoginPage,ProvenanceBadge,i18n}.test.*`) · `npm run build` exit 0 (main JS 581 kB / 185 kB gzip, PWA precache 49 entries, `sw.js` generated, no runtime caching of `/api`) · headless-Edge screenshots of `/`, `/login`, `/register` at 390×844 and 1366×900 (0 px horizontal overflow) in `e2e-artifacts/foundation/`. 2026-12-02: used against the real backend during the browser QA (row 22); suites typecheck OK, 15 files / 58 tests passed, build OK | Frontend foundation |
| 19 | Patient UI (dashboard, navigator, directory/map, documents, preparations) | Tested (UI flows) | 2026-12-01 — `npm run typecheck` OK, `npm run build` OK; Vitest `src/components/{navigator,documents,preparations}` **11 passed**: navigator AI-unavailable (503) → explicit message + structured search sent with `criteria`, safety notice rendered before the criteria, `matched: null` shown as « Information non disponible » (never « non »), first-line general-practice search; upload validation (wrong type / empty / > 10 Mo refused client-side, 415 shown); every preparation item shows its provenance badge, quote and refs, edits keep the origin, added items are patient items, organisation without AI. Real stack (PostgreSQL seed + llama3.1:8b) driven with headless Edge over CDP at 390×844 and 1366×900 (`e2e-artifacts/patient/`, `pass2/`): AI navigator search, structured search, directory list / map / detail drawer, upload dialog, grounded AI summary (8 quotes verified, 0 rejected), AI preparation generate + review; 0 console errors, 0 API errors ≥ 400, no horizontal overflow. No automated test yet for the dashboard, the directory page, document open / download / delete and the editor page flows. | Frontend patient |
| 20 | Care, sharing, doctor/caregiver and admin UI | Tested in the browser: sharing, doctor and caregiver views, admin statistics / doctor verification / audit (row 22). Implemented (unit tests only, not driven in a browser): care page, doctor care-plan authoring, admin centre CRUD, pending-doctor view | 2026-12-01: `CarePage` (timeline à venir/passé with origin badges, consultations CRUD with clinician items status-only, plan de suivi "Consigne du clinicien — Dr X" vs "Noté par moi", rendez-vous with permanent "ne réserve pas" notice + simulated badge, rappels done/undo/delete + overdue), `SharingPage` (consent explainer, grant form → summary → confirm, edit, revoke via ConfirmDialog, access log from `/audit/mine` in French), `GranteeDashboardPage` (pending/rejected doctor banner on 403 `doctor_not_verified`, patients, access history), `SharedPatientPage` (documents / ready preparations with per-item provenance / follow-up or explanation, doctor "Ajouter une consigne de suivi", 404 `no_active_grant` → explanation), `SharedDocumentPage` (metadata, extracted text, grounded AI summary + disclaimer, download only if `can_download`), admin dashboard (StatCards + 4 Recharts charts with data tables), users (filters, pagination, (de)activation confirm, doctor verification), centres (filters incl. inactive, create/edit full PUT, services add/edit/deactivate, verification dialog, deactivate/reactivate), audit (filters, pagination, details key/values). Vitest: 8 new tests in `src/components/{sharing,care,shared,admin}/*.test.tsx` (grant validation + payload, server refusal, revoke confirm/cancel, clinician read-only + 403 message, unverified-doctor banner, verified list, centre required fields, full PUT body). `npm run typecheck` exit 0 · `npm test` 13 files / 53 tests passed · `npm run build` exit 0. Visual check on a seeded SQLite API (:8001) + Vite (:5174), headless Edge CDP at 390×844 and 1366×900 → `e2e-artifacts/pro/*.png`, no console errors, no horizontal overflow. Not verified in a browser: AI summary rendering with a real summary (none seeded), file open/download with `can_download`. 2026-12-02 browser QA (row 22): grant edit and duplicate 409 message, revoke, access log, the doctor view including a real AI summary and no download button, the caregiver follow-up view, and admin statistics / verification / audit filters all passed; file open/download is still not verified | Frontend care & pro |
| 21 | Docker Compose deployment | Implemented, **not executed** (no Docker on this machine) | 2026-12-01: `docker-compose.yml` (postgres:16-alpine + healthcheck + volume, backend with `alembic upgrade head` then uvicorn `--proxy-headers`, nginx frontend on :8080), `backend/Dockerfile` (python:3.12-slim, non-root, runtime deps only), `frontend/Dockerfile` (node:24-alpine → nginx:alpine), `frontend/nginx.conf` (SPA fallback, `/api` proxy, `client_max_body_size 12m`, security headers, no-cache shell/sw.js), `.dockerignore` files, `.env.example`, `scripts/bootstrap_env.py` (run: `.env` created, re-run keeps values). Validated statically only: YAML parsed, build contexts/Dockerfiles/env names/nginx limits checked by script; lockfile contains the musl bindings needed on Alpine | Lead / Database |
| 22 | Browser end-to-end verification (desktop / tablet / phone) | Tested (demo flows); 1 low issue open (B7). B1 and B5 were fixed later on 2 Dec | 2026-12-01/02, real stack (embedded PostgreSQL seed, uvicorn, Vite, llama3.1:8b) driven by headless Edge over CDP with `scripts/e2e/cdp-driver.mjs` + `run-e2e.ps1` (real clicks/typing, console + network capture, screenshots 390×844 / 820×1180 / 1366×900 in `e2e-artifacts/qa/`). Passed: patient login; navigator AI (Tunis métro 4 results 3.9 s, Gafsa nearby fallback, chest-pain request → no specialty + SAMU); structured search; directory + map; PDF/PNG upload; grounded summary (13 quotes, 0 rejected); preparation generate → edit → ready; share edit + duplicate 409 message; doctor sees only granted items; revoke → `no_active_grant`; patient access log; caregiver follow-up only; admin stats, doctor verification, audit filters; Ollama stopped → 503 banner + structured search, restart OK. Replay: `flows/demo-smoke.json` **11/11**, `flows/patient-records.json` **7/7**. Fixed in frontend: preparation editor "Page introuvable" after saving (shared `lazy` object), next account redirected to previous user page after logout, stale AI status pill, tab-bar scrollbar, toasts covering bottom actions on phones. Open: **AI summary overview not grounded (wrong HbA1c statement, High)**, raw `ungrounded_gap` label, post-delete 404 refetch. Suites: backend 263 passed / 1 skipped, `-m ollama` 7 passed, frontend typecheck OK, 15 files / 58 tests, build OK. Details: `docs/TESTING.md`. **Update 2026-12-02 (docs, from git history):** B1 (summary judging HbA1c) and B5 (`ungrounded_gap` label, internal ids) were fixed in commit `a500835` with a regression test and a real-model re-run (rows 9–10). `docs/TESTING.md` §2.2 still lists them as "open" and its owner should update it. B7 (one 404 refetch after a delete) is still open | QA |
| 23 | Documentation + Annex A / Annex B drafts + demo script | Partial (all documents written; team details, pitch, video and any real validation still missing) | **2026-12-02:** `README.md` (pitch, sourced problem facts, per-feature status, safety box, architecture, Windows quick start as run here, macOS/Linux and Docker marked not executed, demo accounts without password, test results), `docs/ANNEX_B_DRAFT.md` (6 sections of the official sheet, 10 priority functions with Met/Partial/Simulated/Unmet, no invented feedback) and `docs/DEMO_SCRIPT.md` (4:30 timed script, checklist, fallbacks, safety sentences) written; known limitations consolidated below. Still to fill: team name, members, main contact, pitch deck link, demo video, Annex A submission confirmation, jury access to the private repository. 2026-11-30: `docs/ANNEX_A_DRAFT.md` written. It is draft v0 of all 5 official templates, with every statement tagged FACT / SPEC SITUATION / ASSUMPTION / DESIGN and 10 external sources checked on 29–30 Nov. **No user interview and no clinician review has taken place yet**; validation actions V1–V6 are PLANNED. `docs/TEAM_TASKS.md` written: roles, file ownership, dependencies, schedule to 4 Dec, definition of done, medical-verification workstream, Git conventions. Team name, member names and validation contacts are still to be filled in. | Docs |
| 24 | Security audit: authorization matrix (76 routes x 8 actors), IDOR, grants, tokens, uploads, headers/CORS, secrets, logs, AI isolation | Tested (M-1, M-2, L-1, L-2, L-3 fixed; L-6 partly fixed; open: M-3 no TLS, L-4 database columns not encrypted, L-5 shared demo password) | 2026-12-02, `docs/SECURITY.md`. `tests/test_security_authz.py` (13), `tests/test_security_sharing_auth.py` (18 incl. 2 strict xfail), `tests/test_security_uploads_ai.py` (9). Fixed: logout now revokes tokens (`token_version` bump, `test_logout_revokes_the_token_server_side`; `tests/test_audit.py` adapted), role refusals audited in `api/deps.py` (`test_role_refusals_are_audited_with_the_route_template`), `hide_parameters=True` in `database/session.py` (`test_sql_errors_never_embed_bound_values`). Open: M-2 nginx `X-Forwarded-For` spoofing (`test_reverse_proxy_overwrites_x_forwarded_for`), L-1 shared-document existence oracle (`test_grantee_cannot_tell_an_unshared_document_from_a_missing_one`), M-3 no TLS. Full suite `pytest -m "not ollama"`: 260 passed, 1 skipped, 2 xfailed; ruff check + format clean; real model `pytest -m ollama -k injection`: 1 passed. **Update 2026-12-02 (lead, commit `24886f2`; see `docs/SECURITY.md` §5):** M-2 fixed (nginx overwrites `X-Forwarded-For` with `$remote_addr`), L-1 fixed (eligibility is checked before the lookup, and unshared items answer `*_not_found`), L-6 partly fixed (`/api/docs` off in production; warnings for a non-local `OLLAMA_BASE_URL` and localhost CORS). The strict xfails were removed (no `xfail` left in `backend/tests`). The full suite gave 263 passed, 1 skipped at that commit, and **264 passed, 1 skipped** on `89d1c95` once the B1 regression test was added | Security |

## Environment verification (dev machine, 2026-11-29)

| Item | Finding |
|---|---|
| OS | Windows 11 Pro, PowerShell 5.1, Git Bash available |
| Python | 3.11.9 (project venv) and 3.14.5 |
| Node / npm | 24.19.0 / 11.17.0 |
| GPU / RAM | RTX 4050 Laptop 6 GB / 24 GB |
| Docker | **not installed** → compose file written but not executed here; PostgreSQL verified with embedded `pgserver` instead |
| Ollama | not installed system-wide → portable v0.40.19 in `.tools/ollama` (SHA-256 checked), model `llama3.1:8b` |
| Tesseract OCR | **not installed** → OCR path reports `ocr_status = unavailable`; manual text entry available |
| Frontend packages | React 19.3.1, Vite 8.4.0, TypeScript 7.0.2, Tailwind 4.3.5, react-router 8.5.3, TanStack Query 5.108.4, vite-plugin-pwa 2.0.0, Vitest 5.1.2 — installed with no peer conflicts |

## Contract change requests

_Agents: append requests here (file, change, reason). The lead applies them._

**Lead resolution (2026-12-02) — the requests below are kept for traceability; their state is:**

* **Applied:** rejected centres never public; login-limiter reset per test; `Retry-After` exposed via CORS;
  `CenterUpdate` requires `languages` / `verification_status` / `is_active` (+ frontend types); `docs/API.md`
  updated for every documented deviation (auth/throttling, directory filters, uploads, clinician items read-only,
  shared-view 404 rules, preparation codes, logout revocation); `ai_interactions` statistics-only note in
  ARCHITECTURE §6; overlapping specialty matches removed; uvicorn `--proxy-headers` + nginx
  `client_max_body_size 12m`; `tzdata` pinned; empty/short JWT secret treated as insecure; POSTGRES_* variables
  documented; security L-1 (no existence oracle — eligibility checked first), M-2 (nginx overwrites
  `X-Forwarded-For`), L-6 partly (API docs off in production + warnings for non-local Ollama / localhost CORS);
  AI gaps grounded; summaries never judge results or invent values; `author_id` nullable in TS types.
* **Declined / deferred (documented as limitations):** `RegisterIn` governorate/city (profile page covers it);
  moving `ensure_grantee` into `access.py` and extra audit action names (cosmetic); hard refusal of a non-local
  `OLLAMA_BASE_URL` in production (warning only); TLS + HSTS (M-3) and a random `DEMO_PASSWORD` are deployment
  tasks for any use beyond `localhost`; `/admin/users` filter by verification status (frontend filters ≤ 200 rows).

- **Frontend foundation, 2026-12-01 — `docs/API.md` ambiguities (frontend follows the literal reading, please confirm):**
  1. `ConsultationUpdate`, `CarePlanUpdate`, `AppointmentUpdate`, `ReminderUpdate` are used but not defined → typed as `Partial<…Create>`; `ReminderUpdate` also gets `is_done?: boolean` (the only way to mark a reminder done). Please define them in §7.
  2. `DELETE /users/me` does not say which status/code a wrong password returns → the UI shows the server message; that request never ends the session on 401.
  3. 401 codes for an expired/invalid token are not listed → any 401 on a request that carried a token (except `invalid_credentials`) logs the user out.
  4. `GET /directory/centers` returns `Page[CenterOut]` (API.md) while ARCHITECTURE §8 says only admin/audit lists are paginated → frontend follows API.md (`Page`).

From Backend core (2026-11-30):

1. `app/services/directory_service.py` `list_centers`: `?verification=rejected` bypasses the rejected-centre
   exclusion even when `include_rejected=False`. `/api/directory/centers` guards it (returns an empty page), but
   the service should always exclude rejected centres unless `include_rejected` is set.
2. `tests/conftest.py`: add an autouse fixture calling `app.services.rate_limit.reset_login_limiter()`. The
   limiter is process-wide and every TestClient request comes from the IP `testclient`, so failed logins in one
   test file could lock later tests. My test files reset it locally.
3. `app/schemas/directory.py` `CenterUpdate`: `verification_status` and `languages` have defaults, so a PUT
   that omits them silently un-verifies the centre and resets its languages. Make them required in
   `CenterUpdate`, or document that the frontend must always send them.
4. `app/schemas/auth.py` `RegisterIn` (optional): accept `governorate` (`GovernorateName`) and `city` for
   patients. Today these fields are silently ignored at registration.
5. `app/main.py` CORS: add `Retry-After` to `expose_headers` (cross-origin clients cannot read it). The 429
   body already carries `details.retry_after_seconds`.

From AI (2026-12-01):

1. `docs/API.md` §6: document the codes the preparation endpoints return: 404 `appointment_not_found` /
   `consultation_not_found` (create/update), 409 `preparation_empty` (PATCH `status=ready` without content),
   409 `preparation_inputs_empty` (generate with no input), 422 `validation_error` (duplicate item ids in
   PATCH `content`); and the PATCH provenance rule (server keeps origin/refs/quote of known items and sets
   `edited`; unknown items become origin `patient`; regenerating with `overwrite=true` resets `ready` → `draft`).
2. `docs/ARCHITECTURE.md` §6: `ai_interactions.output` = validated criteria + validator correction codes for the
   navigator, but **statistics only** for summaries/preparations (the medical content stays in its own row).
3. `app/core/taxonomy.py` `find_specialties_in_text`: returns overlapping codes ("chirurgien dentiste" →
   dentistry + general_surgery); drop shorter terms covered by a longer match. Optional: add Derja service
   names (e.g. "tbib snan", "tbib 9alb") as synonyms so they match literally.
6. Deployment (Dockerfile / compose): run uvicorn with `--proxy-headers --forwarded-allow-ips=<proxy>` behind
   nginx. Otherwise every client shares the proxy IP in the per-IP login counter and in `audit_logs.ip_address`.
7. `docs/API.md` additions to match the implementation:
   * 429 `too_many_attempts` on `POST /users/me/password` and `DELETE /users/me` (password re-confirmation is
     throttled like the login);
   * 400 `invalid_current_password` for a wrong password on `DELETE /users/me`;
   * 404 codes `user_not_found`, `doctor_not_found`, `service_not_found` (`center_not_found` exists already);
   * admin user views return `patient_profile: null` (data minimisation);
   * unknown `governorate` / `specialty` filter values → 422, and public `verification=rejected` → empty page;
   * `AdminStats` definitions: centres and services count active rows; `avg_latency_ms` covers successful
     calls only; audit days are Africa/Tunis calendar days.

From Backend records (2026-11-30):

1. `docs/API.md` §7: consultations with `source = clinician` follow the care-plan rule (patients may change
   only `status`; other changes and DELETE → 403 `clinician_item_readonly`). Implemented this way to keep
   clinician-provided information intact; please document it. Also list the 404 codes
   `consultation_not_found`, `care_plan_not_found`, `appointment_not_found`, `reminder_not_found`,
   `center_not_found`. `upcoming=true` = `scheduled_at ≥ now` and status `planned` / `confirmed`, oldest first
   (the full list is newest first).
2. `docs/API.md` §5: `disposition` defaults to `inline`; a 413 `file_too_large` can come before
   authentication (declared `Content-Length` > `MAX_UPLOAD_MB` + 2 MB); `q` is case- and accent-insensitive;
   PATCH with an empty `text_content` removes the text (`text_source = none`); `extract-text` keeps the existing
   text when extraction yields none (only `ocr_status` changes).
3. `docs/API.md` §8: 422 `careplan_permission_doctor_only` and 422 `validation_error` (past `expires_at`, or a
   PATCH that leaves nothing shared) carry `details: [{field, message}]`; other codes: 404 `grant_not_found`,
   404 `preparation_not_found`, 409 `preparation_not_ready`.
4. `docs/API.md` §9: a revoked / expired grant gives 404 `no_active_grant` (from `services/access.py`), and an
   unlisted document gives 404 `document_not_found`; unverified doctors get 403 `doctor_not_verified` on every
   `/shared` endpoint, patients/admins 403 `forbidden_role` (both audited); the grantee's `GrantOut.preparations`
   lists `ready` preparations only; shared `PreparationOut` also has `validation = null`; `disposition` is
   accepted on `/shared/documents/{id}/file`.
5. `services/access.py`: consider moving `sharing_service.ensure_grantee` (role + eligibility gate with an
   audited denial, needed by `/shared` endpoints that target no patient) into `access.py` as
   `require_eligible_grantee`, so every grant / eligibility rule lives in one module. It only calls
   `access.GRANTEE_ROLES`, `access.is_eligible_grantee` and `audit.record_denied` today.
6. `services/audit.py` `AuditAction`: the denial-only `attempted_action` values `shared.patient.list` and
   `shared.access_history.view` are plain strings in `sharing_service`; add them to the catalogue if the
   frontend maps action codes to labels.
7. Deployment (nginx): set `client_max_body_size` to about `MAX_UPLOAD_MB` + 2 MB. The upload route also has a
   hard 52 MiB `max_body_size`; above it Starlette answers a plain-text 413 instead of the JSON envelope.

From Database (2026-12-01) — Backend core #6 and Backend records #7 are applied in `docker-compose.yml`,
`backend/Dockerfile` (uvicorn `--proxy-headers --forwarded-allow-ips='*'`, backend reachable only through
nginx) and `frontend/nginx.conf` (`client_max_body_size 12m` on `/api`, JSON 413 envelope):

1. `backend/requirements.txt`: pin `tzdata` (installed in the venv but not declared). On Windows,
   `zoneinfo.ZoneInfo("Africa/Tunis")` (`app.core.time`) has no system database and fails without it;
   `scripts/dev_postgres.py` also copies it into the pgserver wheel, which ships without PostgreSQL's
   time-zone files.
2. `app/core/config.py`: treat an EMPTY `JWT_SECRET_KEY` as insecure (`uses_insecure_jwt_secret` and the
   production check). `.env.example` leaves secrets empty by design (filled by `bootstrap_env.py`); a
   hand-copied `.env` would today sign tokens with an empty key and log no warning.
3. `docs/ARCHITECTURE.md` §10: add `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` (compose `db` service
   and `dev_postgres.py`; `DATABASE_URL` in `.env.example` references them with `${...}`, expanded by
   python-dotenv and by docker compose). §11: `docker-compose.yml` and `.env.example` were handed to the
   Database workstream for this build.

- **Frontend care & pro, 2026-12-01 — type drifts found while building the pages (frontend works around them in owned files):**
  1. `frontend/src/types/api.ts:956` `CenterUpdate = CenterCreate & { is_active?: boolean }`, but `backend/app/schemas/directory.py:116-121` requires `languages`, `verification_status` and `is_active` on PUT. Workaround: `CenterReplace` in `src/services/api/admin.ts`. Please tighten `CenterUpdate`.
  2. `frontend/src/types/api.ts:644-646` `CarePlanOut.author_id: number` / `author_role: 'doctor' | 'patient'`, while `backend/app/schemas/care.py:75-77` has `author_id: int | None` and `author_role: Role`.
  3. `frontend/src/types/api.ts:978` `ServiceUpdate.is_active?` is optional but `backend/app/schemas/directory.py:150-151` defaults it to `True`, so a PUT that omits it silently re-activates a service (the UI always sends it).
  4. API semantics: `PUT /admin/services/{id}` with `availability_verified: true` re-stamps `availability_verified_at = now` even when the admin only edited the name; consider keeping the existing date unless re-verified.
  5. `GET /admin/users` has no verification filter: the "pending doctors" panel lists `role=doctor&limit=200` and filters `pending` client-side. A `verification=pending` filter would scale better.

- **Security audit, 2026-12-02 (details in `docs/SECURITY.md` §5):**
  1. `docs/API.md` §2: `POST /auth/logout` is no longer "stateless; audit entry only": it bumps `token_version`, so
     every token of the user is revoked (204 unchanged). The comment in `frontend/src/contexts/AuthContext.tsx`
     ("The logout endpoint is stateless") is now stale.
  2. `docs/API.md` §9 + `services/access.py` (L-1): answer `document_not_found` / `preparation_not_found` instead of
     `no_active_grant` on `/shared/documents/{id}` and `/shared/preparations/{id}` when no active grant covers the
     item's patient (existence oracle); keep `no_active_grant` on `/shared/patients/{id}*`. Then drop the strict
     xfail of `test_grantee_cannot_tell_an_unshared_document_from_a_missing_one`.
  3. `frontend/nginx.conf:35` (M-2): replace `$proxy_add_x_forwarded_for` by `$remote_addr` (nginx is the edge
     proxy; uvicorn trusts `'*'` and takes the left-most entry). Then drop the strict xfail of
     `test_reverse_proxy_overwrites_x_forwarded_for`.
  4. `app/core/config.py` (L-6), production only: disable `/api/docs`, require explicit `CORS_ORIGINS`, refuse an
     `OLLAMA_BASE_URL` that is not local (health data must not leave the host, Law 2004-63 art. 52).
  5. Deployment (M-3): TLS termination + HSTS before any use outside `localhost`; random `DEMO_PASSWORD` for any
     shared demo (L-5).

## Known limitations

_Consolidated on 2026-12-02 from the Backend core, Backend records, AI, QA and Security notes. Details:
`docs/SECURITY.md` §5–6, `docs/AI_DOCUMENTATION.md` §12, `docs/TESTING.md` §3._

**Medical scope and validation**

* No user interview, no clinician review and no clinical validation have taken place. Annex A actions V1–V6
  are planned and none has been done. WASSEL CARE is a prototype, not a medical device, and makes no legal
  compliance claim (no INPDP declaration, no telemedicine platform authorisation).
* Synthetic data only. The directory (51 fictional centres) never has verified availability. Appointments are
  the patient's own records (no booking). There is no teleconsultation.

**AI (local llama3.1:8b)**

* Extraction errors happen. Typos are not recovered (2/28 in the evaluation): the app asks for the service
  instead, a safe failure, because there is no edit-distance matching.
* The symptom, out-of-scope and forbidden-content lists are hand-written for French and English with a few
  Derja words, and do not cover Arabic script. Paraphrases can slip through, and false positives are counted
  and visible.
* Latency on a 6 GB GPU: navigator median 4.2 s; summaries about 15–40 s; preparations about 33–50 s. Only one
  model request runs at a time, and there is no per-user AI rate limit.
* Summaries cut documents at 6,000 characters (a note says so), and preparation inputs are budgeted to about
  6,000 characters. A document that itself states a diagnosis is summarised as such, with its exact quote.
* The evaluation sets are small and synthetic, so the figures are indicative only.

**Records and sharing**

* OCR has never run with a real Tesseract (not installed; tested through a fake only). Images and scanned
  PDFs get `ocr_status = unavailable`, and the patient types the text. Caps: 100 text-layer pages, 10 OCR
  pages, 200,000 characters. `truncated` is not stored.
* Uploads get no antivirus scan and are stored encrypted as uploaded (no re-encoding, no metadata stripping).
  A file between `MAX_UPLOAD_MB` and `MAX_UPLOAD_MB` + 2 MB is spooled before being refused.
* "One active grant per patient/grantee pair" is enforced in the service, not by a database constraint.
  Deleting a document does not edit preparation inputs that list its id.
* Doctor search and the document `q` filter match in Python. This is fine at prototype volume, but would need
  SQL full-text search at scale.
* Account deletion keeps anonymised `ai_interactions` rows for statistics. A file that cannot be removed after
  the commit is only logged.

**Security (prototype, localhost)**

* There is no TLS (M-3), and database columns are not encrypted (L-4); only files are. `DEMO_PASSWORD` is
  shared through `.env.example` (L-5). There is no Fernet key rotation and no backup policy.
* Login throttling lives in process memory: it is lost on restart and counted per worker. Without proxy
  headers (local uvicorn behind the Vite proxy), all clients share one IP counter.
* Logout, password change and deactivation revoke every token of the account, on all devices.
* Caregivers are not verified. Registration answers 409 for an e-mail that already exists. There is no e-mail
  verification and no password reset.
* The admin audit log shows which doctor accessed which patient (metadata, no medical content). The
  `/shared/patients` list and patient-side ownership misses are not audited.

**Not verified on this machine**

* Docker Compose (Docker not installed), PWA install/offline, a keyboard and screen-reader audit, the
  English/Arabic UI, opening or downloading files in the browser, and in the browser: registration, profile,
  password change, account deletion, the care page, doctor care-plan authoring, admin centre CRUD and the
  pending-doctor view.
* Open UI bug B7: one 404 refetch of a deleted item.
