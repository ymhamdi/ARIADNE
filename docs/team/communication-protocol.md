# Team Communication Protocol

How seven developers and seven AI coding agents stay coordinated asynchronously without meetings blocking coding velocity.

---

## 1. Async-First Coordination Rules

1. **Documentation Is the Memory**: Never make verbal agreements about field names, API URLs, or event payloads without updating `docs/contracts/` or `docs/architecture/architecture-decisions/`.
2. **Every AI Agent Reads Before Writing**: Start every coding session by feeding your AI agent:
   - `AGENTS.md`
   - Your assignment file (`docs/team/assignments/member-0X-*.md`)
   - Your module's `AGENT_GUIDE.md`
   - Relevant `docs/contracts/*.md`
3. **Contract Freeze Windows**:
   - **Phase 2 Start**: Member 1 freezes v1 shared schemas (`app/shared/`) and auth dependencies first so Members 2–7 can code in parallel.
   - Any mid-sprint breaking change uses `.github/ISSUE_TEMPLATE/contract_change_proposal.md` and tags Member 1 + all consumers.

---

## 2. Daily Sync Format (5-Minute Async Check-In)

Post in the team channel once per coding session:
- **Workstream / Branch**: e.g., `Member 7 / feat/m7-diabetes-glucose-api`
- **Done**: Merged or tested endpoints/components
- **Next**: Next slice + target date
- **Interface Changes / Blockers**: Any mock waiting on a real service or proposed contract tweak

---

## 3. Handoff Etiquette

When you implement a backend endpoint or UI slot that a teammate was mocking:
1. Verify contract tests pass against `docs/contracts/`.
2. Update your `AGENT_GUIDE.md` status from `Not Started` / `Mocked` to `Implemented`.
3. Tag the consuming teammate in your PR description (e.g., *"Ready for @member-03 to switch `timeline` feature off mock adapter"*).
