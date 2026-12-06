# HMS Live Demonstration Guide & 7-Minute Walkthrough

**Course:** BBAT104 — Fundamentals of Total Quality Management (TQM)  
**Quality Goal:** Q07 — Improve Data Accuracy  
**Quick Launch Command:**
```bash
python run.py --web --demo
```
Launching with `--web --demo` sets `HMS_DEMO_MODE=1`, seeds clearly labeled `[SYNTHETIC DEMO]` sample records if transactional tables are empty, and opens the **Clinical Editorial Two-Pane Demo Access Portal** at `http://127.0.0.1:5000/login` (zero CDN calls; Paper light / Ink dark themes; see `docs/UI_DESIGN_SYSTEM.md`).

---

## 1. Quick-Switch Role Directory (28 Roles · 31 Seeded Accounts)

All accounts below appear automatically as clickable cards inside the **Demo Access** panel on `/login` (filtered dynamically from SQLite + `db_manager.SEEDED_DEMO_USERS` + `src/auth/permissions.py`). Use the **"Switch Role"** button in the top application bar anytime to log out and hop to another persona in one click.

| Group | Role | Username | Landing Route | What to Click | What to Show / Verify |
|---|---|---|---|---|---|
| **Front Office** | Receptionist | `receptionist` | `/#patients` | **Save Patient** / **Appointments** -> **Book Slot** | Input masking (`+91`, ABHA, pincode), fuzzy duplicate check (HTTP 409 + override audit), slot picker from `doctor_schedule`. Attempting **Save Doctor** proves HTTP 403 RBAC. |
| **Front Office** | OPD Desk Attendant (ENT) | `desk_ent` | `/#opd-desk` | Search patient -> **Issue Token** -> **Call Next** | Sequential `<DEPT>-NNN` token counter (`ENT-001`), strict `user_departments` scoping, and public privacy waiting display `/display/ENT`. |
| **Front Office** | OPD Desk Attendant (Eye/Ortho/Derma) | `desk_eye`, `desk_ortho`, `desk_derma` | `/#opd-desk` | Department selector -> **Open Public Display Board** | Separate department queues proving row-level isolation across clinics. |
| **Front Office** | Patient | `patient` | `/#portal` | **My Health Portal** / **Appointments** | Self-service view of own appointments, prescriptions, released lab reports, and bills (zero clinical write access). |
| **Clinical** | Doctor | `doctor` | `/#emr` | **Load Patient EMR** / **e-Prescriptions** | 360° EMR timeline, SOAP note recording, allergy contraindication Poka-Yoke alert (blocks Penicillin for Penicillin-allergic patient). |
| **Clinical** | Telemedicine Doctor | `telemed_doc` | `/#telemedicine` | **Book Tele-Consult** | Virtual video encounter scheduling and meeting room tracking. |
| **Clinical** | OT Manager | `ot_mgr` | `/#ot` | **Checklist** | Surgical theatre schedule and WHO Surgical Safety Checklist verification. |
| **Clinical** | Physiotherapist | `physiotherapist` | `/#physiotherapy` | **Physiotherapy** schedule form | Rehab session plans and functional recovery progress notes. |
| **Clinical** | Dietitian | `dietitian` | `/#dietetics` | **Prescribe Patient Diet** | Therapeutic calorie & allergy-checked meal plans. |
| **Clinical** | MRD Officer | `mrd_officer` | `/#mrd` | **Medical Records (MRD)** | ICD-10 diagnostic coding and physical/digital chart retrieval requests. |
| **Diagnostics** | Lab Technician | `lab_tech` | `/#lab` | **New Lab Investigation** -> Sample/Verify/Release | Enforces `LAB_ORDER_STATUS` FSM: blocks sample collection while bill is unpaid (`SR-LAB-05`) and blocks release prior to verification. |
| **Diagnostics** | Radiologist | `radiologist` | `/#radiology` | **Radiology & PACS** -> **Report** | Modality imaging queue (X-Ray, CT, MRI) and signed radiologist findings. |
| **Diagnostics** | Blood Bank Technician | `blood_tech` | `/#bloodbank` | **Register Donor** / **Request Cross-Match** | Donor hemoglobin screening, PRBC/FFP/Platelet inventory, and cross-match issue queue. |
| **Inpatient** | Nurse | `nurse` | `/#nursing` | **Record Vitals** / **Pending Doctor Orders** | Ward-scoped inpatient roster, physiological vitals bounds validation (SpO2 < 90% alert), MAR order completion. |
| **Inpatient** | Ward Manager | `ward_manager` | `/#bedboard` | **Ward Filter** -> Bed Matrix | Real-time bed occupancy states (`Available`, `Occupied`, `Cleaning / Sanitizing`) and inpatient transfers. |
| **Inpatient** | Infection Control Nurse | `infection_control` | `/#infection-control` | **Infection Control** log | HAI surveillance tracking and isolation protocol compliance. |
| **Finance** | Cashier | `cashier` | `/#billing` | **Generate Bill** -> **Mark Paid** / **Advance Deposits** | Auto-calculated grand total (`Room + Consult + Meds`), printable tax invoice, unblocking `SR-LAB-05` lab collection. |
| **Finance** | Insurance/TPA Desk | `tpa_desk` | `/#insurance` | **Initiate TPA Claim** | Pre-authorization approval amounts and cashless settlement status. |
| **Support** | Housekeeping Supervisor | `housekeeping_sup` | `/#housekeeping` | **Mark Ready** | Post-discharge terminal bed sanitization turnaround queue. |
| **Support** | Biomedical Engineer | `biomed_eng` | `/#biomedical` | **Register Medical Asset** | Equipment calibration due dates and preventive maintenance logs. |
| **Support** | Store/Inventory Manager | `store_mgr` | `/#facility` | **Facility Tickets** / Infrastructure | Maintenance tickets and hospital resource status. |
| **Support** | Ambulance Dispatcher | `ambulance_dispatch` | `/#ambulance` | **Dispatch Ambulance** | ALS/BLS fleet trips, paramedic assignment, and route status. |
| **Support** | CSSD Technician | `cssd_tech` | `/#cssd` | **Start Cycle** | Autoclave sterilization logs and Class 5/6 chemical indicator pass/fail gate. |
| **Support** | Mortuary Attendant | `mortuary_attendant` | `/#mortuary` | **Intake Body** | Cold-chamber decedent intake register and formal release verification. |
| **Quality** | Quality Manager | `quality_mgr` | `/#audit` | **Quality Audits** / **Defect Checksheet** / **SPC** | Immutable audit log (`DEMO LOGIN`, overrides, 403 blocks), defect checksheet synced to CSV, NABH compliance checklist. |
| **Admin** | Admin | `admin` | `/#dashboard` | **Dashboard KPIs & Charts** / **Backup & Restore** | Timestamp-driven KPIs (OPD Wait, Cycle Time, Lab TAT, No-Show, Bed Occupancy), inline SVG charts, RBAC users (`#users`), atomic SQLite backups (`#backup`). Notice Admin has read-only oversight on clinical charts (`clinical: ["view"]`). |
| **Admin** | Hospital Manager | `hospital_manager` | `/#dashboard` | **Dashboard** / **SPC & Audit Trail** | Executive operational dashboard oversight and throughput metrics. |
| **Admin** | HR Admin | `hr_admin` | `/#staff` | **Staff Directory** / **Shift Rosters** / **Leaves** | Staff onboarding, shift schedules, and leave approvals. |
| **Admin** | Security Officer | `security_officer` | `/#security-log` | **Campus Security** | Gate visitor logs and campus security incident tracking. |

---

## 2. 7-Minute Live OPD Walkthrough Script

This scripted flow demonstrates end-to-end data accuracy (Q07), zero-trust RBAC, transaction concurrency, clinical safety gates, and real timestamp KPIs in 7 minutes.

### Minute 0:00 – 1:00 | Launch & One-Click Receptionist Login + Patient Registration
1. Launch `python run.py --web --demo` and open `http://127.0.0.1:5000/login`.
2. Point out the **DEMO MODE** top banner, absence of any pre-filled password fields, and the **Search / Group Filter** on the Demo Access grid.
3. Click the **Receptionist (`Priya Verma`)** card (`Front Office` group).
   - **Verify:** Immediately lands on `/#patients`, sidebar hides Clinical EMR/Admin Backup modules.
4. Register a patient demonstrating `+91` phone masking; attempt to re-register with the same phone number to trigger the **HTTP 409 Duplicate Patient** guard.

### Minute 1:00 – 2:00 | Conflict-Free Appointment Scheduling
1. Click **Appointments** in the sidebar.
2. Select a patient via auto-complete, select **Dr. Rajesh Sharma**, pick today's date, and click **Check Free Slots** (slots loaded from `doctor_schedule`).
3. Book an available slot and show the real-time Poka-Yoke availability pill (`Slot Available` -> `Booked`). Attempting the exact same slot again triggers **HTTP 409 Conflict** via `BEGIN IMMEDIATE` + unique index.

### Minute 2:00 – 3:00 | Department OPD Desk Check-In & Public Waiting Display
1. Click **Switch Role** in the header -> click **OPD Desk Attendant (ENT)** (`desk_ent`).
   - **Verify:** Lands directly on `/#opd-desk` scoped strictly to ENT.
2. Check in an arriving patient -> **Issue Token** (`ENT-NNN`) -> click **Call Next Patient**.
3. Click **Open Public Display Board** (`/display/ENT`) in a new tab to show large-font token numbers with zero patient names (HIPAA/NABH PII compliance).

### Minute 3:00 – 4:30 | Doctor Consultation, Allergy Contraindication Check & Lab Order
1. Click **Switch Role** -> click **Doctor (`Dr. Rajesh Sharma`)**.
   - **Verify:** Lands on `/#emr`.
2. Press `/` (keyboard shortcut) -> search by patient **Name, UHID, or Phone** -> select a Penicillin-allergic patient into the Persistent Patient Banner.
3. Click **Prescribe** in the banner -> select **Amoxicillin 500mg**.
   - **Verify:** Clinical Safety Poka-Yoke alert triggers immediately and blocks contraindicated prescription submission.
4. Close/prescribe a safe drug (e.g., Paracetamol), then open **Laboratory LIS** or **Clinical Orders** to place a diagnostic test.

### Minute 4:30 – 5:30 | Cashier Billing Clearance & Lab Verification Gate (`SR-LAB-05`)
1. Click **Switch Role** -> click **Lab Technician (`Anil Kumar`)** (`/#lab`).
2. Highlight an order in `Billing Pending`: demonstrate that collecting a sample or releasing before pathologist verification is blocked by the `LAB_ORDER_STATUS` state machine (`SR-LAB-05`).
3. Click **Switch Role** -> click **Cashier (`Ramesh Gupta`)** (`/#billing`).
4. Show auto-calculated invoice total and toggle payment status to **Paid**, then return (or print receipt cleanly using `@media print`).

### Minute 5:30 – 7:00 | Admin KPI Dashboard, SVG Charts, Dark Mode & Audit Verification
1. Click **Switch Role** -> click **Admin (`Dr. Ajay Bora`)** (`/#dashboard`).
2. Highlight the **4 Primary Above-the-Fold KPI Tiles** (with secondary KPIs tucked under **More operational metrics**) and the **2 Inline SVG Charts** (`KPI Performance vs SLA Thresholds` & `Appointment Pipeline Distribution`).
3. Toggle **Dark Mode** in the topbar, open a module's **`...` -> Page help (?)** 5-step guide or `/` **Recent** patient switcher, click any table row for the **Slide-Over Detail Drawer**, resize to mobile (`390px`) to show `44px` touch-friendly stacked card tables, and finish on the **Recent Audit Log** showing `DEMO LOGIN` and mutation trails.

---

## Department OPD Desk Attendant Logins (Standard Login Form)

While the Demo Login / Switch Role drawer shows only 2 quick-switch OPD Desk cards (`desk_ent` and `desk_general`), every active OPD department has a dedicated `OPD Desk Attendant` account seeded in `hms.db` (password for all: `desk123`):

| Username | Desk Code | Department |
|---|---|---|
| `desk_ent` | `DESK-ENT` | ENT (Quick-Switch Card) |
| `desk_general` | `DESK-GEN` | General Medicine / Fallback (Quick-Switch Card) |
| `desk_card` | `DESK-CARD` | Cardiology |
| `desk_orth` | `DESK-ORTH` | Orthopedics |
| `desk_ped` | `DESK-PED` | Pediatrics |
| `desk_neur` | `DESK-NEUR` | Neurology |
| `desk_derm` | `DESK-DERM` | Dermatology |
| `desk_gyn` | `DESK-GYN` | Gynecology & Obstetrics |
| `desk_emer` | `DESK-EMER` | Emergency & Trauma |
| `desk_onco` | `DESK-ONCO` | Oncology |
| `desk_neph` | `DESK-NEPH` | Nephrology and Dialysis |
| `desk_urol` | `DESK-UROL` | Urology |
| `desk_gast` | `DESK-GAST` | Gastroenterology |
| `desk_pulm` | `DESK-PULM` | Pulmonology |
| `desk_endo` | `DESK-ENDO` | Endocrinology/Diabetology |
| `desk_psyc` | `DESK-PSYC` | Psychiatry |
| `desk_opht` | `DESK-OPHT` | Ophthalmology |
| `desk_dent` | `DESK-DENT` | Dental |
| `desk_plas` | `DESK-PLAS` | Plastic and Burns |
| `desk_vasc` | `DESK-VASC` | Vascular surgery |
| `desk_rheu` | `DESK-RHEU` | Rheumatology |
| `desk_phys` | `DESK-PHYS` | Physiotherapy and Rehab |
| `desk_pain` | `DESK-PAIN` | Pain clinic |
| `desk_ayus` | `DESK-AYUS` | AYUSH |
| `desk_geri` | `DESK-GERI` | Geriatrics |
| `desk_surg` | `DESK-SURG` | General Surgery |
| `desk_prev` | `DESK-PREV` | Preventive health check-up |
| `desk_vacc` | `DESK-VACC` | Vaccination |
| `desk_tele` | `DESK-TELE` | Telemedicine |
| `desk_psurg` | `DESK-PSURG` | Paediatric Surgery |
| `desk_nsurg` | `DESK-NSURG` | Neurosurgery |
| `desk_rthp` | `DESK-RTHP` | Radiotherapy |
| `desk_dayc` | `DESK-DAYC` | Day Care |
| `desk_pac` | `DESK-PAC` | Pre-anaesthesia Clinic |
| `desk_ivf` | `DESK-IVF` | IVF/Fertility |
| `desk_audi` | `DESK-AUDI` | Audiology and Speech |
| `desk_slep` | `DESK-SLEP` | Sleep Lab |
