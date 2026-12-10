# HIS Coverage Map (Honest Implementation Inventory)

Generated automatically from `COVERAGE_MAP` in `src/config.py` via `scripts/gen_coverage_map.py`.

## Selected Deep Journey (P0 / P1 Focus)

In line with the Base Project Guideline (Section 9.1–9.2), this project concentrates **Deep** engineering on the end-to-end **Outpatient Department (OPD) & Clinical Safety Journey**: Patient Registration & UHID -> Slot-Based Appointment Booking (with approved leave blocking) -> OPD Queue & Tokens -> Consultation/EMR (SOAP, coded `encounter_diagnoses`, structured `follow_ups`) -> Drug Formulary Prescribing (allergy/DDI/duplicate/max-dose Poka-Yoke) -> Diagnostic Laboratory (`SR-LAB-05` billing gate, `Accepted` receipt, verify-before-release) -> Itemized Billing & Payments (`bill_items`, `payments`, four-eyes SoD) -> Timestamp KPIs & TQM SPC/Six Sigma -> Security/Audit/Backup. Remaining P2–P4 hospital areas are implemented as Working modules, breadth-level Prototypes, explicitly labelled Simulated stubs, or documented Out-of-Scope boundaries.

## Summary Counts

**Deep:** 10, **Working:** 14, **Prototype:** 6, **Simulated:** 1, **Not built:** 1 (Total: 32 areas)

## Area-by-Area Coverage Matrix

| Area | Priority | Status | Evidence (Code / Tables / Routes) | SRS / Traceability | Honest Scope Note |
|---|---|---|---|---|---|
| Patient Registration & UHID | P0 | **Deep** | `src/models/patient.py, src/api/patients.py (patients, patient_identifiers, patient_merge_history)` | FR-01..03, FR-33, SR-RBAC-02 | UHID, ABHA masking, duplicate 409 detection, 24h merge undo, SoD soft-deactivate. |
| Appointments & OPD Scheduling | P0 | **Deep** | `src/models/appointment.py, src/api/appointments.py (appointments, doctor_schedule, appointment_status_history)` | FR-04..06, FR-31, SR-WF-03 | Partial unique slot lock, BEGIN IMMEDIATE 409, approved doctor-leave slot & booking block. |
| OPD Queue & Tokens | P0 | **Deep** | `src/models/opd_desk.py, src/api/opd_desk_api.py, src/api/opd_queue.py (opd_queue, opd_desks)` | FR-27, FR-28 | Sequential <DEPT>-NNN tokens, dept-scoped desks, zero-PII public /display/<dept_code>. |
| Consultation & EMR | P0 | **Deep** | `src/models/encounter.py, src/api/encounters.py (encounters, encounter_diagnoses, follow_ups)` | SR-CLN-001, FR-43, SR-NORM-03/04 | SOAP + specialty templates, coded multi-diagnoses, structured follow-ups & 360 timeline. |
| Prescription & Medication Safety | P0 | **Deep** | `src/models/prescription.py, src/api/prescriptions.py (prescriptions, drug_formulary)` | FR-07..09, FR-24, SR-CLN-002 | Allergy, DDI, duplicate-therapy, and max-dose Poka-Yoke guards; external retail Rx print. |
| Laboratory / LIS | P0 | **Deep** | `src/models/lab_test.py, src/api/lab_tests.py (lab_tests, lab_status_history, lab_test_catalog)` | FR-32, SR-LAB-001..004, SR-WF-01 | SR-LAB-05 billing gate, Accepted specimen receipt, verify-before-release, critical alerts. |
| Billing & Payments | P0 | **Deep** | `src/models/bill.py, src/api/bills.py, src/api/finance_ext_api.py (bills, bill_items, payments)` | SR-BIL-001/002, FR-42, SR-NORM-01/02 | Normalized bill_items & payments, partial payments, idempotency, SoD discounts/refunds. |
| Security, Audit & Backup | P0 | **Deep** | `src/auth/permissions.py, src/api/auth.py, src/api/governance_sod_api.py, scripts/restore_backup.py` | FR-26, FR-29, FR-30, FR-35, SR-SEC-001..007 | 34-role deny-by-default RBAC, CSRF, bcrypt, SHA-256 audit chain, 4-eyes SoD, break-glass. |
| Emergency & Triage | P1 | **Working** | `src/models/triage.py, src/api/triage.py, src/api/emergency_api.py (triage_assessments, emergency_visits)` | SR-TRG-001/002 | Physiological vitals validation, Code Red/Yellow/Green triage, NEWS2 escalation alerts. |
| IPD / ADT & Beds | P1 | **Working** | `src/models/admission.py, src/models/ward_bed.py, src/api/admissions.py, src/api/wards.py (admissions, wards, rooms, bed_transfers)` | SR-BED-001/002, SR-WF-02 | Ward bed board, admission/transfer/discharge, Isolation bed allocation block. |
| Nursing Station & MAR | P1 | **Working** | `src/models/nursing.py, src/api/nursing_api.py, src/api/shift_handover.py (nurse_assignments, mar_records)` | SR-RBAC-03 | Nurse-ward/doctor assignments, MAR administration, vitals, and shift handovers. |
| Quality, Incidents & CAPA | P1 | **Deep** | `src/models/quality_audit.py, src/api/quality_audit.py, src/api/safety_dqi_api.py (quality_incidents, capa_actions, defect_log)` | FR-22..25, SR-QI-001..004 | Defect checksheets, SPC c-chart, Six Sigma DPMO, NABH checklists, CAPA SLA tracking. |
| Reports & Analytics (KPIs / TQM) | P1 | **Deep** | `src/models/kpi.py, src/api/dashboard.py, src/api/export.py` | FR-34, FR-39, FR-41, FR-45, SR-KPI-001/02 | Timestamp-derived OPD Wait, Lab TAT, Billing Turnaround, CAPA Overdue Rate, SVG charts. |
| Radiology / PACS | P2 | **Working** | `src/api/radiology_api.py (radiology_orders)` | SR-RAD-001 | Imaging order & radiologist findings report + critical alerts; DICOM viewer is simulated. |
| Blood Bank | P2 | **Working** | `src/api/blood_bank_api.py (blood_donors, blood_inventory, blood_requests)` | SR-BB-001 | Donor registry, component inventory, crossmatch, and unit issue. |
| Operation Theatre (OT) | P2 | **Working** | `src/api/ot_api.py (ot_schedules)` | SR-OT-001 | OT scheduling and WHO surgical safety pre-op/time-out checklist. |
| ICU Monitoring | P2 | **Prototype** | `src/api/wards.py (/api/icu, icu_monitoring_logs)` | SR-ICU-001 | Basic ventilator, FiO2, GCS, and urine output log without live bedside monitor feeds. |
| Insurance & TPA | P2 | **Working** | `src/api/finance_ext_api.py, src/models/billing_ext.py (patient_coverages, insurance_claims)` | SR-INS-001, SR-COV-01 | Coverage cards (masked), simulated PM-JAY/TPA verification, co-pay/sum-insured split, and claims. |
| GST & Billing Tax Rules | P2 | **Working** | `src/models/billing_ext.py, src/api/bills.py (gst_rules, bill_refunds, hospital_profile.gstin)` | SR-GST-01 | Configurable GST rules (default exempt), CGST/SGST/IGST breakup, credit-note tax reversals. |
| HR, Roster & Payroll | P2 | **Working** | `src/api/people_api.py, src/api/staff.py (staff, staff_rosters, staff_leaves, payroll_runs)` | SR-HR-001 | Staff directory, shift rosters, leave approvals (linked to doctor booking), payroll runs. |
| Medical Records & Certificates | P2 | **Working** | `src/api/records_phase5_api.py (medical_certificates, mlc_records, medical_records)` | SR-MRD-001 | Medical/fitness certificates, MLC register, and MRD record indexing. |
| Patient Portal & Telemedicine | P2 | **Working** | `src/api/patient_portal_api.py, src/api/hospital_services_api.py` | SR-RBAC-04 | Patient portal cancel/reschedule/reports/pay works; telemedicine video link is simulated. |
| Inventory & Procurement | P3 | **Prototype** | `src/api/inventory_api.py (inventory_items, ward_requisitions)` | SR-INV-001 | General store catalog and ward issue requisitions; no full PO/GRN accounting. |
| Housekeeping, Laundry, CSSD, Biomedical & Facilities | P3 | **Working** | `src/api/support_api.py, src/api/admin_ext_api.py, src/models/admin_ext.py, src/models/equipment_flow.py (biomedical_equipment, equipment_locations, equipment_purchase_orders, equipment_receipts, equipment_movements, equipment_maintenance_log, facility_tickets)` | SR-SUP-001, SR-SUP-003, SR-EQ-001, SR-EQ-002 | Full equipment lifecycle: PO/GRN receiving, commissioning gate, nurse issue/return desk, open-issue lock, timeline, calibration/AMC/overdue alerts, and downtime KPI. |
| Hospital Licences & Accreditation | P2 | **Working** | `src/api/admin_ext_api.py, src/models/admin_ext.py (hospital_licenses)` | SR-ADM-004 | Tracks statutory/accreditation licences, 60/30/7-day expiry alerts, document uploads, and dashboard expiry counts. |
| TQM Quality Goals | P1 | **Working** | `src/api/admin_ext_api.py, src/models/admin_ext.py (quality_goals)` | SR-QLT-008 | Live KPI target-vs-actual tracking with FMEA/PDCA linkage and Q07 safety feature drilldowns. |
| Diet & Nutrition | P3 | **Prototype** | `src/api/support_api.py (diet_orders)` | SR-SUP-002 | Basic patient diet order and delivery acknowledgement. |
| Infection Control | P3 | **Prototype** | `src/api/support_api.py, src/api/wards.py` | SR-WF-02 | Infection-control checklist plus Isolation bed status enforcement. |
| Physiotherapy, Dialysis, Maternity & Vaccination | P3 | **Prototype** | `src/api/hospital_services_api.py` | SR-SPC-001 | Specialty session/visit logging forms and tables. |
| Mortuary | P3 | **Prototype** | `src/api/support_api.py` | SR-SUP-003 | Basic mortuary release/custody log. |
| Pharmacy Dispensing & Stock | P4 | **Not built** | `docs/KNOWN_LIMITS.md (legacy medicines/purchase_orders deprecated)` | FR-24 | Intentionally out of scope; replaced by Drug Formulary & external retail Rx. |
| Interoperability (ABDM / FHIR / HL7 / DICOM) | P4 | **Simulated** | `src/api/bills.py (/upi-qr), src/static/js/app.js, src/utils/validators.py` | docs/KNOWN_LIMITS.md | Local ABHA/UHID formatting, simulated UPI QR, DICOM modal, and offline SMS/video stubs. |
