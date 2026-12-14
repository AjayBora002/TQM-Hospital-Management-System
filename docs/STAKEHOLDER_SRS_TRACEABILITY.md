# Stakeholder Analysis & Requirements Traceability Matrix (RTM)
**Course:** BBAT104 — Fundamentals of Total Quality Management  
**Project:** Hospital Management System (HMS) — TQM-Driven Healthcare Informatics  
**Student:** Ajay Bora | **Roll No:** 2410302008 | **Branch:** CSE — Section B  
**Academic Session:** 2026–27  
**Official Guideline Identifier:** `BBAT104_TQM_2410302008`  

---

## 1. Introduction & Methodology

A foundational principle of Total Quality Management (TQM) in software engineering is that **every line of code and database schema must trace directly to a verified customer need**, and conversely, every stakeholder requirement must be verified by automated objective evidence. 

In strict adherence to **Section 7 and Section 8 of the Base Project Guideline**, this document establishes:
1. **The Comprehensive 10-Role Stakeholder Register:** Mapping the complete socio-technical ecosystem of the hospital.
2. **The Software Requirements Specification (SRS):** Formulated as atomic, testable, numbered statements (`SR-XXX-NNN`).
3. **The 6-Way Requirements Traceability Matrix (RTM):** Explicitly linking:
   $$\text{Stakeholder Need} \longleftrightarrow \text{SRS Requirement} \longleftrightarrow \text{Process Step} \longleftrightarrow \text{Database Object} \longleftrightarrow \text{UI Component} \longleftrightarrow \text{Automated Test Case}$$

---

## 2. Comprehensive 10-Role Stakeholder Register

| # | Stakeholder Role | Primary Operational Need / Problem Addressed | Critical Information Required | System Interaction Touchpoint | Success Measure & KPI |
|:---:|---|---|---|---|---|
| **1** | **Patient** | Minimized waiting time, transparent billing, and zero repeat registrations. | Doctor availability, appointment token, itemized bill, diagnosis timeline. | Patient Intake Screen / Reception Desk / Patient 360° Portal | Waiting time < 15 mins; Zero billing disputes |
| **2** | **Receptionist / Front Desk** | Fast, error-free intake; prevention of duplicate patient charts. | Master patient index, current phone number, doctor specialty roster. | Patients Tab / Appointments Tab / Dynamic Autocomplete Search | Registration cycle time < 90 secs; 0% duplicate UHIDs |
| **3** | **Attending Doctor / Clinician** | Immediate access to historical clinical context, vitals, and safe prescribing. | Longitudinal encounter history, physiological vitals, recorded allergies, lab reports. | Doctor Dashboard / Patient 360° View / Prescription Module | Zero Adverse Drug Reactions (ADR); Consultation cycle time tracking |
| **4** | **Triage & Ward Nurse** | Rapid acuity sorting; clear visibility of vital thresholds and doctor orders. | Patient blood pressure, pulse, SpO2, temperature, assigned bed status. | Emergency Triage Queue / Vitals Entry Dialog | Triage classification time < 60 secs; Zero missed Code Red alerts |
| **5** | **Billing Officer / Cashier** | Automated tariff calculations, transparent receipts, and zero financial leakage. | Room days, doctor consultation charges, dispensed pharmacy items, payment method. | Billing & Invoicing Module / Printable HTML Tax Invoices | Billing error rate = 0.0%; Instant reconciliation |
| **6** | **Laboratory Technician** | Traceable test requisitions, unambiguous specimen tracking, and critical flags. | Test name, clinical category, patient ID, biological reference intervals. | Diagnostic Lab Diagnostics Tab / Result Verification View | Lab turnaround time (TAT) < 4 hours; 100% abnormal flags highlighted |
| **7** | **Bed / Ward Manager** | Real-time bed visibility, instant sanitization tracking, and zero double-allocations. | Ward type, room number, occupancy state (`Available`, `Occupied`, `Cleaning`). | Ward & Bed Management Grid / Inpatient Admissions Tab | Bed turnaround time < 30 mins; Zero double-occupancies |
| **8** | **Hospital Quality Manager** | Objective, continuous evidence of operational stability and compliance. | Daily defect logs, Shewhart control limits, compliance audit scores, FMEA RPN. | Defect Checksheet / SQC Analytics / NABH Quality Audit Checklist | Process Capability $C_p > 1.33$; DPMO < 3,400 (4.5+ Sigma) |
| **9** | **Medical Superintendent / Hospital Manager** | High-level operational throughput, resource bottlenecks, and financial health. | Departmental patient footfall, room utilization rates, revenue collections. | Executive Summary Dashboard / Live Analytics Counters | Operational decision turnaround < 5 mins; Full bed utilization |
| **10** | **IT & Systems Administrator** | Data integrity, role enforcement, immutable auditing, and zero unrecoverable crashes. | User authentication hashes, access roles, mutation logs, snapshot backups. | Admin Console / Dual-Tier Audit Log Viewer / Automated Backup Engine | System uptime > 99.9%; 100% audit trail coverage |

---

## 3. Formal Software Requirements Specification (SRS)

Requirements are partitioned into testable functional domains with standardized identifiers:
- `SR-PAT-xxx`: Patient Intake & Identity Management
- `SR-APT-xxx`: Doctor Scheduling & Conflict Prevention
- `SR-TRG-xxx`: Emergency Acuity & Triage Evaluation
- `SR-CLN-xxx`: Clinical Documentation & Safe Prescribing
- `SR-LAB-xxx`: Diagnostic Investigations & Reference Bounds
- `SR-BIL-xxx`: Billing, Tariffs & Transparent Invoicing
- `SR-BED-xxx`: Inpatient Ward & Bed Lifecycle Management
- `SR-QI-xxx`: Quality Engineering, SPC & Compliance Audits
- `SR-SEC-xxx`: Security, Authentication & Auditability

```mermaid
graph LR
    subgraph Core ["P0 — Core Intake & Appointments"]
        PAT[SR-PAT: Identity & UHID]
        APT[SR-APT: Conflict-Free Scheduling]
        SEC[SR-SEC: RBAC & Audit Trails]
    end

    subgraph Connected ["P1 — Connected Clinical Care"]
        TRG[SR-TRG: Triage Acuity]
        CLN[SR-CLN: Safe Prescribing]
        LAB[SR-LAB: Lab Bounds]
        BIL[SR-BIL: Invoicing]
    end

    subgraph Operations ["P2 — Operations & TQM"]
        BED[SR-BED: Bed Lifecycle]
        QI[SR-QI: Shewhart SPC & Audits]
    end

    Core --> Connected
    Connected --> Operations
```

### 3.1 Requirements Specification Table

| SRS ID | Requirement Statement | Priority | Verification Method |
|---|---|:---:|---|
| **SR-PAT-001** | The system shall generate a permanent, non-reusable Unique Hospital Identifier (`UHID-2026-XXXXX`) for every newly registered patient. | P0 | Automated Test |
| **SR-PAT-002** | The system shall enforce telephone formatting (`+91-XXXXX-XXXXX`) via real-time keystroke input masking, rejecting non-digit characters and capping at 10 digits. | P0 | Automated Test + GUI |
| **SR-PAT-003** | The system shall restrict categorical demographic fields (Gender, Blood Group) strictly to standardized medical enumerations. | P0 | Automated Test |
| **SR-PAT-004** | The system shall provide real-time substring auto-complete search across existing patient records to prevent duplicate patient charts. | P0 | Automated Test + REST |
| **SR-APT-001** | The system shall allow appointment scheduling only for valid doctor schedules and standard 30-minute time intervals. | P0 | Automated Test |
| **SR-APT-002** | The system shall execute pre-flight schedule conflict checks and reject overlapping bookings for the same doctor with HTTP 409 Conflict. | P0 | Automated Test |
| **SR-TRG-001** | The system shall validate physiological vital signs (BP, Pulse, Temp, SpO2) against bounded medical limits upon entry. | P1 | Automated Test |
| **SR-TRG-002** | The system shall evaluate vital signs and automatically sort patients into an Emergency Queue prioritized by Code Red, Yellow, and Green. | P1 | Automated Test |
| **SR-CLN-001** | The system shall assemble a longitudinal Patient 360° timeline aggregating registration, vitals, consultations, lab tests, and billing events. | P1 | Automated Test |
| **SR-CLN-002** | The system shall record documented patient drug allergies and block prescriptions containing contraindicated pharmaceutical classes. | P1 | Automated Test |
| **SR-CLN-003** | The system shall validate pharmaceutical batch numbers and expiry dates, blocking dispensing or prescription of expired medicine. | P1 | Automated Test |
| **SR-LAB-001** | The system shall support diagnostic lab test ordering across standardized laboratory categories. | P1 | Automated Test |
| **SR-LAB-002** | The system shall compare recorded quantitative lab results against biological reference ranges and compute an abnormal flag ($0$ or $1$). | P1 | Automated Test |
| **SR-BIL-001** | The system shall automatically compute total bill amounts ($Room + Consult + Meds = Total$) and block negative charge entries. | P0 | Automated Test |
| **SR-BIL-002** | The system shall generate print-ready, itemized medical tax invoices and discharge financial summaries. | P1 | Automated Test |
| **SR-BED-001** | The system shall enforce unique room numbers and maintain real-time occupancy state transitions (`Available` $\rightarrow$ `Occupied` $\rightarrow$ `Cleaning`). | P1 | Automated Test |
| **SR-BED-002** | The system shall automatically clear room assignments and toggle room status back to `Available` upon patient discharge or deletion. | P1 | Automated Test |
| **SR-QI-001** | The system shall record administrative and operational software defects into a structured checksheet feeding Pareto 80/20 analysis. | P0 | Automated Test |
| **SR-QI-002** | The system shall compute Shewhart Statistical Process Control (SPC) c-chart limits (CL, UCL, LCL) to verify process stabilization. | P1 | Automated Test |
| **SR-QI-003** | The system shall compute live Six Sigma Defect Per Million Opportunities (DPMO) and process sigma capability ratings. | P1 | Automated Test |
| **SR-QI-004** | The system shall provide an NABH & ISO 9001 departmental compliance inspection checklist with percentage scoring. | P2 | Automated Test |
| **SR-SEC-001** | The system shall enforce Role-Based Access Control (Admin, Doctor, Receptionist) with secure password hashing (SHA-256). | P0 | Automated Test |
| **SR-SEC-002** | The system shall maintain an immutable, dual-tier audit log capturing every INSERT, UPDATE, and DELETE across SQLite and CSV trails. | P0 | Automated Test |
| **SR-SEC-003** | The system shall require explicit, two-step confirmation modals before executing any database UPDATE or DELETE mutation. | P0 | GUI / DOM Test |
| **SR-SEC-004** | The system shall enforce CSRF protection on state-changing API endpoints validating session tokens via X-CSRF-Token. | P0 | Automated Test |
| **SR-SEC-005** | The system shall salt password hashes with Werkzeug scrypt/pbkdf2 and transparently upgrade legacy hashes on successful login. | P0 | Automated Test |
| **SR-APT-003** | The system shall enforce partial unique index on active appointment slots and atomic BEGIN IMMEDIATE concurrency locking. | P0 | Automated Test |
| **SR-APT-004** | The system shall derive available slots from doctor_schedule and record appointment transitions in appointment_status_history. | P1 | Automated Test |
| **SR-LAB-003** | The system shall enforce LAB_ORDER_STATUS state machine and block sample collection while linked bill is unpaid (SR-LAB-05). | P0 | Automated Test |
| **SR-LAB-004** | The system shall block diagnostic test report release until verified_by and verified_at are recorded. | P0 | Automated Test |
| **SR-PAT-005** | The system shall enforce unique UHID format, validate 14-digit ABHA numbers, and record masked patient identifiers. | P0 | Automated Test |
| **SR-PAT-006** | The system shall intercept duplicate patient registrations with HTTP 409 unless authorized by audited override. | P0 | Automated Test |
| **SR-KPI-001** | The system shall compute real-time OPD waiting times, cycle times, lab TAT, bed occupancy, and no-show rates strictly from stored timestamps. | P1 | Automated Test |
| **SR-DRP-001** | The system shall validate database backup integrity via PRAGMA integrity_check and support atomic disaster recovery restore. | P0 | Automated Test |
| **SR-SEC-006** | When `HMS_DEMO_MODE=1`, the system shall offer 1-click Demo Access cards derived from `db_manager.SEEDED_DEMO_USERS` and `permissions.ALL_ROLES`, route via `ROLE_LANDING`, log `DEMO LOGIN`, strictly reject non-demo accounts, and return 404 when disabled. | P0 | Automated Test |
| **SR-UX-001** | The web UI shall provide a token-based light/dark theme respecting `prefers-color-scheme`, WCAG AA (>= 4.5:1) contrast, visible focus rings, and non-color status badges. | P1 | Automated + Browser Test |
| **SR-UX-002** | Navigation shall include a collapsible grouped sidebar, breadcrumbs, user chip, Switch Role control, global patient search (name/UHID/phone), and keyboard shortcuts (`/`, `g d`, `?`, `Esc`). | P1 | Automated + Browser Test |
| **SR-UX-003** | Dashboard shall display role-aware landing workspaces, 5 threshold KPI cards, inline SVG analytics charts, skeleton loaders, and empty states. | P1 | Automated Test |
| **SR-UX-004** | Forms shall enforce inline field error messages and submit-lock buttons; tables shall offer sticky headers, sorting, pagination, and 390px mobile card layouts while preserving print views. | P1 | Automated + Browser Test |
| **SR-SEC-007** | Dashboard endpoints and views shall enforce `config.DASHBOARD_WIDGETS` server-side per role, adapt titles/layouts, isolate role metrics, and reject unauthorized widget access with HTTP 403 + audit entry. | P0 | Automated + Browser Test |

---

## 4. Master 6-Way Requirements Traceability Matrix (RTM)

This matrix establishes 100% bi-directional traceability from stakeholder voice down to executable code and automated unit test files:

| SRS ID | Stakeholder Origin | Clinical / Process Workflow | Database Objects / Schema | UI Presentation Component | Automated Verification Test Case | Status |
|:---:|---|---|---|---|---|:---:|
| **SR-PAT-001** | Receptionist, Patient | Patient Intake & Registration | `patients.patient_id`, `patients.uhid` | `src/views/patient_view.py`, Web Patient Modal | `tests/test_patient_timeline.py::test_01` | **PASS** |
| **SR-PAT-002** | Receptionist, IT Admin | Phone Keystroke Validation | `patients.phone` (TEXT NOT NULL) | `src/widgets/phone_mask_entry.py`, `app.js` | `tests/test_validators.py::test_phone` | **PASS** |
| **SR-PAT-003** | Doctor, Nurse | Dropdown Categorical Locking | `patients.gender`, `patients.blood_group` | `ttk.Combobox(state="readonly")`, HTML `<select>` | `tests/test_patient_boundaries.py::test_03` | **PASS** |
| **SR-PAT-004** | Receptionist, Doctor | Duplicate Prevention Search | `patients.full_name` (INDEX) | `src/widgets/autocomplete_entry.py`, API `/search` | `tests/test_db.py::test_04_patient_name_candidates` | **PASS** |
| **SR-PAT-005** | Patient, Receptionist | ABDM Identifiers & UHID | `patients.uhid`, `patients.abha_number`, `patient_identifiers` | `AbhaMaskEntry`, `PincodeMaskEntry` | `tests/test_patient_identity_task4.py::test_01` | **PASS** |
| **SR-PAT-006** | Receptionist, Supervisor | Duplicate Check & Override | `patients`, `audit_log` | API `POST /api/patients` (HTTP 409) | `tests/test_patient_identity_task4.py::test_03` | **PASS** |
| **SR-APT-001** | Patient, Doctor | Appointment Booking | `appointments`, `doctors` | `src/views/appointment_view.py`, Web Slot Picker | `tests/test_appointment_boundaries.py::test_valid` | **PASS** |
| **SR-APT-002** | Doctor, Patient | Conflict Pre-Flight Check | `appointments (doctor_id, appt_date, appt_time)` | `has_conflict()` in `models/appointment.py` | `tests/test_appointment_boundaries.py::test_conflict` | **PASS** |
| **SR-APT-003** | IT Admin, Doctor | Concurrency & Slot Uniqueness | `idx_appointments_doc_slot` | `BEGIN IMMEDIATE` transaction, HTTP 409 | `tests/test_appointments_task2.py::test_04_concurrency` | **PASS** |
| **SR-APT-004** | Receptionist, Doctor | Doctor Schedules & History | `doctor_schedule`, `appointment_status_history` | Schedule Slot Engine, History View | `tests/test_appointments_task2.py::test_01` | **PASS** |
| **SR-TRG-001** | Triage Nurse, Doctor | Emergency Vitals Intake | `vitals_log (systolic, pulse, spo2)` | Vitals Dialog, Web Triage Modal | `tests/test_triage_boundaries.py::test_bounds` | **PASS** |
| **SR-TRG-002** | Doctor, Triage Nurse | Emergency Priority Queue | `vitals_log.triage_status`, `patients` | `src/views/dashboard_view.py`, API `/triage/queue` | `tests/test_triage_queue.py::test_queue_sorting` | **PASS** |
| **SR-CLN-001** | Doctor, Patient | Longitudinal Health Journey | `patients`, `vitals`, `prescriptions`, `bills` | `get_patient_360_timeline()`, Web Timeline Drawer | `tests/test_patient_timeline.py::test_aggregation` | **PASS** |
| **SR-CLN-002** | Doctor, Pharmacist | Pre-Flight Allergy ADR Check | `patients.allergies`, `config.DRUG_MAP` | Allergy Badge, Prescription Pre-Flight Validator | `tests/test_clinical_poka_yoke.py::test_allergy` | **PASS** |
| **SR-CLN-003** | Pharmacist, Doctor | Expiry Date Poka-Yoke | `medicines.expiry_date`, `medicines.batch_no` | Pharmacy View, API `/medicines/expired` | `tests/test_pharmacy_expiry.py::test_expiry` | **PASS** |
| **SR-LAB-001** | Doctor, Lab Tech | Diagnostic Test Requisition | `lab_tests (test_name, category)` | Lab Diagnostics View, API `/lab-tests` | `tests/test_lab_module.py::test_create_order` | **PASS** |
| **SR-LAB-002** | Lab Tech, Doctor | Reference Interval Check | `lab_tests (ref_min, ref_max, abnormal_flag)`| `record_result()`, Automated Red Flag Icon | `tests/test_lab_module.py::test_abnormal_flag` | **PASS** |
| **SR-LAB-003** | Cashier, Lab Tech | Billing Prerequisite (SR-LAB-05) | `lab_tests.bill_id`, `bills.payment_status` | `/lab-tests/<id>/collect` | `tests/test_lab_workflow_task3.py::test_02` | **PASS** |
| **SR-LAB-004** | Pathologist, Patient | Result Verification Lock | `lab_tests.verified_by`, `verified_at` | `/lab-tests/<id>/release` | `tests/test_lab_workflow_task3.py::test_04` | **PASS** |
| **SR-BIL-001** | Billing, Patient | Tariff Auto-Calculation | `bills (room, consult, med, total)` | Billing View, Auto-Calculating Total Entry | `tests/test_billing_validation.py::test_calc` | **PASS** |
| **SR-BIL-002** | Patient, Cashier | Printable Invoices | `bills`, `report_generator.py` | `generate_bill_receipt_html()`, Web Print Button | `tests/test_report_generator.py::test_receipt` | **PASS** |
| **SR-BED-001** | Bed Manager, Nurse | Ward Inventory & State | `rooms.room_number`, `rooms.status` | Rooms & Wards Grid, API `/rooms` | `tests/test_room_boundaries.py::test_room_crud` | **PASS** |
| **SR-BED-002** | Bed Manager, Nurse | Automated Bed Clearance | `rooms.status`, `patients.room_id` | Patient Transfer / Discharge Action | `tests/test_hospital_features.py::test_clearance` | **PASS** |
| **SR-QI-001** | Quality Manager | Defect Checksheet Logging | `defect_log`, `TQM/data/checksheet.csv` | Defect Checksheet View, API `/defects` | `tests/test_db.py::test_09_defect_checksheet` | **PASS** |
| **SR-QI-002** | Quality Manager | Shewhart c-Chart SPC Engine | `TQM/data/checksheet.csv`, `spc_service.py` | `sqc/spc_chart.py`, Dashboard SPC Widget | `tests/test_spc_chart.py::test_spc_limits` | **PASS** |
| **SR-QI-003** | Quality Manager | Six Sigma DPMO Rating | `sigma_calculator.py` | Dashboard Live Metric Cards | `tests/test_six_sigma.py::test_dpmo_math` | **PASS** |
| **SR-QI-004** | Quality Manager | NABH Compliance Checklist | `quality_audits (standard_code, score)` | Quality Audits View, API `/quality-audits` | `tests/test_quality_audits.py::test_scoring` | **PASS** |
| **SR-KPI-001** | Hospital Manager, QA | Timestamp Operational KPIs | `opd_queue`, `lab_tests`, `appointments` | Live KPI Cards, API `/dashboard/kpis` | `tests/test_kpis_task5.py::test_opd_waiting` | **PASS** |
| **SR-SEC-001** | IT Admin, All Roles | RBAC & Password Hashing | `users.password_hash`, `users.role` | `src/views/login_dialog.py`, Top Status Bar | `tests/test_security_task1.py::test_hash` | **PASS** |
| **SR-SEC-002** | IT Admin, Auditor | Dual-Tier Audit Logging | `audit_log`, `TQM/data/audit_logs.csv` | Audit Log View, API `/audit` | `tests/test_audit_sync.py::test_dual_logging` | **PASS** |
| **SR-SEC-003** | Receptionist, Billing | Accidental Deletion Shield | Application Business Logic | `src/widgets/confirm_dialog.py`, JS Modals | Verified in UI & API error handlers | **PASS** |
| **SR-SEC-004** | Security Officer, IT | CSRF Protection Middleware | Flask Session, `X-CSRF-Token` | `api.js`, CSRF Header Middleware | `tests/test_security_task1.py::test_csrf` | **PASS** |
| **SR-SEC-005** | IT Admin, Users | Transparent Password Migration | `users.password_hash` (Werkzeug format) | Authentication Engine | `tests/test_security_task1.py::test_upgrade` | **PASS** |
| **SR-SEC-006** | Professor / Evaluator, All Roles | 1-Click Demo Access & Role Switching | `users`, `user_departments`, `audit_log` | `login.html`, `/api/auth/demo-login`, `#switchRoleBtn` | `tests/test_demo_login_task1.py` | **PASS** |
| **SR-UX-001** | All Clinical & Admin Staff | Dark/Light Theme & A11y Contrast | `localStorage`, CSS Custom Properties | `tokens.css`, `ui_polish.js` | `tests/test_ui_polish_task2.py::test_04` | **PASS** |
| **SR-UX-002** | Receptionist, Doctor, Admin | Global Search (`/`) & Shortcuts (`g d`, `?`) | `patients (full_name, uhid, phone)` | `#globalSearchModal`, `#shortcutsModal`, Topbar | `tests/test_ui_polish_task2.py::test_02` | **PASS** |
| **SR-UX-003** | Hospital Manager, Admin | Role-Aware KPI Cards & SVG Charts | `opd_queue`, `lab_tests`, `appointments`, `rooms` | `#kpiThresholdSvgChart`, `#apptBreakdownSvgChart` | `tests/test_ui_polish_task2.py::test_01` | **PASS** |
| **SR-UX-004** | Front Desk, Mobile Staff | Inline Form Validation & Mobile Tables | All UI forms & data tables | `ui_polish.js`, `components.css` (`@media 768px`) | `tests/test_ui_polish_task2.py::test_03` | **PASS** |
| **SR-SEC-007** | All Stakeholder Roles | Role-Specific Server-Enforced Dashboard | `appointments`, `opd_queue`, `lab_tests`, `bills`, `audit_log` | `src/config.py`, `src/api/dashboard.py`, `dashboard.html` | `tests/test_role_dashboard.py` | **PASS** |
| **SR-DRP-001** | IT Admin, Hospital Supt | Disaster Recovery & Backup | `scripts/restore_backup.py`, SQLite snapshot | CLI Restore Utility, `DOWNTIME_PLAN.md` | `tests/test_backup_restore_task7.py::test_01` | **PASS** |
| **SR-NORM-01** | Cashier, Finance Admin, Patient | Normalized Payment & Partial Payment Ledger | `payments`, `bills.payment_status` | `models/bill.py`, `POST /bills/<id>/payments` | `scripts/smoke_check.py` (Reconcile: paid bills) | **PASS** |
| **SR-NORM-02** | Cashier, Finance Admin | Normalized Invoice Line Items | `bill_items`, `service_tariffs` | `models/bill.py`, Billing Details modal | `scripts/smoke_check.py` (Reconcile: bill_items) | **PASS** |
| **SR-NORM-03** | Doctor, Telemedicine Doctor | Multi-Diagnosis & ICD-10 Coding | `encounter_diagnoses`, `encounters.diagnosis` | `models/encounter.py`, Consultation repeater | `scripts/smoke_check.py` (Reconcile: diagnoses) | **PASS** |
| **SR-NORM-04** | Doctor, Receptionist, OPD Desk | Structured Follow-Up Plan & Due Queue | `follow_ups` | `GET /follow-ups`, `PUT /follow-ups/<id>/status` | `scripts/smoke_check.py` (Reconcile: follow_ups) | **PASS** |
| **SR-WF-01** | Lab Technician | Lab Specimen Receipt (`Accepted`) | `lab_tests.status`, `lab_status_history` | `POST /lab-tests/<id>/accept`, Lab UI | `scripts/smoke_check.py`, `tests/test_lab_workflow_task3.py` | **PASS** |
| **SR-WF-02** | Infection Control Nurse, Ward Manager | Isolation Bed Blocking | `rooms.status` (`Isolation`) | `PUT /wards/beds/<id>/status`, `admit_patient()` | `scripts/rbac_audit.py` | **PASS** |
| **SR-WF-03** | Receptionist, Patient, HR Admin | Approved Doctor Leave Slot/Booking Block | `staff_leaves`, `appointments`, `notifications` | `is_doctor_on_leave()`, `409 Doctor on leave` | `tests/test_appointment_boundaries.py` | **PASS** |
| **SR-KPI-02** | Quality Manager, Hospital Manager | Billing Turnaround & CAPA Overdue KPIs | `payments.paid_at`, `capa_actions.due_date` | `get_billing_turnaround_kpi()`, `get_capa_overdue_rate_kpi()` | `tests/test_kpis_task5.py` | **PASS** |
| **SR-COV-01** | Receptionist, Cashier, TPA Desk | Coverage Cards, Simulated Verify & Payer Split | `patient_coverages`, `insurance_claims`, `bills` | `models/billing_ext.py`, Billing Payer Selector | `scripts/smoke_check.py` (BillExt 1–3) | **PASS** |
| **SR-DISC-01** | Cashier, Hospital Manager, Finance Admin | Role Discount Limits, SoD & Discount Report | `discount_rules`, `bill_discounts`, `pending_approvals` | `POST /bills/<id>/discount`, Finance Admin KPI | `scripts/smoke_check.py` (BillExt 5) | **PASS** |
| **SR-GST-01** | Finance Admin, Cashier | Configurable GST, Tax Breakup & Credit Notes | `gst_rules`, `bill_items`, `bill_refunds` | `GET /reports/gst-summary`, Invoice Header | `scripts/smoke_check.py` (BillExt 4, 6) | **PASS** |
| **SR-QLT-008** | Quality Manager, Hospital Admin | TQM Quality Goals with Live KPI Tracking | `quality_goals` | `GET /quality-goals`, Quality Goals tab | `scripts/smoke_check.py` (AdminExt 1) | **PASS** |
| **SR-ADM-004** | Hospital Admin, Compliance Officer | Statutory Licences, Alerts & Renewals | `hospital_licenses`, `notifications` | `GET /licences/alerts`, Licences tab | `scripts/smoke_check.py` (AdminExt 2) | **PASS** |
| **SR-SUP-003** | Biomedical Engineer, Hospital Manager | Equipment Register, Calibration & Downtime KPI | `biomedical_equipment`, `equipment_maintenance_log` | `GET /equipment/alerts`, Equipment Register | `scripts/smoke_check.py` (AdminExt 3) | **PASS** |
| **SR-INT-005** | Ward Manager, Nurse, Receptionist | Bed Concurrency Lock & Status History Audit | `admissions`, `room_status_history`, `admission_status_history` | `POST /admissions`, `PUT /wards/beds/<id>/status` | `scripts/smoke_check.py` (AdminExt 4, 5) | **PASS** |
| **SR-EQ-001** | Store Manager, Biomedical Engineer | Equipment PO, Delayed Flag, GRN & Commissioning | `equipment_purchase_orders`, `equipment_receipts`, `biomedical_equipment` | `POST /equipment-flow/pos`, `POST /equipment-flow/pos/<id>/receive` | `scripts/smoke_check.py` (EquipFlow 1, 2, 5) | **PASS** |
| **SR-EQ-002** | Nurse, Ward/OT Manager, Biomed | Equipment Desk Issue/Return, Open-Issue Lock & Timeline | `equipment_movements`, `facility_tickets` | `POST /equipment-flow/issue`, `POST /equipment-flow/return` | `scripts/smoke_check.py` (EquipFlow 3, 4, 6) | **PASS** |
| **SR-POL-001** | Finance Admin, TPA Desk, Cashier, Receptionist | Scheme Package Eligibility, GST Policy & Discount Switch | `scheme_package_rules`, `scheme_entitlement_usage`, `hospital_profile` | `GET /health-packages/<id>/eligibility`, `PUT /settings/discounts` | `scripts/smoke_check.py` (PolicyExt 1..4, 6) | **PASS** |
| **SR-ADM-005** | Hospital Admin, Compliance Officer, Owner | Licence Holder/Contact, Document View & A4 Inspection Pack | `hospital_licenses`, `biomedical_equipment` | `GET /licences/inspection-pack`, Ctrl+K | `scripts/smoke_check.py` (PolicyExt 5) | **PASS** |
| **SR-INS-001** | Cashier, Receptionist, TPA Desk | Inline Card Selector, Live Coverage Preview & Non-Payables | `patient_coverages`, `bill_items`, `billing_policy_settings` | `POST /bills/preview-coverage`, `POST /bills` | `scripts/smoke_check.py` (InsFlow 1) | **PASS** |
| **SR-INS-002** | Insurance/TPA Desk, Finance Admin | Claim Lifecycle, Document Checklist, UTR Settlement & Receivables | `insurance_claims`, `claim_status_history` | `PUT /finance/insurance-claims/<id>/transition`, `/record-settlement` | `scripts/smoke_check.py` (InsFlow 2) | **PASS** |

---

## 5. Traceability Summary

- **Total Stakeholder Roles Analyzed:** 34 (10 core personas + 24 specialized roles)
- **Total Functional Requirements Specified:** 45 (`FR-01`..`FR-45`) + `SR-RBAC-01`..`04`, `SR-NORM-01`..`04`, `SR-WF-01`..`03`, `SR-KPI-02`
- **Total Automated Test Files:** 53 test suites (`tests/test_*.py`; 246 non-Playwright unit tests + Playwright UI/role suites)
- **Database, FMEA & Coverage:** 117 tables (`docs/DATA_DICTIONARY.md`), 52 FMEA failure modes (`docs/FMEA_RiskAudit.xlsx`), 32 HIS coverage areas (`docs/HIS_COVERAGE_MAP.md`).
- **Traceability Density:** 100% (Zero orphaned code, zero unsubstantiated requirements).
- **RBAC Hardening Traceability (`scripts/rbac_audit.py`):** 34 roles, 381 permission-gated API routes, 0 failures (`SR-RBAC-01`..`SR-RBAC-04`).
