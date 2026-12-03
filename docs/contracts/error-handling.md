# Error Handling Contract

All FastAPI endpoints and internal service boundaries use a single unified error response shape owned by `backend/app/shared/errors.py` (Member 1).

---

## 1. Standard Error Response Envelope

```json
{
  "error": {
    "code": "ACCESS_DENIED_SCOPE",
    "message": "Your active role does not permit viewing oncology records for this patient.",
    "details": {
      "required_category": "cancer",
      "active_role": "pharmacist"
    },
    "request_id": "req_01J9XK2M...",
    "timestamp": "2026-12-01T10:15:30Z"
  }
}
```

### Security Rules for Errors
- Never leak stack traces, SQL errors, internal file paths, or secret values in HTTP responses.
- For cross-tenant/unauthorized patient probes where revealing existence would leak privacy, return `403` (`ACCESS_DENIED_RELATIONSHIP`) or `404` (`PATIENT_NOT_FOUND`) consistently per security policy (`docs/security/authorization-rbac.md`).

---

## 2. Canonical Error Codes

| HTTP Status | Error Code | When Used |
|---|---|---|
| `400` | `VALIDATION_ERROR` | Invalid query/body schema, negative glucose value, invalid date range |
| `400` | `INVALID_STATE_TRANSITION` | Editing an already signed clinical note, dispensing a cancelled prescription |
| `401` | `AUTH_TOKEN_MISSING` | Missing Bearer token |
| `401` | `AUTH_TOKEN_INVALID` | Expired or malformed JWT |
| `403` | `ACCESS_DENIED_ROLE` | Active role header mismatches user's verified memberships |
| `403` | `ACCESS_DENIED_RELATIONSHIP` | User lacks active care-team link or `PatientAccessGrant` for patient |
| `403` | `ACCESS_DENIED_SCOPE` | Grant exists, but requested `DataCategory` or action is outside allowed scope |
| `403` | `CONSENT_REVOKED_OR_EXPIRED` | Grant expired or revoked |
| `403` | `AI_AUTONOMOUS_ACTION_BLOCKED` | Attempted AI flow violates clinical safety policy (e.g., prescribing/dosing) |
| `404` | `RESOURCE_NOT_FOUND` | Entity UUID does not exist |
| `409` | `DUPLICATE_RESOURCE` | Conflicting email/phone, duplicate active condition case of same module, duplicate dispense idempotency key |
| `413` | `DOCUMENT_TOO_LARGE` | Uploaded file exceeds configured max size (default 20 MB) |
| `415` | `UNSUPPORTED_MEDIA_TYPE` | Uploaded file is not PDF/PNG/JPEG |
| `422` | `SCHEMA_CONSTRAINT_FAILED` | Pydantic validation failure (field-level errors populated in `details.fields`) |
| `429` | `RATE_LIMIT_EXCEEDED` | Too many auth or AI requests |
| `503` | `AI_PROVIDER_UNAVAILABLE` | External/local LLM gateway failed; caller should preserve record without AI enrichment |
