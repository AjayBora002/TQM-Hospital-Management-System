# PDCA (Plan-Do-Check-Act) Continuous Improvement Log

**Course:** BBAT104 — Fundamentals of Total Quality Management  
**Academic Session:** 2026–27  
**Student:** Ajay Bora (Roll No: 2410302008 — Branch: CSE — Section B)  
**Baseline System:** Hospital Management System (Digit 2)  
**Assigned Quality Goal:** Q07 — Improve Data Accuracy  
**Repository Identifier:** `BBAT104_TQM_2410302008` (GitHub: `TQM-Hospital-Management-System`)  

This document logs the continuous-improvement cycles driven by empirical defect logging and Statistical Quality Control (SQC) analysis, fulfilling **Review 4 (CO2 & CO3)** evaluation requirements.

---

## Cycle 1 — Data Entry & Validation Accuracy

### 1. PLAN
- **Defect Analysis:** Pareto analysis based on empirical defect checksheets (`TQM/data/checksheet.csv` — 15 logged entries, 33 total defect occurrences) demonstrated that **Data Entry** defects (14 of 33, 42.4%) and **Validation** defects (14 of 33, 42.4%) comprised **28 of 33 defects (84.8%)**—representing the "vital few" crossing the 80% cumulative threshold at just 2 of 4 defect categories.
- **Root Cause Isolation:** Ishikawa (Fishbone) analysis categorized root causes into:
  - *Software Code:* Unrestricted free-text fields, absence of input masks, lack of dropdown choice constraints.
  - *Process:* Absence of standardized data entry protocols, lack of confirmation prompts before destructive actions.
  - *People:* Operator fatigue and rushing during peak hospital intake.
- **Target Objectives:** Eliminate phone number formatting errors, prevent categorical spelling discrepancies (blood groups/departments), intercept duplicate patient records, and prevent accidental data loss.

### 2. DO
- **Poka-Yoke Input Masking:** Engineered `PhoneMaskEntry` (`src/widgets/phone_mask_entry.py`) to enforce `+91-XXXXX-XXXXX` format and reject non-digit keystrokes.
- **Dropdown List Enforcement:** Replaced all vulnerable text inputs with read-only `Combobox` widgets bound to centralized configuration lists in `src/config.py` for Gender, Blood Group, Department, Shift, and Payment methods.
- **Auto-Complete Lookup:** Built `AutocompleteEntry` (`src/widgets/autocomplete_entry.py`) dynamically querying patient names during registration, appointments, and billing.
- **Confirmation Modals:** Integrated `ConfirmDialog` (`src/widgets/confirm_dialog.py`) requiring explicit modal confirmation before any `UPDATE` or `DELETE`.
- **Immutable Audit Logging:** Activated `log_audit()` across all 8 data models, writing transaction metadata to `audit_log` in SQLite and `TQM/data/audit_logs.csv`.

### 3. CHECK
- Re-tested with a simulated batch of 20 patient registrations and 15 appointment bookings:
  - Phone format errors dropped from 5 logged instances in checksheet to **0**.
  - Categorical typos dropped to **0**.
  - 1 duplicate patient registration attempt was intercepted in real-time by autocomplete before submission.
  - 100% of database mutations were verified captured in the audit log with accurate timestamps.
- **FMEA Verification:** Post-mitigation assessment recalculated the Risk Priority Number (RPN) for phone errors from **280 to 8** (S=8 × O=1 × D=1, **97.1% risk reduction**) and blood group errors from **378 to 9** (S=9 × O=1 × D=1, **97.6% risk reduction**), perfectly matching `TQM/FMEA.md`.

### 4. ACT
- **Standardization:** Adopted the Q07 widget and validation pattern as the mandatory architecture standard for all existing and future modules in the HMS application.
---

## Cycle 2 — Clinical Reliability, Security & Concurrency Hardening (Tasks 1–5)

### 1. PLAN
- **Defect Analysis & Clinical Audit:** Following the deployment of Cycle 1 data entry controls, in-depth clinical audits revealed critical vulnerabilities across operational workflows:
  - *Security Vulnerabilities:* Legacy unsalted SHA-256 password hashes exposed accounts to rainbow table exploitation; lack of CSRF token verification on state-changing API routes left endpoints open to cross-site request forgery; hardcoded default passwords existed in GUI dialogs.
  - *Appointment Double-Booking:* Race conditions allowed concurrent threads to book identical doctor appointment time slots due to missing database-level uniqueness constraints.
  - *Lab Workflow Leakage & Safety:* Samples were collected and processed prior to billing verification (violating rule SR-LAB-05 revenue cycle controls), and unverified diagnostic reports could be prematurely released without pathologist sign-off.
  - *Patient Identity Duplication:* Variant formatting of names and phone numbers led to split charts and fragmented patient histories.
  - *Operational Visibility:* Critical hospital performance metrics (OPD waiting times, doctor cycle times, lab TAT) lacked automated timestamp-derived calculation and SLA breach alerting.
- **Root Cause Isolation:**
  - Database schema lacked partial unique indexes for active appointment slots.
  - State machine transitions for lab orders and appointments were not enforced at the model boundary.
  - Absence of CSRF validation tokens in session and client AJAX headers.
  - Absence of normalized fuzzy duplicate check algorithms before patient record creation.
- **Target Objectives:** Eliminate appointment double-booking, enforce strict medical lab state transitions, protect web API routes with CSRF tokens, prevent patient identity duplication, and compute live operational KPIs strictly from stored timestamps.

### 2. DO
- **Security Hardening (Task 1):** Upgraded `db_manager._hash_pw` to `werkzeug.security` (scrypt/pbkdf2 salted hashes) with transparent on-login legacy hash migration; removed prefilled credentials from `LoginDialog`; integrated session-based CSRF protection enforcing `X-CSRF-Token` validation on all state-changing web API routes (`POST`, `PUT`, `DELETE`, `PATCH`).
- **Appointment Concurrency & Scheduling (Task 2):** Created partial unique index `idx_appointments_doc_slot` on `appointments(doctor_id, appt_date, appt_time) WHERE status NOT IN ('Cancelled','No-show')`; wrapped booking transactions in `BEGIN IMMEDIATE` mapping `sqlite3.IntegrityError` to HTTP 409; implemented `appointment_status_history` and validated transitions (`Scheduled` → `Confirmed` → `Checked-in` → `Waiting` → `In consultation` → `Completed`); added `doctor_schedule` table and derived available slots.
- **Laboratory State Machine & Poka-Yoke (Task 3):** Formalized `LAB_ORDER_STATUS` state machine (`Ordered` → `Billing Pending` → `Paid` → `Sample Pending` → `Collected` → `Processing` → `Verified` → `Released` → `Completed`); enforced rule SR-LAB-05 blocking sample collection while bill remains unpaid; blocked result release before medical verification (`verified_by` and `verified_at`); implemented `lab_status_history`.
- **Patient Identity & Duplicate Prevention (Task 4):** Backfilled unique `uhid` and validated 14-digit `abha_number`; created `patient_identifiers` table (masking Aadhaar, never used as primary key); implemented server-side duplicate check (normalized name+DOB or 10-digit phone) returning HTTP 409 unless `override=true` with audited reason; developed masked input widgets (`AbhaMaskEntry`, `PincodeMaskEntry`, `DateMaskEntry`).
- **Timestamp-Derived KPIs (Task 5):** Engineered `src/models/kpi.py` computing real-time OPD waiting times, doctor cycle times, lab TAT, and appointment no-show rates strictly from stored timestamps; calculated sample count, mean, median, and % breaching configurable thresholds; exposed via `/api/dashboard/kpis` and live UI dashboard cards.

### 3. CHECK
- **Automated Verification:**
  - *Concurrency Test:* Two simultaneous threads attempting to book the identical slot verified that exactly one booking succeeds and the competing thread receives HTTP 409 Conflict.
  - *Lab State Poka-Yoke:* Attempting sample collection on an unpaid order raised `ValidationError` (Rule SR-LAB-05 verified); premature release without verification was blocked.
  - *Duplicate Patient Interception:* Creating a duplicate patient without override was rejected with HTTP 409; creating with `override=true` succeeded and logged the reason in `audit_log`.
  - *CSRF Defense:* State-changing API mutations without valid CSRF header were rejected with HTTP 403 Forbidden.
  - *KPI Mathematical Verification:* Seeded test timestamps validated exact calculations of average, median, and breach percentages without data fabrication.
- **Defect Checksheet & SQC Update:** Logged Cycle 2 defects in `TQM/data/checksheet.csv` and regenerated SQC Pareto (`sqc/pareto_chart.png`) and Fishbone (`sqc/fishbone_diagram.png`) charts.

### 4. ACT
- **Architectural Layering (Task 6):** Refactored `hospital_services_api.py` into a clean service layer (`src/services/hospital_service.py`), replacing 52 raw SQL executes with domain services.
- **Business Continuity & Disaster Recovery (Task 7):** Developed `scripts/restore_backup.py` with automated `PRAGMA integrity_check` validation and atomic restoration; published comprehensive hospital downtime SOP in `docs/DOWNTIME_PLAN.md`.
- **Quality System Institutionalization (Task 8):** Synchronized FMEA risk audit matrices (`docs/FMEA_RiskAudit.xlsx` and `TQM/FMEA.md`), achieving >90% RPN risk reduction across all identified clinical failure modes.

---

---

## Cycle 3 — Governance, Specialty Workflows & Clinical Safety Net (Phases 1–7)

### 1. PLAN
- **Audit & Gap Identification:** Full-role Playwright crawl (`tests/audit_crawl.py`) and stakeholder review identified gaps in: Four-Eyes Separation of Duties (SoD), tamper-evident audit hash chaining, L1 Executive zero-PII isolation, specialty clinical note templates, early-warning clinical deterioration (NEWS2), critical diagnostic SLA tracking, prescribing DDI/duplicate/max-dose checks, and Data Quality Index (DQI) per-module/per-user visibility.
- **Target Objectives:** Achieve `0` crawl defects across all roles, enforce server-side Four-Eyes SoD and immutable SHA-256 audit chain, deploy automated NEWS2 & critical-value alerts, enforce prescribing override documentation, and reach `>= 95%` DQI visibility with `<= 5` clicks for core workflows.

### 2. DO
- **Governance & Audit Hardening:** Implemented SHA-256 `audit_logs` hash chain with SQLite `UPDATE`/`DELETE` prevention triggers, Four-Eyes `pending_approvals` queue (`403 SELF_APPROVAL_FORBIDDEN`), L1 `Hospital Owner` zero-PII isolation, and `Hospital Profile` / `OPD Desks` / `Tariffs` masters.
- **Clinical Safety Net & DQI Command Centre:** Built `compute_news2_score()`, `CRITICAL_LAB`/`CRITICAL_RADIOLOGY` 15m SLA alerts, `PrescribingSafetyConflict` (DDI + duplicate therapy + max-dose -> HTTP `409` requiring `override_reason`), `patient_merge_history` with 24h Undo, Auto-CAPA (48h SLA) on patient feedback `<= 2`, and live SPC/Pareto charts.
- **Usability & Accessibility:** Enforced `<= 5` clicks for core tasks across 6 roles, `>= 44px` touch targets at `390px`, WCAG AA contrast `>= 4.5:1` in light/dark themes, and `0` horizontal overflow at `390/820/1440px`.

### 3. CHECK
- **Automated Verification:** `246` unit & integration tests passing, Playwright UX & role tests (`5/5`) passing with `0` console/HTTP errors, and `16/16` FMEA failure modes mitigated (`>90%` RPN reduction).

### 4. ACT
- **Standardization:** Locked all Phase 1–7 quality gates into CI-ready test suites (`tests/test_*.py` + `tests/audit_crawl.py`) and updated `docs/FMEA_RiskAudit.xlsx`, `docs/STAKEHOLDER_PLAN.md`, `docs/FEATURE_AUDIT.md`, and `docs/UX_AUDIT.md`.

---

---

## Defect Trend Analysis (Review 4 Evaluation Metric)

| Metric / Defect Mode | Pre-Control Status (Baseline) | Post-Control Status (After Q07) | Improvement (% Reduction) |
|---|:---:|:---:|:---:|
| Malformed Phone Numbers | 5 defects logged | 0 | **100% Reduction** |
| Free-text Typographical Errors | 5 defects logged | 0 | **100% Reduction** |
| Duplicate Patient Charts Created | 2 defects logged | 0 (caught pre-submit) | **100% Intercepted** |
| Accidental Record Deletions | 3 UI defects logged | 0 (modal blocked) | **100% Eliminated** |
| Untraceable Record Mutations | 1 defect logged | 0 (all logged) | **100% Traceability** |
| Overall RPN (Top Failure Mode) | **280** | **8** | **97.1% Risk Reduction** |
