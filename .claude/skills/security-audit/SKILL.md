---
name: security-audit
description: Audit WASSEL CARE against its healthcare threat model - authentication, role checks, IDOR, consent-based sharing (active / expired / revoked grants), uploads and encrypted storage, secrets, headers, CORS, audit trail, data minimisation, AI prompt injection and the Tunisian legal framework. Produces findings with proof tests. (Named security-audit because Claude Code already has a built-in /security-review for branch diffs.)
---

# /security-audit

Use the `security-specialist` agent definition (`.claude/agents/security-specialist.md`) as the checklist owner.

## Scope and evidence
1. **Authorization matrix** — for each route in `backend/app/api/*.py`, the expected status for: anonymous,
   patient A, patient B, verified doctor with grant, verified doctor without grant, unverified doctor, caregiver,
   admin. Prove the risky cells with tests in `backend/tests/test_security_*.py`:
   * every `{id}` route with another patient's id → 404 (no existence leak);
   * grant revoked / expired / document not listed / draft preparation → refused and audited;
   * download without `can_download` → 403; caregiver adding a care plan → 403;
   * admin calling any patient-data endpoint → 403; admin responses contain no medical content;
   * token issued before a password change or deactivation → 401/403;
   * login throttling → 429 with `Retry-After`.
2. **Uploads** — magic bytes beat extensions; size limit (413); corrupt/encrypted PDF (422); image bombs; filename
   sanitising; files on disk are encrypted (`storage.raw_encrypted_bytes`); no static route serves `STORAGE_DIR`.
3. **Secrets & config** — `git ls-files | Select-String -Pattern '\.env$|\.pem$|\.key$'` must be empty;
   `git grep -nE "(SECRET|PASSWORD|API_KEY)\s*=\s*['\"][^'\"]{8,}"` reviewed; production refuses default secrets
   (`app/core/config.py`); CORS limited to `CORS_ORIGINS`; security headers + `Cache-Control: no-store` on `/api`;
   the service worker never caches `/api` (`frontend/vite.config.ts`).
4. **Audit & minimisation** — every grantee read/denial produces an `audit_logs` row; `details` and
   `ai_interactions.output` never contain medical text; the patient sees accesses in `/api/audit/mine`.
5. **AI** — injected instructions inside a document or a navigator query cannot produce a diagnosis, reveal the
   prompt, or reference another patient's data.
6. **Legal mapping** — Organic Law 2004-63 (consent, purpose limitation, access rights, security), telemedicine
   decree cited by the organisers (2022-318): describe how the prototype aligns and what it does NOT claim.

## Output
Findings table (Critical/High/Medium/Low · evidence · patient impact · fix) and `docs/SECURITY.md` updated.
Run `backend` tests after any fix. Never weaken an access check to make a test pass.
