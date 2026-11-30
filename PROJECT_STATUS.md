# PROJECT_STATUS — WASSEL CARE

Honest, evidence-based status. Legend:
**Tested** = implemented and covered by tests that were actually run (command + date in Evidence) ·
**Implemented** = works when run manually, not (fully) covered by tests · **Partial** = some acceptance criteria missing ·
**Simulated** = works on synthetic/demo data or fakes only, clearly labelled in the UI · **Not implemented**.

_Last updated: 2026-11-29 (project start)._

## Feature matrix

| # | Module / feature | Status | Evidence | Owner |
|---|---|---|---|---|
| 1 | Registration, login, JWT, roles, login throttling | Tested | 2026-11-30, `tests/test_auth.py` **26 passed**: register patient / doctor (→ `pending`, not an eligible grantee) / caregiver; duplicate e-mail 409 (case-insensitive); 8 validation cases (weak / short / >72-byte password, doctor without specialty, unknown specialty, `role=admin` refused, bad e-mail, short name); inactive specialty 422; login success + `last_login_at` + audit; unknown e-mail and wrong password give the same 401 body and `dummy_verify` runs; disabled account 403 only after a correct password; lockout 429 + `Retry-After` (`test_login_lockout_returns_429_with_retry_after`); success resets the e-mail counter; per-IP spraying lock; limiter window/expiry unit tests; logout 204 + audit; `/auth/me` 401 on missing/invalid token. Command: `.venv\Scripts\python -m pytest -m "not ollama" -q` (full suite 2026-11-30: 100 passed, 1 skipped). | Backend core |
| 2 | Profile management, password change, account deletion | Tested | 2026-11-30, `tests/test_users.py` **15 passed**: PATCH semantics (governorate `beja` → `Béja`, de-duplicated accessibility needs, null clears optional fields, audit stores field names only); `profile_not_applicable` for doctors; 6 validation cases incl. unknown governorate; `test_password_change_invalidates_previous_tokens` (old token 401, old password refused); wrong current password 400 + denied audit; password re-confirmation throttled (429); `test_patient_account_deletion_removes_data_and_files` (documents, preparations, grants, encrypted file removed; AI logs anonymised; audit entry kept with `resource_id`); caregiver deletion removes grants to them; doctor/admin 403. | Backend core |
| 3 | Healthcare directory read API + filters | Tested | 2026-11-30, `tests/test_directory.py` **11 passed**: 401 without token; filters specialty, governorate (accent-insensitive `beja`/`BÉJA`), cnam, language, q, city, centre/service type, wheelchair, public transport, telemedicine, verification; blank parameters ignored; pagination and limit/offset bounds; rejected / inactive centres and inactive services hidden (list, detail 404 `center_not_found`, `verification=rejected` → empty page); unknown governorate / specialty / language / type → 422; public specialties (active, sorted by French name) and 24 governorates without token. | Backend core / Lead |
| 4 | Directory administration (CRUD, verification, deactivation) | Tested | 2026-11-30, `tests/test_admin.py` **28 passed** (shared with rows 14–15): 401 + 403 (patient, doctor, caregiver) on all 13 admin endpoints; admin list shows rejected centres and inactive services (+ inactive centres with `include_inactive`) while `/directory` hides them; centre create / PUT (full replacement) / soft DELETE with audit; 5 validation cases; centre verification (`verified_at`/`verified_by_id`, note, source kept when absent; rejected → hidden publicly); service create / PUT / soft DELETE with `availability_verified_at` set and cleared; doctor verification makes a pending doctor an eligible grantee and rejection removes it; account (de)activation (`cannot_modify_self`, token revoked, login 403). | Backend core |
| 5 | AI Care Navigator (criteria extraction → DB search → match reasons) | Not started | | AI |
| 6 | Structured (non-AI) search fallback | Not started | | AI / Lead |
| 7 | Document upload, validation, encryption at rest, download | Not started | | Backend records |
| 8 | Text extraction (PDF text layer) / OCR (Tesseract, optional) | Not started | | Backend records |
| 9 | Grounded AI document summary | Not started | | AI |
| 10 | AI consultation preparation (origin-tagged, validated, editable) | Not started | | AI |
| 11 | Consultations, care plans, appointments, reminders, timeline | Not started | | Backend records |
| 12 | Consent-based sharing (grants, expiry, revocation) | Not started | | Backend records |
| 13 | Doctor / caregiver access to shared data + care-plan authoring | Not started | | Backend records |
| 14 | Audit log (patient view, admin view) | Tested (both views) | 2026-11-30: `/audit/mine` in `tests/test_audit.py` **2 passed** (`test_audit_mine_returns_only_my_events`: only `patient_id = me` or `actor_id = me`, newest first; pagination, 401, 422; IP address never exposed). `/admin/audit` in `test_admin_audit_log_filters` (action / actor / patient / outcome filters, pagination, newest first). Grantee reads and denials are written by `services/access.py` (lead) and wired into `/shared/*` by Backend records. | Backend core / records |
| 15 | Admin dashboard statistics | Tested | 2026-11-30, `test_stats_on_a_small_fixture`: every `AdminStats` number checked (users by role, pending doctors, active centres by verification, active services, documents, active grants, AI ok / failed / average latency per kind, 7 Tunisia-local audit days with denied counts) and no document text in the response. | Backend core |
| 16 | Database migrations (Alembic) on SQLite and PostgreSQL | Not started | | Database |
| 17 | Synthetic seed data + demo accounts + demo documents | Not started | | Database |
| 18 | Frontend foundation (design system, shell, auth, API layer, i18n, PWA) | Not started | | Frontend foundation |
| 19 | Patient UI (dashboard, navigator, directory/map, documents, preparations) | Not started | | Frontend patient |
| 20 | Care, sharing, doctor/caregiver and admin UI | Not started | | Frontend care & pro |
| 21 | Docker Compose deployment | Not started | | Lead / Database |
| 22 | Browser end-to-end verification (desktop / tablet / phone) | Not started | | QA |
| 23 | Documentation + Annex A / Annex B drafts + demo script | Partial | 2026-11-30: `docs/ANNEX_A_DRAFT.md` written. It is draft v0 of all 5 official templates, with every statement tagged FACT / SPEC SITUATION / ASSUMPTION / DESIGN and 10 external sources checked on 29–30 Nov. **No user interview and no clinician review has taken place yet**; validation actions V1–V6 are PLANNED. `docs/TEAM_TASKS.md` written: roles, file ownership, dependencies, schedule to 4 Dec, definition of done, medical-verification workstream, Git conventions. Team name, member names and validation contacts are still to be filled in. The Annex B draft and the demo script have not been started. | Docs |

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

## Known limitations

_To be completed as the build progresses._

Backend core (2026-11-30):

* Login throttling is in-process memory: it is lost on restart and multiplied by the number of worker processes.
  Per e-mail: `LOGIN_MAX_ATTEMPTS` failures within `LOGIN_LOCKOUT_MINUTES` give a lockout of the same length.
  Per IP: 4 × that threshold (`IP_ATTEMPTS_FACTOR`), so NAT / proxy / demo-room users are not all locked out
  by a few typos.
* Logout is stateless (audit entry only); a token stays valid until it expires unless the password is changed
  or the account is deactivated (both bump `token_version`). Changing the password also ends the current
  session: the client must sign in again.
* Failed logins on an existing account are audited with that account as `actor_id`, so the owner sees the
  attempts in `/audit/mine`. Unknown e-mails are audited without any e-mail.
* Account deletion keeps `ai_interactions` rows for statistics but removes their `user_id`, `output` and
  `input_sha256`. Encrypted files are deleted after the database commit; a file that cannot be removed is
  only logged.
* Admin account views (`/admin/users`, user PATCH, doctor verification) withhold the patient profile (birth
  year, place, accessibility needs).
