# WaselCare — System Overview

> Primary reference: [WaselCare_Full_System_Architecture.md](../../WaselCare_Full_System_Architecture.md)

WaselCare is structured as a **Modular Monolith** backend (FastAPI + PostgreSQL 16 with `pgvector`) paired with a **single role-aware Web Application** (Next.js App Router + TypeScript + Tailwind CSS).

---

## 1. Visual Architecture & Seven-Member Ownership Map

```mermaid
flowchart TB
    subgraph FRONTEND["Frontend: Next.js App Router (Single Repo App, Role Route Groups)"]
        SHELL["App Shell, Auth, UI Kit & Condition Slot Container<br/>(Member 1)"]
        PAT_UI["(patient) & (caregiver) Workspaces<br/>Dashboard, Timeline, Doc Review, Grants<br/>(Member 3)"]
        PRO_UI["(doctor), (clinic) & (pharmacy) Workspaces<br/>Clinical Console, Rx Builder, Dispensing<br/>(Member 4)"]
        CANCER_UI["Cancer Widget Slot<br/>(Member 5)"]
        DIAB_UI["Diabetes Widget Slot<br/>(Member 7)"]
        AI_UI["AI Assistant Widgets<br/>Cited Q&A, Draft Summaries<br/>(Member 6)"]
    end

    subgraph API_GATE["Backend Entry & Cross-Cutting Platform (Member 1)"]
        FASTAPI["FastAPI App & /api/v1 Router"]
        IAM["Security / IAM / RBAC / Consent<br/>(iam schema)"]
        ORGS["Organizations & Care Teams<br/>(iam schema)"]
        CREG["Condition Registry<br/>(condition_registry schema)"]
        AUDIT["Append-only Audit Service<br/>(audit schema)"]
        EVTBUS["In-Process Domain Event Bus"]
    end

    subgraph CORE_DOM["Longitudinal Patient Foundation (Member 2)"]
        PCORE["Patient Core & Timeline Projection<br/>(patient_core schema)"]
        DOCS["Document Vault & Fact Review<br/>(documents schema)"]
        MEDS["Medications, Rx & Dispensing<br/>(medication schema)"]
        CG["Caregiver Invitations & Views<br/>(iam/patient_core interface)"]
    end

    subgraph WORKFLOW_DOM["Coordination & Specialist Domains"]
        COORD["Care Coordination & Workspace BFFs<br/>Plans, Tasks, Appts, Referrals<br/>(Member 4 | coordination schema)"]
        CANCER["Cancer Module<br/>(Member 5 | cancer schema)"]
        DIAB["Diabetes Module<br/>(Member 7 | diabetes schema)"]
    end

    subgraph AI_LAYER["Shared AI Infrastructure & Workers (Member 6)"]
        ORCH["Code-Based AI Orchestrator<br/>& Safety Validators"]
        DOC_AI["Document Intelligence Pipeline<br/>PyMuPDF + OCR + Structured Extraction"]
        RAG["RAG & Vector Retrieval<br/>(ai_assistant schema + pgvector)"]
        GW["Model Gateway & Prompt Registry"]
    end

    subgraph STORAGE["Infrastructure Layer"]
        PG[("PostgreSQL 16 + pgvector<br/>Schema-per-Module")]
        OBJ[("Private Object Storage<br/>Local / S3-compatible")]
    end

    SHELL --> PAT_UI & PRO_UI
    CANCER_UI & DIAB_UI -. slot mount .-> PAT_UI & PRO_UI
    AI_UI -. slot mount .-> PAT_UI & PRO_UI

    PAT_UI & PRO_UI & CANCER_UI & DIAB_UI & AI_UI --> FASTAPI
    FASTAPI --> IAM
    FASTAPI --> PCORE & DOCS & MEDS & CG & COORD & CREG & CANCER & DIAB & ORCH
    IAM --> ORGS
    CANCER & DIAB --> CREG
    IAM & PCORE & DOCS & MEDS & COORD & CANCER & DIAB & ORCH --> AUDIT
    PCORE & DOCS & MEDS & COORD & CREG & CANCER & DIAB --> EVTBUS
    EVTBUS --> PCORE
    EVTBUS --> DOC_AI
    EVTBUS --> RAG
    DOC_AI --> DOCS
    ORCH --> GW & RAG
    DOCS --> OBJ
    IAM & PCORE & DOCS & MEDS & COORD & CREG & CANCER & DIAB & RAG & AUDIT --> PG
```

---

## 2. Three Orthogonal Dimensions

| Dimension | Purpose | Modules Involved |
|---|---|---|
| **1. Patient Data Dimension** | Single longitudinal patient identity + condition extensions without duplicating baseline records | `patient_core`, `documents`, `medication`, `condition_registry`, `cancer`, `diabetes` |
| **2. Actor / Workspace Dimension** | Least-privilege interfaces tailored to each participant's clinical or practical role | `patient-workspace`, `caregiver-access`, `doctor-workspace`, `pharmacy-workspace`, `care-coordination` |
| **3. Shared AI Dimension** | Permission-filtered retrieval, OCR/structured extraction, and cited draft generation with human sign-off | `ai/gateway`, `ai/orchestrator`, `ai/document_intelligence`, `ai/rag`, `ai/capabilities` |

---

## 3. Initial Technology Stack & Runtime Topology

```mermaid
flowchart LR
    DEV["Browser / PWA Client"] -->|"HTTPS / JSON"| FE["Next.js Web App :3000"]
    FE -->|"REST /api/v1/* + Bearer JWT"| BE["FastAPI API Server :8000"]
    BE -->|"SQL (Schema-Isolated)"| PG[("PostgreSQL 16 + pgvector :5432")]
    BE -->|"Private File I/O"| OBJ[("Private Volume / MinIO S3")]
    BE -->|"Enqueues DocumentProcessingJob"| PG
    WRK["Python Async Worker Process"] -->|"Polls Jobs & Embeddings"| PG
    WRK -->|"Reads Private PDFs"| OBJ
    WRK -->|"Calls LLM / OCR Providers"| GW["Model Gateway"]
```

### Key Constraints Reflected from Phase 0 Inspection
1. **Repository initialization**: The workspace currently has no `.git` repository and no scaffolded `backend/` or `frontend/` directories. Member 1 initializes Git and Phase 2 skeletons after team alignment on open decisions.
2. **Deferred Modules**: `claims/` (Insurance/Claims) is documented as a post-MVP extension only and MUST NOT block Phases 2–5.
3. **Single-Command Local Setup**: Phase 2 will introduce `docker-compose.yml` running PostgreSQL (`pgvector/pgvector:pg16`), FastAPI API, Python async worker, and Next.js frontend. Local host fallback (Python 3.10+ + Node.js) is also supported for developers without Docker.
