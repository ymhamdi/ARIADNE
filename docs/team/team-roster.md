# Team Roster & Role Assignment

Update the **Developer Name** and **GitHub Handle** columns once teammates claim their workstreams. No architecture or code files need to change when reassigning names.

---

## Seven-Member Workstream Roster

| Workstream | Role Title | Developer Name | GitHub Handle | Primary Scope | Assignment Guide |
|---|---|---|---|---|---|
| **Member 1** | Platform & Integration Lead | *TBD — Member 1* | `@member-1` | Shared contracts, Auth/IAM/RBAC/Consent, Orgs, Audit, Event Bus, Condition Registry, Infra, Frontend Auth & UI Kit | [member-01-platform.md](assignments/member-01-platform.md) |
| **Member 2** | Patient Core Backend | *TBD — Member 2* | `@member-2` | Patient Core, Timeline projection, Document Vault & Fact Review, Medication/Prescriptions/Dispensing, Caregivers backend | [member-02-patient-core.md](assignments/member-02-patient-core.md) |
| **Member 3** | Patient Frontend | *TBD — Member 3* | `@member-3` | Patient Dashboard, Timeline UI, Document Upload & Fact Review UI, Patient Meds UI, Caregiver Grants & View | [member-03-patient-frontend.md](assignments/member-03-patient-frontend.md) |
| **Member 4** | Professional Workspaces | *TBD — Member 4* | `@member-4` | Care Coordination backend (`CarePlan`, `CareTask`, `Appointment`, `Referral`), Workspace BFF APIs, Doctor/Clinic/Pharmacy portals | [member-04-professional-workspaces.md](assignments/member-04-professional-workspaces.md) |
| **Member 5** | Cancer Module | *TBD — Member 5* | `@member-5` | Cancer backend (`cancer` schema: treatment plans, chemo cycles, sessions, symptoms, oncology follow-ups) + `<CancerCasePanel />` UI | [member-05-cancer-module.md](assignments/member-05-cancer-module.md) |
| **Member 6** | AI Engineering | *TBD — Member 6* | `@member-6` | AI Infrastructure (Model Gateway, Registry, Eval), Code Orchestrator, Doc Intelligence OCR/Extraction, RAG, AI UI widgets | [member-06-ai-engineering.md](assignments/member-06-ai-engineering.md) |
| **Member 7** | Diabetes Module | *TBD — Member 7* | `@member-7` | Diabetes backend (`diabetes` schema: monitoring plans, glucose readings, trend stats, HbA1c, diabetes follow-ups) + `<DiabetesCasePanel />` UI | [member-07-diabetes-module.md](assignments/member-07-diabetes-module.md) |

---

## Future / Unassigned Extensions

- **Insurance / Claims Module (`claims/`)**: Intentionally deferred post-MVP (`ADR-007`). Do not assign or implement during Phases 2–5 unless explicitly promoted after core milestones pass.
