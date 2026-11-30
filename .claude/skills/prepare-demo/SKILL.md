---
name: prepare-demo
description: Prepare and rehearse the 4-5 minute WASSEL CARE jury demo - fresh synthetic data, services started and the model warmed up, the scripted path checked step by step, fallbacks ready, and an honest list of what is real, simulated or not implemented.
---

# /prepare-demo

1. **Fresh data** (synthetic only): from `backend/`, `.\.venv\Scripts\python scripts\seed.py` (use its reset
   option only if you explicitly want to wipe the local demo database). Confirm the demo accounts listed in
   `README.md` can log in.
2. **Services**: `scripts\start-ollama.ps1 -WarmUp` (first load ≈ 30 s on the RTX 4050 — do it before the jury
   arrives; `keep_alive` keeps it loaded 30 min), API on :8000, PWA on :5173 (or the built PWA via
   `npm run build` + `npx vite preview`). Check `/api/health` and `/api/ai/status` in the UI status indicator.
3. **Rehearse `docs/DEMO_SCRIPT.md`** with a stopwatch (target 4:00–4:45): patient navigator query → results with
   field-level match reasons → upload a demo document from `backend/demo_data/documents/` → grounded summary →
   consultation preparation (origin badges) → share with Dr Démo → doctor view → revoke → access log.
   Time each AI call; if one exceeds ~20 s, pre-run it once so the model is warm.
4. **Fallbacks**: if Ollama fails live, say so and switch to the structured search (same results engine, no AI);
   keep screenshots/video of the AI path in `e2e-artifacts/` as backup; never fake an AI result.
5. **Honesty slide/notes**: real (implemented + tested) vs simulated (synthetic directory, simulated
   appointments, no real booking, no clinical validation) vs not implemented — taken from `PROJECT_STATUS.md`.
6. **Safety lines to say out loud**: no diagnosis, no triage, no prescribing; availability never invented;
   emergency 190; synthetic data only; data stays on the local machine (local LLM).
