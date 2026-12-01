# Ownership Map — Conflict-Free Directory & Module Ownership

> **Golden Rule:** Exactly **one** team member owns each file, backend module, frontend feature directory, and PostgreSQL schema. Never edit another member's files without prior PR agreement.

---

## 1. Visual Ownership Diagram

```mermaid
flowchart LR
    subgraph M1["Member 1: Platform & Integration"]
        M1B["backend/app/{core,shared,security,events,api/v1/router.py}<br/>modules/{organizations,audit,condition_registry}<br/>alembic/, docker-compose.yml, .github/"]
        M1F["frontend/src/{lib,components/ui,components/layout,app/(auth),features/conditions}"]
    end

    subgraph M2["Member 2: Patient Core Backend"]
        M2B["backend/app/modules/{patient_core,documents,medication,caregivers}"]
    end

    subgraph M3["Member 3: Patient Frontend"]
        M3F["frontend/src/app/{(patient),(caregiver)}<br/>features/{patient-dashboard,timeline,document-vault,patient-medications,caregiver-access}"]
    end

    subgraph M4["Member 4: Professional Workspaces"]
        M4B["backend/app/modules/{coordination,workspaces}"]
        M4F["frontend/src/app/{(doctor),(clinic),(pharmacy)}<br/>features/{doctor-workspace,clinic-workspace,pharmacy-workspace,care-coordination}"]
    end

    subgraph M5["Member 5: Cancer Module"]
        M5B["backend/app/modules/cancer"]
        M5F["frontend/src/features/cancer"]
    end

    subgraph M6["Member 6: AI Engineering"]
        M6B["backend/app/{ai,workers}"]
        M6F["frontend/src/features/ai-assistant"]
    end

    subgraph M7["Member 7: Diabetes Module"]
        M7B["backend/app/modules/diabetes"]
        M7F["frontend/src/features/diabetes"]
    end
```

---

## 2. Exact File & Directory Ownership Matrix

| Area | Path Pattern | Owner | PostgreSQL Schema |
|---|---|---|---|
| **Repo Governance & Root Docs** | `AGENTS.md`, `README.md`, `CONTRIBUTING.md`, `TEAM_WORKFLOW.md`, `.gitignore`, `.github/` | **Member 1** | — |
| **Architecture & Contracts** | `docs/architecture/*`, `docs/contracts/*`, `docs/security/*`, `docs/team/*`, `docs/workflows/*` | **Member 1** (Lead maintainer; PR approval required) | — |
| **AI Reference Docs** | `docs/ai/*`, `docs/modules/{document-intelligence,ai-assistant}/AGENT_GUIDE.md` | **Member 6** | — |
| **Infra & Tooling** | `docker-compose.yml`, `.env.example`, `backend/pyproject.toml`, `backend/Dockerfile`, `backend/alembic*`, `frontend/package.json` | **Member 1** | — |
| **Backend Core & Contracts** | `backend/app/main.py`, `backend/app/core/`, `backend/app/shared/`, `backend/app/events/`, `backend/app/api/v1/router.py` | **Member 1** | — |
| **IAM, Orgs, Audit & Condition Registry** | `backend/app/security/`, `backend/app/modules/{organizations,audit,condition_registry}/` | **Member 1** | `iam`, `audit`, `condition_registry` |
| **Patient Core Backend** | `backend/app/modules/patient_core/`, `docs/modules/patient-core/AGENT_GUIDE.md` | **Member 2** | `patient_core` |
| **Document Vault & Review** | `backend/app/modules/documents/` | **Member 2** | `documents` |
| **Medication & Prescriptions** | `backend/app/modules/medication/`, `docs/modules/medication-core/AGENT_GUIDE.md` | **Member 2** | `medication` |
| **Caregivers Backend** | `backend/app/modules/caregivers/` | **Member 2** | `caregivers` |
| **Care Coordination Backend** | `backend/app/modules/coordination/`, `docs/modules/care-coordination/AGENT_GUIDE.md` | **Member 4** | `coordination` |
| **Pro Workspace BFFs** | `backend/app/modules/workspaces/` | **Member 4** | *(stateless facade)* |
| **Cancer Module Backend & UI** | `backend/app/modules/cancer/`, `frontend/src/features/cancer/`, `frontend/tests/cancer/`, `docs/modules/cancer/AGENT_GUIDE.md` | **Member 5** | `cancer` |
| **AI & Extraction Workers** | `backend/app/ai/`, `backend/app/workers/`, `frontend/src/features/ai-assistant/`, `frontend/tests/ai/` | **Member 6** | `ai_assistant` |
| **Diabetes Module Backend & UI** | `backend/app/modules/diabetes/`, `frontend/src/features/diabetes/`, `frontend/tests/diabetes/`, `docs/modules/diabetes/AGENT_GUIDE.md` | **Member 7** | `diabetes` |
| **Frontend Core, Auth & Condition Slot Shell** | `frontend/src/app/layout.tsx`, `(auth)/`, `src/lib/`, `src/components/`, `src/features/conditions/` | **Member 1** | — |
| **Patient & Caregiver UI** | `frontend/src/app/{(patient),(caregiver)}/`, `frontend/src/features/{patient-dashboard,timeline,document-vault,patient-medications,caregiver-access}/`, `docs/modules/{patient-workspace,caregiver-access}/AGENT_GUIDE.md` | **Member 3** | — |
| **Doctor, Clinic & Pharmacy UI** | `frontend/src/app/{(doctor),(clinic),(pharmacy)}/`, `frontend/src/features/{doctor-workspace,clinic-workspace,pharmacy-workspace,care-coordination}/`, `docs/modules/{doctor-workspace,pharmacy-workspace}/AGENT_GUIDE.md` | **Member 4** | — |
| **Cross-Module Integration Tests** | `backend/tests/architecture/`, `backend/tests/contracts/`, `backend/tests/integration/` | **Member 1** (with contributions from owners) | — |

---

## 3. Touchpoints Requiring Two-Party Coordination

Only four controlled touchpoints connect modules across owners:

1. **Mounting a new module router**: Member 1 owns `backend/app/api/v1/router.py` and wires each module's `router.py` (or reviews 1-line router registration PRs).
2. **Alembic migrations**: Each module defines SQLAlchemy models inside its own schema; Member 1 coordinates Alembic revision chain numbering on `develop` so migration heads never diverge!
3. **Frontend slot registration**: Member 3 (`(patient)`) and Member 4 (`(doctor)`) mount Member 1's `<ConditionModulesSlot />` (`features/conditions/`) and Member 6's `features/ai-assistant`; Member 1's slot container imports only the public `index.ts` exports of Member 5 (`features/cancer`) and Member 7 (`features/diabetes`).
4. **Shared contract edits**: Follow the Contract Change Proposal workflow in [TEAM_WORKFLOW.md](../../TEAM_WORKFLOW.md).
