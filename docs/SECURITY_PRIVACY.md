# Security, Privacy & Governance Controls

1. **Authentication & Password Hashing:** Passwords are hashed using `bcrypt` via `db_manager._hash_pw` / `_verify_pw`. Session cookies are `HttpOnly` and `SameSite=Lax`. Forced password change (`must_change_password`) is enforced after admin password resets.
2. **CSRF Protection:** All mutating endpoints (`POST`, `PUT`, `PATCH`, `DELETE`) require a valid `X-CSRF-Token` issued by `GET /api/auth/csrf-token`.
3. **Fine-Grained RBAC (Deny-by-Default):** Every protected API route is decorated with `@require_permission(...)` or `@require_any_permission(...)` backed by `ROLE_PERMISSIONS` across 34 roles in `src/auth/permissions.py`. Continuous verification is enforced by `scripts/rbac_audit.py` (`FAILURES=0`, `undeclared=0`).
4. **Segregation of Duties (Four-Eyes SoD):** High-risk actions (`BILL_DISCOUNT`, `BILL_REFUND`, `RESTORE_BACKUP`, `PATIENT_MERGE`, `LEAVE_OVERRIDE`) enter `pending_approvals` and cannot be approved by the requester (`403 SELF_APPROVAL_FORBIDDEN`).
5. **Break-Glass Emergency Access:** Clinicians can invoke `POST /api/patients/<id>/break-glass` with a mandatory reason for time-bound emergency access, recorded in `break_glass_logs` and `audit_log`.
6. **Executive Zero-PII Redaction:** The `Hospital Owner` (L1) dashboard returns aggregated KPIs and financial totals only, with zero patient PII. Cashiers and Receptionists have clinical fields (`diagnosis`, `allergies`, `clinical_notes`) stripped from billing responses.
7. **Tamper-Evident Audit Trail:** `audit_log` maintains a SHA-256 hash chain (`prev_hash` -> `entry_hash`) across mutations and RBAC denials.
8. **Synthetic Data Boundary:** All demo/seeded records in `seed_showcase_data` and `scripts/smoke_check.py` are strictly synthetic.
