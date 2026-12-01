# Medical Data Privacy & Protection Standards

---

## 1. Mandatory Privacy Controls

1. **Synthetic Data Only During Development & Demo**:
   - Every fixture, seed script, test PDF, and demo persona (e.g., synthetic multi-condition patient *Sarah Benali*) MUST use completely fabricated data.
   - Real patient names, CIN/CNAM numbers, real phone numbers, or real clinical documents are strictly forbidden in the repo, branches, logs, or screenshots.
2. **Private Document Storage**:
   - Uploaded documents reside in a private filesystem path (`./storage/private` in local dev, excluded via `.gitignore`) or private MinIO/S3 bucket.
   - Zero static file serving (`/static` or `public/` MUST NEVER host patient documents).
   - File downloads stream through `GET /api/v1/documents/{document_id}/download` only after `PolicyEngine.authorize(...)` passes and `AuditEvent(action="document.download")` is written.
3. **Log Redaction**:
   - Structured application logs (`structlog` / Python `logging`) must log UUIDs (`request_id`, `actor_user_id`, `patient_id`, `document_id`) and timings—NEVER clinical notes, extracted values, glucose values, or prompt/LLM raw text at `INFO` level.
4. **Provenance Preservation**:
   - Original uploaded documents are immutable after checksum verification.
   - Corrections to extracted facts or clinical notes create new `FactReview` or addendum records rather than silently overwriting history.
5. **Tunisian Regulatory Readiness Note**:
   - Before any non-synthetic pilot in Tunisia, legal/clinical compliance must verify INPDP data-protection registration, hosting/residency requirements, prescription electronic signature standards, and telemedicine rules.
