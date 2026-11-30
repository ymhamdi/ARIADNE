---
name: verify-project
description: Run every automated check of WASSEL CARE (backend lint + tests on SQLite, optional PostgreSQL run, real-model AI tests, frontend typecheck + tests + build) and report exact results. Use before a commit, a merge, a demo or a submission.
---

# /verify-project

Goal: an honest, reproducible picture of what passes **right now**. Never report a check as passing unless it ran
in this session.

## 1. Backend (from `backend/`)
Windows (Defender makes Python slow — always redirect long runs to a file):
```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -m ruff check app tests scripts
& $py -m ruff format --check app tests scripts
$p = Start-Process $py -ArgumentList '-m','pytest','-m','not ollama','-q' -NoNewWindow -PassThru `
     -RedirectStandardOutput $env:TEMP\wassel-verify.out -RedirectStandardError $env:TEMP\wassel-verify.err
$null = $p.WaitForExit(900000); Get-Content $env:TEMP\wassel-verify.out -Tail 30
```
macOS/Linux: `.venv/bin/python -m pytest -m "not ollama" -q`.

## 2. PostgreSQL (when time allows, always before a submission)
```powershell
& $py scripts\dev_postgres.py start        # prints the URL; see docs/DATABASE.md
$env:TEST_DATABASE_URL = "<url of a separate test database>"
& $py -m pytest -m "not ollama" -q ; Remove-Item Env:TEST_DATABASE_URL
& $py scripts\dev_postgres.py stop
```

## 3. Real model (needs Ollama)
`powershell -File ..\scripts\start-ollama.ps1 -WarmUp` then `& $py -m pytest -m ollama -q`. If Ollama is down,
report "not run" — never "passed".

## 4. Frontend (from `frontend/`)
`npm run typecheck` · `npm test` · `npm run build` (note the bundle size printed by Vite).

## 5. Report
| Check | Command | Result (counts) | Notes |
|---|---|---|---|

Then update the matching rows of `PROJECT_STATUS.md` (status + evidence + date). List every failure with the test
name and the first relevant error line. Do not "fix" a failing test by weakening it.
