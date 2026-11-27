# Hospital Management System (HMS) - Downtime Contingency & Disaster Recovery Plan

**Document ID:** SOP-HMS-DRP-001  
**Standard:** NABH / ISO 9001:2015 Quality Management Systems  
**TQM Project:** Q07 Improve Data Accuracy & Reliability  
**Effective Date:** 2026-11-27  
**Review Cycle:** Semi-Annual  

---

## 1. Executive Summary & Objective

In modern clinical environments, patient safety and continuity of care cannot be compromised by software failures, server crashes, power interruptions, or database corruption. This **Downtime Contingency & Disaster Recovery Plan** defines standardized operating procedures for hospital staff when the Hospital Management System (HMS) is unavailable.

### Severity Classification

| Level | Severity | Definition | Action Trigger |
|---|---|---|---|
| **Level 1** | Minor Glitch | Single terminal or isolated peripheral issue; server healthy. | IT desk fixes terminal; clinical workflows continue normally. |
| **Level 2** | Partial Outage | Single subsystem down (e.g., Lab or Billing offline, Front Office active). | Subsystem manual fallback; other departments operate digitally. |
| **Level 3** | Total Outage | Database inaccessible or server offline across the entire campus. | Immediate activation of Code Amber (Downtime Fallback). |

---

## 2. Roles and Responsibilities (RACI Matrix)

| Role | During Downtime (Fallback Execution) | System Recovery Phase | Post-Downtime Reconciliation |
|---|---|---|---|
| **Incident Commander (Medical Supt.)** | Declares Code Amber; coordinates campus departments. | Authorizes failover restore execution. | Signs off on downtime incident audit report. |
| **Lead IT Systems Admin** | Investigates cause; monitors offline backup health. | Executes `scripts/restore_backup.py` and integrity checks. | Verifies database integrity and server readiness. |
| **Front Desk / Reception** | Issues manual pre-printed intake slips; assigns manual token numbers. | Remains on standby until IT gives all-clear. | Backfills manual registrations into digital HMS. |
| **Doctors / Medical Staff** | Uses physical prescription pads and paper clinical charts. | Continues manual care until shift end or all-clear. | Signs off digitized prescriptions upon resumption. |
| **Nursing Staff** | Tracks manual bed chart and paper medication administration records (MAR). | Cross-checks patient wristbands against manual MAR. | Reconciles vital signs and nursing orders. |
| **Laboratory Staff** | Accepts paper lab requisitions; performs emergency bench testing. | Delivers paper stamped reports with manual doctor signature. | Backfills test results into HMS lab module. |
| **Billing / Cashier** | Issues manual carbon-copy receipt books; records cash/advance payments. | Reconciles register balance against cash box. | Digitizes bills and links to backfilled orders. |

---

## 3. Manual Fallback Workflow (Offline Operations)

```
[Patient Arrival] ──> [Front Desk: Issue Manual Slip + Token] 
                           │
                           ▼
                  [Triage & OPD Paper Register]
                           │
            ┌──────────────┴──────────────┐
            ▼                             ▼
   [Doctor Consultation]         [Emergency / Inpatient]
   - Carbon Prescription Pad     - Manual Bed Chart
   - Physical Allergy Stamp      - Physical Paper MAR
            │                             │
            ▼                             ▼
   [Manual Lab Requisition]      [Cashier: Manual Receipt Book]
   - Stamped Sample Tube         - Triplicate Invoice
   - Manual Result Register      - Cash/Offline Card Slip
```

### 3.1 Patient Registration & Front Desk
1. Retrieve the **Emergency Downtime Intake Kit** located in Front Office Drawer #1.
2. Issue temporary manual UHID using the format `TEMP-YYYYMMDD-XXXX` (e.g. `TEMP-20261127-0001`).
3. Record patient demographics (Name, Age, Gender, Phone, Pincode) in the physical **Hardbound Downtime Logbook**.
4. Hand the duplicate paper intake sheet to the patient or attendant.

### 3.2 OPD Consultation & Prescribing
1. Physicians write prescriptions using standard triplicate prescription pads.
2. Mandatory red-ink allergy stamp must be applied to every paper sheet:
   - `[ ] ALLERGIC TO: _______________`
   - `[X] NO KNOWN DRUG ALLERGIES (NKDA)`
3. Prescriptions must display the patient's temporary UHID and doctor's registration number.

### 3.3 Diagnostic Lab Workflow
1. Requisitions arrive via paper slip stamped with `DOWNTIME REQUISITION`.
2. Phlebotomist labels sample tubes with patient name and temporary UHID in waterproof permanent marker.
3. Technicians record results in the **Emergency Bench Worklist**.
4. Critical/panic values must be communicated verbally to the ordering physician within 15 minutes and documented in the phone log.
5. All released paper reports must be stamped: `OFFLINE EMERGENCY REPORT - PENDING DIGITAL RECONCILIATION` and physically signed by the pathologist.

---

## 4. Disaster Recovery & System Restoration Steps

### 4.1 Root Cause Assessment & Quarantine
1. Terminate any runaway processes or stuck threads:
   ```powershell
   Get-Process -Name "python" | Stop-Process -Force
   ```
2. Verify available disk space on the database drive:
   ```powershell
   Get-PSDrive C
   ```
3. Check the current active database integrity:
   ```powershell
   py -3.14 -c "import sqlite3; c=sqlite3.connect('hms.db'); print(c.execute('PRAGMA integrity_check;').fetchall()); c.close()"
   ```

### 4.2 Restoring from Verified Backup Snapshot
1. Inspect the list of available snapshots generated by the automated backup engine:
   ```powershell
   dir backups\hms_backup_*.db
   ```
2. Run integrity verification on the candidate snapshot before touching the target database:
   ```powershell
   py -3.14 scripts/restore_backup.py --check-only --backup backups\hms_backup_YYYYMMDD_HHMMSS.db
   ```
3. Execute the automated restoration into the target production path:
   ```powershell
   py -3.14 scripts/restore_backup.py --backup backups\hms_backup_YYYYMMDD_HHMMSS.db --target hms.db
   ```
4. Verify application regression tests:
   ```powershell
   py -3.14 -m unittest discover tests -p "test_[!p]*.py"
   ```
5. Restart the production service:
   ```powershell
   py -3.14 run.py --web
   ```

---

## 5. Post-Downtime Data Reconciliation Protocol

Once the all-clear is declared by IT:
1. **Front Desk Reconciliation:** Enter all `TEMP-YYYYMMDD-XXXX` paper records into the digital HMS. The system assigns a permanent institutional UHID; the temporary identifier is logged in `patient_identifiers` with `id_type = 'DOWNTIME_TEMP'`.
2. **Clinical Records Backfill:** Medical Records (MRD) clerks digitize paper consultation notes and update the patient timeline.
3. **Lab Orders & Invoices:** Cashiers reconcile paper receipt books against payment gateways; lab technicians enter completed bench results and upload them with digital verification timestamps.
4. **Audit Sign-off:** Medical Superintendent and IT Lead review the reconciliation completion checklist within 24 hours of system restoration.
