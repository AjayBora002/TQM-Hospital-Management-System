# Hospital Management System (HMS) — Comprehensive User & Operations Manual

**Course:** BBAT104 — Fundamentals of Total Quality Management  
**Academic Session:** 2026–27  
**Student:** Ajay Bora (Roll No: 2410302008 — Branch: CSE — Section B)  
**Assigned Quality Goal:** Q07 — Improve Data Accuracy  
**Repository Identifier:** `BBAT104_TQM_2410302008` (GitHub: `TQM-Hospital-Management-System`)  
**Platform Version:** Modern Enterprise Clinical Edition (21 Roles, 11 Domains, Zero-Trust Server-Side RBAC)

---

## 1. System Overview & Architecture

The Hospital Management System is an enterprise-grade clinical and administrative software platform designed in compliance with **NABH Hospital Standards**, **ABDM (Ayushman Bharat Digital Mission)** digital health guidelines, and **Total Quality Management (TQM)** principles under **Quality Goal Q07 (Improve Data Accuracy)**.

### Architectural Highlights:
- **Zero-Trust Server-Side RBAC**: Every REST API route is protected by the `@require_permission(module, action)` decorator in `src/auth/permissions.py`. Unauthorized calls return `401 Unauthorized` or `403 Forbidden` and write to the immutable security audit trail.
- **Enterprise Authentication**: Werkzeug PBKDF2-HMAC password hashing, secure session management, **15-minute idle timeout** with 2-minute proactive warning, and **5-attempt account lockout** protection.
- **Clinical Editorial Interface (Offline-First)**: Flat `224px` sidebar navigation with 11 domain groupings and bundled `1.5px` SVG icons, `Newsreader` + `Instrument Sans` + tabular `IBM Plex Mono` self-hosted `.woff2` fonts (`~202.4 KB`), Paper/Ink themes, breadcrumb topbar, global search (`/` keyboard shortcut), and dot+text status indicators (see [`docs/UI_DESIGN_SYSTEM.md`](UI_DESIGN_SYSTEM.md)).
- **Dedicated Print Views**: Ink-clean `@media print` and standalone `report_generator.py` sheets locked to Paper light styling for Prescriptions, Lab Reports, Discharge Summaries, and Itemized Bills.
- **21 Stakeholder Roles**: Complete separation of duty across administrative, medical, nursing, diagnostic, allied healthcare, and patient roles.
- **Automated Verification**: Comprehensive test suite with 176 automated tests passing in under 5 seconds.

---

## 2. Launching the Application

### 2.1 Web Platform (Modern Clinical SaaS)
Launch the web interface locally (or pass `--demo` to enable `HMS_DEMO_MODE=1` and seed synthetic sample records if empty):
```bash
python run.py --web --demo
```
Access the application in any modern browser:
- **URL**: `http://127.0.0.1:5000` (or `http://127.0.0.1:5000/login`)
- When unauthenticated, the application automatically redirects to the clinical sign-in page.

### 2.2 Native Desktop GUI (Tkinter)
Launch the legacy Tkinter desktop interface:
```bash
python run.py
```

### 2.3 Executing the Automated Quality Test Suite
Execute all 214 automated unit and integration tests:
```bash
python -m unittest discover tests -p "test_[!p]*.py"
```

---

## 3. Authentication & One-Click Demo Access

### 3.1 Sign In & Demo Access Workflow
1. Navigate to `http://127.0.0.1:5000/login`.
2. **Standard Credentials Form**: Enter your authorized username and password (no passwords are ever pre-filled).
3. **One-Click Demo Access (`HMS_DEMO_MODE=1`)**:
   - When Demo Mode is active, a visible **DEMO MODE** banner appears and the **Demo Access** grid renders cards dynamically from SQLite + `db_manager.SEEDED_DEMO_USERS` + `src/auth/permissions.py` (grouped into **Front Office, Clinical, Diagnostics, Inpatient, Finance, Support, Quality, Admin**).
   - Use the search box or group filter pills to locate any role (including `desk_ent`, `desk_eye`, `desk_ortho`, `desk_derma`), then click a card.
   - Clicking a card calls `POST /api/auth/demo-login`, sets the normal HttpOnly session and rotated CSRF token, records a `DEMO LOGIN` entry in `audit_log`, and opens the role's dedicated workspace via `config.ROLE_LANDING` (e.g., Doctor -> `/#emr`, Nurse -> `/#nursing`, Lab Tech -> `/#lab`, Receptionist -> `/#patients`, Cashier -> `/#billing`).
   - Users created later by an admin are strictly excluded from Demo Access; when `HMS_DEMO_MODE=0`, Demo Access cards are hidden and demo endpoints return `HTTP 404`.
4. **Quick Role Switching**: Click **Switch Role** in the top header bar anytime to log out and return to the Demo Access card grid.

![Demo Login Screen](../screenshots/login_demo_desktop.png)
![Admin KPI Dashboard](../screenshots/dashboard_admin_desktop.png)

### 3.2 Demo Accounts (21 Personas)
All demo accounts are pre-seeded in SQLite with default credentials:
- **Admin**: `admin` / `admin123`
- **Hospital Manager**: `manager` / `mgr123`
- **Doctor (Lead Cardiologist)**: `doctor` / `doc123`
- **Nurse (Cardiac Ward)**: `nurse` / `nurse123`
- **Ward Manager**: `ward_mgr` / `ward123`
- **Receptionist**: `receptionist` / `rec123`
- **Lab Technician**: `labtech` / `lab123`
- **OPD Desk Attendant**: `desk_ent` / `desk123` (also `desk_eye`, `desk_ortho`, `desk_derma`)
- **Cashier**: `cashier` / `cash123`
- **Patient**: `patient` / `pat123`
- **Quality Manager**: `quality_mgr` / `qual123`
- **Radiologist**: `radiologist` / `rad123`
- **OT Manager**: `ot_mgr` / `ot123`
- **Blood Bank Tech**: `bloodbank_tech` / `bb123`
- **Housekeeping Supervisor**: `housekeeper` / `hk123`
- **Biomedical Engineer**: `biomed_eng` / `bio123`
- **HR Manager**: `hr_mgr` / `hr123`
- **Store Manager**: `store_mgr` / `store123`
- **Insurance / TPA Desk**: `insurance_desk` / `ins123`
- **Ambulance Dispatcher**: `ambulance_disp` / `amb123`
- **Dietitian**: `dietitian` / `diet123`

### 3.3 Session Idle Timeout Policy
- The system enforces a strict **15-minute inactivity timeout**.
- If no mouse, keyboard, or touch events occur for **13 minutes**, a prominent toast alert notifies the user:
  `⚠️ Idle Session Warning: Inactivity timeout in 2 minutes. Any unsaved data will be secured.`
- At 15 minutes, the session is invalidated server-side, and the browser redirects to `/login`.

### 3.4 Brute-Force Lockout
- After 5 consecutive failed login attempts for any account, that account is automatically locked for **15 minutes**.
- All lockout events are recorded in `login_attempts` with client IP and timestamps.

### 3.5 Changing Password
1. Click the profile avatar in the top-right corner of the topbar.
2. Select **Change Password** from the dropdown menu.
3. Enter your current password and your new password (minimum 6 characters).
4. Click **Update Password**.

---

## 4. Navigation & Workspace Controls

### 4.1 Collapsible Sidebar
- Click the hamburger toggle button in the sidebar header to collapse the sidebar into icon-only mode.
- Hovering over any icon in collapsed mode surfaces an instant tooltip.
- Navigation items are organized into 11 distinct clinical and administrative domains:
  1. **Dashboard**
  2. **Front Office**
  3. **Clinical Care**
  4. **Diagnostics**
  5. **Inpatient (IPD)**
  6. **Pharmacy & Supply**
  7. **Finance & TPA**
  8. **Support Services**
  9. **People & HR**
  10. **Quality & TQM**
  11. **Administration**
  12. **Patient Portal**

### 4.2 Top Bar Features
- **Facility Label**: Displays the active facility name (**Apex Central Hospital**) as a static clinical header indicator.
- **Global Search Button**: Clicking or pressing the `/` key anywhere in the application opens the global patient search dialog.
- **Notification Bell**: Live system alert counter for critical clinical orders and turnaround time warnings.
- **User Profile Menu**: Displays user initials avatar, full name, role badge, session status, password management, and one-click Sign Out.

### 4.3 Persistent Patient Context Banner
Whenever a patient is selected from a table, appointment queue, bed board, or search result, the **Patient Context Banner** docks immediately below the topbar:
- Displays: UHID (e.g., `UHID-2026-0001`), Full Name, Age / Gender, Blood Group, Location (e.g., `Bed 101` or `Outpatient`), and Allergies (red warning pill if documented).
- **Quick Action Buttons**:
  - `+ SOAP Note`: Instantly opens clinical consultation encounter.
  - `💊 Prescribe`: Navigates to e-Prescription with patient pre-selected.
  - `🧪 Order Lab`: Navigates to LIS orders with patient pre-selected.
  - `🛏️ Admit`: Navigates to Inpatient Admissions with patient pre-selected.
  - `💳 Bill`: Navigates to Invoices with patient pre-selected.
  - `360° EMR`: Opens the complete chronological clinical timeline.
  - `✕ Clear`: Dismisses active patient context.

### 4.4 Global Quick Search (`/`)
- Press `/` from anywhere in the application to summon the search modal.
- Type full or partial patient name, phone number, or UHID.
- Click any result row to immediately lock that patient into the persistent banner.

---

## 5. Domain-by-Domain Operational Workflows

### 5.1 Front Office
- **Patient Registration & Duplicate Check**: Registers new patients with input masking (`+91-XXXXX-XXXXX`), mandatory blood group dropdown, and automated duplication check by phone number. Assigns standard institutional UHID (`UHID-YYYY-XXXX`).
- **Appointments & Doctor Schedules**: Books appointments against standard 15-minute slot intervals, validating against double-booking, collects consultation fees, and prints official OPD appointment slips.
- **Visitor Passes**: Issues hospital visitor badges with relation to inpatient, contact phone, and room assignment. Tracks check-in and check-out times.

### 5.2 Clinical Care
- **Triage & Acuity Scoring**: Performs standardized Emergency Severity Index (ESI) Level 1 through 5 scoring, vital signs (BP, Pulse, SpO2, Temperature), and presenting complaints.
- **360° EMR & SOAP Consultations**: Records Subjective, Objective, Assessment, and Plan (SOAP) clinical encounter notes with attending physician attribution.
- **e-Prescriptions with Poka-Yoke Allergy Checks**: Selects medicine from active formulary, sets dosage, frequency, and duration. Warns immediately if the patient has a documented allergy matching the prescribed drug.
- **Doctor Clinical Orders**: Physicians dispatch STAT, Urgent, or Routine medication administration and vital monitoring orders directly to the nursing station.
- **Emergency / Trauma Board**: Real-time casualty board tracking incoming trauma cases, GCS scores, resuscitation bays, and attending trauma surgeons.
- **ICU Vital Flowsheet**: Hourly intensive care telemetry recording invasive arterial blood pressure, SpO2, ventilator mode, inotrope titrations, and hourly urine output.
- **Operation Theatre (OT) & WHO Checklist**: Schedules surgical procedures, assigns theatre rooms, lead surgeons, and anaesthetists. Enforces the WHO Surgical Safety Checklist (Sign In, Time Out, Sign Out).
- **Radiology & Medical Imaging**: Orders X-Ray, CT, MRI, and Ultrasound scans. Radiologists review imaging series and file digitally signed diagnostic findings.

### 5.3 Diagnostics
- **Laboratory Information System (LIS)**: Tracks diagnostic investigations through Sample Collection &rarr; Accessioning &rarr; Processing &rarr; Pathologist Verification &rarr; Report Release. Flags critical values outside biological reference intervals.
- **Blood Bank & Transfusion Safety**: Manages voluntary donor registration, serology screening, blood component inventory (Packed Red Blood Cells, Fresh Frozen Plasma, Platelets), and clinical cross-match requests.

### 5.4 Inpatient (IPD)
- **Admissions & Bed Board**: Bed matrix visualizing room availability, current occupancy, and sanitization status across wards (Cardiology, Orthopedics, General, ICU).
- **Bed Transfers**: Moves inpatients between beds or wards with clinical justification and nursing handover.
- **Nursing Station & MAR**: Medication Administration Record tracking dose schedules, vital recordings, and nursing shift handovers.
- **Shift Handover (SBAR)**: Standardized Situation-Background-Assessment-Recommendation transition of patient care between duty shifts.
- **Discharge Summaries**: Formulates clinical course summaries, discharge medications, follow-up advice, and bed turnover clearance.

### 5.5 Drug Formulary & Department OPD Desks (Pharmacy Stock is Out of Scope; Future Phase)
- **Scope Decision**: Internal pharmacy retail inventory, stock deduction, and dispensing are out of scope (future phase). Replaced by a standardized read-only hospital Drug Formulary.
- **Allergy-Checked e-Prescriptions**: Doctors prescribe medications with automated allergy cross-checks and dosage guidelines. Prescriptions are printable for patients to purchase outside.
- **Department OPD Token Counters**: Specialized desks in each OPD (ENT, Eye, Ortho, Dermatology, etc.) issue sequential tokens (`<DEPT>-NNN`), manage priority triage, and call waiting patients.
- **Public Digital Waiting Displays**: Large-font, auto-refreshing public boards at `/display/<dept_code>` broadcasting current serving tokens and doctor rooms with strict patient privacy (no patient names).

### 5.6 Finance & Accounts
- **Invoicing & Billing**: Consolidates consultation fees, room rent, pharmacy items, and lab investigations into itemized patient bills with GST breakdowns.
- **IPD Advance Deposits**: Collects advance payments for inpatient stays, updates the ledger, and prints advance receipts.
- **Insurance / TPA Claims**: Manages Third-Party Administrator insurance claims, pre-authorization submissions, approved coverage amounts, and cashless settlements.

### 5.7 Support Services
- **Housekeeping & Bed Turnaround**: Coordinates room sanitization tasks (Terminal Clean, Routine, Biohazard) to return discharged beds to `Available` status.
- **Dietetics & Patient Nutrition**: Prescribes customized clinical diets (Diabetic, Renal, High-Protein, Liquid, NPO) and tracks meal preparation and ward delivery.
- **Ambulance Fleet Dispatch**: Logs emergency ambulance dispatches, vehicle types (ALS/BLS), driver assignments, and destination GPS coordinates.
- **Biomedical Assets**: Maintains hospital medical equipment registers (ventilators, defibrillators, dialysis machines) with preventive maintenance and calibration tracking.
- **Facility Maintenance Tickets**: Logs engineering tickets for HVAC, medical gas pipelines, electrical systems, and plumbing.

### 5.8 People & Staff
- **Staff Directory**: Registry of healthcare workers, doctors, nurses, technicians, and administrative staff.
- **Shift Rosters**: Manages morning, evening, and night duty rosters across departments.
- **Leave Requests**: Staff leave submission and supervisor approval workflows.

### 5.9 Quality & Governance
- **Quality Incidents & CAPA**: Root Cause Analysis (RCA) and Corrective & Preventive Action cycles for clinical sentinel events, medication errors, and near misses.
- **Quality Audits**: Structured checklists evaluating hospital infection control, record completeness, and pharmacy expiry audits.
- **Defect Checksheet & Pareto Analysis**: Classifies data-entry defects (missing phone, wrong blood group, unmapped room) and plots defect distributions.
- **Statistical Process Control (SPC)**: 3-Sigma control charts tracking OPD waiting times, medication error rates, and laboratory turnaround times.

### 5.10 System Administration
- **User Management & RBAC**: Administers accounts for all 21 stakeholder roles, locks/unlocks users, and triggers administrative password resets.
- **Database Backup & Hot Recovery**: Creates atomic online SQLite database snapshots with sha256 checksums and automated verification.
- **Security Audit Trail**: Immutable query trail of every database mutation and unauthorized access attempt.

### 5.11 Patient Self-Service Portal
- When logged in with a `Patient` role, accesses personal health records:
  - Upcoming and past doctor appointments.
  - Active e-Prescriptions with dosage instructions.
  - Released diagnostic lab reports.
  - Billing invoices and payment receipts.

### 5.12 Department OPD Token Desk & Public Display Board
- **Role Assignment & Department Scoping**: Attendants (`OPD Desk Attendant`) log in with departmental credentials (e.g., `desk_ent`, `desk_eye`, `desk_ortho`). Scoping tables (`user_departments`) ensure attendants only see and act on their assigned department queues; unauthorized cross-department access is strictly forbidden (HTTP 403) and logged to security audit trail.
- **Patient Slip Search & Verification**: Attendants look up patients arriving at the department counter using their appointment slip UHID, contact phone number, or patient name.
- **Triage Priority & Token Issuance**: Attendants select triage priority (`Normal`, `Urgent`, `Emergency`) and click **Issue Token** to generate a sequential departmental token (`<DEPT_CODE>-NNN`). Transaction locks prevent duplicate tokens for the same appointment.
- **Queue Calling & Status Workflow**:
  - Attendant clicks **Call Next Patient** to call the next waiting patient according to triage priority and check-in time.
  - Manages status transitions: `Waiting` → `Called` → `In consultation` → `Completed`.
  - Supports exception handling via `Skip`, `No-show`, and `Recall` controls.
- **Real-Time Waiting Room Display (`/display/<dept_code>`)**:
  - Full-screen responsive board accessible without authentication for wall monitors.
  - Displays currently serving token, consulting doctor, and room/cabin number alongside the next 5 queue tokens.
  - Full HIPAA / NABH PII compliance: strictly token numbers displayed, ensuring zero patient name leakage in public waiting areas.

---

## 6. Dedicated Clinical Print Views

The system includes standardized print templates that automatically strip away application navigation, sidebars, and buttons during printing (`@media print`):

1. **e-Prescription Slip**:
   - Hospital letterhead with address, contact info, and NABH accreditation tag.
   - Patient demographics strip (UHID, Name, Age/Sex, Blood Group, Allergy alert).
   - Structured Rx medication table (Drug name, dosage, frequency, duration, special instructions).
   - Doctor's digital signature block and medical registration number.
   - ABDM QR code placeholder.
2. **Laboratory Diagnostic Report**:
   - Patient and ordering physician details.
   - Test parameter, observed value, unit, biological reference interval.
   - Highlighted flags for abnormal high/low values.
   - Dual sign-off: Medical Lab Technician and Consultant Pathologist.
3. **Discharge Summary**:
   - Admission and discharge dates with total length of stay.
   - Primary and secondary diagnoses.
   - Clinical course during hospitalization, procedures performed.
   - Discharge medications and dietary/wound care advice.
   - Emergency contact numbers and scheduled follow-up clinic date.
4. **Tax Invoice & Bill**:
   - Invoice number, date, and hospital GSTIN.
   - Itemized charge ledger categorized by department (Consultation, Diagnostics, Bed charges). Drug prescriptions are fulfilled via external pharmacy using standardized e-Prescription slips.
   - Subtotal, GST, advance deposits applied, and net balance due.
   - Cashier signature and payment QR code.

To print any document, open its preview in the application and click the **Print Document** button or press `Ctrl + P`.

---

## 7. Keyboard Shortcuts, Themes & Responsive Views

- **Dark / Light Theme Toggle**: Respects OS `prefers-color-scheme` on initial visit and persists user choice in `localStorage`.
- **Keyboard Shortcuts & Ergonomics**:
  - `/` — Open Global Patient Search & **Recent (Last 5)** patient history
  - `g` then `d` — Navigate directly to Dashboard
  - `Ctrl + K` — Open Module Command Palette
  - `Enter` / `Ctrl + Enter` — Advance to the next form field or submit with the sticky Save bar
  - `?` — Open Keyboard Shortcuts & contextual **5-step Page Guide** help drawer
  - `Esc` — Close any active modal, print overlay, or row-click **Slide-Over Detail Drawer**
- **Workflow Safety & Mobile Ergonomics**:
  - **My tasks & Progressive Forms**: Sidebar groups start collapsed cleanly around a pinned **My tasks** block, long forms collapse optional fields inside **More details**, and completed saves display direct next-step actions (e.g., **Book an appointment?** or **Print receipt?**).
  - **8-Second Undo & Safe Tables**: Cancellations and payment toggles name the patient/bill explicitly before confirming and surface an **Undo** action for 8 seconds; dense tables display 6 key columns with a **Columns** toggle, sticky filters, and `44px` touch targets on `390px` mobile screens.
- **Refreshed Role Landing Views (`1440px` / `390px`)**:
  - Doctor EMR (`/#emr`): [Desktop](../screenshots/role_doctor_desktop.png) · [Mobile](../screenshots/role_doctor_mobile_390.png)
  - Receptionist Front Office (`/#patients`): [Desktop](../screenshots/role_receptionist_desktop.png) · [Mobile](../screenshots/role_receptionist_mobile_390.png)
  - Nursing Station (`/#nursing`): [Desktop](../screenshots/role_nurse_desktop.png) · [Mobile](../screenshots/role_nurse_mobile_390.png)
  - Lab Technician LIS (`/#lab`): [Desktop](../screenshots/role_lab_tech_desktop.png) · [Mobile](../screenshots/role_lab_tech_mobile_390.png)
  - OPD Token Desk (`/#opd-desk`): [Desktop](../screenshots/role_desk_ent_desktop.png) · [Mobile](../screenshots/role_desk_ent_mobile_390.png)
  - Cashier Billing (`/#billing`): [Desktop](../screenshots/role_cashier_desktop.png) · [Mobile](../screenshots/role_cashier_mobile_390.png)
