# Software Requirements Specification

## 1. Introduction

The Hospital Management System is a software application for managing hospital records and workflows while applying TQM principles with a focus on improving data accuracy.

## 2. Scope

### In Scope

- Patient registration and records (institutional UHID)
- Doctor roster, specialties, and department directory
- Appointment scheduling linking patients and doctors
- Department-level OPD desks (token counters) with sequential token generation (<DEPT>-NNN), department scoping, call-next patient queue, and public digital waiting room display boards
- Room and ward management
- Staff administration
- Read-only Drug Formulary and allergy-checked e-Prescriptions (printable for outside retail fulfillment)
- Billing and invoicing
- Input masking
- Dropdown validation
- Auto-complete search
- Confirmation modals
- Audit logging
- Defect checksheet

### Out of Scope / Future Phase

- **Pharmacy dispensing and retail medicine inventory stock**: Pharmacy/inventory is out of scope; future phase. Replaced by a standardized read-only hospital Drug Formulary for electronic prescriptions. Prescriptions are printable so patients purchase medications externally.
- Biometric hardware integration
- Direct bank payment gateways (simulated via Cashier ledger)
- Native mobile application

These may be considered separately only if required later.

## 3. Functional Requirements

| ID | Requirement |
|---|---|
| FR-01 | The system shall allow authorized users to register and manage patient records. |
| FR-02 | The system shall allow authorized users to manage doctor and department records. |
| FR-03 | The system shall allow appointment scheduling linking patients and doctors. |
| FR-04 | The system shall manage room availability and occupancy status. |
| FR-05 | The system shall manage staff records with role and shift assignments. |
| FR-06 | The system shall maintain a read-only Drug Formulary and autocomplete medications for e-prescriptions. |
| FR-07 | The system shall generate itemized bills and track payment status. |
| FR-08 | The system shall enforce phone number formatting through input masking. |
| FR-09 | The system shall restrict categorical fields to validated dropdown lists. |
| FR-10 | The system shall provide auto-complete suggestions during patient search. |
| FR-11 | The system shall require explicit confirmation before update or delete operations. |
| FR-12 | The system shall maintain an immutable audit trail for all INSERT, UPDATE, and DELETE events. |
| FR-13 | The system shall allow staff to log software defects in a checksheet for SQC analysis. |
| FR-14 | The system shall prevent doctor double-booking and patient schedule conflicts via automated slot-level conflict checks. |
| FR-15 | The system shall record patient allergies and perform automated pre-flight contraindication checks against prescribed medications. |
| FR-16 | The system shall validate clinical triage vital signs against physiological limits and automatically categorize triage risk severity. |
| FR-17 | The system shall maintain drug allergy-class tags in the formulary and automatically block the prescribing of contraindicated medications. |
| FR-18 | The system shall provide diagnostic lab test ordering and automatically flag quantitative results that fall outside biological reference ranges. |
| FR-19 | The system shall generate print-ready, formatted medical tax invoices and inpatient clinical discharge summaries. |
| FR-20 | The system shall evaluate real-time physiological vitals and maintain an emergency queue sorted by Code Red / Yellow / Green triage severity. |
| FR-21 | The system shall assemble a consolidated Patient 360° timeline detailing all historic admissions, appointments, vitals, prescriptions, and payments. |
| FR-22 | The system shall compute Statistical Process Control (SPC) Shewhart c-chart limits (CL, UCL, LCL) to mathematically verify process stabilization. |
| FR-23 | The system shall calculate live Six Sigma Defect Per Million Opportunities (DPMO) and Process Sigma Level ratings. |
| FR-24 | Pharmacy inventory is out of scope (future phase); the system shall provide printable e-prescriptions for external retail fulfillment. |
| FR-27 | The system shall provide department-level OPD desks with sequential token numbering (<DEPT>-NNN), queue priority management, and server-enforced department scoping. |
| FR-28 | The system shall provide an unauthenticated, zero-PII public waiting room display board at /display/<dept_code> broadcasting serving and upcoming tokens. |
| FR-25 | The system shall provide an NABH & ISO 9001 compliance audit checklist with automated departmental percentage scoring. |
| FR-26 | The system shall enforce Role-Based Access Control (Admin, Doctor, Receptionist) with secure password hashing and 1-click evaluation logins. |
| FR-29 | The system shall protect all state-changing REST API routes (POST, PUT, DELETE, PATCH) with session-based CSRF tokens transmitted via X-CSRF-Token headers. |
| FR-30 | The system shall secure user authentication passwords using Werkzeug salted hashing (scrypt/pbkdf2), transparently upgrading legacy unsalted SHA-256 hashes upon next successful login. |
| FR-31 | The system shall enforce a partial unique constraint on active appointment slots (doctor_id, appt_date, appt_time) within atomic BEGIN IMMEDIATE transactions, map race-condition clashes to HTTP 409 Conflict, track appointment transitions in appointment_status_history, and derive available slots from doctor_schedule. |
| FR-32 | The system shall enforce the clinical lab state machine (Ordered -> Billing Pending -> Paid -> Sample Pending -> Collected -> Processing -> Verified -> Released -> Completed), block sample collection/processing while the linked bill is unpaid (Rule SR-LAB-05), prohibit result release prior to pathologist verification, and log state history in lab_status_history. |
| FR-33 | The system shall manage permanent institutional UHIDs, validate 14-digit national ABHA identifiers, store patient identifiers in patient_identifiers with masked Aadhaar numbers, and intercept duplicate registrations using server-side fuzzy matching (normalized name + DOB, or phone), returning HTTP 409 Conflict unless authorized by explicit supervisor override. |
| FR-34 | The system shall calculate real-time OPD waiting times, doctor cycle times, lab turnaround times (TAT), and appointment no-show rates strictly from stored transactional timestamps, showing counts, averages, medians, and breach percentages against configurable thresholds. |
| FR-35 | The system shall provide an automated database backup and restore utility validating snapshot integrity via PRAGMA integrity_check before atomic restoration, supplemented by a comprehensive downtime standard operating procedure. |
| FR-36 | (SR-SEC-006) When `HMS_DEMO_MODE=1`, the system shall render a grouped, searchable Demo Access grid built directly from `SEEDED_DEMO_USERS` and `permissions.ALL_ROLES`, authenticate via `POST /api/auth/demo-login` through standard session + CSRF + `DEMO LOGIN` audit trails, route users to `config.ROLE_LANDING`, provide a header Switch Role control, and reject non-demo users (403) or return 404 when disabled. |
| FR-37 | (SR-UX-001) The web application shall implement a cohesive token-driven design system (`tokens.css`) with persisted light/dark theme toggle respecting `prefers-color-scheme`, WCAG AA (>= 4.5:1) contrast, visible focus rings, and non-color indicators on all status badges and KPI thresholds. |
| FR-38 | (SR-UX-002) The navigation shell shall provide a grouped collapsible sidebar, dynamic multi-segment breadcrumbs, user profile chip, global patient search by name/UHID/phone (`/`), and keyboard shortcuts (`/` search, `g then d` dashboard, `?` help, `Esc` close). |
| FR-39 | (SR-UX-003) The role-aware dashboard shall display timestamp-driven KPI cards (OPD Wait, Doctor Cycle Time, Lab TAT, No-Show Rate, Bed Occupancy), pure inline SVG threshold/distribution charts, skeleton loaders, and friendly empty states. |
| FR-40 | (SR-UX-004) Forms shall provide inline field-level error validation, disabled-while-submitting buttons, and toast notifications; data tables shall support sticky headers, column sorting, pagination, and responsive mobile card layouts across 390px, 820px, and 1440px viewports without breaking `@media print` templates. |
| FR-41 | (SR-SEC-007) The `/#dashboard` view and dashboard APIs (`/api/dashboard/stats`, `/api/dashboard/widgets/<widget>`, `/api/dashboard/kpis`) shall adapt titles and widgets per role via `config.DASHBOARD_WIDGETS`, enforce widget authorization server-side, and refuse unauthorized widget queries with HTTP 403 and a `FORBIDDEN_ACCESS` audit entry while keeping `ROLE_LANDING` unchanged. |
| FR-42 | (SR-NORM-01/02) The billing engine shall persist normalized `bill_items` and `payments` rows in the same transaction as `bills` mutations, support partial payments (`Partially Paid`) with idempotency keys, and expose read-only `bill_items`, `payments`, and `amount_paid` on invoice responses. |
| FR-43 | (SR-NORM-03/04) Clinical encounters shall persist normalized `encounter_diagnoses` (supporting multiple coded diagnoses) and `follow_ups` (when `follow_up_date` is set), exposing `GET /api/follow-ups` and `PUT /api/follow-ups/<id>/status` on Doctor and Receptionist dashboards with prefilled booking. |
| FR-44 | (SR-WF-01/02/03) The workflow engine shall support lab specimen receipt (`Collected -> Accepted -> Processing`), `Isolation` bed status (blocking IPD allocation), and doctor leave blocking (empty slots, HTTP `409 Doctor on leave` on booking/reschedule, and leave-approval overlap notifications). |
| FR-45 | (SR-KPI-02) The KPI engine (`src/models/kpi.py`) shall compute Billing Turnaround Time (`bills.created_at -> MIN(payments.paid_at)`) and CAPA Overdue Rate (`overdue open CAPA / open CAPA`) on the Quality Manager and Hospital Manager dashboards. |
| FR-46 | (SR-COV-01) The system shall manage masked `patient_coverages` (PM-JAY / Private Insurance / Corporate), perform simulated verification, block expired/unverified cashless billing unless overridden by Insurance/TPA Desk, and compute `insurer_share` / `patient_share` with auto-linked `insurance_claims`. |
| FR-47 | (SR-DISC-01) The system shall enforce role-based `discount_rules` (Cashier 5%/₹500, Hospital Manager 20%, Finance Admin 100%), route over-limit discounts through four-eyes SoD approval, block discounts on PM-JAY covered items, and expose discount reports and Finance Admin KPI. |
| FR-48 | (SR-GST-01) The system shall support configurable `gst_rules` (default exempt), `hospital_profile` GSTIN/PAN/state_code, CGST/SGST/IGST invoice breakup, proportional tax reversal credit notes (`bill_refunds`), and GST summary CSV/Excel export. |

> **Honest Scope & Coverage Inventory:** See [`docs/HIS_COVERAGE_MAP.md`](HIS_COVERAGE_MAP.md) (generated from `COVERAGE_MAP` in `src/config.py`) for the P0–P4 area-by-area implementation status (`Deep`, `Working`, `Prototype`, `Simulated`, `Not built`).

## 4. Non-Functional Requirements

- Usability: all mandatory fields should be clearly labeled with appropriate input controls.
- Reliability: validation failures and database errors should be handled without uncontrolled crashes.
- Maintainability: models and views should have separate responsibilities with no cross-layer SQL.
- Traceability: every data change must produce a corresponding audit record.
- Data integrity: database constraints and application validation must work together.
- Testability: all data-access models must be independently testable without the GUI.

## 5. Assigned Quality Goal

**Q07 — Improve Data Accuracy**

The five required quality-goal features are:

1. Input Masking
2. Dropdown Lists
3. Auto-Complete
4. Confirmation Modals
5. Audit Logs

### 3.6 RBAC Hardening, Nurse Assignments & Self-Service Controls
- **SR-RBAC-01**: All API routes enforce fine-grained `resource.action` permissions (`ROLE_FINE_PERMISSIONS`) with read-only runtime guard for `Demo Evaluator` and `Hospital Owner`.
- **SR-RBAC-02**: Patient records use SoD-approved soft deactivation (`POST /api/patients/<id>/deactivate`, `is_active=0`); appointment cancellations require a reason.
- **SR-RBAC-03**: `nurse_assignments` maps Nurses to Doctors/Wards per shift with overlap/leave conflict checks (`409`), feeding Doctor Care Team and Nurse My Assignments views and NEWS2/critical alert routing.
- **SR-RBAC-04**: Front-desk Receptionist collects consultation fees (`POST /api/bills/consultation-fee`) idempotently per appointment; Patient Portal supports self-service cancel, reschedule, and simulated payment.

### 3.9 Admin, Quality Goals, Licences, Equipment & Integrity Extensions
- **SR-QLT-008**: TQM Quality Goals (`quality_goals`) shall track target vs live operational KPI actuals (`On track`, `At risk`, `Off track`) with linked FMEA IDs, PDCA cycles, and drilldown links (including Q07's 5 safety features).
- **SR-ADM-004**: Statutory Licences (`hospital_licenses`) shall track registration/accreditation expiry, support renewals and document uploads (type/size checked), emit 60/30/7-day and expiry alerts, and print registration numbers on invoices.
- **SR-SUP-003**: Biomedical Equipment Register (`biomedical_equipment`, `equipment_maintenance_log`) shall track asset tags, category, criticality, calibration intervals, warranty/AMC 30-day alerts, downtime hours KPI, and maintenance history.
- **SR-INT-005**: Inpatient bed allocation shall enforce `BEGIN IMMEDIATE` + partial unique index `idx_admissions_one_active_per_room` returning HTTP 409 on concurrent conflict, record `room_status_history` and `admission_status_history`, and stamp `created_by`/`updated_by`/`updated_at` on core records.
- **SR-EQ-001**: Equipment procurement (`equipment_purchase_orders`, `equipment_receipts`) shall flag delayed deliveries, receive GRNs into `In store` (`Pending` commissioning) with auto asset tags, and block `In service`/`In use` until `Accepted` by Biomedical Engineer.
- **SR-EQ-002**: Equipment Desk (`equipment_movements`) shall enforce single open-issue lock (`idx_equip_one_open_issue`, HTTP 409), block uncalibrated/out-of-service issue (with audited Biomed override), auto-create maintenance tickets on damaged returns, and render per-unit timelines.
- **SR-POL-001**: Health-checkup scheme rules (`scheme_package_rules`, `scheme_entitlement_usage`) shall evaluate package eligibility (`GET /health-packages/<id>/eligibility`), record annual usage on billing, refuse duplicate annual claims (`409` unless TPA override), and provide a read-only GST & Pricing Policy + `discounts_enabled` switch (`403` when off).
- **SR-ADM-005**: `hospital_licenses` shall record legal `holder_name`, `responsible_role`, and `authority_contact`, expose permission-checked document viewing, appear in Ctrl+K finder, and render an A4 printable Inspection Pack (`/api/licences/inspection-pack`).
- **SR-INS-001**: Generate Patient Invoice shall provide an inline insurance/Ayushman switch, modal card addition preserving form state, and a live coverage preview (`POST /bills/preview-coverage`) using the exact server split engine (`calculate_coverage_breakdown`) with non-payable items and room-rent excess.
- **SR-INS-002**: Claim tracking (`insurance_claims`, `claim_status_history`) shall enforce valid transitions (`Pre-auth requested -> Pre-auth approved/Query/Rejected -> Claim submitted -> Settled/Partially settled/Rejected`), mandatory document checklist before submission, UTR/deduction settlement, receivables ageing report, and Claims KPIs.
