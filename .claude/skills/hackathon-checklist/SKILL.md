---
name: hackathon-checklist
description: Check WASSEL CARE against the HackNHeal 2026 rules - deliverables and deadlines, medical functional requirements, safety and confidentiality, implementation/feasibility items and the 100-point evaluation grid - and list what is missing with owners.
---

# /hackathon-checklist

Source: HackNHeal 2026 Specification Book (Track 03, pp. 2–9, Annex A pp. 11–16, Annex B pp. 17–20).
Deadlines (Tunisia, UTC+1): **Annex A — Wed 2 Dec 12:00** · **technical submission — Fri 4 Dec 22:00** ·
pitch 4–5 Dec at INSAT.

## Deliverables (spec p. 6)
| Item | Where | Status |
|---|---|---|
| Annex A (5Ws, problem tree, empathy map, user journey, value proposition) | `docs/ANNEX_A_DRAFT.md` → official form | |
| Pitch deck | | |
| GitHub repository accessible to the jury (push only with the team's authorization) | | |
| Architecture documentation (architecture, flows, code organisation) | `docs/ARCHITECTURE.md`, `docs/API.md`, `docs/DATABASE.md` | |
| 4–5 min demo (video backup) | `docs/DEMO_SCRIPT.md` | |
| Annex B project sheet | `docs/ANNEX_B_DRAFT.md` → official form | |

## Medical functional requirements (p. 7) — evidence required for each
need & scope · fit with real care pathways · coverage of needs (met / partial / simulated / unmet with tests) ·
medical verification (references, reviewed cases, **genuine** domain feedback or "not yet") · safety & boundaries
(no diagnosis/triage/prescribing; missing-information and sensitive-situation tests; human review; no false
reassurance) · confidentiality (synthetic data, permissions, Law 2004-63, telemedicine framework).

## Implementation (p. 8)
implemented vs partial vs simulated vs untested features · usability & language (French UI, Arabic/English
prepared) · explainability & traceability (sources, provenance, versions) · costs & constraints (local hardware,
no API fees) · scalability assumptions flagged.

## Evaluation grid (p. 9) — map each criterion to concrete evidence
Medical relevance 20 · User-centred design 15 · Technical quality 15 · AI integration 15 · Innovation & impact 5 ·
Safety & validation 10 · Feasibility & scalability 10 · Pitch & demo 10.

## Output
The filled tables, the list of gaps with an owner and a deadline, and the statements that must NOT appear anywhere
(clinical validation, certification, real patients, invented interviews or numbers).
