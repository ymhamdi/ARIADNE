---
name: test-application
description: Start the real WASSEL CARE stack (API + PWA + Ollama) and drive the browser through the key patient, doctor, caregiver and admin flows with the headless Edge over the DevTools protocol - screenshots at phone, tablet and desktop sizes, console and network errors - then report what actually works.
---

# /test-application

Use `.claude/agents/qa-testing-specialist.md` for the full procedure. Short version:

## 1. Start the stack (repo root, PowerShell)
```powershell
powershell -File scripts\start-ollama.ps1 -WarmUp                 # Ollama + llama3.1:8b in memory
cd backend
.\.venv\Scripts\python scripts\bootstrap_env.py                    # ../.env with random secrets (once)
.\.venv\Scripts\python -m alembic upgrade head
.\.venv\Scripts\python scripts\seed.py                             # synthetic data + demo accounts
Start-Process .\.venv\Scripts\python.exe -ArgumentList '-m','uvicorn','app.main:app','--port','8000' -WindowStyle Hidden -PassThru
cd ..\frontend ; Start-Process npm.cmd -ArgumentList 'run','dev' -WindowStyle Hidden -PassThru   # :5173, proxies /api
```
Health: `Invoke-RestMethod http://localhost:8000/api/health` and `.../api/ai/status` (with a token).

## 2. Drive the browser
Use the reusable CDP scripts in `scripts/e2e/` when present (Node, built-in `WebSocket`, no packages). Launch the
browser from **PowerShell** (not Git Bash):
`& "C:\Program Files (x86)\Microsoft\EdgeCore\<version>\msedge.exe" --headless --remote-debugging-port=9333 --remote-allow-origins=* --user-data-dir=$env:TEMP\wassel-e2e-<n> about:blank`
Fresh `--user-data-dir` per run (sessionStorage/localStorage persist otherwise).

## 3. Flows to cover (demo accounts in README, all synthetic)
1. Patient login → dashboard → AI navigator: "Je cherche un cardiologue à Tunis accessible en métro"
   (results + match reasons), "cardiologue à Gafsa" (nearby fallback), "j'ai mal à la poitrine" (no specialty,
   emergency notice first), Ollama stopped → error banner + structured search still works.
2. Directory filters + map. 3. Upload PDF + PNG → text / OCR status → grounded summary (quotes visible).
4. Consultation preparation → generate → edit → mark ready. 5. Share with Dr Démo (documents + preparation) →
   doctor sees exactly those → patient revokes → doctor loses access → patient sees the access log.
6. Caregiver view (read-only). 7. Admin: verify the pending doctor, directory edit, audit log, statistics.

## 4. Report
Table per flow (expected / actual / pass-fail-not run), screenshots in `e2e-artifacts/<date>/` (gitignored) at
390×844, 820×1180 and 1366×900 — open and look at them — plus console/network errors. Stop every process you
started (`taskkill /PID <pid> /T /F`).
