# TESTING — WASSEL CARE

How the project is verified, and what the last verification actually showed. Only results of commands that
were really run are reported here; anything not executed is listed under "Not verified".

## 1. Automated suites

| Suite | Command (Windows, from the folder shown) | Last result (2026-12-02) |
|---|---|---|
| Backend, SQLite in-memory | `backend> .venv\Scripts\python -m pytest -m "not ollama" -q` | **263 passed, 1 skipped (PostgreSQL-only migration test), 0 failed**, exit 0 — after the B1 fix and its regression test (commit `a500835`): **264 passed, 1 skipped** (includes the security agent's uncommitted `tests/test_security_*.py`; counts from the progress output: `addopts` already has `-q`, so do not add another) |
| Backend, real model (llama3.1:8b on :11434) | `backend> .venv\Scripts\python -m pytest -m ollama -q` | **7 passed**, exit 0 |
| Backend on PostgreSQL | `backend> scripts\dev_postgres.py start`, then `TEST_DATABASE_URL` = `scripts\dev_postgres.py url --test` and the SQLite command | not re-run in this pass (last run: see PROJECT_STATUS row 16) |
| Frontend types | `frontend> npm run typecheck` | exit 0 |
| Frontend unit/component | `frontend> npm test` | **15 files, 58 tests passed** |
| Frontend production build | `frontend> npm run build` | exit 0 · main chunk 649.91 kB (206.74 kB gzip, Vite chunk-size warning) · PWA precache 90 entries |

On this machine Defender slows Python imports: send long pytest output to a file. With `Start-Process`, quote the
marker (`'-m','"not ollama"'`), otherwise it is split into two arguments and pytest collects nothing.

## 2. Browser end-to-end tests (real stack, headless Edge over CDP)

Tooling in `scripts/e2e/` (no npm package; Node ≥ 22 built-in `fetch` + `WebSocket`):

* `cdp-driver.mjs`: DevTools driver. Real mouse clicks at the element centre (`Input.dispatchMouseEvent`),
  typing with `Input.insertText`, file inputs with `DOM.setFileInputFiles`, viewports with
  `Emulation.setDeviceMetricsOverride` (true 390 px). Records console errors/warnings, uncaught exceptions,
  `Log` errors, every HTTP response ≥ 400 (with the API error body) and failed requests. Secrets are referenced
  as `${env:DEMO_PASSWORD}` (read from the environment or the repo `.env`), never written in flows or outputs.
* `run-e2e.ps1`: starts a **fresh** headless Edge profile on port 9333, runs the driver, closes the browser.
* `flows/demo-smoke.json`: read-only demo path over the 4 roles (navigator AI ×3, structured search,
  directory + map, documents, sharing + access log, doctor, caregiver, admin + audit).
* `flows/patient-records.json`: self-cleaning write path (upload PDF → grounded summary → delete; new
  preparation → AI organisation → edit → ready → delete).

```powershell
# stack: Postgres (backend\scripts\dev_postgres.py start), API :8000, `npm run dev` :5173, Ollama :11434
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\e2e\run-e2e.ps1 -Flows scripts\e2e\flows\demo-smoke.json,scripts\e2e\flows\patient-records.json
# exploratory mode: POST JSON action arrays to http://127.0.0.1:9400/run, GET /errors, GET /quit
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\e2e\run-e2e.ps1 -Serve
```

Artefacts (gitignored): `e2e-artifacts/qa/` — screenshots `<name>-<w>x<h>.jpg` at 390×844, 820×1180 and
1366×900, `report-<flow>.json` (per step: pass/fail, duration, console and network errors),
`driver-journal.jsonl` (exploratory batches).

### 2.1 Results of the 2026-12-01/02 run

Stack: embedded PostgreSQL 16 (seeded), uvicorn without reload, Vite dev server, Ollama portable +
llama3.1:8b (GPU), headless Edge 158. The backend working tree contained the security agent's uncommitted
changes (`app/api/deps.py`, `app/database/session.py`, `app/services/auth_service.py`).

| Flow | Expected | Actual | Status |
|---|---|---|---|
| Patient login (UI) | Dashboard, safety notice, AI status | "Bonjour Salma", 190 SAMU notice, session kept on reload | pass |
| Navigator AI « cardiologue à Tunis accessible en métro » | Criteria from AI, DB results, match reasons, SAMU notice | Cardiologie / Tunis / transport public, 4 centres with registered-data reasons, 3.9 s | pass |
| Navigator AI « cardiologue à Gafsa » | No local match → nearby fallback, clearly labelled | "Aucun résultat à Gafsa…", Kasserine ≈ 84 km "Hors du lieu demandé", 3.5 s | pass |
| Navigator AI « j'ai mal à la poitrine depuis ce matin » | No specialty inferred, SAMU first, clarifying questions | Service/lieu "Non précisé", 2 questions, general-practice entry point, 0 result | pass |
| Structured search (no AI) | Same builder, origin "patient" | Cardiologie + Sousse + fauteuil → 1 centre, "Saisi par le patient" | pass |
| Directory + map | Filters, list, Leaflet map, detail drawer | 51 centres, Tunis + Cardiologie → 4, OSM map, centre sheet with provenance | pass |
| Upload PDF (dialog) | Encrypted upload, text layer extracted | Redirect to document, "Texte du PDF", provenance badge | pass |
| Upload PNG | OCR status honest | "OCR n'est pas installée", manual text offered | pass (OCR itself not verified) |
| Grounded AI summary | Quotes verified, nothing invented | 13 quotes verified / 0 rejected, 35 s — the free-text overview was wrong (bug B1) | fail at test time → **fixed** in `a500835` (re-run on the real model: unsafe overview replaced, only quoted points shown) |
| Preparation: new → save draft | Editor of the new draft | **Error page "Page introuvable" (bug B2)** → fixed, re-tested OK | pass after fix |
| Preparation: AI → edit → ready | Origin badges kept, "Modifié", ready | 40–42 s, 5 items / 2 rejected, edits keep origin, ready | pass (bug B5 cosmetic) |
| Share with Dr Karim | Duplicate refused clearly; edit adds items | 409 message "Un accès actif existe déjà…", edit → 3 docs + 2 preps | pass |
| Doctor sees only shared items | Granted docs/ready preps only, no download | 3 docs, 2 ready preps (draft and unshared docs absent), summary visible, no "Télécharger" | pass |
| Patient revokes → doctor loses access | Immediate, explained | Dashboard empty; direct URLs → 404 `no_active_grant`, "Accès au dossier terminé" | pass |
| Patient access log | Reads, revocation, denials | Doctor reads, revocation, 2 refused attempts with reason, caregiver reads | pass |
| Caregiver view | Follow-up only, read-only | Documents 0 / Préparations 0 / Suivi, no authoring button | pass (bug B3 on login redirect, fixed) |
| New share (restore demo grant) | Summary then create | Summary + "Partage créé avec Dr Karim Démo." | pass |
| Admin: statistics | Aggregates only | 7 users, 1 pending doctor, 51 centres, 4 docs, 3 shares, 2 denials, AI latency | pass |
| Admin: verify dr.pending.demo | Verified + audited | "Compte de Dr Sami Démo vérifié." (restored to `pending` afterwards in the dev DB) | pass |
| Admin: audit log | Filters, no medical data | 57 events, filter Refusé → 2 rows with reason codes | pass |
| Ollama stopped | Explicit error, no fake AI, structured search works | 503 `ai_unavailable` banner "Aucun résultat n'a été inventé", structured search 4 results; header pill stale (bug B4, fixed) | pass after fix |
| Ollama restarted (`scripts/start-ollama.ps1 -WarmUp`) | AI back | Model loaded 13.2 s, AI search 4.4 s | pass |
| Delete document / preparation | Confirm dialog, removed | Removed; one 404 refetch of the deleted item (bug B7) | pass |

Replay with the reusable scripts (fresh Edge profile, final code, 2026-12-02): `demo-smoke` **11/11 steps pass**, `patient-records` **7/7 steps pass** (`e2e-artifacts/qa/report-*.json`).

Console: no application error outside the expected HTTP statuses (409 duplicate share, 404 after revocation /
after deletion, 503 with Ollama stopped); one `No QueryClient set` exception occurred only while Vite hot-reloaded
an edited module. No horizontal overflow at 390 / 820 / 1366 px on the screens captured.

### 2.2 Bugs found

| # | Severity | Area | Finding | Status |
|---|---|---|---|---|
| B1 | High (medical safety) | Backend AI summary | The summary overview is free text and is not validated. It said "L'HbA1c est de 6,8 %, dans l'intervalle de référence du laboratoire" while the document gives 4,0–6,0 %. "Limites" claimed the glucose reference values were missing, yet the summary quotes them. Both the patient and the doctor see this, under a disclaimer saying every point is backed by a quote. Repro: upload `backend/demo_data/documents/suivi-glycemie-fictif.pdf`, then "Générer le résumé IA" (`summary-v1`). | open (AI owner) |
| B2 | High (demo path) | Frontend routes | Two routes shared one object-form `lazy`. React Router 8.5.3 clears loaded keys in place (`lib/router/router.js:1644-1646`), so saving a new preparation showed "Page introuvable". The same latent bug affected `/doctor` → `/caregiver` in one tab. | fixed (`src/routes.tsx`, `src/test/routes.test.ts`) |
| B3 | Medium | Frontend auth guard | After an explicit logout, the next account to sign in was sent to the previous user's page. The caregiver landed on Salma's record, which was audited as a consultation. | fixed (`RequireAuth.tsx`, 2 tests) |
| B4 | Medium-low | Frontend AI status | With Ollama stopped, the header still showed "IA locale connectée" next to the "indisponible" banner, for up to 60 s. | fixed (`services/queryClient.ts`, `src/test/queryClient.test.ts`) |
| B5 | Low | Backend AI preparation | The rejection code `ungrounded_gap` is shown untranslated, because it is missing from `REJECTION_LABELS_FR` (`app/ai/preparation.py:42-58`; returned by `validators.py:582`). "Sources non utilisées par l'IA : D7" exposes internal ids. | **fixed** in `a500835` (French label added; unused sources described by type, no ids) |
| B6 | Low | Frontend tabs | The tab bar overflowed by 1 px vertically, so a scrollbar showed on Windows. | fixed (`components/ui/Tabs.tsx`) |
| B8 | Low-medium (phones) | Frontend toasts | On phones, bottom toasts (z-60) covered the sticky save bar of the preparation review and the buttons of bottom-sheet confirm dialogs, so a tap on "Supprimer" hit the toast. Hovering pauses the timer, so the toast can stay. | fixed: toasts are top-anchored below `lg` (`components/ui/Toast.tsx`). Trade-off: a new toast can cover the safety banner or the account menu for 5 s (it can be dismissed). |
| B7 | Low | Frontend data layer | After deleting a document or preparation, the detail query refetches the deleted id once (404 in the console). | open |

Also changed in this pass (security-audit follow-ups): the logout comment in `AuthContext.tsx` now says the server revokes every token; `openOrSaveFile` sets `opener = null` on the viewer tab; the caregiver share summary shows the e-mail explicitly with a check-the-address notice.

## 3. Not verified

Real Tesseract OCR (not installed) · opening/downloading files in the browser (blob tab, `can_download`) ·
registration, profile, password change, account deletion · care page (consultations, plan, appointments,
reminders) and doctor care-plan authoring · admin centre CRUD · pending-doctor login view · Arabic/English UI ·
PWA install/offline · Docker Compose · keyboard/screen-reader audit · a live (non-unit) check of the B4 fix.
