# Enterprise Role-Based Access Control (RBAC) Matrix
**Hospital Management System (HMS) | BBAT104 Course Project**  
**Quality Goal:** Q07 - Improve Data Accuracy | **Author:** Ajay Bora (CSE-B)

---

## 1. Executive Summary & Security Model

The Hospital Management System implements a multi-tier, zero-trust security architecture enforcing **Server-Side Role-Based Access Control (RBAC)** on every REST API route and database transaction. 

### Core Architectural Principles:
1. **Server-Side Enforcement**: Permissions are evaluated on the backend using the `@require_permission(module, action)` decorator in `src/auth/permissions.py`. Frontend navigation hiding and field disabling are strictly for user experience; unauthorized requests receive an immediate `403 Forbidden` response.
2. **Audit Logging of Access Violations**: Every `403 Forbidden` attempt and security violation is logged immutably into `access_control` and the SQLite audit log with client IP, timestamp, role, target module, and action.
3. **Session Security & Timeout**: Sessions expire automatically after **15 minutes of user inactivity** with a proactive 2-minute client-side warning banner. 
4. **Brute-Force Protection**: After **5 consecutive failed login attempts**, the account is temporarily locked for 15 minutes, recorded in the `login_attempts` audit table.
5. **No Universal Fallbacks**: Unauthenticated requests to `/api/auth/current` or `/api/auth/me` return `401 Unauthorized` (no silent Admin fallback).
6. **Hard Clinical Restrictions**: Administrators have configuration and user management rights but are strictly barred from creating, editing, or deleting patient medical/clinical records (`create`, `edit`, `delete` on `clinical`).
7. **Principle of Least Privilege**: 
   - Cashiers and Billing Officers cannot access clinical notes or medical histories.
   - Receptionists cannot create doctor profiles or issue clinical consultation tokens; they handle front-office registration, appointment booking, fee collections, and slips.
   - OPD Desk Attendants only access and control queues for their assigned departments (`user_departments`).
   - Lab Technicians and Radiologists can report and verify diagnostics but cannot modify doctor prescriptions.
   - Nurses can record vitals and execute administered clinical orders but cannot create new consultation encounters or physician diagnosis entries.

---

## 2. 21 Stakeholder Roles & Access Rights Matrix

Legend:
- `V`: **View / Read**
- `C`: **Create**
- `E`: **Edit / Update**
- `D`: **Delete**
- `A`: **Approve / Verify**
- `-`: **No Access (HTTP 403 Forbidden)**

| # | Stakeholder Role | Front Office | Clinical Care | Diagnostics (LIS/Blood) | Inpatient (IPD) | Pharmacy & Supply | Finance & Billing | Support Services | People & HR | Quality & Governance | System Admin | Patient Portal |
|---|------------------|:------------:|:-------------:|:-----------------------:|:---------------:|:-----------------:|:-----------------:|:----------------:|:-----------:|:--------------------:|:------------:|:--------------:|
| 1 | **Administrator** | V, C, E, D | V *(Read Only)* | V, C, E, D | V, C, E, D | V, C, E, D | V, C, E, D | V, C, E, D | V, C, E, D | V, C, E, D | **V, C, E, D, A** | - |
| 2 | **Hospital Manager** | V | V | V | V | V, A | V, A | V, A | V, A | **V, A** | V | - |
| 3 | **Doctor** | V, C | **V, C, E** | V, C | V, C, E | V, C | V | V | V | V, C | - | - |
| 4 | **Nurse** | V | V, E | V | **V, C, E** | V | V | V, E | V | V, C | - | - |
| 5 | **Ward Manager** | V | V | - | **V, C, E, A** | V | V | V, E | V | V | - | - |
| 6 | **Receptionist** | **V, C, E** | - | - | V, C | - | V, C | V | - | - | - | - |
| 7 | **Lab Technician** | - | V | **V, C, E, A** | - | - | - | - | - | V | - | - |
| 8 | **OPD Desk Attendant** | V, C, E | - | - | - | - | - | - | - | - | - | - |
*(Note: Pharmacy retail inventory & stock dispensing is out of scope; future phase. Replaced by a read-only Drug Formulary and department OPD token counters).*
| 9 | **Cashier** | V | - | - | V | V | **V, C, E** | - | - | - | - | - |
| 10 | **Patient** | V, C | - | - | - | - | V | - | - | - | - | **V, C** |
| 11 | **Quality Manager** | V | V | V | V | V | V | V | V | **V, C, E, A** | V | - |
| 12 | **Radiologist** | - | **V, C, E, A** | V | - | - | - | - | - | V | - | - |
| 13 | **OT Manager** | - | **V, C, E, A** | - | V | V | - | V | V | V | - | - |
| 14 | **Blood Bank Tech** | - | V | **V, C, E, A** | - | - | - | - | - | V | - | - |
| 15 | **Housekeeping Sup.**| - | - | - | V, E | - | - | **V, C, E, A** | V | V | - | - |
| 16 | **Biomedical Engineer**| - | - | - | - | V | - | **V, C, E, A** | - | V | - | - |
| 17 | **HR Manager** | - | - | - | - | - | - | V | **V, C, E, A** | V | - | - |
| 18 | **Store Manager** | - | - | - | - | **V, C, E, A** | V | V | - | V | - | - |
| 19 | **Insurance Desk** | V | - | - | V | - | **V, C, E, A** | - | - | V | - | - |
| 20 | **Ambulance Disp.** | V | - | - | - | - | - | **V, C, E, A** | - | V | - | - |
| 21 | **Dietitian** | - | V | - | V | - | - | **V, C, E, A** | - | V | - | - |

---

## 3. Row-Level Security (RLS) & Compartmentalization

In addition to modular permissions, the following data-isolation rules are enforced in the API query layers:

1. **Patient Data Isolation**:
   - When authenticated as a `Patient`, database queries automatically filter records by `session["patient_id"]` or linked user UHID. Patients can only query their own appointments, invoices, prescriptions, and verified/released laboratory reports. Unreleased preliminary lab results remain invisible.
2. **Doctor Patient Scoping & Break-Glass Protocol**:
   - Under standard operations, Doctors can view and update records for patients actively assigned to their consultations, OPD tokens, surgical lists, or inpatient beds.
   - For emergency resuscitation or cross-department consultation, a **Break-Glass Access** mechanism requires the doctor to supply a mandatory clinical justification string. The break-glass invocation is permanently logged in the audit trail with an alert flag.
3. **Nursing Station Ward Scoping**:
   - Nurses can only access bed boards, medication administration records (MAR), and clinical orders for patients admitted to their assigned clinical department or ward.
4. **Cashier vs. Clinical Separation**:
   - Billing personnel can query line items, procedure codes, diagnostic billing amounts, and pharmacy pricing, but the API suppresses clinical SOAP notes, psychiatric evaluations, and sensitive diagnosis strings.
5. **Department OPD Desk Scoping (`user_departments`)**:
   - OPD Desk Attendants see and act exclusively on queues matching their assigned departments via `user_departments`. Cross-department queue queries or token actions return HTTP 403 and are audited as `[FORBIDDEN_ACCESS]`.
6. **Doctor Department Scoping**:
   - Doctors only see waiting queue patients checked in for their assigned department(s).

---

## 3.5 Role-Specific Dashboard Widgets & Server-Side Filtering (`DASHBOARD_WIDGETS`)

`/api/dashboard/stats`, `/api/dashboard/widgets/<widget_name>`, and `/api/dashboard/kpis` enforce role scoping strictly on the backend using `src/config.py::DASHBOARD_WIDGETS` and `src/models/kpi.py`:

| Role | Dashboard Title | Allowed Server Widgets | Explicitly Blocked (HTTP 403 + Audit) |
|---|---|---|---|
| **Receptionist** | Front Desk Overview | `today_appointments`, `checkins_waiting`, `registrations_today`, `no_show_rate` | Revenue, collections, clinical labs, quality/DPMO |
| **OPD Desk Attendant** | OPD Desk Overview | `department_queue`, `opd_waiting_time` (dept scoped), `next_token` | Other departments, revenue, quality |
| **Doctor** | Clinical Overview | `my_appointments_today`, `my_queue`, `my_avg_cycle_time`, `my_pending_lab_results` | Hospital revenue, billing, quality CAPA |
| **Nurse / Ward Manager** | Nursing Station / Ward Overview | `ward_bed_occupancy`, `pending_nursing_tasks`, `medication_due` | Billing/revenue, quality DPMO |
| **Lab Technician** | Lab Overview | `pending_samples`, `lab_tat`, `lab_tat_breaches`, `critical_lab_values` | Revenue, billing, appointments |
| **Cashier** | Billing & Collections Overview | `unpaid_bills`, `today_collections`, `pending_insurance_claims` | Clinical queues, lab values, quality |
| **Quality Manager** | Quality & TQM Overview | `opd_waiting_time`, `lab_tat`, `no_show_rate`, `dpmo_sigma`, `open_capa`, `defect_pareto` | Patient revenue ledgers |
| **Hospital Manager / Admin** | Hospital Operations / Command Overview | All hospital-wide KPIs, bed occupancy, revenue, queues, breakdowns, audit | N/A |
| **Patient** | My Health Portal Overview | `my_upcoming_appointments`, `my_recent_reports`, `my_unpaid_bills` (own records only) | All other patients & hospital metrics |
| **Other Roles (Default)** | `<Role> Workspace Overview` | `welcome_modules` (links strictly to role's permitted modules) | All KPI/revenue/quality widgets |

Direct queries to unauthorized widgets (e.g. `GET /api/dashboard/widgets/revenue` or `/api/dashboard/stats?widget=dpmo_sigma` by a Receptionist) immediately return **HTTP 403 Forbidden** and record a `FORBIDDEN_ACCESS` entry in `audit_log`.

---

## 4. Verification & Testing Evidence

The RBAC implementation is validated by automated test suites in `tests/test_rbac_matrix.py`:
- `test_unauthenticated_requests_fail_with_401`: Verifies that requests without valid session tokens receive HTTP 401 across endpoints.
- `test_complete_21_role_matrix_coverage`: Iterates through all 21 stakeholder personas, asserting that each role receives HTTP 403 on at least 3 unauthorized endpoints while successfully accessing authorized endpoints (HTTP 200).
- `test_admin_clinical_restriction`: Ensures administrators cannot post new consultations or modify clinical encounters.
- `test_audit_logging_on_forbidden_access`: Asserts that security rejections write an audit entry with `[FORBIDDEN_ACCESS]` details.

