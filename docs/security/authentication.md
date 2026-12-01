# Authentication & Active Workspace Context

Owned by `backend/app/security/` and `frontend/src/lib/auth/` (**Member 1**).

---

## 1. Authentication Flow

1. Users authenticate via `POST /api/v1/auth/login` (`email` or `phone` + `password`).
2. Server hashes passwords using `Argon2id` (or `bcrypt` fallback via `passlib`/`pwdlib`).
3. Server issues:
   - Short-lived **Access Token** (JWT, HS256/RS256, 15–30 min TTL) containing `sub` (`user_id`), `jti`, `iat`, `exp`, and `memberships_version`.
   - **Refresh Token** (opaque or signed token stored hashed in DB for revocation on logout/password reset).
4. Login response also returns the user's eligible **Workspace Contexts** (e.g., `patient` profile ID if claimed, plus `OrganizationMembership[]` with `(org_id, org_name, role)` and active caregiver grants).

---

## 2. Multi-Role & Multi-Organization Switching

Because a single person can be both a **Doctor** at Clinic A and a **Patient** managing their own health (`WaselCare_Full_System_Architecture.md` Section 2):

1. Every authenticated API request specifies the active workspace context via headers (or defaults cleanly when the user holds only one role):
   - `X-Active-Role`: e.g., `patient`, `clinician`, `pharmacist`, `caregiver`, `clinic_staff`
   - `X-Organization-Id`: required when `X-Active-Role` is `clinician`, `pharmacist`, or `clinic_staff`
   - `X-Access-Purpose`: optional explicit purpose (`treatment`, `dispensing`, `caregiver_support`, `self_management`)
2. **Server Verification**: `get_actor_context()` dependency **never trusts headers blindly**—it queries `iam.organization_memberships` / `patient_core.patients` to verify the user actually holds an `active` membership for that `(role, organization_id)` pair. Invalid combinations fail with `403 ACCESS_DENIED_ROLE`.

---

## 3. Password & Token Security Requirements

- Never store plaintext passwords, refresh tokens, prescription verification codes, or caregiver invitation tokens—store cryptographic hashes (`Argon2id` for passwords; `SHA-256` + server salt for high-entropy single-use tokens).
- Never embed clinical data (diagnoses, patient names, allergies) inside JWT claims.
