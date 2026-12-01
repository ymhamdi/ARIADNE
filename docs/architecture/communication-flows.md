# Communication Flows

WaselCare separates communication into three explicit patterns depending on coupling and latency requirements.

---

## 1. Synchronous Client -> Backend API Flow

All workspaces (Patient, Caregiver, Doctor, Clinic, Pharmacy) communicate strictly over authenticated HTTPS REST endpoints (`/api/v1/...`).

```mermaid
sequenceDiagram
    participant UI as Workspace Frontend
    participant API as FastAPI Router
    participant IAM as Security Policy Engine
    participant MOD as Domain Module Service
    participant AUD as Audit Service

    UI->>API: HTTP Request + Bearer JWT + X-Active-Role / X-Org-Id
    API->>IAM: Validate Token & Build ActorContext
    API->>IAM: authorize(actor, patient_id, action, data_category, purpose)
    alt Access Denied
        IAM->>AUD: Write AuditEvent(outcome="denied")
        IAM-->>UI: 403 Forbidden (ErrorResponse)
    else Access Allowed
        IAM-->>API: PermissionDecision(allowed_categories, scope)
        API->>MOD: Execute Domain Command / Query
        MOD->>AUD: Write AuditEvent(outcome="allowed")
        MOD-->>UI: 200/201 Typed JSON DTO
    end
```

---

## 2. Synchronous Cross-Module Service Calls (Modular Monolith)

When a module needs data or wants to validate state from another module synchronously, it calls the target module's Python `interfaces.py` Protocol via FastAPI dependency injection—never direct SQL.

```mermaid
flowchart LR
    WS["Workspaces BFF<br/>(Member 4)"] -->|"PatientCoreService.get_summary()"| PC["Patient Core<br/>(Member 2)"]
    WS -->|"MedicationService.create_prescription()"| MED["Medication<br/>(Member 2)"]
    WS -->|"ConditionRegistryService.list_cases()"| CREG["Condition Registry<br/>(Member 1)"]
    AI["AI Orchestrator<br/>(Member 6)"] -->|"PolicyEngine.get_allowed_categories()"| IAM["Security / IAM<br/>(Member 1)"]
    AI -->|"PatientCoreService.get_permitted_context()"| PC
    AI -->|"DocumentVaultService.submit_extracted_facts()"| DOC["Documents<br/>(Member 2)"]
```

---

## 3. Asynchronous Internal Event & Job Flows

Long-running work (PDF OCR, LLM structured extraction, chunk embedding, reminder dispatch) NEVER blocks HTTP requests.

```mermaid
sequenceDiagram
    participant P as Patient UI
    participant DOC as Document Vault (M2)
    participant DB as PostgreSQL (documents.jobs)
    participant BUS as Event Bus (M1)
    participant WRK as AI Worker (M6)
    participant PC as Timeline Subscriber (M2)

    P->>DOC: POST /api/v1/patients/{id}/documents
    DOC->>DB: Store Document + ProcessingJob(status="queued")
    DOC->>BUS: Emit DocumentUploaded
    BUS->>PC: Record "Document uploaded" TimelineEvent
    DOC-->>P: 202 Accepted (document_id, job_id)

    loop Worker Polling / Trigger
        WRK->>DB: Claim queued DocumentProcessingJob
        WRK->>DOC: Read private file bytes via interface
        WRK->>WRK: PyMuPDF/OCR + Schema-Constrained Extraction
        WRK->>DOC: Submit candidate ExtractedFacts (status="ai_extracted")
        WRK->>BUS: Emit FactsExtracted + index chunks in pgvector
    end
```

Full event schemas are specified in [docs/contracts/event-contracts.md](../contracts/event-contracts.md).
