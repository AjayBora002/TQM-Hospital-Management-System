# Hospital Management System — TQM Project

**Student:** Ajay Bora  
**Roll No:** 2410302008  
**Branch:** CSE — Section B  
**Course:** BBAT104 — Fundamentals of Total Quality Management  
**Academic Session:** 2026–27  
**Official Guideline Repo Identifier:** `BBAT104_TQM_2410302008`  
**GitHub Repository:** [https://github.com/AjayBora002/TQM-Hospital-Management-System](https://github.com/AjayBora002/TQM-Hospital-Management-System)  

---

## Assigned Project

| Item | Details |
|---|---|
| Baseline System | Hospital Management System |
| Assigned Quality Goal | **Q07 — Improve Data Accuracy** |
| Q07 Features Implemented | Input Masking · Dropdown Lists · Auto-Complete · Confirmation Modals · Audit Logs |

---

## TQM Approach

**Prevent → Validate → Confirm → Log → Analyze → Improve**

Quality is built into every data entry point using **Poka-Yoke (mistake-proofing)** rather than corrected after the fact. The five Q07 features are implemented once as reusable widgets and applied consistently across all eight data-entry modules.

---

## How to Run

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Launch the Desktop GUI (Tkinter - Primary Syllabus Deliverable)
python run.py
# (Or directly via: python src/main.py)

# 3. (Optional) Launch Web Portal Demo (with synthetic seed & 1-click Demo Access)
python run.py --web --demo
# Opens http://127.0.0.1:5000 with HMS_DEMO_MODE=1

# 4. Run automated test suite (246 non-Playwright unit tests + Playwright UI suites across 53 test files)
python -m unittest discover tests -p "test_[!p]*.py"

# 5. Regenerate SQC Pareto & Fishbone charts
python sqc/pareto_chart.py
python sqc/fishbone_diagram.py

# 6. Regenerate Shewhart SPC Control Chart (c-Chart)
python sqc/spc_chart.py

# 7. Regenerate FMEA Excel workbook
python docs/build_fmea.py
```

---

## System Modules (11 Domains & Complete Hospital Coverage)

| Tab / Route | Model / Blueprint | Core Purpose |
|---|---|---|
| Dashboard | `api/dashboard.py` | Live counts — patients, doctors, appointments, available rooms, unpaid bills, defects, DPMO, and Sigma level |
| Patients & UHID | `models/patient.py` | Register / update / delete patients with allergy documentation, vitals, and Patient 360° timeline |
| Appointments | `models/appointment.py` | Schedule appointments with automated slot conflict prevention & free slot lookup |
| OPD Queue & Tokens | `api/opd_queue.py` | Real-time digital token queue with consultation triage states |
| Visitor Passes | `api/support_api.py` | Inpatient visitor logging, pass issuance, and badge check-in/out |
| Triage & Vitals | `models/triage.py` | Standardized Emergency Severity Index (ESI Levels 1-5) & vital sign assessments |
| EMR & Timeline | `api/encounters.py` | 360° Electronic Medical Record with SOAP consultation encounters |
| e-Prescriptions | `models/formulary.py`, `models/prescription.py` | Prescriptions with Poka-Yoke drug allergy contraindication checks & printable slips |
| Clinical Orders | `api/clinical_orders.py` | STAT, Urgent, and Routine orders from doctors to nursing units |
| Emergency / Trauma | `api/emergency_api.py` | Casualty trauma board auto-prioritizing Code Red, Yellow, Green cases |
| ICU Vital Flowsheet | `api/emergency_api.py` | Hourly intensive care telemetry, arterial line, ventilator & GCS tracking |
| Operation Theatre | `api/ot_api.py` | Theatre schedules & WHO Surgical Safety Checklist (Sign In, Time Out, Sign Out) |
| Radiology & Imaging | `api/radiology_api.py` | Modality scan orders (X-ray, CT, MRI, USG) & radiologist diagnostic reports |
| Laboratory LIS | `models/lab_test.py` | Phlebotomy accessioning, critical value flags, and pathologist report release |
| Blood Bank | `api/blood_bank_api.py` | Donor registry, component inventory (PRBC, FFP, Platelets) & cross-matching |
| Admissions & Stays | `models/room.py` | Inpatient stays, ward assignments, and bed turnover clearance |
| Bed Board Matrix | `api/rooms.py` | Real-time hospital ward occupancy matrix across clinical departments |
| Bed Transfers | `api/admissions.py` | Patient bed movements with clinical handover reasons |
| Nursing Station & MAR | `api/nursing_api.py` | Medication Administration Records and vital monitoring flowsheets |
| Shift Handover (SBAR)| `api/shift_handover.py` | Standardized nursing shift handover logs with critical watchlists |
| Discharge Summaries | `api/admissions.py` | Hospital course summaries, discharge medications, and follow-up advice |
| Drug Formulary & e-Prescriptions | `models/prescription.py` | Read-only formulary autocomplete with allergy checks; printable external Rx (pharmacy stock out of scope) |
| Department OPD Desks | `models/opd_desk.py` | Dedicated token counters, sequential `<DEPT>-NNN` tokens, priority triage, and call-next queue control |
| Waiting Room Display | `templates/display.html` | Public high-contrast digital board at `/display/<dept_code>` with patient privacy protection (token-only) |
| Central Stores | `api/inventory_api.py` | Ward consumables catalog, bin locations, and stock issue requisitions |
| Invoicing & Billing | `models/bill.py` | Itemized patient bills, GST calculations, and payment tracking |
| Advance Deposits | `api/finance_ext_api.py` | IPD deposit collection, balance ledger, and receipt generation |
| Insurance / TPA | `api/finance_ext_api.py` | Cashless insurance pre-authorizations and claims settlement |
| Housekeeping | `api/support_api.py` | Room sanitization tasks, hygiene inspections, and bed turnover |
| Diet & Nutrition | `api/support_api.py` | Clinical diet orders (Diabetic, Renal, High-Protein) & kitchen dispatch |
| Ambulance Fleet | `api/support_api.py` | Emergency fleet dispatch with ALS/BLS vehicles and GPS trip logs |
| Biomedical Assets | `api/support_api.py` | Medical device registry, calibration dates, and work orders |
| Facility Maintenance | `api/support_api.py` | Hospital infrastructure maintenance tickets (HVAC, O2, Electrical) |
| Staff & Rosters | `api/people_api.py` | Staff directory, shift duty rosters, and leave approvals |
| Incidents & CAPA | `api/governance_api.py` | Sentinel event reporting, Root Cause Analysis (RCA), and CAPA tracking |
| Quality Audits | `models/quality_audit.py` | NABH & ISO 9001 hospital quality inspection checklist with compliance scoring |
| Defect Checksheet | `models/audit.py` | Quality defect checksheet feeding Pareto 80/20 and Shewhart SPC analyses |
| SPC Control Charts | `sqc/spc_chart.py` | 3-Sigma Shewhart control charts tracking waiting times and TAT |
| User Management | `api/auth.py` | 21-role RBAC user accounts, lockout management, and password resets |
| Patient Portal | `api/patient_portal_api.py`| Patient self-service access to appointments, Rx, labs, and bills |
---

## Q07 Feature Implementation (Poka-Yoke & Clinical Safety)

Quality is enforced through Poka-Yoke mistake-proofing across both Desktop GUI and Web Application interfaces:

| # | Feature | Desktop GUI (Tkinter) | Web Portal (Flask / JS) | How It Works & Poka-Yoke Impact |
|---|---|---|---|---|
| 1 | **Input Masking** | `src/widgets/phone_mask_entry.py` | `src/static/js/app.js` | Enforces `+91-XXXXX-XXXXX` on every keystroke, strips non-digit characters via regex, and caps at 10 digits |
| 2 | **Dropdown Lists** | `src/config.py` + `ttk.Combobox(state="readonly")` | HTML `<select>` validated against `src/config.py` | Categorical values (Gender, Blood Group, Department, Status, Role, Shift, Payment, Allergies) are strictly locked to standard sets |
| 3 | **Auto-Complete** | `src/widgets/autocomplete_entry.py` | Dynamic debounce search in `app.js` + `/api/patients/search` | Real-time substring query surfaces existing patient records as user types, preventing accidental duplicate patient charts |
| 4 | **Confirmation Modals** | `src/widgets/confirm_dialog.py` | Custom async modal dialogs in `app.js` | Critical UPDATE and DELETE operations require explicit two-step user confirmation before database execution |
| 5 | **Audit Logs** | `db_manager.log_audit()` + `audit_view.py` | Dual-tier logging (`db_manager` + `logging_service.py`) | Atomic transactional logging of `table_name`, `record_id`, `action`, `details`, and `timestamp` across SQLite & CSV trails |
| 6 | **Schedule Conflict Prevention** | `src/models/appointment.py` (`has_conflict`) | Real-time pre-flight checker + Slot Picker in `app.js` | Blocks doctor double-booking and patient time slot clashes with HTTP 409 conflict safeguards |
| 7 | **Drug Allergy Safety (ADR)** | `src/utils/validators.py` | Patient allergy badges + Pre-flight contraindication API | Checks patient allergy history against prescribed medicine classes to prevent adverse drug reactions |
| 8 | **Triage Vitals Validation** | `src/models/patient.py` (`record_vitals`) | Boundary checks in `validators.py` | Validates BP, pulse, temp, SpO2 against physiological limits and automatically flags critical triage severity |
| 9 | **Drug Formulary Poka-Yoke** | `src/models/prescription.py` | API `/api/formulary` | Enforces validated hospital formulary lookup (name, form, strength, category, allergy class) without inventory dependency |
| 10 | **Diagnostic Lab Reference Flags** | `src/models/lab_test.py` (`record_result`) | API `/api/lab-tests` | Automatically flags abnormal lab results outside biological reference intervals ($0$ or $1$) |
| 11 | **Emergency Priority Queue** | `src/models/triage.py` (`get_emergency_queue`) | API `/api/triage/queue` | Automatically prioritizes patients into Code Red, Yellow, Green based on vital boundaries |
| 12 | **Patient 360° Timeline** | `src/models/patient.py` (`get_patient_360_timeline`) | API `/api/patients/<id>/timeline` | Aggregates all chronological hospital touchpoints into a unified electronic health journey |
| 13 | **Printable Invoices & Summaries** | `src/utils/report_generator.py` | API `/api/bills/<id>/receipt` | Instant print-ready HTML & PDF receipts and clinical discharge summaries |
| 14 | **Shewhart SPC Control Chart** | `sqc/spc_chart.py` (`spc_service.py`) | `sqc/spc_control_chart.png` | Analyzes daily defect rates against 3-sigma UCL/LCL and verifies process stabilization |
| 15 | **Six Sigma DPMO Engine** | `src/utils/sigma_calculator.py` | API `/api/tqm/six-sigma` | Live DPMO and process sigma capability rating calculated on dashboard |
| 16 | **Department Token Scoping** | `src/models/opd_desk.py` | API `/api/opd-desk/queue` | Enforces `user_departments(user_id, department_id)` scoping with 403 audit logging and duplicate token blocks |
| 17 | **NABH & ISO Quality Checklist** | `src/models/quality_audit.py` | API `/api/quality-audits` | Standardized hospital audit matrix with departmental compliance percentages |
| 18 | **Startup Authentication & RBAC** | `src/views/login_dialog.py` | Top status bar in `main.py` | Desktop GUI login modal with 1-click Quick Login for Admin, Doctor, Receptionist |
| 19 | **Multi-Tier Boundary Validation** | `src/utils/validators.py` | Global REST API handler + Model layers | Enforces non-negative billing charges, DOB boundaries, room tariffs, stock pricing, and dropdown categorizations |
| 20 | **Dual-Tier Checksheet Synchronization** | `src/models/audit.py` | `src/utils/logging_service.py` | Automatically mirrors defect log additions to `TQM/data/checksheet.csv` in real-time for Pareto analysis |

---

## Institutional Guideline Compliance & Traceability

In accordance with the **Base Project Guideline (Sections 1 to 26)**, the system implements end-to-end clinical traceability from stakeholder need down to automated unit tests:

| Document / Dossier | Scope & Statutory Standard Covered | Key Deliverable |
|---|---|---|
| [`docs/RBAC_MATRIX.md`](docs/RBAC_MATRIX.md) | 21-Role Enterprise RBAC Matrix & Row-Level Security Rules | Complete permissions table across 11 module domains with audit violation logging. |
| [`docs/LITERATURE_REVIEW.md`](docs/LITERATURE_REVIEW.md) | NABH 6th Edition (10 Chapters) & ABDM Interoperability | Benchmarks (Apollo, Practo, e-Hospital, and NABH Case Study *"Small Hospital, Big Leap"*). |
| [`docs/STAKEHOLDER_SRS_TRACEABILITY.md`](docs/STAKEHOLDER_SRS_TRACEABILITY.md) | 10-Role Stakeholder Register & 24 Testable SRS Items | 6-Way Requirements Traceability Matrix (`SR-PAT-001` through `SR-SEC-003`). |
| [`docs/PROCESS_WORKFLOW_MAPS.md`](docs/PROCESS_WORKFLOW_MAPS.md) | Lean Waste Analysis (Muda), Multi-Role Swimlanes | Finite State Machines (FSM) for Appointment, Lab Order, and Bed lifecycles. |
| [`docs/REVIEW_DEFENSE_GUIDE.md`](docs/REVIEW_DEFENSE_GUIDE.md) | Review-1 & Review-2 Defense Dossier | 7-step live demo script, 5 verified negative error-prevention tests, Top 10 viva Q&As. |
| [`docs/DEMO_GUIDE.md`](docs/DEMO_GUIDE.md) | Live Demonstration & 7-Minute Script | Role-by-role directory (What to Click / What to Show) + 7-minute OPD walkthrough. |
| [`docs/UI_DESIGN_SYSTEM.md`](docs/UI_DESIGN_SYSTEM.md) | Clinical Editorial UI Architecture & Accessibility | Paper/Ink design tokens, offline WOFF2 typography (`~202.4 KB`), hairline tables, dot+text semantics, A4 print sheets. |
| [`docs/HIS_COVERAGE_MAP.md`](docs/HIS_COVERAGE_MAP.md) | Honest HIS Coverage Map (29 Areas, P0–P4) | Single-source-of-truth inventory generated from `COVERAGE_MAP` in `src/config.py` (`Deep`, `Working`, `Prototype`, `Simulated`, `Not built`). |

---

## One-Click Demo Access & Visual Showcase

Launch `python run.py --web --demo` (`HMS_DEMO_MODE=1`) to experience the **Clinical Editorial** interface (`Newsreader` headings, `Instrument Sans` UI, tabular `IBM Plex Mono` clinical data, self-hosted offline without CDN dependencies). Browse all **34 hospital roles (35 seeded demo accounts)** from the two-pane Demo Access directory (`POST /api/auth/demo-login`), jump directly into each role's dedicated workspace via `config.ROLE_LANDING`, toggle Paper (light) / Ink (dark) themes, inspect inline sparklines and SVG KPI charts, and hop between personas via the header **Switch Role** link. See [`docs/DEMO_GUIDE.md`](docs/DEMO_GUIDE.md) and [`docs/UI_DESIGN_SYSTEM.md`](docs/UI_DESIGN_SYSTEM.md).

| View | Desktop (`1440px`) | Mobile (`390px`) |
|---|---|---|
| **Demo Access Login** | ![Login Demo Desktop](screenshots/login_demo_desktop.png) | ![Login Demo Mobile](screenshots/login_demo_mobile_390.png) |
| **Admin KPI Dashboard (Light / Dark)** | ![Dashboard Light](screenshots/dashboard_admin_desktop.png) | ![Dashboard Mobile](screenshots/role_admin_mobile_390.png) |
| **Doctor 360° EMR (`/#emr`)** | ![Doctor EMR](screenshots/role_doctor_desktop.png) | ![Doctor Mobile](screenshots/role_doctor_mobile_390.png) |
| **Receptionist Front Office (`/#patients`)** | ![Receptionist Patients](screenshots/role_receptionist_desktop.png) | ![Receptionist Mobile](screenshots/role_receptionist_mobile_390.png) |
| **Lab Technician LIS (`/#lab`)** | ![Lab LIS](screenshots/role_lab_tech_desktop.png) | ![Lab Mobile](screenshots/role_lab_tech_mobile_390.png) |

---

## Process Measurement & KPI Formulations

Operational KPIs are calculated dynamically from transactional event timestamps rather than manually entered numbers:

| Process Indicator | Operational Definition & Formula | Target / Benchmark | Clinical Impact |
|---|---|:---:|---|
| **OPD Waiting Time** | $T_{\text{wait}} = t_{\text{consult\_start}} - t_{\text{check\_in}}$ | $< 15\text{ mins}$ | Reduces patient anxiety and clinic crowding |
| **Registration Duration** | $T_{\text{reg}} = t_{\text{save}} - t_{\text{intake\_open}}$ | $< 60\text{ secs}$ | Front-desk throughput via Poka-Yoke auto-complete |
| **Doctor Cycle Time** | $T_{\text{cycle}} = t_{\text{rx\_signed}} - t_{\text{consult\_start}}$ | $8\text{--}12\text{ mins}$ | Clinic scheduling capacity optimization |
| **Diagnostic Lab TAT** | $\text{TAT}_{\text{lab}} = t_{\text{verified}} - t_{\text{sample\_collected}}$ | $< 4\text{ hours}$ | Rapid diagnostic turnaround for critical pathology |
| **Shewhart Control Limits** | $CL = \bar{c},\; UCL = \bar{c} + 3\sqrt{\bar{c}},\; LCL = \max(0, \bar{c} - 3\sqrt{\bar{c}})$ | In Control | Statistical quality surveillance of daily defects |
| **Six Sigma DPMO** | $\text{DPMO} = \frac{D}{N \times O} \times 10^6 \implies \text{Sigma} \approx 0.8406 + \sqrt{29.37 - 2.221 \ln(\text{DPMO})}$ | $> 4.0\sigma$ | Mathematical quantification of administrative accuracy |

---

## Institutional Patient Identifier (UHID) & ABDM Hierarchy

The system strictly adheres to the National Health Authority (NHA) ABDM architectural standards by decoupling internal hospital records from national government identity documents:

```text
┌─────────────────────────────────────────────────────────────────────────────┐
│                       PATIENT IDENTIFICATION HIERARCHY                      │
└─────────────────────────────────────────────────────────────────────────────┘
                                       │
     ┌─────────────────────────────────┴─────────────────────────────────┐
     ▼                                                                   ▼
[ Internal Institutional Tier ]                         [ National Interoperable Tier ]
  UHID (Unique Hospital Identifier)                       ABHA (Ayushman Bharat Health Account)
  Format: UHID-2026-XXXXX                                 Format: 14-Digit / ABHA Address
  • Primary internal key for patient records              • Citizen-controlled health identity
  • Generated sequentially per facility                   • Nationwide interoperability layer
                                       │
     ┌─────────────────────────────────┴─────────────────────────────────┐
     ▼                                                                   ▼
[ Financial / Encounter Tier ]                          [ Statutory KYC Tier ]
  Encounter / Episode ID                                  Aadhaar / Passport / Voter ID
  Format: ENC-2026-XXXX                                   • Identity verification at intake only
  • Discrete outpatient/inpatient visit                   • NEVER used as database primary key
  • Links Vitals, Prescriptions, Bills                    • NEVER persisted in unencrypted tables
```

- **Format Enforcement:** `UHID-2026-XXXXX` zero-padded sequential formatting ([`format_uhid()`](src/models/patient.py)).
- **Patient 360° Binding:** Every historical encounter, triage vital sign, prescription, lab test, and invoice links directly to the permanent UHID.

---

## 5 Verified Negative Error-Prevention Demonstrations

In compliance with Review-2 criteria, the system demonstrates active mistake-proofing (Poka-Yoke) across five core failure modes:

| # | Failure Mode Tested | Negative Test Action | Expected Poka-Yoke Defense | System Response |
|:---:|---|---|---|:---:|
| **1** | **Doctor Double-Booking** | Book 2 appointments for Dr. Shalini Kapoor at `2026-11-20 10:30`. | Pre-flight slot conflict engine intercepts duplicate booking. | HTTP 409 Conflict; Booking rejected; Zero DB mutation |
| **2** | **Contraindicated Drug (ADR)** | Prescribe Amoxicillin to patient with documented Penicillin allergy. | Cross-check vs `DRUG_CONTRAINDICATION_MAP` intercepts order. | Submission blocked; Pop-up allergy warning displayed |
| **3** | **Expired Drug Dispensing** | Prescribe medicine batch with past expiry date (`2025-12-31`). | Batch expiry validator checks against current calendar date. | Prescription blocked; Low-stock/expiry alert raised |
| **4** | **Negative Billing Entry** | Enter `-250.00` for medicine charges. | Non-negative numeric boundary assertion in `validators.py`. | Form rejects submission; Error highlights charge field |
| **5** | **Future Date of Birth** | Enter DOB `2035-05-12` during patient registration. | ISO-8601 calendar validator checks `dob <= today`. | Rejection modal: *"Date of birth cannot be in future"* |

---

## Project Structure

```
HMS_Project/
├── run.py                         # Web Application launcher & port configuration
├── README.md                      # Project documentation and guide
├── requirements.txt               # Python project dependencies
├── .gitignore                     # Git ignore rules
│
├── src/
│   ├── main.py                    # Entry point — Native Desktop GUI (Tkinter, 10 tabs)
│   ├── web_app.py                 # Entry point — Flask Web Application & Blueprint router
│   ├── config.py                  # All dropdown lists + app constants (single source of truth)
│   │
│   ├── api/                       # Modular REST API Blueprints for Web Portal
│   │   ├── patients.py            # Patient CRUD & autocomplete API
│   │   ├── doctors.py             # Doctor roster API
│   │   ├── appointments.py        # Appointment scheduling API
│   │   ├── rooms.py               # Ward & bed inventory API
│   │   ├── staff.py               # Staff administration API
│   │   ├── medicines.py           # Pharmacy & low-stock API
│   │   ├── bills.py               # Billing & itemized invoicing API
│   │   ├── audit.py               # Audit trail viewer API
│   │   ├── dashboard.py           # Live KPI counters API
│   │   └── helpers.py             # API utilities & response helpers
│   │
│   ├── templates/                 # Jinja2 HTML templates for Web Application
│   │   ├── index.html             # Responsive Single-Page Application interface
│   │   ├── display.html           # Anonymous public waiting room display (/display/<dept>)
│   │   └── partials/              # Modular Jinja2 domain cards & OPD desk partial
│   │
│   ├── static/                    # Responsive UI assets (Vanilla CSS & JS)
│   │   ├── css/
│   │   │   └── style.css          # Modern dark/light design system
│   │   └── js/
│   │       └── app.js             # Client-side validation, input masking & async REST client
│   │
│   ├── database/
│   │   └── db_manager.py          # SQLite schema, connection pool, init_db(), log_audit()
│   │
│   ├── models/                    # Data-access layer — pure SQL, framework-agnostic
│   │   ├── patient.py
│   │   ├── doctor.py
│   │   ├── appointment.py
│   │   ├── opd_desk.py            # Department queues, sequential tokens & call-next
│   │   ├── formulary.py           # Read-only drug formulary & allergy-class tags
│   │   ├── prescription.py        # e-Prescription orders & print slips
│   │   ├── room.py
│   │   ├── staff.py
│   │   ├── medicine.py
│   │   ├── bill.py
│   │   └── audit.py               # audit_log reads + defect_log CRUD
│   │
│   ├── widgets/                   # Q07 Desktop GUI widgets (Tkinter)
│   │   ├── phone_mask_entry.py    # Feature 1: Input Masking
│   │   ├── autocomplete_entry.py  # Feature 3: Auto-Complete
│   │   └── confirm_dialog.py      # Feature 4: Confirmation Modals
│   │
│   ├── views/                     # Native Desktop GUI tabs (Tkinter)
│   │   ├── dashboard_view.py
│   │   ├── patients_view.py
│   │   ├── doctors_view.py
│   │   ├── appointments_view.py
│   │   ├── rooms_view.py
│   │   ├── staff_view.py
│   │   ├── medicines_view.py
│   │   ├── billing_view.py
│   │   ├── audit_view.py          # Feature 5: Audit Log viewer (read-only)
│   │   └── defects_view.py        # Defect Checksheet UI
│   │
│   └── utils/                     # Shared cross-cutting utilities
│       ├── validators.py          # Shared date, time, phone, and field validation rules
│       ├── logging_service.py     # Dual-tier logging service (SQLite + CSV)
│       └── exception_handler.py   # Global exception management & error logging
│
├── docs/
│   ├── LITERATURE_REVIEW.md       # NABH 6th Ed (10 chapters), ABDM/ABHA & Benchmarking Analysis
│   ├── STAKEHOLDER_SRS_TRACEABILITY.md # 10-Role Stakeholder Register & 6-Way Traceability Matrix
│   ├── PROCESS_WORKFLOW_MAPS.md   # As-Is vs To-Be OPD Swimlanes & State Machines (Appt/Lab/Bed)
│   ├── REVIEW_DEFENSE_GUIDE.md    # Review-1 & Review-2 Defense Dossier, Live Demo Scripts & Viva Q&A
│   ├── SRS.md                     # Software Requirements Specification
│   ├── SRS_HMS_AjayBora.docx      # Formal SRS document
│   ├── architecture.md            # Full layer diagram and file-by-file responsibilities
│   ├── architecture.png           # System architecture flowchart image
│   ├── USER_MANUAL.md             # Comprehensive User and Operations Manual
│   ├── GITHUB_ISSUES.md           # Defect register mapped to checksheets & commits
│   ├── ER_Diagram.md              # Entity-relationship diagram (Mermaid)
│   ├── sipoc_diagram.png          # SIPOC process map image
│   ├── FMEA_RiskAudit.xlsx        # FMEA matrix with formula-driven RPN scores
│   ├── build_fmea.py              # Regenerates FMEA_RiskAudit.xlsx
│   └── testing.md                 # Testing strategy and test record format
│
├── TQM/                           # TQM documentation
│   ├── assigned_quality_goal.md
│   ├── customer_requirements.md
│   ├── quality_features.md
│   ├── CTQ_Tree.md
│   ├── SIPOC.md
│   ├── FMEA.md
│   ├── Pareto.md
│   ├── Fishbone.md
│   ├── PDCA.md
│   ├── error_prevention.md
│   ├── process_control.md
│   ├── process_map.md
│   ├── quality_monitoring.md
│   ├── requirements_traceability.md
│   ├── software_features_tqm_mapping.md
│   └── data/                      # TQM SQC CSV Datasets & Audits
│       ├── audit_logs.csv
│       ├── checksheet.csv
│       ├── error_logs.csv
│       ├── process_metrics.csv
│       └── quality_metrics.csv
│
├── sqc/
│   ├── pareto_chart.py            # 80/20 defect frequency analysis
│   ├── pareto_chart.png           # Generated Pareto chart
│   ├── fishbone_diagram.py        # Ishikawa root-cause diagram generator
│   └── fishbone_diagram.png       # Generated Fishbone diagram
│
└── tests/                         # 246 non-Playwright unit & integration tests + Playwright suites across 53 test files (34 roles, 381 API routes, 117 tables, 52 FMEA rows, 32 coverage areas)
    ├── test_demo_login_task1.py   # One-click demo login cards, HMS_DEMO_MODE=0 404 gating, RBAC & audit log
    ├── test_ui_polish_task2.py    # Bed occupancy KPI, UHID/phone search, SVG charts & dark mode assets
    ├── test_demo_readiness_task3.py # Synthetic `--demo` seeding idempotency & timestamp KPI checks
    ├── test_security_task1.py     # Werkzeug salted password hashing, legacy upgrade, CSRF protection
    ├── test_appointments_task2.py # Slot uniqueness, concurrency locks, doctor schedules, transitions
    ├── test_lab_workflow_task3.py # LAB_ORDER_STATUS FSM, SR-LAB-05 billing lock, verification release lock
    ├── test_patient_identity_task4.py # UHID uniqueness, ABHA 14-digit validation, duplicate 409 check, masking
    ├── test_kpis_task5.py         # Timestamp-derived OPD wait time, cycle time, lab TAT, no-show rate
    ├── test_backup_restore_task7.py # PRAGMA integrity_check validation and disaster recovery database restore
    ├── test_institutional_uhid.py # Institutional UHID generation and padding tests
    ├── test_extended_process_states.py # Extended appointment and room state machine tests
    ├── test_db.py                 # Data access layer & CRUD tests
    ├── test_validators.py         # Input validation & boundary condition tests
    ├── test_billing_validation.py # Non-negative billing and decimal rounding tests
    ├── test_appointment_boundaries.py # Slot conflict & calendar boundary tests
    ├── test_patient_boundaries.py # Future DOB upper bound & phone digit validation
    ├── test_room_boundaries.py    # Room tariff boundaries & categorical type validation
    ├── test_medicine_boundaries.py # Pharmacy non-negative stock & unit pricing tests
    ├── test_staff_doctor_boundaries.py # Staff role, shift & department verification tests
    ├── test_admission_boundaries.py # Inpatient stay chronology & admission date validations
    ├── test_purchase_boundaries.py # Supplier name, non-negative unit cost & delivery date chronology
    ├── test_quality_audit_boundaries.py # Quality audit compliance scoring, non-zero max_score & date checks
    ├── test_spc_resilience.py     # Checksheet CSV resilient parsing & null-safe API serialization
    ├── test_triage_boundaries.py  # Emergency vitals safe-casting, hypothermia & crisis diastolic checks
    ├── test_lab_module.py         # Inverted reference range prevention & non-negative result validation
    ├── test_prescription_boundaries.py # Non-negative dispense quantity & active status checks
    ├── test_audit_sync.py         # Real-time checksheet CSV dual-sync tests
    ├── test_api_error_handling.py # Global REST API validation HTTP 400 error handling
    ├── test_tqm_services.py       # Dual-tier logging and exception handling tests
    ├── test_web_app.py            # Web application endpoints & static asset tests
    └── test_clinical_poka_yoke.py # Schedule conflict, allergy safety & triage vitals tests
```

---

## Evaluation Deliverables & Marking Scheme (70 Raw Marks)

| Milestone / Deliverable | Max Marks | Mapped COs | Required Artefacts & Submission Files | Status |
|---|:---:|:---:|---|:---:|
| **Review 1: Setup & SRS** | 10 Marks | CO1 | GitHub repo initialized, System Architecture Flowchart (`docs/architecture.png`, `docs/architecture.md`), SRS document (`docs/SRS.md`, `docs/SRS_HMS_AjayBora.docx`), Scope definition. | Completed |
| **Review 2: Base System & CRUD** | 15 Marks | CO1, CO2 | 8 Core CRUD modules + 5 assigned Q07 features (Input Masking, Dropdown Lists, Auto-Complete, Confirmation Modals, Audit Logs). Verified via `tests/test_db.py` & web portal. | Completed |
| **Review 3: FMEA & Risk Audit** | 15 Marks | CO2 | Formula-driven FMEA Matrix with RPN calculations (`docs/FMEA_RiskAudit.xlsx`, `TQM/FMEA.md`), SIPOC Process Map (`TQM/SIPOC.md`, `docs/sipoc_diagram.png`), CTQ Tree (`TQM/CTQ_Tree.md`), Defect Checksheet (`TQM/data/checksheet.csv`). | Completed |
| **Review 4: SQC & Continuous Improvement** | 15 Marks | CO2, CO3 | Pareto Chart with 80/20 analysis (`sqc/pareto_chart.png`, `TQM/Pareto.md`), Ishikawa Fishbone Root-Cause Diagram (`sqc/fishbone_diagram.png`, `TQM/Fishbone.md`), PDCA continuous improvement cycle log (`TQM/PDCA.md`). | Completed |
| **Final Demonstration & Viva** | 10 Marks | CO3 | Live software demonstration (Web Portal `python run.py` / Desktop GUI `python src/main.py`), bug-handling defense, oral viva defense on TQM tools selection. | Ready |
| **Documentation & GitHub Health** | 5 Marks | CO3 | Comprehensive `README.md`, User & Operations Manual (`docs/USER_MANUAL.md`), ≥30 meaningful commit history (**148+ commits logged**; verify via `git rev-list --count HEAD` or [GitHub Commits](https://github.com/AjayBora002/TQM-Hospital-Management-System/commits/main)), 15 Defect Issues documented in `docs/GITHUB_ISSUES.md` matching `TQM/data/checksheet.csv`. | Completed |
| **Total Assessment** | **70 Marks** | **CO1, CO2, CO3** | All 4 reviews, live demonstration, and documentation artifacts fully synchronized. | **100% Complete** |

---

## Architectural Design Rules

1. **Models never import UI frameworks.** All SQL lives exclusively in `src/models/`.
2. **Views never execute raw SQL.** Data access always goes through validated model functions.
3. **Poka-Yoke widgets are written once.** `PhoneMaskEntry`, `AutocompleteEntry`, and `ConfirmDialog` are centralized in `src/widgets/` and imported everywhere.
4. **Categorical dropdowns are single-source.** All fixed value lists live in `src/config.py`.
5. **Atomic audit logging.** `log_audit()` is called inside the model within the database transaction, preventing unlogged side-effects.

---

## Repository Principle

> Data accuracy must be built into the entry process, not corrected after the fact.
