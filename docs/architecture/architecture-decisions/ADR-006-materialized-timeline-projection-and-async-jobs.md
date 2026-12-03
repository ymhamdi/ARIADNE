# ADR-006: Materialized Timeline Projection & Async Job Queue

- **Status**: Accepted
- **Owner**: Member 1 (Platform Lead) & Member 2 (Patient Core Backend)
- **Date**: 2026-12-01

## Context

WaselCare must render one chronological unified patient timeline combining events from Patient Core, Documents, Medications, Care Coordination, Cancer, and Diabetes, filtered by user role/consent. Additionally, OCR, embedding generation, and notifications are asynchronous tasks, and Redis is listed as "optional" in Section 9 while distributed brokers are discouraged for MVP.

## Decision

1. **Materialized `patient_core.timeline_events` Projection**:
   - Patient Core maintains an indexed `timeline_events` projection table populated via internal domain event handlers (`DocumentUploaded`, `FactConfirmed`, `EncounterSigned`, `PrescriptionIssued`, `MedicationDispensed`, `CareTaskCreated`, `ConditionMeasurementRecorded`, etc.).
   - Each projection row stores `source_module`, `source_type`, `source_id`, `condition_case_id` (nullable), `data_category`, `verification_status`, `title`, and `summary_snippet`.
   - Timeline queries execute cleanly inside `patient_core` with server-side `data_categories` permission filtering—no cross-schema SQL joins.
2. **PostgreSQL-Backed Async Worker for MVP**:
   - Use `documents.document_processing_jobs` (PostgreSQL table with `SELECT ... FOR UPDATE SKIP LOCKED`) and a lightweight async Python worker (`backend/app/workers/runner.py`) for OCR, extraction, and embedding indexing.
   - Do NOT require Redis, Celery, or RabbitMQ in MVP Docker Compose. Keep the job dispatcher behind a clean interface so Redis/ARQ can be swapped in post-MVP if throughput requires it.

## Consequences

- **Positive**: Faster timeline queries, lower operational footprint in Docker Compose, fewer moving parts for a 7-person team.
- **Trade-offs**: Event subscribers must run reliably inside the transaction (or via immediate post-commit dispatch) so the timeline stays consistent with source records.
