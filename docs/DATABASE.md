# WASSEL CARE — Database

Source of truth: `backend/app/models/*` (SQLAlchemy 2, lead-owned) → migration
`backend/migrations/versions/0001_initial_schema.py`. Target: **PostgreSQL 16**; SQLite for tests
and zero-setup development. 17 tables, all names from the naming convention of
`app.database.base` (`pk_<table>`, `fk_<table>_<column>_<referred>`, `uq_<table>_<column>`,
`ck_<table>_<name>`, `ix_<table>_<column>`).

## 1. Entity-relationship diagram

```mermaid
erDiagram
  users ||--o| patient_profiles : "has (CASCADE)"
  users ||--o| doctor_profiles : "has (CASCADE)"
  specialties ||--o{ doctor_profiles : "specialty_code (SET NULL)"
  healthcare_centers ||--o{ doctor_profiles : "practice_center (SET NULL)"
  healthcare_centers ||--o{ healthcare_services : "offers (CASCADE)"
  specialties ||--o{ healthcare_services : "specialty_code (RESTRICT)"
  users ||--o{ healthcare_centers : "verified_by (SET NULL)"
  users ||--o{ consultations : "patient (CASCADE) / doctor (SET NULL)"
  healthcare_centers ||--o{ consultations : "center (SET NULL)"
  consultations ||--o{ medical_documents : "consultation (SET NULL)"
  users ||--o{ medical_documents : "patient (CASCADE)"
  users ||--o{ care_plans : "patient (CASCADE) / author (SET NULL)"
  consultations ||--o{ care_plans : "consultation (SET NULL)"
  care_plans ||--o{ appointments : "care_plan (SET NULL)"
  users ||--o{ appointments : "patient (CASCADE)"
  users ||--o{ reminders : "patient (CASCADE)"
  appointments ||--o{ reminders : "appointment (SET NULL)"
  care_plans ||--o{ reminders : "care_plan (SET NULL)"
  users ||--o{ consultation_preparations : "patient (CASCADE)"
  appointments ||--o{ consultation_preparations : "appointment (SET NULL)"
  users ||--o{ access_permissions : "patient / grantee (CASCADE)"
  access_permissions ||--o{ permission_documents : "CASCADE"
  medical_documents ||--o{ permission_documents : "CASCADE"
  access_permissions ||--o{ permission_preparations : "CASCADE"
  consultation_preparations ||--o{ permission_preparations : "CASCADE"
  users ||--o{ ai_interactions : "user (SET NULL)"
  users ||--o{ audit_logs : "actor / patient (SET NULL)"

  users { int id PK
    string email UK
    string role "patient|doctor|caregiver|admin"
    int token_version }
  healthcare_centers { int id PK
    string name
    string governorate
    string verification_status "synthetic_demo|unverified|verified|rejected"
    string source }
  healthcare_services { int id PK
    int center_id FK
    string specialty_code FK
    datetime availability_verified_at "verified only when set" }
  medical_documents { int id PK
    int patient_id FK
    string stored_filename UK "random, Fernet-encrypted file"
    string sha256
    text text_content }
  access_permissions { int id PK
    int patient_id FK
    int grantee_id FK
    datetime expires_at
    datetime revoked_at }
  audit_logs { int id PK
    int actor_id FK
    int patient_id FK
    string action
    json details "ids/flags only" }
```

## 2. Tables

| Table | Purpose | Key columns / constraints / indexes |
|---|---|---|
| `users` | accounts of every role | `email` unique index; `role` enum + index; `token_version` (bumped on password change/deactivation invalidates JWTs); `is_active` |
| `patient_profiles` | minimal patient data (PK = `user_id`) | `birth_year` CHECK 1900–2100; `governorate`, `city`; `accessibility_needs` JSON (preference codes) |
| `doctor_profiles` | doctor data (PK = `user_id`) | `specialty_code` → specialties; `verification_status` (pending/verified/rejected, indexed); `verified_by_id`; `practice_center_id` |
| `specialties` | closed vocabulary (`app.core.taxonomy`) | `code` unique; names fr/en/ar; `synonyms` JSON |
| `healthcare_centers` | directory entries with provenance | `source` NOT NULL, `source_url`; `verification_status` (indexed); `lat/lon` CHECK ranges + `coordinates_are_approximate`; nullable booleans (wheelchair, public transport, parking, CNAM) where **NULL = unknown**; indexes on name, type, governorate, city, is_active |
| `healthcare_services` | what a centre offers | `specialty_code` (RESTRICT: a specialty in use cannot be deleted); `service_type`; `availability_verified_at` (availability is "verified" only when set) |
| `consultations` | past/planned consultations of a patient | `consulted_at` (indexed); `source` patient/clinician; `is_simulated` |
| `medical_documents` | uploaded files (metadata + extracted text) | `stored_filename` unique (random `<32 hex>.bin`, file encrypted with Fernet in `STORAGE_DIR`); `sha256`, `size_bytes`, `mime_type`; `text_source` / `ocr_status`; validated `ai_summary` JSON |
| `care_plans` | follow-up instructions | `author_role` + `author_name` snapshot (provenance kept if the author is deleted); `follow_up_date` (indexed) |
| `appointments` | the patient's own records (`patient_recorded`) or demo data (`simulated_demo`) — never real bookings | `scheduled_at` (indexed), `status`, `kind` |
| `reminders` | patient reminders | `remind_at` (indexed), optional appointment / care plan |
| `consultation_preparations` | patient inputs, validated AI draft, edited content | `inputs`, `ai_draft`, `content`, `ai_meta`, `validation` JSON; `status` draft/ready |
| `access_permissions` | consent grants | active = `revoked_at IS NULL` and (`expires_at` NULL or future); flags `share_followup`, `can_download`, `can_add_careplan`; composite index `ix_access_permissions_pair (patient_id, grantee_id)` |
| `permission_documents`, `permission_preparations` | items listed in a grant | composite PK; CASCADE on both sides |
| `ai_interactions` | one row per LLM call | kind, model, prompt version, status, latency, `input_chars` + `input_sha256`, validated `output` |
| `audit_logs` | append-only security log | `action`, `outcome`, `details` JSON; indexes `(patient_id, created_at)`, `(actor_id, created_at)`, `created_at`, `action` |

Enums are stored as `VARCHAR(32)` + a CHECK constraint named `ck_<table>_<enum>` (e.g.
`ck_users_role`): portable, no PostgreSQL `CREATE TYPE`, values frozen per migration.
Defaults (`created_at`, flags, statuses) are applied by the ORM (no server defaults), exactly as
in the models.

**ON DELETE rules.** Patient-owned rows (`patient_id`) and profiles: `CASCADE` (deleting an
account deletes the patient's data; the API also deletes the encrypted files). Optional references
(doctor, centre, consultation, appointment, care plan, author, verifier, audit actor/patient,
AI user): `SET NULL`. Grant items: `CASCADE`. `healthcare_services.specialty_code`: `RESTRICT`.

## 3. Data minimisation

* No raw AI prompt or medical text in `ai_interactions` (length + SHA-256 only, plus the validated
  structured output); no medical content in `audit_logs.details` (ids, flags, reasons).
* Document files never in the database and never in clear on disk (Fernet, random names, served
  only through checked endpoints); the database keeps metadata + extracted text for search/summary.
* Patient profile = birth year (not a full date), governorate/city, accessibility needs.
* Admins have no endpoint returning medical content (enforced in the API, not by the schema).

## 4. Time

All instants are `TIMESTAMP WITH TIME ZONE` on PostgreSQL and naive-UTC `DATETIME` on SQLite;
`UTCDateTime` always returns aware UTC datetimes in Python. Use `app.core.time.utcnow()`.
Calendar dates (`document_date`, `follow_up_date`) are plain `DATE`. Tunisia is UTC+1 all year;
naive client datetimes are interpreted as Africa/Tunis. The embedded server runs with
`timezone = 'UTC'`, like the official Docker image.

## 5. SQLite vs PostgreSQL

| | PostgreSQL 16 (target) | SQLite (tests / zero-setup) |
|---|---|---|
| JSON columns | `JSONB` | `JSON` (text) |
| Datetimes | `timestamptz` | naive UTC, re-tagged UTC on load |
| Foreign keys | always enforced | enforced by `build_engine` (`PRAGMA foreign_keys=ON`); deliberately **off** during migrations (batch mode recreates tables) |
| ALTER TABLE | native | via Alembic batch mode (`render_as_batch=True` in `env.py`) |
| Case-insensitive search | `lower()` follows the server locale | `lower()` is ASCII-only |

The test suite runs on in-memory SQLite by default and on PostgreSQL with `TEST_DATABASE_URL`.

## 6. Migrations (Alembic)

```powershell
cd backend
.venv\Scripts\python -m alembic upgrade head                         # DATABASE_URL from ../.env
.venv\Scripts\python -m alembic -x url=sqlite:///./other.db upgrade head  # another database
.venv\Scripts\python -m alembic revision --autogenerate -m "add x"   # after changing app/models
.venv\Scripts\python -m alembic downgrade -1
.venv\Scripts\python -m alembic upgrade head --sql                   # SQL script, no connection
```

* URL: `-x url=...` or `get_settings().database_url`. Never stored in `alembic.ini`.
* `env.py` renders the custom types as frozen SQLAlchemy types (`UTCDateTime` →
  `sa.DateTime(timezone=True)`, `JSONType` → `sa.JSON().with_variant(postgresql.JSONB(), "postgresql")`,
  enums → `sa.Enum(<values>, native_enum=False, create_constraint=True, length=32)`); new revision
  files are formatted by ruff (post-write hook). Review every autogenerated file (names, ON DELETE,
  data migrations) and keep the history linear.
* `tests/test_migrations.py` proves `upgrade head` = `Base.metadata` (alembic `compare_metadata`
  with type and server-default comparison + a reflected snapshot of columns, PK, FK/ON DELETE,
  indexes, unique and CHECK constraints compared with `create_all`), then `downgrade base`; the
  PostgreSQL variant runs in throw-away databases when `TEST_DATABASE_URL` is set.

## 7. PostgreSQL without Docker (embedded server)

```powershell
cd backend
.venv\Scripts\python scripts\bootstrap_env.py         # once: ../.env (POSTGRES_PASSWORD, secrets)
.venv\Scripts\python scripts\dev_postgres.py start    # 127.0.0.1:54329, keeps running in background
.venv\Scripts\python scripts\dev_postgres.py status
$env:TEST_DATABASE_URL = (.venv\Scripts\python scripts\dev_postgres.py url --test)
.venv\Scripts\python -m pytest -m "not ollama"         # whole suite on PostgreSQL
Remove-Item Env:TEST_DATABASE_URL
.venv\Scripts\python scripts\dev_postgres.py stop
```

PostgreSQL 16.2 binaries from the `pgserver` wheel, data in `.tools/pgdata` (gitignored),
SCRAM password authentication, loopback only. `start` creates `<POSTGRES_DB>` and
`<POSTGRES_DB>_test`. The wheel lacks PostgreSQL's time-zone database: the first `start` copies it
from the `tzdata` package into the wheel's `share/postgresql/timezone`. Same credentials and address
as the compose `db` service, so `.env`'s `DATABASE_URL` works with either. To start from scratch:
`stop`, delete `.tools/pgdata`, `start` (needed after changing `POSTGRES_PASSWORD`).
The server outlives the command but not the terminal session that launched it (closing that
session or rebooting triggers a fast shutdown): run `start` again; `status` tells.

## 8. Synthetic seed and demo accounts

`backend/scripts/seed.py` (data in `seed_data.py`, files in `backend/demo_data/documents/` generated by
`make_demo_documents.py`). Runs `alembic upgrade head`, then seeds in one transaction; idempotent
(taxonomy synchronised, centres matched by name, users by e-mail, each story created once). Refuses
to run when `ENVIRONMENT=production` or `DEMO_PASSWORD` is missing/weak; prints counts and e-mails,
never the password. **No audit history and no AI output are seeded.**

* **Directory**: 25 specialties; 51 fictional centres covering the 24 governorates (155 services, 2–6
  per centre), all `synthetic_demo`, source "WASSEL CARE — jeu de données synthétique v1
  (établissements fictifs)", names "… Démo … (fictif/fictive)", coordinates = governorate reference
  point + small offset (approximate), phone null or "+216 00 000 0NN (fictif)", texts marked
  "(donnée fictive)", accessibility flags mixing true/false/unknown, `availability_verified_at`
  always null. Storyline: no cardiology/neurology in Gafsa (nearby fallback: Kasserine, Sidi Bouzid,
  Gabès…); 4 cardiology centres in Tunis with different transport/wheelchair/CNAM/language values;
  Sousse telemedicine diabetes follow-up programme; primary care in every interior governorate;
  laboratory + radiology in several interior governorates.
* **Demo accounts** (password = `DEMO_PASSWORD` of your `.env`): `patient.demo@example.com` (Salma Démo,
  Gafsa, 1968, needs public transport), `patient2.demo@example.com` (Hédi Démo, Kasserine),
  `dr.demo@example.com` (Dr Karim Démo, cardiology, verified, Tunis), `dr.endo.demo@example.com`
  (Dr Leila Démo, endocrinology-diabetology, verified, Sousse), `dr.pending.demo@example.com`
  (Dr Sami Démo, pending verification), `aidant.demo@example.com` (Youssef Démo, caregiver),
  `admin.demo@example.com` (Admin Démo).
* **Salma's story (simulated)**: GP visit in Gafsa → lab results → cardiology visit with Dr Karim
  Démo (dates of the demo documents, 03/09, 24/09 and 02/10/2026, while they are 20–100 days old;
  otherwise shifted relative to today); 3 documents stored encrypted (cardiology report PDF, lab
  results PDF, prescription PNG with `ocr_status=unavailable`); doctor care plan "Contrôle
  cardiologique" (+4 months) and a patient-authored item; one past and one upcoming
  `simulated_demo` appointment; 2 reminders; a `ready` consultation preparation containing only
  patient-origin items (`ai_draft`/`ai_meta` null); grants: active → Dr Karim (2 documents + the
  preparation, follow-up, care-plan writing, no download, 30 days), active → Youssef (follow-up),
  revoked → Dr Leila. Hédi: 1 document + active grant to Dr Leila.

## 9. Resetting safely

```powershell
.venv\Scripts\python scripts\seed.py --reset --yes-delete-everything
```

Drops every application table and `alembic_version`, deletes the encrypted files referenced by the
dropped documents (never the whole storage directory), re-applies the migrations and re-seeds.
`--reset` without the confirmation flag is refused; the script never runs in production.
