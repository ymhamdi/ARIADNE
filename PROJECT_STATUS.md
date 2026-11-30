# PROJECT_STATUS — WASSEL CARE

Honest, evidence-based status. Legend:
**Tested** = implemented and covered by tests that were actually run (command + date in Evidence) ·
**Implemented** = works when run manually, not (fully) covered by tests · **Partial** = some acceptance criteria missing ·
**Simulated** = works on synthetic/demo data or fakes only, clearly labelled in the UI · **Not implemented**.

_Last updated: 2026-11-29 (project start)._

## Feature matrix

| # | Module / feature | Status | Evidence | Owner |
|---|---|---|---|---|
| 1 | Registration, login, JWT, roles, login throttling | Not started | | Backend core |
| 2 | Profile management, password change, account deletion | Not started | | Backend core |
| 3 | Healthcare directory read API + filters | Not started | | Backend core / Lead |
| 4 | Directory administration (CRUD, verification, deactivation) | Not started | | Backend core |
| 5 | AI Care Navigator (criteria extraction → DB search → match reasons) | Not started | | AI |
| 6 | Structured (non-AI) search fallback | Not started | | AI / Lead |
| 7 | Document upload, validation, encryption at rest, download | Not started | | Backend records |
| 8 | Text extraction (PDF text layer) / OCR (Tesseract, optional) | Not started | | Backend records |
| 9 | Grounded AI document summary | Not started | | AI |
| 10 | AI consultation preparation (origin-tagged, validated, editable) | Not started | | AI |
| 11 | Consultations, care plans, appointments, reminders, timeline | Not started | | Backend records |
| 12 | Consent-based sharing (grants, expiry, revocation) | Not started | | Backend records |
| 13 | Doctor / caregiver access to shared data + care-plan authoring | Not started | | Backend records |
| 14 | Audit log (patient view, admin view) | Not started | | Backend core / records |
| 15 | Admin dashboard statistics | Not started | | Backend core |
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

## Known limitations

_To be completed as the build progresses._
