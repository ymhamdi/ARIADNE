## Summary

<!-- Describe what this PR implements or fixes and reference the assignment / issue -->
- Member workstream: `Member X - ...`
- Target module(s): `...`
- Implementation status change in `AGENT_GUIDE.md`: `Not Started -> In Progress / Implemented (Mocked) / Integrated`

## Checklist (Required Before Merge)

### Ownership & Architecture
- [ ] All modified files belong to my assigned paths in `docs/team/ownership-map.md` (or cross-owner changes were explicitly coordinated).
- [ ] Zero direct imports of another module's private ORM models or DB tables.
- [ ] Module communication uses documented `interfaces.py` contracts or `app/events/` domain events.
- [ ] No unapproved changes to `docs/contracts/`, `backend/app/shared/`, or `frontend/src/lib/`.

### Clinical Safety, Security & Privacy
- [ ] Every endpoint enforces server-side authentication, RBAC, and patient relationship/consent checks.
- [ ] Write operations (and patient-scoped reads) emit `AuditEvent` records.
- [ ] No AI capability performs autonomous diagnosis, prescribing, triage, or dose changes.
- [ ] Provenance (`source_type`, `verification_status`) is preserved and clearly surfaced.
- [ ] Synthetic data only — zero real patient data, secrets, or credentials included.

### Quality, Testing & Documentation
- [ ] Unit tests added/updated and passing.
- [ ] RBAC negative tests (403/404 unauthorized actor checks) added/updated and passing.
- [ ] Linter and type checks (`ruff`, `mypy` / `eslint`, `tsc`) pass locally.
- [ ] Corresponding `AGENT_GUIDE.md` status and relevant `docs/contracts/` docs updated.
- [ ] Any mocked dependency is explicitly labeled as a mock/stub (not claimed as real integration).
