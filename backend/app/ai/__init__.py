"""Local-LLM features of WASSEL CARE (Ollama), isolated from routers, services and ORM models.

* ``client``      — shared HTTP client, typed errors, ``chat_json`` (JSON-schema output + retry)
* ``prompts``     — one versioned French prompt per task (``*_PROMPT_VERSION``)
* ``schemas``     — strict Pydantic models for raw model outputs + JSON schemas for ``format``
* ``validators``  — deterministic checks: quote grounding, references, forbidden content,
  symptom vocabulary (anti-triage), out-of-scope questions, preference trigger words
* ``navigator`` / ``summary`` / ``preparation`` — one module per task
* ``tracking``    — ``ai_interactions`` rows (metadata + validated output, never raw text)
* ``testing``     — scripted fake Ollama for the test-suite only (never wired into the app)
"""
