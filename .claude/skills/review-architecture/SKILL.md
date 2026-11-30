---
name: review-architecture
description: Check that the WASSEL CARE code still matches its contracts - docs/ARCHITECTURE.md, docs/API.md, the OpenAPI schema, the frontend TypeScript types and the ownership/layering rules - and list every drift with a fix.
---

# /review-architecture

Owner: `.claude/agents/software-architect.md`.

1. **API contract drift** — start the API (`uvicorn app.main:app --port 8000`), save
   `http://localhost:8000/api/openapi.json`, and compare with `docs/API.md` (paths, methods, status codes, error
   codes) and `frontend/src/types/api.ts` (field names, optionality, enums). A small Node or Python script that
   lists OpenAPI paths and schema properties beats eyeballing. Every mismatch → file:line + fix.
2. **Layering** — routers contain no SQL and no business rules (`Select-String -Path backend\app\api\*.py
   -Pattern 'select\(|session\.query|db\.execute'`); grant checks only in `services/access.py`; prompts and Ollama
   calls only in `backend/app/ai/`; the frontend calls the API only from `src/services/`.
3. **Data model** — `alembic` head matches `Base.metadata` (see docs/DATABASE.md); every FK indexed; cascades
   match ARCHITECTURE §4 (patient deletion removes patient-owned rows; audit rows survive with nulls).
4. **Safety architecture** — closed vocabularies in AI schemas; deterministic validators wired in for every AI
   output; Ollama failures map to 502/503/504 and never to fabricated results; directory results only from SQL.
5. **Docs** — ARCHITECTURE.md diagrams and the ownership map still describe reality; update them in the same change.

Output: findings ranked contract break > safety/security > layering > docs, each with evidence and fix.
