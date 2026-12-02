# SECURITY — WASSEL CARE

Security and confidentiality design of the WASSEL CARE prototype (HackNHeal 2026), with the evidence
for each control and the risks that remain. Audit run: **2 Dec 2026**, branch `wassel-care`.

WASSEL CARE is a **prototype on synthetic data**. It is not certified, not audited by a third party,
not authorised as a telemedicine platform and not declared to the INPDP. Nothing below claims legal
compliance: §8 maps what the design already does to the Tunisian texts, and what a real deployment
would still need.

## 1. Assets and actors

| Asset | Where | Sensitivity |
|---|---|---|
| Uploaded medical documents (PDF / images) | `STORAGE_DIR`, Fernet-encrypted files | Health data (Law 2004-63 art. 62–64) |
| Extracted text, AI summaries, consultation preparations, consultations, care plans, appointments, reminders | PostgreSQL | Health data |
| Grants (who may see what, until when) | `access_permissions` | Personal data; shows a care relationship |
| Audit log, AI interaction log | `audit_logs`, `ai_interactions` | Metadata only (ids, counts, reasons) |
| Accounts, password hashes (bcrypt), JWT signing key, Fernet key | DB / `.env` | Credentials and secrets |

Actors: **patient** (owns their records), **doctor** (self-registered, must be verified by an admin
before any grant works), **caregiver** (self-registered, no verification, sees only what a patient
grants), **admin** (directory and accounts, **never** medical content), **anonymous** visitor,
the **local LLM** (Ollama on the same host; treated as untrusted output).

## 2. Threat model (main threats → control)

| # | Threat | Control |
|---|---|---|
| T1 | A patient reads or changes another patient's records by changing an id (IDOR) | Every patient route loads the row and checks `patient_id == me`; miss → **404** (no existence leak). Cross-record references (consultation in a document, care plan in an appointment, documents in a preparation or a grant…) are checked the same way |
| T2 | A doctor / caregiver reads more than the patient shared, or after revocation / expiry | `services/access.py` re-evaluates the grant **on every request**: active (not revoked, not expired), document listed, preparation listed **and** `ready`, `can_download`, `share_followup`, `can_add_careplan` (doctors only); unverified or inactive doctors refused everywhere |
| T3 | An administrator reads medical content | Admin routes return accounts (patient profile withheld), directory data, counters and audit metadata only; patient-data routes refuse the admin role (403, **audited**) |
| T4 | Stolen / replayed token | HS256 JWT (issuer, `exp` required), role read from the DB not the token, `token_version` checked on every request and bumped on **logout**, password change and deactivation; token in `sessionStorage` (cleared with the tab) |
| T5 | Password guessing | bcrypt (cost 12), password policy, lockout per e-mail (5 failures / 15 min → 429 + `Retry-After`) and per IP (4×), same 401 and timing for unknown e-mail / wrong password; re-authentication (password change, account deletion) throttled too |
| T6 | Malicious upload (disguised executable, HTML/SVG, PDF/image bomb, path traversal, header injection) | Type from **magic bytes** only (PDF, JPEG, PNG, WEBP), size limit read in chunks + `Content-Length` pre-check (413), PDF must open without password and have pages (422), images verified under an 89.5 MP limit (422), base-name sanitising, random stored names, RFC 6266 `Content-Disposition`, `nosniff` |
| T7 | Theft of the file store or a backup of it | Files encrypted at rest with Fernet (AES-128-CBC + HMAC); `STORAGE_DIR` never served statically |
| T8 | Medical text leaking into logs | Audit `details` and `ai_interactions.output` hold ids / counts / codes only; the 500 handler logs exception types without bound SQL values (`hide_parameters=True`); extraction errors log the exception type only |
| T9 | Prompt injection through a document or a navigator query; cross-patient leakage through the LLM | Untrusted text fenced (`<document>`, `<demande>`, `<entrees>`) after stripping the delimiters; system prompts say fenced text is data; JSON-schema output + Pydantic + deterministic validators (quote grounding, closed vocabularies, forbidden diagnosis / dose wording); the prompt is built only from the caller's own records; the model has no tools and no database access |
| T10 | Health data sent abroad / to a cloud AI | The LLM runs locally (Ollama on the host); no third-party API is called |
| T11 | Browser / proxy caching of medical data | `Cache-Control: no-store` on every `/api` response; the service worker has **no** runtime caching and never answers `/api` with the cached shell |
| T12 | Cross-site attacks | Bearer tokens (no cookies → no CSRF), CORS limited to `CORS_ORIGINS` without credentials, CSP `default-src 'none'` on the API and a strict CSP for the PWA (nginx), `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer` |
| T13 | Secrets in the repository / weak production config | `.env` gitignored and generated with random secrets (`scripts/bootstrap_env.py`); `ENVIRONMENT=production` refuses the default or a short JWT secret and a missing Fernet key; the seed refuses production |

## 3. Authorization matrix

76 API routes (checked against the OpenAPI schema by `test_route_catalogue_covers_every_api_route`).
Status codes are the server's answers, proven by `backend/tests/test_security_*.py`.

| Routes | Anonymous | Patient A (owner) | Patient B | Verified doctor with A's grant | Verified doctor, no grant | Unverified doctor (even with a grant row) | Caregiver with A's grant | Admin |
|---|---|---|---|---|---|---|---|---|
| Public (5): health, register, login, specialties, governorates | 200 | 200 | 200 | 200 | 200 | 200 | 200 | 200 |
| Any signed-in user (8): `auth/me`, `auth/logout`, `users/me`, password, `ai/status`, `audit/mine`, directory | **401** | 200 | 200 | 200 | 200 | 200 | 200 | 200 |
| `DELETE /users/me` | 401 | 204 | 204 (own) | 403 | 403 | 403 | 204 (own) | 403 |
| Patient records (39): documents, files, summaries, preparations, consultations, care plans, appointments, reminders, timeline, navigator, sharing/grants | 401 | 2xx | **404 on A's ids** (22 `{id}` routes), lists show only B's rows | 403 | 403 | 403 | 403 | **403, audited** |
| `/shared/*` (10) | 401 | 403 | 403 | 200 for listed items; 404 outside the grant, drafts, revoked / expired; 403 file without `can_download`, care plan without `can_add_careplan`, follow-up without `share_followup` | **404, audited** (patient A sees it) | **403** `doctor_not_verified` | as a doctor, but care plans always 403 | 403 |
| `/admin/*` (13) | 401 | 403 | 403 | 403 | 403 | 403 | 403 | 200; no patient profile, no medical text |

## 4. Controls and evidence

All results from `backend\.venv\Scripts\python -m pytest -m "not ollama"` on 2 Dec 2026:
**260 passed, 1 skipped** (PostgreSQL-only migration test), **2 xfailed** at the end of the audit. After the
lead fixed M-2 and L-1 (2 Dec 2026) the markers were removed and a regression test added: full suite
**263 passed, 1 skipped, 0 xfailed** (`pytest -m "not ollama"`).

| Control | Evidence |
|---|---|
| Every route × every role | `test_security_authz.py`: `test_anonymous_and_forged_tokens_get_401_on_every_non_public_route` (incl. an `alg=none` token), `test_every_role_restricted_route_refuses_the_other_roles`, `test_role_refusals_are_audited_with_the_route_template` |
| IDOR | `test_patient_b_gets_404_on_every_id_route_of_patient_a` (22 routes, A's data unchanged afterwards), `test_lists_of_patient_b_never_contain_patient_a_records`, `test_references_to_another_patients_records_are_refused` (14 cross-references + upload), `test_mass_assignment_cannot_change_role_status_or_verification` |
| Grants | `test_inactive_grant_closes_every_grantee_route_and_is_audited[revoked/expired]` (8 routes each, every refusal audited and visible in the patient's `/audit/mine`), `test_verified_doctor_without_grant_gets_404_and_every_refusal_is_audited`, `test_grant_from_a_never_opens_patient_b`, `test_preparation_reverted_to_draft_disappears_from_the_grant`, `test_caregiver_cannot_write_care_plans_or_read_unshared_sections`; plus `test_shared_access.py`, `test_sharing.py` |
| Admin isolation | `test_admin_responses_contain_no_medical_content` (stats, users, audit, centres, user PATCH; DB-wide scan of audit details) |
| Tokens | `test_forged_expired_and_foreign_tokens_are_rejected` (wrong key, `change-me` key, wrong issuer, expired, no `exp`, bad / unknown `sub`, old version, forged `role` claim), `test_logout_revokes_the_token_server_side`, `test_password_change_and_deactivation_revoke_existing_tokens` |
| Throttling | `test_login_lockout_hides_whether_the_password_is_right` (429 + `Retry-After` even with the right password); `test_auth.py` (IP counter, window) ; `test_users.py::test_password_confirmation_is_throttled` |
| Uploads | `test_hostile_uploads_are_refused_and_nothing_is_stored` (PNG declaring 40 000 × 40 000 px, SVG with script, HTML named `.pdf`, GIF as JPEG, ZIP as PDF), `test_filename_cannot_inject_headers_or_paths_and_files_are_encrypted` (`..\..\etc/passwd"\r\nX-Injected` name, no `%PDF`/text in the stored bytes, safe headers on owner and grantee downloads); `test_documents.py` (size 413, corrupt / encrypted PDF 422, magic bytes); `test_storage.py` |
| No static exposure | `test_no_route_serves_the_storage_directory_or_static_files` |
| Headers / CORS | `test_api_responses_carry_security_headers_and_no_store` (200, 401, 404, 422), `test_cors_allows_only_configured_origins` |
| Config / secrets | `test_production_refuses_insecure_secrets`, `test_no_secret_or_private_data_file_is_tracked` (`git ls-files`, empty secrets in `.env.example`, `.gitignore`), `test_service_worker_never_caches_the_api` |
| Logs | `test_sql_errors_never_embed_bound_values`, `test_ai_logs_and_audit_hold_no_medical_text` (summary + navigator) |
| AI | `test_summary_prompt_holds_only_the_owners_document_and_cannot_break_out` (other patient's text never sent, injected `</document>` stripped, ungrounded quote and diagnosis dropped), `test_preparation_prompt_never_contains_another_patients_records`; `test_ai_summary.py`, `test_ai_navigator.py::test_prompt_injection_in_query_cannot_force_triage`; real model: `test_ai_ollama.py::test_real_injection_in_document_produces_no_diagnosis` (**1 passed**, 2 Dec 2026, `llama3.1:8b` on 127.0.0.1:11434) |

Manual review (2 Dec 2026): `git grep` for secret assignments and key material in tracked files found
only test passwords, the `change-me` sentinel and `DEMO_PASSWORD` in `.env.example` (see L-5).

## 5. Findings of the 2 Dec 2026 audit

| ID | Severity | Finding | Status |
|---|---|---|---|
| M-1 | Medium | `POST /auth/logout` only wrote an audit entry: a token copied before logout stayed valid up to 60 min | **Fixed**: logout bumps `token_version` (all sessions of the user end). `test_logout_revokes_the_token_server_side` |
| M-2 | Medium (Docker deployment) | `frontend/nginx.conf` appends the client's `X-Forwarded-For` (`$proxy_add_x_forwarded_for`) and uvicorn trusts `'*'`, which makes it use the **left-most** (client-supplied) entry: the per-IP login limit can be bypassed and audit IPs forged | **Fixed** (lead): nginx now overwrites the header with `$remote_addr`. Test `test_reverse_proxy_overwrites_x_forwarded_for` |
| M-3 | Medium (any non-local deployment) | The provided deployment serves HTTP only (nginx `listen 80`, no HSTS): tokens and documents would cross the network in clear text | **Open**: terminate TLS (certificate) and add HSTS before any use outside `localhost` |
| L-1 | Low | Existence oracle on `/shared/documents/{id}` and `/shared/preparations/{id}`: an existing item outside any grant answers `no_active_grant`, a missing id `document_not_found` / `preparation_not_found` (no content leaks) | **Fixed** (lead, `services/access.py`): eligibility is checked before the lookup, and an item of a patient who never granted the caller anything answers the same `*_not_found` as a missing id; only former grantees get `no_active_grant`. Tests `test_grantee_cannot_tell_an_unshared_document_from_a_missing_one`, `test_no_existence_oracle_for_preparations_or_unverified_doctors` |
| L-2 | Low | Role refusals of `require_roles` (e.g. an admin calling `GET /api/documents/{id}`) were not audited | **Fixed**: `access.denied` / `role_not_allowed` with method and path. `test_role_refusals_are_audited_with_the_route_template` |
| L-3 | Low | SQLAlchemy error messages embed bound values (document text, notes) and the 500 handler logs them | **Fixed**: `hide_parameters=True`. `test_sql_errors_never_embed_bound_values` |
| L-4 | Low | Only files are encrypted at rest; extracted text, notes, summaries and preparations are plain columns | Open (residual): disk / volume encryption on the database host |
| L-5 | Low (synthetic data) | `DEMO_PASSWORD` is published in `.env.example` and the seed creates an admin with it; the login page lists demo accounts (`VITE_SHOW_DEMO_ACCOUNTS=true`) | Open: set a random `DEMO_PASSWORD` for any demo reachable by others |
| L-6 | Low | Production config does not disable `/api/docs`, keeps localhost CORS defaults, and accepts any `OLLAMA_BASE_URL` (a remote URL would send health data off the host, art. 52) | **Partly fixed** (lead, `app/main.py`): `/api/docs` and the OpenAPI schema are disabled in production; startup warns when `OLLAMA_BASE_URL` is not a local host or when production CORS still allows localhost. A hard refusal is not implemented |

## 6. Residual risks and limits (accepted for the prototype)

* Login throttling lives in process memory (lost on restart, per worker). Without `--proxy-headers`
  (local `uvicorn`, Vite proxy) every client shares one IP counter, so 20 failures lock every login for
  15 min. The per-e-mail lockout can be used to lock a known account for 15 min.
* `POST /auth/register` answers 409 for a registered e-mail (account enumeration); there is no e-mail
  verification and no password reset.
* Logout ends **every** session of the user (one `token_version` per account; no per-token revocation list).
* Caregivers are not verified: a patient who mistypes an e-mail that belongs to another caregiver account
  shares immediately. The UI should show the grantee's name before confirming.
* Metadata is sensitive too: the admin audit log shows which doctor accessed which patient (a grant to a
  specialist can hint at a condition). It holds no medical content and is admin-only.
* Patient-side ownership misses (404) are not audited; grantee denials and role refusals are.
* No antivirus scan; uploaded files are stored as uploaded (no re-encoding, no metadata stripping).
  PDFs are opened by PyMuPDF and images by Pillow on the server.
* No Fernet key rotation (`MultiFernet` not wired); losing `DOCUMENT_ENCRYPTION_KEY` loses every file.
  No backup policy.
* One active grant per patient/grantee pair is enforced in the service, not by a database constraint.
* The local LLM can be monopolised by one account (one concurrent request, 120 s timeout); no per-user
  rate limit on AI endpoints.
* The JWT lives in `sessionStorage`; an XSS in the PWA could read it (mitigated by the nginx CSP
  `script-src 'self'`; the Vite dev server sends no CSP).

## 7. Prompt injection and the LLM

* Only the signed-in patient's own records are put in a prompt (ownership checked when the preparation is
  created **and** again when it is generated). The model has no tool, no retrieval and no database access,
  so an injected instruction cannot fetch another patient's data.
* Prompts are versioned in `app/ai/prompts.py` and are public in the repository: they contain no secret and
  no patient data, so revealing them has no confidentiality impact.
* An obedient model is caught by the validators: quotes must exist in the source document, vocabularies are
  closed (specialties, preferences), diagnosis / dose / urgency wording is removed, and the navigator never
  maps symptoms to a specialty. Failure, timeout or malformed output → explicit error, nothing fabricated.
* `ai_interactions` stores the length and SHA-256 of the input and validation statistics, never the query,
  the document text or the raw output.

## 8. Tunisian legal framework (design alignment — no compliance claim)

Sources: Organic Law 2004-63 of 27 July 2004 (S9), Presidential Decree 2022-318 of 8 April 2022 (S2,
full text not read), Health Minister's orders of 13 June 2024, JORT n° 73 of 14 June 2024 (S3) — see
`docs/ANNEX_A_DRAFT.md` §sources.

| Text | Requirement (summary) | What the prototype does | Not done / needed for a real deployment |
|---|---|---|---|
| Law 2004-63 art. 7 | Prior declaration to the INPDP | — | Declaration / authorisation before any real data |
| art. 11 | Only the data necessary for the purpose | Grantees see the patient's name, birth year, place and **only** the items selected; preparations shared without raw inputs, AI draft or validation notes; admins see no profile or medical content; AI logs keep no text | Retention schedule; data-minimisation review by a DPO |
| art. 14 | Health data only with express consent leaving a **written trace** | Each grant is an explicit act of the patient (item list, flags, optional expiry), stored with timestamps and audited (`sharing.grant.create / update / revoke`); revocation is immediate; the patient sees every access and refusal in `/audit/mine` | Legal wording of the consent screen; consent for the AI processing itself |
| art. 18 | Security of the processing | Controls of §2–§4: role + grant checks on every request, bcrypt, token revocation, encrypted files, audit trail, upload validation, no-store | TLS (M-3), DB encryption (L-4), key management, backups, third-party security audit |
| art. 52 | Prior INPDP authorisation for any transfer abroad | The LLM runs locally (Ollama); no cloud AI or third-party API receives data | Enforce a local `OLLAMA_BASE_URL` in production (L-6); hosting in Tunisia |
| art. 62–64 | Lawful cases for health data; processing by doctors or people bound by secrecy; no longer than necessary | Doctors must be verified by an admin before any grant works; caregivers only receive what the patient grants; account deletion removes records and files | Verification against the medical council register; formal secrecy undertaking for caregivers and admins; retention limits |
| Decree 2022-318 + orders of 13 June 2024 | Telemedicine: prior in-person consultation (art. 3 of the order), doctor judges suitability (art. 4), reports sent **securely** to the patient and, **with consent**, to the professionals the patient designates (art. 9); platform authorisation file includes an INPDP decision and a security audit validated by the national cybersecurity agency | WASSEL CARE is **not** a teleconsultation platform: no remote consultation, no diagnosis, no prescription. Document sharing goes only to professionals the patient designates, through authenticated, audited, revocable grants | Platform authorisation, INPDP decision, ANCS-validated security audit, TLS, clinical governance |

## 9. How to re-run the checks

```powershell
cd backend
.venv\Scripts\python -m pytest -m "not ollama" tests\test_security_authz.py tests\test_security_sharing_auth.py tests\test_security_uploads_ai.py
.venv\Scripts\python -m pytest -m ollama -k injection      # needs Ollama + llama3.1:8b
git ls-files | Select-String -Pattern '\.env$|\.pem$|\.key$'   # must print nothing
```

An `xfail(strict=True)` test turns into a failure as soon as its finding is fixed: remove the marker then.
