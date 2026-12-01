---
name: Module Implementation Task
about: Track a bounded implementation task inside a single module workstream
title: "[M<X>] <module>: <short task description>"
labels: feature
---

## Workstream & Module
- **Member**: Member X
- **Module**: `<module-name>`
- **Assignment Doc**: `docs/team/assignments/member-0X-*.md`
- **Module Guide**: `docs/modules/<module>/AGENT_GUIDE.md`

## Task Description
Describe the exact vertical slice or component to build.

## Contracts Referenced
- Endpoint(s):
- Schemas / DTOs:
- Events produced / consumed:

## Dependencies & Mocking Plan
- Upstream dependencies needed:
- Mock adapter needed if upstream is not merged yet? (Yes / No)

## Acceptance Criteria
- [ ] Functional requirement implemented within owned directories
- [ ] RBAC & consent checks enforced and tested
- [ ] Unit + contract tests passing with synthetic data
- [ ] `AGENT_GUIDE.md` implementation status updated
