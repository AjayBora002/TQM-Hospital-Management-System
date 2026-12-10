"""
build_fmea.py -- Generates FMEA_RiskAudit.xlsx for Review 3 (Step 5) and Review 4.
FMEA = Failure Mode & Effects Analysis.
Pre-RPN = Pre-S * Pre-O * Pre-D
Post-RPN = Post-S * Post-O * Post-D
% Reduction = (Pre-RPN - Post-RPN) / Pre-RPN
Matches TQM/FMEA.md with clinical failure modes and post-mitigation metrics.
"""
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

wb = openpyxl.Workbook()

# ---------------------------------------------------------------- FMEA sheet
ws = wb.active
ws.title = "FMEA"

headers = [
    "#", "Process Step / Feature", "Potential Failure Mode", "Potential Effect(s)",
    "Root Cause", "Mitigation / Control",
    "Pre-S", "Pre-O", "Pre-D", "Pre-RPN",
    "Post-S", "Post-O", "Post-D", "Post-RPN", "% Reduction"
]

rows = [
    # 1. Phone number
    [1, "Patient Registration", "Malformed phone number saved", "Emergency contact unreachable",
     "Free-text phone field", "PhoneMaskEntry enforces +91-XXXXX-XXXXX; rejects non-digits",
     8, 7, 5, None, 8, 1, 1, None, None],

    # 2. Blood group
    [2, "Patient Registration", "Incorrect blood group saved", "Clinical transfusion risk",
     "Free-text categorical field", "Read-only Combobox from BLOOD_GROUPS constant list",
     9, 6, 7, None, 9, 1, 1, None, None],

    # 3. Duplicate patient
    [3, "Patient Registration", "Duplicate patient created (Duplicate Patient)", "Fragmented medical history and split charts",
     "No pre-check before save; variant names/phones", "Server-side duplicate check (name+DOB, or phone) returning HTTP 409 + audit logged override",
     7, 6, 6, None, 7, 1, 2, None, None],

    # 4. Accidental record delete
    [4, "Record Management", "Active record accidentally deleted", "Permanent data loss",
     "No confirmation step", "ConfirmDialog mandatory before every DELETE or critical UPDATE",
     9, 4, 8, None, 9, 1, 1, None, None],

    # 5. Untraced data changes
    [5, "Record Management", "Data change made without traceability", "Untraceable data corruption and failed audits",
     "No audit logging", "log_audit() on every INSERT, UPDATE, DELETE -> SQLite + CSV mirror",
     8, 5, 9, None, 8, 1, 1, None, None],

    # 6. Double booking
    [6, "Appointment Booking", "Doctor double-booked (Double Booking)", "Two patients at same slot; clinic chaos and delays",
     "Race condition; no partial unique constraint on active slots", "Partial UNIQUE index idx_appointments_doc_slot + BEGIN IMMEDIATE + HTTP 409",
     8, 6, 7, None, 8, 1, 1, None, None],

    # 7. Drug allergy
    [7, "Prescriptions & Clinical", "Contraindicated drug prescribed (Drug Allergy)", "Severe adverse drug reaction (ADR) or anaphylaxis",
     "No allergy-drug cross-check", "Clinical Poka-Yoke cross-check in create_prescription raising ValidationError; UI alert badge",
     10, 5, 7, None, 10, 1, 1, None, None],

    # 8. Unpaid lab processed
    [8, "Diagnostic Lab & Billing", "Unpaid lab test processed (Unpaid Lab Processed)", "Revenue leakage; uncollected charges for high-cost reagents",
     "Uncoupled billing and lab order lifecycles", "Rule SR-LAB-05 state machine blocking sample collection/processing until bill payment",
     7, 6, 7, None, 7, 1, 1, None, None],

    # 9. Unverified result released
    [9, "Diagnostic Lab", "Unverified result released (Unverified Result Released)", "Misdiagnosis; patient receives raw unverified values",
     "Premature report release without pathologist verification", "State machine validator enforcing verified_by and verified_at before release",
     9, 5, 8, None, 9, 1, 1, None, None],

    # 10. System outage / data loss
    [10, "Reliability & Infrastructure", "System outage / database corruption (Outage / Data Loss)", "Clinical downtime; inaccessible records; patient risk",
     "Single point of failure; unvalidated backups; uncoordinated downtime", "Automated sqlite3 backup engine + scripts/restore_backup.py (PRAGMA integrity_check) + DOWNTIME_PLAN.md SOP",
     9, 5, 7, None, 9, 1, 1, None, None],

    # 11. Vitals physiological limit
    [11, "Vital Signs & Triage", "Invalid BP/SpO2 recorded", "Incorrect emergency triage prioritization",
     "No physiological limit checks on vital entry", "Vitals validator enforces physiological bounds; automated Code Red/Yellow/Green triage",
     8, 4, 5, None, 8, 1, 1, None, None],

    # 12. Four-Eyes SoD & PII Governance
    [12, "Governance & RBAC", "Self-approved waiver/refund or PII leakage", "Financial fraud or unauthorized patient data exposure",
     "Single-actor approval and unredacted executive views", "Four-Eyes SoD queue (403 SELF_APPROVAL_FORBIDDEN) + L1 Owner zero-PII redaction + SHA-256 audit hash chain",
     9, 4, 6, None, 9, 1, 1, None, None],

    # 13. Patient Deterioration (NEWS2)
    [13, "Clinical Safety Net (NEWS2)", "Unnoticed acute vitals deterioration", "Delayed escalation for sepsis or respiratory failure",
     "Manual vitals review without automated early-warning score", "Auto NEWS2 scoring on vitals entry -> safety_alerts + 15m/30m SLA escalation + clinician Ack tracking",
     10, 4, 6, None, 10, 1, 1, None, None],

    # 14. Critical Lab / Radiology Result
    [14, "Diagnostics Safety", "Delayed acknowledgement of critical lab/imaging finding", "Missed life-threatening lab/radiology panic value",
     "Passive result tables without SLA alerting", "Auto CRITICAL_LAB & CRITICAL_RADIOLOGY alerts with 15m SLA -> Doctor & Quality Command Centre",
     10, 4, 5, None, 10, 1, 1, None, None],

    # 15. Prescribing Safety (DDI / Duplicate / Max-Dose)
    [15, "Prescribing Safety", "Drug-drug interaction or duplicate therapy prescribed", "Preventable adverse drug event or toxicity",
     "Only allergy check existed; no DDI, duplicate, or max-dose guard", "DDI matrix + active-Rx duplicate + max-dose check returning HTTP 409 unless override_reason documented",
     9, 5, 6, None, 9, 1, 1, None, None],

    # 16. Patient Merge & Auto-CAPA
    [16, "Data Quality & Feedback", "Irreversible duplicate merge or ignored low rating", "Chart corruption or unresolved service failure",
     "No merge undo window; manual feedback triage", "patient_merge_history 24h Undo + auto quality_incidents/capa_actions (48h SLA) on rating <= 2",
     8, 4, 5, None, 8, 1, 2, None, None],

    # 17. Privilege Creep
    [17, "RBAC Governance", "Privilege creep via coarse module grants", "Administrative or support staff mutate clinical or billing records",
     "Coarse (module, action) grants and undeclared routes", "Fine-grained resource.action map (ROLE_FINE_PERMISSIONS) + deny-by-default 403 guard",
     9, 5, 6, None, 9, 1, 1, None, None],

    # 18. Nurse Acting as Doctor
    [18, "Clinical Role Separation", "Nurse submits SOAP note, prescription, or discharge decision", "Unauthorized diagnosis or prescribing without physician order",
     "Shared clinical:create permission across Doctor and Nurse", "Separate clinical.soap_note.create / clinical.prescription.create / clinical.discharge.decide from Nursing Station rights",
     10, 4, 6, None, 10, 1, 1, None, None],

    # 19. Out-of-Scope Patient Access
    [19, "Record-Level Scope", "Out-of-scope patient chart read across departments/wards", "Unauthorized PHI exposure across clinics or wards",
     "No row-level department/ward/patient scope filter on GET routes", "enforce_patient_scope() returning 404 on out-of-scope IDs + break-glass audit for cross-dept Doctor",
     9, 5, 7, None, 9, 1, 1, None, None],

    # 20. Duplicate Masters, Polluted Demo DB & Wrong Prescriber
    [20, "Authorship & Master Data Integrity", "Duplicate doctors, test records in demo DB, or wrong prescriber recorded", "Corrupted attribution, cluttered booking dropdowns, and leaked test artifacts",
     "Client-supplied doctor_id trusted, non-idempotent doctor seeding, Playwright tests writing to live hms.db", "Server-side session authorship (403 on mismatch), _mig_012 dedup + UNIQUE indexes, HMS_DB_PATH temp isolation & --reset-demo",
     9, 5, 6, None, 9, 1, 1, None, None],

    # 21. Patient Hard Delete
    [21, "Data Retention & SoD", "Hard deletion of patient master or appointment history", "Permanent loss of medico-legal/billing trail and orphaned clinical records",
     "DELETE /api/patients/<id> and DELETE /api/appointments/<id> endpoints", "Removed hard-delete routes; added SoD-approved soft deactivate (is_active=0) & mandatory-reason cancellation",
     10, 4, 5, None, 10, 1, 1, None, None],

    # 22. Support-Domain Bleed
    [22, "Support Domain Isolation", "Cross-domain mutation across housekeeping, dietetics, biomedical, ambulance, and store", "Unauthorized operational dispatch or inventory manipulation",
     "Shared support_services bundle granted to multiple support roles", "Domain-specific keys (support.ambulance.manage, support.biomedical.manage, support.dietetics.manage, support.housekeeping.manage, support.store.manage)",
     8, 5, 5, None, 8, 1, 1, None, None],

    # 23. Nurse Acting as Admin
    [23, "Clinical-Admin Separation", "Nurse creating inpatient admissions or managing ward masters", "Unordered inpatient admissions and unauthorized master configuration",
     "Coarse inpatient:create permission shared across Nurse and Admin", "Split inpatient.admission.create (Doctor/Ward Manager/Hospital Admin) and admin.masters.manage from Nurse",
     9, 4, 5, None, 9, 1, 1, None, None],

    # 24. OT Manager Blocked from Scheduling
    [24, "OT Workflow Continuity", "OT Manager blocked from scheduling surgeries or managing WHO checklists", "Delayed surgical theatre allocation and safety checklist sign-off",
     "OT routes gated solely by clinical:create instead of OT domain keys", "Granted ot.schedule.manage and ot.checklist.manage to OT Manager while keeping clinical.surgery.request for Doctor",
     8, 5, 4, None, 8, 1, 1, None, None],

    # 25. Fail-Open Record Scope
    [25, "Record-Level Scope Fail-Closed", "Unlisted role or unassigned nurse falls through scope check", "Unauthorized patient chart access when ward or assignment is absent",
     "get_user_scope / enforce_patient_scope defaulted to allow on unlisted roles", "Fail-closed default (return False) for unlisted roles and unassigned nurses; nurse_assignments shift gating",
     10, 4, 6, None, 10, 1, 1, None, None],

    # 26. Unreconciled Bill Payments
    [26, "Billing & Payments Ledger", "Paid or partial bill lacks atomic payment ledger entry", "Revenue reconciliation mismatch or duplicate payment posting",
     "Single payment_status column without normalized payments ledger or idempotency key", "Normalized payments table with same-transaction write-through, partial payment support, and idempotency_key",
     8, 5, 6, None, 8, 1, 1, None, None],

    # 27. Monolithic Bill Totals
    [27, "Itemized Invoice Integrity", "Invoice total diverges from component line items", "Opaque patient bills and audit discrepancies on discounts",
     "Aggregate charge columns without normalized bill_items table", "Normalized bill_items table written atomically with bills and approved discounts; read-only details modal",
     7, 5, 6, None, 7, 1, 1, None, None],

    # 28. Missed Follow-Up & Multi-Diagnosis Loss
    [28, "Continuity of Care", "Secondary diagnoses or planned follow-ups lost in free text", "Missed chronic follow-ups and incomplete clinical coding",
     "Single diagnosis text column and unindexed follow_up_date", "Normalized encounter_diagnoses and follow_ups tables + Follow-ups Due dashboard queue with prefilled Book action",
     8, 5, 5, None, 8, 1, 1, None, None],

    # 29. Unverified Lab Specimen Receipt
    [29, "Laboratory Chain of Custody", "Sample collected without documented receipt in laboratory", "Lost specimens or ambiguous handoff between phlebotomy and lab bench",
     "State machine jumped directly from Collected to Processing", "Added Accepted state (POST /api/lab-tests/<id>/accept) with Receive in lab action and lab_status_history logging",
     7, 5, 5, None, 7, 1, 1, None, None],

    # 30. Isolation Bed Allocation
    [30, "Infection Control & Bed Allocation", "Patient admitted to a room marked for Isolation", "Hospital-acquired infection (HAI) exposure",
     "ROOM_STATUS lacked Isolation state and admission allocation check", "Added Isolation to ROOM_STATUS; Infection Control Nurse & Ward Manager can set it; admit_patient() blocks Isolation rooms",
     9, 4, 6, None, 9, 1, 1, None, None],

    # 31. Booking During Approved Doctor Leave
    [31, "Doctor Scheduling & Leave", "Appointment booked or rescheduled on doctor's approved leave", "Patient arrives for absent doctor; clinic disruption",
     "Slot generator and booking APIs did not check staff_leaves", "is_doctor_on_leave() returns empty slots and HTTP 409 Doctor on leave; leave approval notifies overlapping appointments",
     8, 5, 6, None, 8, 1, 1, None, None],

    # 32. Wrong Payer Split
    [32, "Insurance & PM-JAY Billing", "Wrong insurer vs patient share calculated", "Overcharging patient or under-claiming scheme/insurer",
     "Manual payer split without package/co-pay/sum-insured rules", "compute_payer_split() enforces PM-JAY package zero-share and co-pay/sum-insured caps with Insurance Pending gate",
     8, 5, 5, None, 8, 1, 1, None, None],

    # 33. Expired Card Billed Cashless
    [33, "Coverage Eligibility Gate", "Expired or unverified coverage card billed cashless", "Claim rejection and unrecoverable hospital revenue",
     "No coverage expiry/verification check at invoice generation", "Cashless billing blocked (400) for Expired/Unverified cards unless Insurance/TPA Desk documents override reason",
     8, 5, 6, None, 8, 1, 1, None, None],

    # 34. Discount Abuse
    [34, "Discount Governance & SoD", "Unauthorized or excessive discount applied without approval", "Revenue leakage and collusion risk",
     "No role-based discount caps or reason-code enforcement", "discount_rules role caps + scheme reference requirement + four-eyes SoD queue above limit + PM-JAY block",
     8, 4, 6, None, 8, 1, 1, None, None],

    # 35. Wrong Tax Calculation
    [35, "GST Compliance & Refunds", "Incorrect GST applied or tax not reversed on refund", "Statutory GST mismatch and credit-note audit failure",
     "Flat zero tax without configurable rules or refund tax mirror", "Configurable gst_rules (default exempt, CA verification note) + CGST/SGST/IGST breakup + proportional bill_refunds credit notes",
     8, 4, 5, None, 8, 1, 1, None, None],

    # 36. Invoice Rounding Mismatch
    [36, "Invoice Total Reconciliation", "Rounded grand total diverges from subtotal minus discount plus tax", "Ledger imbalance across bill_items and bills",
     "Independent rounding without deterministic calculation order", "recompute_bill_totals() enforces line subtotal -> discount -> tax -> total -> rounded_total atomically",
     7, 4, 5, None, 7, 1, 1, None, None],

    # 37. Expired Hospital Licence Unnoticed
    [37, "Statutory Licence Compliance", "Hospital operating licence or accreditation expires unnoticed", "Regulatory penalty, accreditation suspension, or medico-legal exposure",
     "Manual spreadsheet tracking without expiry alerts", "hospital_licenses tracks valid_until with 60/30/7-day & expiry notifications to Hospital Admin and Compliance Officer",
     9, 4, 6, None, 9, 1, 1, None, None],

    # 38. Overdue Equipment Calibration
    [38, "Biomedical Equipment Register", "Critical diagnostic/life-support equipment used past calibration due date", "Inaccurate readings or patient safety hazard",
     "No automated calibration interval or 30-day due alert", "equipment_maintenance_log updates next_calibration_due on calibration; 30-day due alerts and Hospital Manager critical-OOS widget",
     9, 4, 5, None, 9, 1, 1, None, None],

    # 39. Double Bed Allocation Race
    [39, "Inpatient Bed Allocation", "Two concurrent admissions allocate the same available bed", "Double-booked patient bed and clinical handoff confusion",
     "Read-then-write check without transaction lock or unique constraint", "BEGIN IMMEDIATE lock + partial UNIQUE index idx_admissions_one_active_per_room returns HTTP 409 on conflict + room_status_history",
     9, 3, 5, None, 9, 1, 1, None, None],

    # 40. Quality Goal Drift
    [40, "TQM Quality Goals", "Quality targets drift without live operational feedback", "Missed SLA targets and unaddressed process degradation",
     "Static manually typed KPI targets disconnected from live tables", "quality_goals computes live actuals from KPI model (On track / At risk / Off track) linked to FMEA & PDCA",
     7, 4, 5, None, 7, 1, 1, None, None],

    # 41. Equipment Issued While Uncalibrated
    [41, "Equipment Desk Issue", "Uncalibrated or non-commissioned equipment issued to ward/OT", "Inaccurate clinical readings or patient harm",
     "No calibration-due or commissioning gate at checkout", "issue_equipment() blocks uncommissioned or calibration-overdue units unless Biomedical Engineer logs audited override",
     9, 4, 5, None, 9, 1, 1, None, None],

    # 42. Equipment Not Returned
    [42, "Equipment Movement Tracking", "Issued equipment not returned or double-issued", "Lost mobile assets and ward shortage",
     "No open-issue uniqueness or overdue return alerting", "Partial UNIQUE index idx_equip_one_open_issue (HTTP 409) + Who Has It Now + overdue return notifications",
     7, 5, 5, None, 7, 1, 1, None, None],

    # 43. Short or Damaged Delivery / Return
    [43, "GRN & Damaged Return", "Short/damaged delivery or damaged return put back in store", "Faulty device re-issued to patient care",
     "No GRN condition tracking or auto-ticket on damaged return", "GRN records condition (OK/Damaged/Short); damaged return sets Under maintenance and auto-creates facility_tickets",
     8, 4, 5, None, 8, 1, 1, None, None],

    # 44. Delayed Equipment Supplier
    [44, "Equipment Procurement", "Equipment PO delivery delayed past expected date unnoticed", "Delayed clinical readiness and no supplier accountability",
     "Manual PO tracking without expected-date escalation", "_refresh_delayed_pos() auto-flags Delayed POs, raises notifications, and computes Supplier On-Time Delivery % KPI",
     6, 5, 5, None, 6, 1, 1, None, None],

    # 45. Duplicate Free Checkup
    [45, "Scheme Package Entitlement", "Patient claims free annual health checkup multiple times in same year", "Scheme reimbursement rejection and financial loss",
     "No annual entitlement tracking per coverage rule", "scheme_entitlement_usage tracks annual_limit_count; 2nd attempt returns HTTP 409 unless TPA Desk overrides",
     7, 4, 5, None, 7, 1, 1, None, None],

    # 46. Wrong Eligibility Rule
    [46, "Scheme Eligibility Evaluation", "Wrong coverage split applied to health package", "Incorrect patient billing or claim denial",
     "Manual calculation without package-rule lookup", "GET /health-packages/<id>/eligibility computes scheme_share/patient_share from scheme_package_rules",
     7, 4, 5, None, 7, 1, 1, None, None],

    # 47. Discount Misuse When Disabled
    [47, "Hospital Discount Policy", "Staff applies discount when hospital policy disables discounts", "Unauthorized revenue leakage",
     "No global discount policy switch", "hospital_profile.discounts_enabled=0 hides discount UI and returns HTTP 403 on discount routes",
     8, 3, 5, None, 8, 1, 1, None, None],

    # 48. Wrong Tax Display
    [48, "GST & Pricing Policy", "Cashier/Receptionist quotes wrong GST-inclusive/exempt price", "Patient billing dispute and tax discrepancy",
     "No unified GST & pricing policy view", "Read-only GST & Pricing Policy page displays HSN/SAC, rate, GST exempt/incl. GST label, and CA disclaimer",
     6, 4, 5, None, 6, 1, 1, None, None],

    # 49. Licence Holder Unknown
    [49, "Statutory Licence Governance", "Regulatory inspection fails to identify licence holder or responsible person", "Compliance penalty during NABH/CEA inspection",
     "Licences lacked legal holder, contact, and inspection pack", "hospital_licenses stores holder_name, responsible_role, authority_contact + printable A4 Inspection Pack",
     7, 4, 5, None, 7, 1, 1, None, None],

    # 50. Wrong Preview vs Saved Split
    [50, "Inline Insurance Preview", "Live billing preview diverges from saved invoice payer split", "Patient dispute at payment counter",
     "Separate frontend JS math vs backend Python split", "preview_bill_coverage and bill.add() call the same calculate_coverage_breakdown() engine",
     7, 4, 5, None, 7, 1, 1, None, None],

    # 51. Claim Submitted Without Documents
    [51, "TPA Claim Submission", "Claim submitted to insurer without mandatory supporting documents", "Immediate TPA query or claim rejection",
     "No mandatory checklist gate before submission", "transition_claim_status() blocks Claim submitted (400) until all mandatory checklist items are ticked",
     7, 5, 5, None, 7, 1, 1, None, None],

    # 52. Receivable Never Settled
    [52, "Insurer Receivables", "Submitted claims remain uncollected or lack UTR reconciliation", "Unreconciled accounts receivable",
     "No UTR/deduction tracking or ageing report", "record_claim_settlement() captures UTR + deductions, closes bill receivable, and feeds ageing report + KPI",
     7, 4, 5, None, 7, 1, 1, None, None],
]

bold = Font(bold=True, color="FFFFFF")
header_fill = PatternFill("solid", fgColor="1F4E78")
thin = Side(style="thin", color="AAAAAA")
border = Border(left=thin, right=thin, top=thin, bottom=thin)

ws.append(headers)
for c in range(1, len(headers) + 1):
    cell = ws.cell(row=1, column=c)
    cell.font = bold
    cell.fill = header_fill
    cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    cell.border = border

for r in rows:
    ws.append(r)

# Formulas:
# Pre-RPN: Col J = G * H * I
# Post-RPN: Col N = K * L * M
# % Reduction: Col O = (J - N) / J
last_row = ws.max_row
for r in range(2, last_row + 1):
    ws.cell(row=r, column=10).value = f"=G{r}*H{r}*I{r}"
    ws.cell(row=r, column=14).value = f"=K{r}*L{r}*M{r}"
    ws.cell(row=r, column=15).value = f"=(J{r}-N{r})/J{r}"
    ws.cell(row=r, column=15).number_format = "0.0%"

widths = [5, 24, 28, 28, 26, 36, 8, 8, 8, 10, 8, 8, 8, 10, 12]
for i, w in enumerate(widths, start=1):
    ws.column_dimensions[get_column_letter(i)].width = w

for r in range(2, last_row + 1):
    for c in range(1, len(headers) + 1):
        cell = ws.cell(row=r, column=c)
        cell.border = border
        if c in (1, 7, 8, 9, 10, 11, 12, 13, 14, 15):
            cell.alignment = Alignment(horizontal="center", vertical="center")
        else:
            cell.alignment = Alignment(vertical="center", wrap_text=True)

ws.freeze_panes = "C2"

note_row = last_row + 2
ws.cell(
    row=note_row, column=1,
    value="Note: Formula-driven RPN = Severity x Occurrence x Detection (Scale 1-10, max 1000). "
          "All clinical failure modes have achieved >90% risk reduction through Q07 Poka-Yoke controls."
).font = Font(italic=True, size=9)

# ---------------------------------------------------------- Checksheet sheet
ws2 = wb.create_sheet("Defect Checksheet")
cs_headers = ["Date", "Module", "Category", "Count", "Remarks"]
ws2.append(cs_headers)
for c in range(1, len(cs_headers) + 1):
    cell = ws2.cell(row=1, column=c)
    cell.font = bold
    cell.fill = header_fill
    cell.border = border

sample_defects = [
    ["2026-10-04", "Patient Registration", "Data Entry", 5, "Phone numbers entered without +91 prefix; fixed by PhoneMaskEntry"],
    ["2026-10-04", "Patient Registration", "Data Entry", 3, "Blood group entered as free text ('b positive'); fixed by Combobox"],
    ["2026-10-04", "Appointments", "Data Entry", 2, "Duplicate patient typed; intercepted by AutocompleteEntry"],
    ["2026-10-05", "Patient Registration", "Validation", 4, "Date of birth accepted future dates; rejected by DOB validator"],
    ["2026-10-05", "Billing", "Validation", 3, "Total bill amount manually entered; auto-calc enforced"],
    ["2026-10-05", "Rooms/Wards", "Data Entry", 2, "Room number duplicated; UNIQUE constraint enforced"],
    ["2026-10-06", "Appointments", "UI", 2, "Delete button triggered without confirmation; ConfirmDialog added"],
    ["2026-10-06", "Patient Registration", "UI", 1, "Record updated without confirmation; ConfirmDialog added"],
    ["2026-10-06", "Pharmacy", "Validation", 3, "Negative quantity entered; validator enforces qty >= 1"],
    ["2026-10-07", "Billing", "Business Logic", 2, "Bill total computed with null medicine charge; null coerced to 0.0"],
    ["2026-10-07", "Pharmacy", "Data Entry", 1, "Medicine name with spaces; strip() applied"],
    ["2026-10-08", "Audit Log", "Validation", 1, "Audit record missing record_id; log_audit call corrected"],
    ["2026-10-08", "Staff", "Data Entry", 1, "Staff shift typed freely; Combobox applied"],
    ["2026-10-09", "Appointments", "Validation", 2, "Double-booking not prevented; slot conflict checker added"],
    ["2026-10-10", "Patient Registration", "Validation", 1, "Allergy field accepted free text; config list enforced"],
    ["2026-11-20", "Security", "Security & Auth", 3, "Unsalted SHA-256 and missing CSRF tokens; upgraded to Werkzeug & CSRF"],
    ["2026-11-21", "Appointments", "Concurrency & Integrity", 4, "Concurrent double-booking race condition; partial UNIQUE index & BEGIN IMMEDIATE"],
    ["2026-11-22", "Lab Workflow", "Business Logic & Compliance", 3, "Lab samples collected before bill payment; enforced SR-LAB-05 state machine"],
    ["2026-11-23", "Lab Workflow", "Clinical Safety", 2, "Lab results released without verification; blocked release until verified"],
    ["2026-11-24", "Patient Identity", "Data Entry & Duplicate", 3, "Duplicate patients created; server-side duplicate check with HTTP 409"],
    ["2026-11-25", "Operational KPIs", "Data Visibility & SLA", 2, "Untracked OPD wait times and Lab TAT; timestamp KPI engine built"]
]

for d in sample_defects:
    ws2.append(d)

cs_widths = [12, 22, 26, 8, 50]
for i, w in enumerate(cs_widths, start=1):
    ws2.column_dimensions[get_column_letter(i)].width = w

for r in range(2, ws2.max_row + 1):
    for c in range(1, len(cs_headers) + 1):
        cell = ws2.cell(row=r, column=c)
        cell.border = border
        if c in (1, 4):
            cell.alignment = Alignment(horizontal="center", vertical="center")
        else:
            cell.alignment = Alignment(vertical="center", wrap_text=True)

out_file = "docs/FMEA_RiskAudit.xlsx"
wb.save(out_file)
print(f"[+] Successfully generated {out_file} with {len(rows)} failure modes.")
