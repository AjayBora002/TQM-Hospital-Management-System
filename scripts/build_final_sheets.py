"""
Build the simplified, professor-approved Excel deliverables:
1. TQM/deliverables/TQM_HMS_Stakeholder_Process_FMEA.xlsx  (1 SINGLE WORKSHEET)
   Columns: No. | Stakeholder | Voice of Customer (VOC) | Clubbed HOQ Voice |
            Business Process / Activity | Module & SRS ID |
            Potential Failure Mode | Potential Effect | Root Cause |
            S | O | D | Initial RPN | Poka-Yoke / Control |
            S' | O' | D' | Revised RPN | % Risk Reduction | TQM KPI
2. TQM/deliverables/TQM_HMS_House_of_Quality_HOQ.xlsx       (1 SINGLE WORKSHEET)
   6-Room QFD Matrix whose 12 WHATs (VOC-01..VOC-12) match the exact
   Clubbed HOQ Voice groups in File 1.
"""

from pathlib import Path
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from openpyxl.chart import BarChart, Reference

OUT_DIR = Path("TQM/deliverables")
OUT_DIR.mkdir(parents=True, exist_ok=True)

NAVY = "0A2540"
TEAL = "00A389"
MINT = "E6F6F3"
LIGHT_GRAY = "F4F6F9"
WHITE = "FFFFFF"
BORDER_HEX = "CBD5E1"
GREEN_BG = "DCFCE7"
GREEN_FG = "166534"
AMBER_BG = "FEF3C7"
AMBER_FG = "92400E"

THIN_SIDE = Side(style="thin", color=BORDER_HEX)
GRID_BORDER = Border(left=THIN_SIDE, right=THIN_SIDE, top=THIN_SIDE, bottom=THIN_SIDE)

FONT_TITLE = Font(name="Calibri", size=14, bold=True, color=WHITE)
FONT_SUBTITLE = Font(name="Calibri", size=10, italic=True, color=NAVY)
FONT_HEADER = Font(name="Calibri", size=10, bold=True, color=WHITE)
FONT_BODY = Font(name="Calibri", size=10, color="1E293B")
FONT_BOLD = Font(name="Calibri", size=10, bold=True, color="0F172A")

FILL_NAVY = PatternFill("solid", fgColor=NAVY)
FILL_TEAL = PatternFill("solid", fgColor=TEAL)
FILL_MINT = PatternFill("solid", fgColor=MINT)
FILL_ZEBRA = PatternFill("solid", fgColor=LIGHT_GRAY)
FILL_WHITE = PatternFill("solid", fgColor=WHITE)

# 60 atomic stakeholder VOC rows covering ALL hospital roles & patient needs
# Format:
# (Stakeholder, VOC, Clubbed_HOQ_Voice, Business_Process, Module_SRS,
#  Failure_Mode, Effect, Root_Cause, S, O, D, Poka_Yoke, S1, O1, D1, KPI)
ROWS = [
    # --- PATIENT (7 detailed requirements: registration, booking, queue, emergency, reports, billing, portal) ---
    ("Patient", "Register once with permanent UHID and accurate phone/blood group", "VOC-01: Demographics & UHID",
     "Register Patient -> Save Patient (e.g. Ananya Verma, +91-98765-43210, O+)", "M01 Intake & UHID | SR-PAT-001/002",
     "Malformed phone or duplicate UHID created", "Split medical history; unreachable emergency contact", "Free-text phone/name entry without pre-check",
     8, 7, 5, "Phone mask (+91-XXXXX-XXXXX), blood-group dropdown & duplicate 409 check", 8, 1, 2, "0% duplicate UHIDs; 0 phone typos"),
    ("Patient", "Book available OPD doctor slot without clashes or absent-doctor visits", "VOC-02: OPD Wait & Slot Lock",
     "Schedule Appointment -> Free Slots -> Book Appointment (e.g. Dr. Amit Mehra)", "M02 OPD Scheduling | SR-APT-001/003",
     "Slot double-booked or booked during doctor leave", "Clinic crowding, long wait & wasted hospital visit", "Unchecked concurrent booking & disconnected leave log",
     8, 6, 7, "Schedule-derived Free Slots lock (409) + approved doctor-leave slot removal", 8, 1, 1, "0% double-bookings; OPD wait <= 30m"),
    ("Patient", "Know my OPD token number and room without exposing my name publicly", "VOC-03: Dept Routing & Zero-PII",
     "Check-in desk -> Issue Token (MED-001) -> Call next patient -> Print Token", "M03 OPD Queue | SR-OPD-001/002",
     "Patient sent to wrong department or PII shown on TV", "Waiting-area confusion & patient privacy breach", "Unscoped desk queue & full name shown on display",
     7, 5, 6, "Dept-scoped queue, <DEPT>-NNN slip (Ground Floor - OPD) & zero-PII board", 7, 1, 1, "OPD wait <= 30m; 0 PII leaks"),
    ("Patient", "Receive immediate triage priority and escalation in an emergency", "VOC-04: Clinical Safety & NEWS2",
     "Emergency arrival -> vitals capture -> acuity triage", "M04 Emergency & Triage | SR-TRG-001/002",
     "Critical deterioration (low SpO2/BP) missed in queue", "Delayed life-saving escalation for sepsis/shock", "Manual vitals paper without early-warning scoring",
     10, 4, 6, "Physiological vitals bounds + auto NEWS2 score & Code Red 15m escalation", 10, 1, 1, "100% panic vitals alerted <= 15m"),
    ("Patient", "Receive verified, accurate Lab & Radiology reports on time", "VOC-05: Lab Custody & Verify",
     "Lab/imaging order -> sample/scan -> verify -> release", "M05 Diagnostics (Lab/Rad) | SR-LAB-004",
     "Unverified raw lab result released prematurely", "Misdiagnosis or wrong treatment from unvalidated values", "No pathologist sign-off lock before report release",
     9, 5, 8, "Verification lock (verified_by + timestamp) mandatory before release", 9, 1, 1, "Lab TAT <= 240m; 0% unverified release"),
    ("Patient", "Get transparent itemized bills with exact insurance/PM-JAY split", "VOC-07: Itemized Bills & GST",
     "Generate itemized invoice -> apply coverage -> pay share", "M06 Billing & Payments | SR-BIL-001/INS",
     "Hidden charges, wrong co-pay split or double payment", "Patient billing dispute & financial mistrust", "Manual calculation & unlinked payment status",
     8, 5, 6, "Deterministic line->discount->tax->split engine + payment idempotency key", 8, 1, 1, "Billing TAT <= 30m; 100% ledger match"),
    ("Patient", "View my prescriptions, reports, bills and follow-ups in Patient Portal", "VOC-10: Follow-up, Portal & Consent",
     "Login to portal -> view Rx/reports/bills -> pay/reschedule", "M07 Patient Portal | SR-RBAC-04",
     "Patient views another patient's record or misses follow-up", "Severe confidentiality breach & lost chronic review", "Missing patient-scope filter & unstructured follow-up",
     9, 4, 6, "Strict self-only patient scope + structured Follow-up Due reminders", 9, 1, 1, "0 cross-patient leaks; 24-48h reminders"),
    ("Patient", "Cancel or reschedule my booked OPD appointment cleanly when plans change", "VOC-02: OPD Wait & Slot Lock",
     "Open appointment -> Cancel or Reschedule -> release slot", "M02 OPD Scheduling | SR-APT-002",
     "Cancelled slot stays blocked or double-booked on reschedule", "Wasted doctor slot capacity & patient frustration", "No atomic slot release on cancellation/reschedule",
     7, 5, 5, "Atomic cancel/reschedule releases slot immediately & audits change", 7, 1, 1, "100% cancelled slots released"),
    ("Patient", "Review and sign informed consent before procedures, OT or tele-consults", "VOC-10: Follow-up, Portal & Consent",
     "Receive procedure explanation -> record informed consent", "M07 Patient Comms & Consent | SR-COM-001",
     "Procedure or tele-consult started without documented consent", "Legal liability & violation of NABH PRE patient rights", "Verbal consent not recorded in patient encounter",
     9, 4, 6, "Mandatory consent status check before OT/procedure & telemed", 9, 1, 1, "100% procedures with recorded consent"),
    ("Patient", "Receive approved Discharge Summary, meds & follow-up plan at discharge", "VOC-06: Admission, Beds, OT & Discharge",
     "Complete IPD stay -> receive signed Discharge Summary & Rx", "M07 Patient Portal / M13 IPD | SR-IPD-004",
     "Patient discharged with incomplete or unapproved summary", "Post-discharge medication confusion & preventable readmission", "Paper summary handed out before doctor sign-off",
     9, 4, 6, "Portal & print Discharge Summary gated by Doctor sign-off", 9, 1, 1, "100% signed discharge summaries"),

    # --- RECEPTIONIST & OPD DESK ATTENDANT ---
    ("Receptionist", "Search existing patients fast before creating a new UHID", "VOC-01: Demographics & UHID",
     "Search name/phone/UHID -> verify match -> register if new", "M01 Intake & UHID | SR-PAT-002",
     "Duplicate UHID created for returning patient", "Fragmented encounters & allergy history lost", "No live autocomplete or duplicate pre-check",
     7, 6, 6, "Live autocomplete + server-side duplicate check (409) + override audit", 7, 1, 2, "0% duplicate UHIDs"),
    ("Receptionist", "Book, reschedule or cancel appointments cleanly from live slots", "VOC-02: OPD Wait & Slot Lock",
     "Choose doctor/date -> view open slots -> confirm booking", "M02 OPD Scheduling | SR-APT-001",
     "Booking made outside doctor schedule or on leave date", "Patient arrives to empty clinic; scheduling chaos", "Manual time entry instead of schedule-derived slots",
     8, 5, 6, "Schedule-derived slot engine + approved leave block (409 Doctor on leave)", 8, 1, 1, "0% out-of-schedule bookings"),
    ("Receptionist", "See due follow-ups and convert them into booked appointments", "VOC-10: Follow-up, Portal & Consent",
     "Open Follow-ups Due queue -> click Book -> prefill visit", "M02 OPD Scheduling | SR-CLN-005",
     "Planned follow-up forgotten after consultation", "Missed post-op or chronic disease review", "Follow-up date buried in unstructured clinical text",
     8, 5, 5, "Dedicated follow_ups register + prefilled Book button on dashboard", 8, 1, 1, "Follow-up conversion tracked live"),
    ("OPD Desk Attendant", "Manage only my department's waiting queue and print token slips", "VOC-03: Dept Routing & Zero-PII",
     "Check in arrival -> assign priority -> print <DEPT>-NNN", "M03 OPD Queue | SR-OPD-001",
     "Desk attendant checks in or views another department's patients", "Cross-department routing errors & privacy exposure", "Unscoped OPD desk view showing all hospital queues",
     7, 5, 6, "Primary-department server filter + <DEPT>-NNN slip with room/floor", 7, 1, 1, "0% cross-dept access; clear room routing"),
    ("OPD Desk Attendant", "Call next patient cleanly and show live tokens on waiting screen", "VOC-03: Dept Routing & Zero-PII",
     "Call next token -> mark In Consultation -> update TV board", "M03 OPD Queue | SR-OPD-002",
     "Stale queue or patient name exposed on waiting monitor", "Patient anxiety, missed turns & privacy violation", "Manual shouting/paper slips without token board",
     7, 5, 5, "One-click call-next + zero-PII public display (/display/<dept_code>)", 7, 1, 1, "OPD waiting time <= 30m"),

    # --- DOCTOR & TELEMEDICINE DOCTOR ---
    ("Doctor", "Review complete patient history, vitals and prior lab results before consult", "VOC-10: Follow-up, Portal & Consent",
     "Open assigned patient -> review 360 timeline & vitals", "M08 Clinical EMR | SR-CLN-004",
     "Out-of-scope patient chart opened or history fragmented", "Unauthorized PHI exposure or incomplete clinical picture", "Missing row-level scope & fragmented paper charts",
     9, 5, 7, "enforce_patient_scope() + auditable break-glass + unified 360 timeline", 9, 1, 1, "Doctor cycle <= 15m; 100% break-glass audit"),
    ("Doctor", "Record structured multi-diagnoses and follow-up date per encounter", "VOC-10: Follow-up, Portal & Consent",
     "Document SOAP note -> add ICD-10 diagnoses -> set follow-up", "M08 Clinical EMR | SR-CLN-001",
     "Secondary diagnoses or follow-up date lost in free text", "Incomplete medical coding & missed continuity of care", "Single plain-text diagnosis field",
     8, 5, 5, "Normalized encounter_diagnoses + automatic follow_ups row creation", 8, 1, 1, "100% encounter-to-follow-up reconciliation"),
    ("Doctor", "Prescribe safely with automatic allergy, DDI and max-dose checks", "VOC-04: Clinical Safety & NEWS2",
     "Select formulary drug -> run safety checks -> issue Rx", "M09 Safe Prescribing | SR-CLN-002",
     "Allergic drug, DDI, duplicate therapy or overdose prescribed", "Severe adverse drug reaction (ADR) or toxicity", "Manual memory check without formulary safety rules",
     10, 5, 7, "Allergy, DDI, duplicate & max-dose hard stops (409) requiring override reason", 10, 2, 2, "0% unflagged ADR conflicts"),
    ("Doctor", "Order lab/radiology tests and acknowledge critical panic alerts fast", "VOC-04: Clinical Safety & NEWS2",
     "Place diagnostic order -> receive 15m critical alert -> ack", "M05 Diagnostics | SR-CLN-003",
     "Life-threatening panic lab/imaging finding acknowledged late", "Delayed emergency intervention on critical patient", "Passive result table without SLA escalation timer",
     10, 4, 5, "Auto CRITICAL_LAB / CRITICAL_RADIOLOGY alerts with 15m SLA tracking", 10, 1, 2, "100% critical alerts acked <= 15m"),
    ("Doctor", "Refer patients in-house (specialty) or externally with full clinical summary", "VOC-10: Follow-up, Portal & Consent",
     "Create referral -> select internal dept or external hospital -> track", "M08 Clinical EMR | SR-CLN-007",
     "Referral lost verbally or receiving doctor lacks clinical context", "Delayed specialist consult & repeated diagnostic tests", "Unstructured referral notes without tracking status",
     8, 4, 5, "Structured in-house & external referral log linked to encounter", 8, 1, 1, "100% referrals tracked with summary"),
    ("Doctor", "Inspect chronological clinical decision history & past override rationales", "VOC-10: Follow-up, Portal & Consent",
     "Open patient EMR -> review prior diagnoses, Rx & override history", "M08 Clinical EMR | SR-CLN-004",
     "Prior drug override reason or diagnostic rationale invisible", "Repeated unsafe prescribing or conflicting care plan", "Encounter notes without decision/override audit trail",
     8, 4, 6, "Chronological decision & override history in Patient 360 timeline", 8, 1, 1, "100% clinical overrides traceable"),
    ("Doctor", "Review and formally approve IPD Discharge Summary before patient release", "VOC-06: Admission, Beds, OT & Discharge",
     "Draft discharge summary -> reconcile meds -> sign off approval", "M13 IPD Admission & Discharge | SR-IPD-004",
     "Unverified discharge summary released with wrong follow-up dose", "Medication error at home & readmission risk", "No formal doctor approval lock on discharge record",
     9, 4, 5, "Mandatory Doctor sign-off before discharge status & printable summary", 9, 1, 1, "100% discharge summaries doctor-approved"),
    ("Telemedicine Doctor", "Conduct remote video consultations with same prescribing safety", "VOC-04: Clinical Safety & NEWS2",
     "Open remote queue -> conduct consult -> issue digital Rx", "M10 Telemedicine | SR-TEL-001",
     "Unsafe drug prescribed remotely or unlabelled video stub", "Remote ADR risk & evaluator confusion on video mode", "Bypassed safety checks or missing simulated badge",
     9, 4, 6, "Identical allergy/DDI/max-dose guards + explicit Simulated video badge", 9, 2, 2, "100% remote Rx safety parity"),

    # --- NURSE, WARD MANAGER, OT MANAGER & INFECTION CONTROL ---
    ("Nurse", "Record vitals accurately and administer scheduled inpatient medicines (MAR)", "VOC-04: Clinical Safety & NEWS2",
     "Enter BP/SpO2/Temp -> review NEWS2 -> record MAR dose", "M11 Nursing & MAR | SR-NUR-001",
     "Physiologically impossible vitals saved or clinical Rx altered", "Wrong triage score or unauthorized prescription edit", "Unbounded vitals fields & shared clinical edit rights",
     9, 4, 6, "Physiological range bounds + auto NEWS2 + Rx edit denied (403) for Nurse", 9, 1, 1, "0% invalid vitals; 0% nurse Rx edits"),
    ("Nurse", "Complete structured ISBAR shift handover for pending tasks & high-risk patients", "VOC-04: Clinical Safety & NEWS2",
     "End shift -> log ISBAR handover -> incoming nurse acknowledges", "M11 Nursing & MAR | SR-NUR-002",
     "Critical patient task, allergy or pending order missed at shift change", "Delayed care or duplicated nursing intervention", "Verbal/informal handover without acknowledgement log",
     9, 5, 5, "Structured Shift Handover module with pending orders & incoming ack", 9, 1, 1, "100% shift handovers acknowledged"),
    ("Nurse", "View complete inpatient Medication History (given, held & refused doses)", "VOC-04: Clinical Safety & NEWS2",
     "Open patient MAR -> inspect chronological dose & hold history", "M11 Nursing & MAR | SR-NUR-001",
     "Nurse unaware of recently given or held dose across shifts", "Double dosing or missed therapeutic window", "Fragmented paper MAR sheets per shift",
     9, 4, 5, "Unified chronological MAR history with actor, time & hold reason", 9, 1, 1, "0% duplicate MAR administrations"),
    ("Nurse", "Receive real-time Missing Dose Alerts for overdue scheduled medications", "VOC-04: Clinical Safety & NEWS2",
     "Monitor MAR schedule -> alert on overdue dose -> administer/escalate", "M11 Nursing & MAR | SR-NUR-003",
     "Scheduled antibiotic or insulin dose missed silently", "Sub-therapeutic treatment or clinical deterioration", "No automated overdue-dose timer on MAR schedule",
     9, 4, 6, "Automated overdue/missing dose alert in nursing worklist", 9, 1, 2, "0% unflagged missed doses"),
    ("Nurse", "Administer PRN (as-needed) doses with indication & min-interval guard", "VOC-04: Clinical Safety & NEWS2",
     "Check last PRN time -> verify pain/fever indication -> log PRN", "M11 Nursing & MAR | SR-NUR-004",
     "PRN analgesic/sedative given too early or over daily max", "Drug toxicity or respiratory depression", "No minimum-interval or max-daily-dose check on PRN",
     9, 4, 6, "PRN indication required + min-interval & max-24h dose validation", 9, 1, 1, "0% PRN interval/max-dose violations"),
    ("Emergency Medical Officer (EMO)", "Triage trauma/emergency arrivals, register MLC & trigger STAT orders", "VOC-04: Clinical Safety & NEWS2",
     "Rapid ER intake -> Red/Yellow/Green triage -> STAT lab/OT/MLC", "M04 Emergency & Triage | SR-TRG-001/002",
     "Critical trauma delayed in registration queue or MLC unflagged", "Life-threatening treatment delay & medico-legal gap", "Standard OPD queue used for emergency arrivals",
     10, 4, 5, "Dedicated Emergency Triage fast-track + Code Red alert + MLC flag", 10, 1, 1, "Door-to-triage <= 5m; 100% MLC logged"),
    ("Nurse", "Check out calibrated ward equipment and return damaged items cleanly", "VOC-09: Equipment & Calibration",
     "Scan/enter asset tag -> issue to ward -> return with condition", "M12 Equipment Desk | SR-EQ-003",
     "Same unit issued twice or damaged unit re-issued to ward", "Missing ward equipment or unsafe patient readings", "Paper register without open-issue or damage lock",
     8, 5, 5, "Single-open-issue lock + damaged return auto-sets Under Maintenance & ticket", 8, 1, 1, "0 overdue returns; 0 double-issues"),
    ("Ward Manager", "Allocate inpatient beds without double-booking or isolation breach", "VOC-06: Admission, Beds, OT & Discharge",
     "View bed board -> admit patient -> track discharge/cleaning", "M13 Ward & Beds | SR-BED-001/002",
     "Two patients assigned to one bed or admitted to Isolation", "Admission conflict & hospital-acquired infection (HAI)", "No active-admission lock or isolation guard",
     9, 4, 6, "Single-active-admission bed lock (409) + Isolation bed allocation block", 9, 1, 1, "0% double bed allocations"),
    ("Admission Desk (ADT)", "Admit IPD patients with bed lock, advance deposit & TPA pre-auth check", "VOC-06: Admission, Beds, OT & Discharge",
     "Receive admission order -> lock bed -> collect deposit/pre-auth", "M13 IPD Admission & Discharge | SR-IPD-001",
     "Patient admitted without deposit/pre-auth or to uncleaned bed", "Billing disputes & delayed ward readiness", "Informal verbal admission without ADT checklist",
     8, 5, 5, "ADT admission workflow checks bed Ready status, deposit & pre-auth", 8, 1, 1, "100% structured IPD admissions"),
    ("Discharge Coordinator", "Enforce multi-dept discharge clearance before final bed release", "VOC-06: Admission, Beds, OT & Discharge",
     "Verify Doctor Summary -> Nursing Med Rec -> Final Bill -> Discharge", "M13 IPD Admission & Discharge | SR-IPD-004",
     "Patient leaves without final bill settlement or discharge meds", "Revenue leakage & unsafe post-discharge transition", "Disjointed paper clearance across ward, pharmacy & billing",
     8, 4, 5, "Discharge gate requires Doctor sign-off, MAR close & final bill clearance", 8, 1, 1, "100% cleared discharges; Bed TAT <= 60m"),
    ("Pharmacist / Formulary Manager", "Maintain approved Drug Formulary, LASA alerts & dispensing handoff", "VOC-04: Clinical Safety & NEWS2",
     "Curate formulary -> flag LASA/max-dose -> verify Rx handoff", "M09 Formulary & Pharmacy | SR-PHM-001",
     "Look-alike/sound-alike drug dispensed or formulary stock mismatch", "Wrong medication dispensed to patient", "Uncontrolled drug master (retail dispensing external)",
     9, 4, 6, "Standardized Drug Formulary + DDI/max-dose guards (external pharmacy noted)", 9, 1, 2, "100% Rx validated against formulary"),
    ("Patient Relations / Comms Desk", "Send consent forms & timely appointment/lab/discharge alerts", "VOC-10: Follow-up, Portal & Consent",
     "Trigger consent/SMS/WhatsApp alert -> log delivery & patient ack", "M07 Patient Comms & Consent | SR-COM-001",
     "Patient misses prep/follow-up or arrives without consent/alert", "No-shows, delayed surgery & poor patient experience", "Manual phone calls without automated notification log",
     7, 5, 5, "In-app notifications + Simulated SMS/WhatsApp alerts & consent log", 7, 1, 1, "No-show rate reduced; 100% alert log"),
    ("IT Downtime Coordinator", "Execute NABH IMS downtime paper-backup & post-outage sync recovery", "VOC-12: Live KPIs, CAPA & Audit",
     "Trigger downtime SOP -> run encrypted backup -> verify restore", "M26 Security, Backup & Downtime | SR-SEC-007",
     "Data loss or un-audited manual back-entry after server/power outage", "Clinical discontinuity & broken audit trail", "No tested backup restore or downtime contingency protocol",
     9, 3, 6, "Automated integrity-checked backup/restore + downtime SOP & audit trail", 9, 1, 1, "100% verified backups; 0 data loss"),
    ("OT Manager", "Schedule surgical suites and enforce WHO Surgical Safety Checklist", "VOC-06: Admission, Beds, OT & Discharge",
     "Schedule surgery -> verify PAC -> sign WHO Time-Out", "M14 Operation Theatre | SR-OT-001",
     "Surgery proceeds without documented WHO pre-op Time-Out", "Wrong-site/wrong-patient surgical safety hazard", "Unverified paper checklist not enforced in workflow",
     10, 3, 6, "Mandatory WHO Pre-Op Time-Out verification persisted with actor/time", 10, 1, 1, "100% WHO checklist completion"),
    ("Infection Control Nurse", "Track HAI rates and lock Isolation beds immediately", "VOC-06: Admission, Beds, OT & Discharge",
     "Log HAI surveillance -> mark room Isolation -> monitor", "M15 Infection Control | SR-WF-02",
     "Routine patient placed in contaminated/isolation room", "Cross-infection outbreak across inpatient ward", "No Isolation status or allocation block on rooms",
     9, 4, 6, "Isolation status controlled by IPC Nurse & Ward Mgr; blocks admission", 9, 1, 1, "0% isolation bed breaches"),

    # --- LAB, RADIOLOGY & BLOOD BANK ---
    ("Lab Technician", "Block unpaid self-pay lab collection and record bench specimen receipt", "VOC-05: Lab Custody & Verify",
     "Check billing gate -> collect -> mark Accepted -> process", "M05 Diagnostics (Lab) | SR-LAB-005",
     "Unpaid test processed or collected sample lost before bench", "Reagent revenue leakage & lost specimen custody", "Lab queue uncoupled from billing & missing Accepted step",
     7, 6, 7, "SR-LAB-05 billing/verified-coverage gate + mandatory Accepted bench receipt", 7, 1, 1, "0% unpaid self-pay lab processing"),
    ("Lab Technician", "Release lab reports only after authorized verification", "VOC-05: Lab Custody & Verify",
     "Enter result -> flag abnormal -> submit for verify -> release", "M05 Diagnostics (Lab) | SR-LAB-004",
     "Raw unverified result released directly to patient", "Clinical error from unvalidated analytical numbers", "Missing state-machine lock before Released state",
     9, 5, 8, "State machine blocks Released until verified_by & verified_at recorded", 9, 1, 1, "0% unverified report releases"),
    ("Lab Technician", "Reject hemolyzed/mislabeled samples with documented re-collection reason", "VOC-05: Lab Custody & Verify",
     "Inspect specimen -> reject invalid sample -> notify ward/desk", "M05 Diagnostics (Lab) | SR-LAB-006",
     "Hemolyzed or mislabeled specimen processed silently", "False lab values & wrong patient treatment", "No sample-rejection workflow or re-collection alert",
     9, 4, 5, "Mandatory sample-rejection reason + auto re-collection notification", 9, 1, 1, "100% rejected samples re-collected"),
    ("Radiologist", "Report imaging findings and escalate critical findings within 15 mins", "VOC-05: Lab Custody & Verify",
     "Open paid imaging order -> enter findings -> flag critical", "M16 Radiology | SR-RAD-001",
     "Critical CT/X-ray finding overlooked or DICOM viewer misrepresented", "Delayed stroke/trauma care & false PACS claim", "No critical SLA alert & unlabelled simulated DICOM",
     9, 4, 5, "Auto 15m CRITICAL_RADIOLOGY alert + explicit Simulated DICOM badge", 9, 1, 1, "100% critical findings alerted <= 15m"),
    ("Radiologist", "Screen contrast-allergy & pregnancy status before CT/MRI/X-ray", "VOC-05: Lab Custody & Verify",
     "Verify contrast/pregnancy checklist -> clear scan -> perform", "M16 Radiology | SR-RAD-002",
     "IV contrast or radiation given to allergic or pregnant patient", "Anaphylaxis or fetal radiation hazard", "No pre-scan safety checklist in radiology workflow",
     10, 3, 6, "Pre-imaging allergy & pregnancy safety check before scan completion", 10, 1, 1, "0% contrast/radiation safety incidents"),
    ("Blood Bank Technician", "Verify donor screening and ABO/Rh crossmatch before blood unit issue", "VOC-06: Admission, Beds, OT & Discharge",
     "Screen donor -> log component -> crossmatch -> issue unit", "M17 Blood Bank | SR-BB-001",
     "Incompatible blood group unit issued to patient", "Fatal hemolytic transfusion reaction", "Manual label check without crossmatch gate",
     10, 3, 6, "Mandatory ABO/Rh crossmatch verification lock before unit issue", 10, 1, 1, "0% incompatible blood issues"),

    # --- CASHIER, INSURANCE/TPA & FINANCE ADMIN ---
    ("Cashier", "Generate itemized bills with live payer split and atomic payment ledger", "VOC-07: Itemized Bills & GST",
     "Generate Patient Invoice (e.g. Rohan Sharma) -> Live Coverage Preview -> Generate Bill", "M06 Billing & Payments | SR-BIL-001/002",
     "Bill total diverges from items or payment posted twice", "Ledger imbalance & duplicate patient charge", "Aggregate totals without bill_items or idempotency",
     8, 5, 6, "Atomic bill_items + payments write-through with idempotency_key + UPI QR Simulated", 8, 1, 1, "100% bill-to-payment reconciliation"),
    ("Cashier", "Apply discounts only within role cap and route higher requests for approval", "VOC-07: Itemized Bills & GST",
     "Bills -> Disc Req -> apply <=5%/500 or send to Four-Eyes approval", "M06 Billing & Discounts | SR-BIL-003",
     "Unauthorized high discount or discount on PM-JAY covered item", "Revenue leakage & scheme billing violation", "No role ceiling or PM-JAY discount guard",
     8, 4, 6, "Role discount caps (5%/500), PM-JAY block & Four-Eyes SoD queue", 8, 1, 1, "0% unauthorized discount waivers"),
    ("Cashier", "Reconcile shift cash/UPI collection & adjust IPD advance deposits", "VOC-07: Itemized Bills & GST",
     "Deduct advance deposit -> close shift -> match payment ledger", "M06 Billing & Payments | SR-BIL-004",
     "Advance deposit forgotten at final bill or shift cash mismatch", "Patient overcharged & end-of-day cash discrepancy", "Manual deposit deduction without linked payment ledger",
     8, 4, 5, "Auto-linked advance receipts & shift-wise payment summary ledger", 8, 1, 1, "100% shift cash/UPI reconciliation"),
    ("Insurance/TPA Desk", "Verify coverage cards and block expired/unverified cashless billing", "VOC-08: Coverage & TPA Claims",
     "Insurance > Coverage cards -> Verify (Simulated) / Mark expired (Neha Kothari)", "M18 Insurance & TPA | SR-COV-01",
     "Expired or unverified card billed cashless", "Claim rejection & unrecoverable hospital revenue", "No eligibility gate before cashless invoice",
     8, 5, 6, "Cashless blocked (400) for Expired/Unverified unless TPA documents override", 8, 2, 2, "0% unverified cashless leaks"),
    ("Insurance/TPA Desk", "Submit complete claim packets and settle receivables with UTR", "VOC-08: Coverage & TPA Claims",
     "Insurance > Claims -> Manage (#CLM-1) -> doc checklist -> record UTR", "M18 Insurance & TPA | SR-INS-002",
     "Claim submitted with missing docs or receivable left open", "TPA query delay & stalled hospital cash flow", "Manual packet check without document checklist",
     7, 5, 5, "Mandatory doc checklist blocks submission; UTR settlement closes receivable", 7, 1, 2, "100% complete claim submissions"),
    ("Finance Admin", "Govern service tariffs, discount rules, GST policy & Four-Eyes approvals", "VOC-07: Itemized Bills & GST",
     "Configure tariffs/GST -> approve pending discounts/refunds", "M19 Finance & GST | SR-GST-01",
     "Self-approved waiver/refund or wrong tax on credit-note refund", "Financial fraud & statutory GST mismatch", "Single-actor approval & flat unreversed refund tax",
     9, 4, 6, "Four-Eyes SoD (403 self-approval) + proportional tax credit-note refunds", 9, 1, 1, "0% self-approved waivers; 100% GST match"),

    # --- BIOMEDICAL, STORES, HR, ADMIN, QUALITY, OWNER, COMPLIANCE & SUPPORT ---
    ("Biomedical Engineer", "Commission new equipment and block overdue-calibration issue", "VOC-09: Equipment & Calibration",
     "Commission GRN unit -> log calibration -> manage repairs", "M12 Biomedical Assets | SR-EQ-002",
     "Uncommissioned or overdue-calibration unit used on patient", "Inaccurate diagnostic/life-support readings", "Manual asset sheet without commissioning/calib gate",
     9, 4, 5, "Commissioning gate + calibration-due issue block + 30d expiry alerts", 9, 1, 1, "Overdue calibration <= 5%"),
    ("Store/Inventory Manager", "Track equipment POs, flag delayed deliveries & receive GRN units", "VOC-09: Equipment & Calibration",
     "Create equipment PO -> flag Delayed -> receive GRN -> issue store", "M20 Procurement & Stores | SR-EQ-001",
     "Delayed supplier unnoticed or short/damaged GRN unlogged", "Equipment shortage & untraceable asset warranty", "Manual PO tracking without delivery-date check",
     7, 4, 5, "Auto-Delayed PO flag + unit asset-tag generation at GRN receipt", 7, 1, 1, "Supplier on-time delivery >= 85%"),
    ("HR Admin", "Manage staff rosters and sync approved doctor leave with booking slots", "VOC-02: OPD Wait & Slot Lock",
     "Maintain staff roster -> approve leave -> trigger slot block", "M21 HR & Workforce | SR-HR-001",
     "Doctor leave approved without blocking slots or notifying bookings", "Patients arrive for absent doctor; clinic chaos", "HR leave table disconnected from OPD slot engine",
     8, 5, 6, "Approved leave hides open slots & notifies overlapping appointments", 8, 1, 1, "0% bookings on approved leave"),
    ("Hospital Administrator", "Track statutory hospital licences and own TQM quality goals", "VOC-11: Licences & Zero-PII",
     "Maintain licences -> monitor 60/30/7d alerts -> print A4 pack", "M22 Admin & Licences | SR-ADM-004",
     "Hospital licence/accreditation expires unnoticed", "Statutory non-compliance & regulatory penalty", "No automated reminder or responsible-owner register",
     9, 4, 6, "60/30/7d expiry alerts + legal holder + printable A4 Inspection Pack", 9, 1, 1, "100% licences alerted before expiry"),
    ("Hospital Owner", "Monitor aggregate hospital performance with zero patient PII exposure", "VOC-11: Licences & Zero-PII",
     "Open executive summary -> review revenue, KPIs & licences", "M23 Executive Governance | SR-SEC-005",
     "Executive view leaks patient PII or raw clinical notes", "Privacy violation at board/executive tier", "Unredacted patient tables exposed to Owner role",
     9, 3, 6, "Server-enforced zero-PII redaction on all Hospital Owner endpoints", 9, 1, 1, "0% PII exposure on executive views"),
    ("Hospital Manager", "Monitor live bottlenecks across OPD, Lab, Beds, Equipment & CAPA", "VOC-12: Live KPIs, CAPA & Audit",
     "Review KPI command centre -> resolve threshold breaches", "M24 Operations Command | SR-KPI-001",
     "Bottlenecks discovered too late via manual end-of-month counts", "Prolonged patient waits & unresolved equipment outages", "Typed-in dashboard numbers instead of live timestamps",
     8, 4, 6, "Live timestamp KPIs + critical equipment outage & overdue CAPA cards", 8, 1, 1, "All 12+ KPIs live from DB timestamps"),
    ("Quality Manager", "Run Pareto/SPC analytics, track Quality Goals & enforce 48h CAPA SLAs", "VOC-12: Live KPIs, CAPA & Audit",
     "Quality Dashboard (Dr. Ananya Roy) -> Defect Log -> Control Charts -> Recalculate 3-Sigma Limits", "M25 Quality & TQM | SR-QI-001..005",
     "Software audit bugs skew operational SPC or low ratings ignored", "False SPC signals & unresolved patient complaints", "Mixed defect checksheet & manual feedback triage",
     8, 4, 5, "Separate operational_data_entry vs software_audit Pareto + 48h auto-CAPA", 8, 1, 2, "CAPA overdue <= 10%; Sigma >= 3.0 (live: 3.67)"),
    ("System Administrator", "Enforce 34-role RBAC, immutable audit trail & verified backups", "VOC-12: Live KPIs, CAPA & Audit",
     "Audits -> Verify Hash Chain -> User Management -> Backup Restore", "M26 Security & Backup | SR-SEC-001..007",
     "Privilege creep, silent record tampering or unverified backup", "Unauthorized clinical edits or unrecoverable outage", "Coarse permissions & untested database copies",
     9, 5, 6, "Deny-by-default 34-role RBAC + SHA-256 audit chain + integrity-checked restore", 9, 1, 1, "0 RBAC failures; 100% audit coverage"),
    ("Compliance Officer", "Audit break-glass accesses, calibration & statutory licence compliance", "VOC-11: Licences & Zero-PII",
     "Inspect audit logs, break-glass reasons & licence register", "M22 Compliance | SR-SEC-004",
     "Unjustified cross-department chart access goes unreviewed", "Silent patient privacy breach", "Missing break-glass justification log",
     9, 4, 6, "Mandatory break-glass reason logged immutably & audited", 9, 1, 1, "100% break-glass events justified"),
    ("Housekeeping Supervisor", "Complete post-discharge room cleaning & record bed-ready timestamps", "VOC-06: Admission, Beds, OT & Discharge",
     "Receive vacated room task -> sanitize -> mark Bed Ready", "M27 Housekeeping | SR-BED-003",
     "Uncleaned bed allocated or turnaround time unmeasured", "Hygiene failure & invisible bed-turnover bottlenecks", "No bed_cleaned_at / bed_ready_at timestamp capture",
     8, 4, 5, "Cleaning state machine + discharge-to-ready timestamps feed Bed TAT KPI", 8, 2, 2, "Bed turnaround <= 60m"),
    ("CSSD Technician", "Verify sterilization indicators before releasing instrument packs", "VOC-06: Admission, Beds, OT & Discharge",
     "Log autoclave cycle -> verify indicators -> release to OT", "M28 CSSD | SR-SUP-003",
     "Unverified sterile pack released to Operation Theatre", "Surgical site infection (SSI) risk", "Missing indicator-pass check before pack release",
     9, 3, 6, "Mandatory Bowie-Dick & Class 5/6 indicator pass before pack release", 9, 1, 1, "100% verified sterile pack release"),
    ("Dietitian", "Prescribe therapeutic patient diets and track meal delivery ack", "VOC-06: Admission, Beds, OT & Discharge",
     "Assess nutrition -> order diabetic/renal/NPO diet -> ack delivery", "M29 Diet & Nutrition | SR-SUP-002",
     "Wrong diet delivered to diabetic or NPO patient", "Hyperglycemia or pre-op aspiration hazard", "Unstructured verbal meal orders",
     8, 4, 5, "Structured therapeutic diet categories + delivery acknowledgement log", 8, 1, 1, "100% diet delivery acknowledged"),
    ("Physiotherapist", "Schedule rehab sessions and log functional mobility progress", "VOC-10: Follow-up, Portal & Consent",
     "Log physiotherapy session -> record mobility progress", "M30 Specialty Care | SR-SPC-001",
     "Therapy notes mixed with drug prescribing authority", "Unauthorized medication order risk", "Shared clinical write rights across allied health",
     7, 3, 5, "Role-scoped therapy session log with prescribing denied (403)", 7, 1, 1, "0% unauthorized Rx access"),
    ("MRD Officer", "Index archived charts, ICD-10 codes & statutory MLC registers", "VOC-11: Licences & Zero-PII",
     "Archive file -> verify ICD-10 code -> log MLC/certificates", "M31 Medical Records | SR-MRD-001",
     "Statutory MLC record missing or MRD alters doctor Rx", "Legal compliance failure or chart tampering", "Missing MLC register or unrestricted clinical edit",
     8, 3, 5, "Dedicated MLC/certificate register + read-only clinical indexing", 8, 1, 1, "100% MLC & certificate traceability"),
    ("Ambulance Dispatcher", "Dispatch emergency ambulances and track trip readiness", "VOC-04: Clinical Safety & NEWS2",
     "Assign ambulance & crew -> dispatch -> log trip status", "M32 Fleet & Security | SR-SUP-003",
     "Trip dispatched without crew log or telemetry misrepresented", "Delayed emergency pickup or false GPS claim", "Unlogged dispatch & unlabelled simulated GPS",
     8, 3, 5, "Structured trip dispatch log + simulated GPS control removed/labelled", 8, 1, 1, "100% emergency trips logged"),
    ("Security Officer", "Control campus visitor passes and security incidents without PHI", "VOC-11: Licences & Zero-PII",
     "Issue visitor badge -> log gate entry -> record incidents", "M32 Fleet & Security | SR-SEC-003",
     "Security guard accesses clinical charts or billing ledgers", "Severe patient privacy breach at campus gate", "Over-broad receptionist/ward permissions",
     8, 3, 5, "Strict campus-only gate permissions; clinical & billing denied (403)", 8, 1, 1, "0% PHI access by security role"),
    ("Mortuary Attendant", "Manage cold-chamber custody and verified next-of-kin body release", "VOC-11: Licences & Zero-PII",
     "Log decedent intake -> assign cabinet -> verify NOC -> release", "M33 Mortuary | SR-SUP-003",
     "Body released without statutory/MLC or next-of-kin verification", "Grave legal & ethical hospital failure", "Informal paper release without checklist",
     10, 2, 5, "Mandatory cabinet log + statutory/next-of-kin release verification", 10, 1, 1, "100% verified mortuary releases"),
    ("Demo Evaluator", "Switch roles safely across synthetic hospital data during review", "VOC-12: Live KPIs, CAPA & Audit",
     "Select demo role -> walk OPD journey -> check coverage map", "M34 Academic Review | SR-REV-001",
     "Simulated features mistaken for live external integrations", "Misleading evaluation of prototype boundaries", "Unlabelled simulated stubs in UI",
     6, 4, 4, "Explicit Simulated badges + honest About System Coverage map", 6, 1, 1, "100% honest scope labelling"),
    ("Vendor Support", "Inspect non-clinical system health without viewing patient PII", "VOC-11: Licences & Zero-PII",
     "Review system configuration & non-PII health status", "M26 Security & Backup | SR-SEC-003",
     "External support accesses real or synthetic patient charts", "Unauthorized third-party PHI exposure", "Admin-equivalent credentials given to vendor",
     8, 3, 5, "Strict non-clinical, non-financial support scope", 8, 1, 1, "0% clinical/billing mutations"),
    # --- EXTERNAL STAKEHOLDERS ---
    ("NABH Accreditation Assessor", "Verify AAC–IMS quality controls, FMEA, CAPA & statutory licences", "VOC-12: Live KPIs, CAPA & Audit",
     "Inspect A4 Inspection Pack, FMEA, SPC & CAPA closures", "M25 Quality & NABH | SR-QI-004",
     "Missing audit evidence or unclosed overdue CAPAs", "Accreditation non-conformity observation", "Manual paper registers without timestamp trail",
     8, 4, 5, "Printable A4 Inspection Pack + immutable audit log + live KPIs", 8, 1, 1, "100% audit evidence availability"),
    ("ABDM / Digital Health Auditor", "Ensure UHID is internal key and ABHA is separate interoperable ID", "VOC-01: Demographics & UHID",
     "Audit patient identifier schema -> verify Aadhaar never PK", "M01 Intake & ABDM | SR-PAT-001",
     "Aadhaar/Govt ID used as primary key or stored unmasked", "National digital health & privacy non-compliance", "Using external KYC ID as database primary key",
     9, 3, 5, "Permanent internal UHID + 14-digit ABHA validation + masked KYC", 9, 1, 1, "0% unmasked govt IDs"),
    ("PM-JAY / Insurer Verifier", "Receive accurate package claims with complete mandatory documents", "VOC-08: Coverage & TPA Claims",
     "Verify package entitlement -> review claim doc pack -> settle UTR", "M18 Insurance & TPA | SR-INS-001",
     "Duplicate free annual checkup claimed or incomplete claim packet", "Scheme fraud & rejected insurance claim", "No annual entitlement counter or doc checklist",
     8, 4, 5, "Annual entitlement lock (409 on 2nd free checkup) + mandatory doc checklist", 8, 1, 1, "0% duplicate free claims"),
    ("Medical Equipment Supplier", "Fulfill equipment POs on time and record calibration/AMC service", "VOC-09: Equipment & Calibration",
     "Receive PO -> deliver by expected date -> complete GRN/AMC", "M20 Procurement & Assets | SR-EQ-001",
     "Late delivery unnoticed or faulty unit accepted silently", "Delayed clinical readiness & unrecorded warranty", "No delivery SLA tracking or GRN condition check",
     7, 4, 5, "Auto-Delayed PO flag + GRN condition check + On-Time Delivery KPI", 7, 1, 1, "On-time delivery >= 85%"),
    ("Chartered Accountant / GST Auditor", "Audit HSN/SAC tax breakup, exempt rules & refund credit notes", "VOC-07: Itemized Bills & GST",
     "Inspect GST policy register, tax invoices & GST summary export", "M19 Finance & GST | SR-GST-01",
     "Wrong GST rate applied or refund fails to reverse tax", "Statutory GST filing mismatch & tax penalty", "Hardcoded 0 tax or non-proportional refund",
     8, 3, 5, "Configurable gst_rules + CGST/SGST/IGST breakup + proportional credit notes", 8, 1, 1, "100% tax & credit-note reconciliation"),
]


def build_single_sheet_master():
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Stakeholder_Process_FMEA"
    ws.views.sheetView[0].showGridLines = True
    ws.views.sheetView[0].zoomScale = 80

    headers = [
        "No.",
        "Stakeholder",
        "Voice of Customer (VOC) — Requirement",
        "Business Process / Activity",
        "Clubbed HOQ Voice (Links to HOQ)",
        "Module & SRS ID",
        "Potential Failure Mode (FMEA)",
        "Potential Effect(s)",
        "Root Cause",
        "Initial S",
        "Initial O",
        "Initial D",
        "Initial RPN (S×O×D)",
        "Poka-Yoke / Mistake-Proofing Control",
        "Revised S'",
        "Revised O'",
        "Revised D'",
        "Revised RPN (S'×O'×D')",
        "% Risk Reduction",
        "TQM KPI / Success Measure",
    ]
    total_cols = len(headers)

    # Banner
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=total_cols)
    c1 = ws.cell(1, 1, "HOSPITAL MANAGEMENT SYSTEM (HMS) — UNIFIED STAKEHOLDER VOC, PROCESS, FMEA & POKA-YOKE SHEET")
    c1.font, c1.fill = FONT_TITLE, FILL_NAVY
    c1.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 30

    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=total_cols)
    c2 = ws.cell(2, 1, "Single-Worksheet TQM Traceability (BBAT104 Q07 — Ajay Bora, Roll No: 2410302008): Stakeholder VOC -> Business Process -> Clubbed HOQ Group -> FMEA (with RPN) -> Poka-Yoke -> KPI.")
    c2.font, c2.fill = FONT_SUBTITLE, FILL_MINT
    c2.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[2].height = 22

    # Header row (Row 4)
    ws.row_dimensions[4].height = 36
    for idx, h in enumerate(headers, 1):
        c = ws.cell(4, idx, h)
        c.font = FONT_HEADER
        c.fill = FILL_NAVY if 7 <= idx <= 13 else FILL_TEAL
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = GRID_BORDER

    for i, row in enumerate(ROWS, start=1):
        r = 4 + i
        (stk, voc, hoq_v, proc, mod_srs, fm, eff, rc, s0, o0, d0, poka, s1, o1, d1, kpi) = row
        rpn0 = f"=J{r}*K{r}*L{r}"
        rpn1 = f"=O{r}*P{r}*Q{r}"
        red = f"=IF(M{r}>0,(M{r}-R{r})/M{r},0)"
        vals = [i, stk, voc, proc, hoq_v, mod_srs, fm, eff, rc, s0, o0, d0, rpn0, poka, s1, o1, d1, rpn1, red, kpi]
        fill = FILL_ZEBRA if r % 2 == 1 else FILL_WHITE
        ws.row_dimensions[r].height = 44
        for c_i, val in enumerate(vals, 1):
            c = ws.cell(r, c_i, val)
            c.font = FONT_BOLD if c_i in (1, 2, 5, 13, 18, 19) else FONT_BODY
            c.fill = FILL_MINT if c_i in (13, 18, 19) else fill
            c.border = GRID_BORDER
            horiz = "center" if c_i in (1, 10, 11, 12, 13, 15, 16, 17, 18, 19) else "left"
            c.alignment = Alignment(horizontal=horiz, vertical="center", wrap_text=True)
            if c_i == 19:
                c.number_format = "0.0%"

    # Totals / Averages Summary Row
    last_r = 4 + len(ROWS)
    sum_r = last_r + 1
    ws.row_dimensions[sum_r].height = 28
    ws.merge_cells(start_row=sum_r, start_column=1, end_row=sum_r, end_column=9)
    sc = ws.cell(sum_r, 1, f"PORTFOLIO SUMMARY ({len(ROWS)} Stakeholder VOC Processes Clubbed into 12 HOQ Voices)")
    sc.font, sc.fill, sc.border = FONT_BOLD, FILL_MINT, GRID_BORDER
    sc.alignment = Alignment(horizontal="right", vertical="center")
    for c_i in range(10, total_cols + 1):
        c = ws.cell(sum_r, c_i)
        c.font, c.fill, c.border = FONT_BOLD, FILL_MINT, GRID_BORDER
        c.alignment = Alignment(horizontal="center", vertical="center")
    ws.cell(sum_r, 13, f"=AVERAGE(M5:M{last_r})").number_format = "0.0"
    ws.cell(sum_r, 18, f"=AVERAGE(R5:R{last_r})").number_format = "0.0"
    ws.cell(sum_r, 19, f"=IF(M{sum_r}>0,(M{sum_r}-R{sum_r})/M{sum_r},0)").number_format = "0.0%"
    ws.cell(sum_r, 14, "Avg Initial RPN -> Avg Revised RPN -> Overall % Drop")

    widths = [6, 22, 36, 34, 26, 24, 30, 28, 28, 8, 8, 8, 12, 38, 8, 8, 8, 12, 13, 28]
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "C5"
    ws.auto_filter.ref = f"A4:{get_column_letter(total_cols)}{last_r}"

    out = OUT_DIR / "TQM_HMS_Stakeholder_Process_FMEA.xlsx"
    try:
        wb.save(out)
    except PermissionError:
        out = OUT_DIR / "TQM_HMS_Stakeholder_Process_FMEA_v2.xlsx"
        wb.save(out)
    return out


# --- Standalone 1-sheet HOQ: WHATs = 12 Clubbed Voices, HOWs = HMS Software Modules / Technical Requirements ---
HOQ_HOWS = [
    ("MOD-1", "Patient Intake,\nUHID & Consent", "↑ Maximize", "0% dup UHIDs; 100% consent", "Receptionist / Admin"),
    ("MOD-2", "OPD Scheduling,\nCancel & Queue", "↑ Maximize", "OPD wait <= 30m; 0 double-book", "OPD Desk / Reception"),
    ("MOD-3", "Clinical EMR, ER,\nSafe Rx & Nursing", "↑ Maximize", "0% ADR; 100% MAR/ISBAR/PRN", "Doctor / Nurse / EMO"),
    ("MOD-4", "Diagnostic Lab,\nRad & Blood Bank", "↑ Maximize", "Lab TAT <= 240m; 0 unverified", "Lab Tech / Radiologist"),
    ("MOD-5", "IPD Admission, Beds,\nOT & Discharge", "↑ Maximize", "Bed TAT <= 60m; 100% sign-off", "Ward / ADT / OT / IPC"),
    ("MOD-6", "Billing, PM-JAY,\nDiscounts & GST", "↑ Maximize", "Billing TAT <= 30m; 100% match", "Cashier / TPA / Finance"),
    ("MOD-7", "Patient Portal,\nFollow-up & Comms", "↑ Maximize", "0% PII leaks; 24-48h alerts", "Patient / Comms Desk"),
    ("MOD-8", "Biomedical Assets,\nFormulary & Store", "◎ Target", "Overdue calib <= 5%; >=85% PO", "Biomedical / Pharmacist"),
    ("MOD-9", "HR Roster, Leave &\nLicence (Phase 2)", "↑ Maximize", "0% leave clash; 60/30/7d alerts", "HR / Hospital Admin"),
    ("MOD-10", "Quality, CAPA, KPIs,\nRBAC & IT Downtime", "↑ Maximize", "CAPA <= 10%; 0 downtime loss", "Quality / IT / SysAdmin"),
]

ROOF_CORR = {
    (0, 1): "++", (0, 2): "+", (0, 6): "+", (0, 9): "+",
    (1, 2): "++", (1, 8): "+", (1, 9): "+",
    (2, 3): "++", (2, 4): "++", (2, 6): "++", (2, 9): "+",
    (3, 5): "++", (4, 7): "+", (5, 9): "+", (7, 8): "++", (8, 9): "++",
}

HOQ_WHATS = [
    ("VOC-01", "Demographics & UHID (3 rows)", "Error-free demographics & zero duplicate UHIDs", 5, [9, 3, 3, 0, 1, 1, 3, 0, 0, 1], 5, 1, 2),
    ("VOC-02", "OPD Wait, Cancel & Slot Lock (4 rows)", "Short OPD wait, clean cancel/reschedule & zero double-booking", 5, [3, 9, 3, 0, 0, 1, 3, 0, 3, 0], 5, 1, 2),
    ("VOC-03", "Dept Routing & Zero-PII (3 rows)", "Clear department routing & zero-PII waiting board", 4, [1, 9, 1, 0, 0, 0, 1, 0, 1, 1], 5, 1, 1),
    ("VOC-04", "ER, Clinical Safety, MAR & PRN (12 rows)", "Zero ADR, ER triage, NEWS2, ISBAR handover, missing/PRN guard", 5, [3, 1, 9, 3, 3, 0, 1, 3, 0, 1], 5, 1, 2),
    ("VOC-05", "Lab Custody & Verify (6 rows)", "Traceable specimen custody, rejection & zero unpaid lab loss", 4, [1, 1, 3, 9, 1, 3, 1, 1, 0, 0], 5, 1, 2),
    ("VOC-06", "Admission, Beds, OT & Discharge (11 rows)", "ADT admission, bed lock, WHO OT, Isolation & Discharge sign-off", 5, [3, 1, 9, 1, 9, 3, 1, 1, 0, 0], 5, 1, 2),
    ("VOC-07", "Itemized Bills & GST (6 rows)", "Transparent itemized bills, advance/shift tally, GST & refunds", 5, [1, 1, 1, 3, 3, 9, 1, 0, 0, 1], 5, 2, 3),
    ("VOC-08", "Coverage & TPA Claims (3 rows)", "Valid coverage check, PM-JAY split & claim tracking", 4, [1, 0, 0, 3, 3, 9, 1, 0, 0, 0], 5, 1, 2),
    ("VOC-09", "Equipment & Calibration (4 rows)", "Commissioned, calibrated & traceable ward equipment", 4, [0, 0, 1, 1, 3, 0, 0, 9, 1, 0], 5, 1, 1),
    ("VOC-10", "Follow-up, Portal & Consent (9 rows)", "Follow-up continuity, referrals, portal, consent & patient alerts", 5, [3, 3, 3, 1, 1, 1, 9, 0, 0, 0], 5, 1, 2),
    ("VOC-11", "Licences & Zero-PII (7 rows)", "Active hospital licences & zero-PII oversight", 3, [1, 1, 0, 0, 1, 1, 0, 1, 9, 3], 5, 1, 2),
    ("VOC-12", "Live KPIs, CAPA & Downtime (6 rows)", "Phase-2 oversight: Live KPIs, CAPA, RBAC & IT downtime recovery", 3, [1, 1, 1, 1, 1, 1, 1, 1, 3, 9], 5, 1, 1),
]


def build_hoq_sheet():
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "House of Quality (HOQ)"
    ws.views.sheetView[0].showGridLines = True
    ws.views.sheetView[0].zoomScale = 75

    total_cols = 3 + len(HOQ_HOWS) + 4
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=total_cols)
    c1 = ws.cell(1, 1, "HOSPITAL MANAGEMENT SYSTEM (HMS) — HOUSE OF QUALITY (QFD)")
    c1.font, c1.fill = FONT_TITLE, FILL_NAVY
    c1.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 28

    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=total_cols)
    c2 = ws.cell(2, 1, f"12 Clubbed Hospital Voice Groups (VOC-01..VOC-12, rolled up from all {len(ROWS)} detailed processes in TQM_HMS_Stakeholder_Process_FMEA.xlsx) x 10 TQM Process Controls (HOWs).")
    c2.font, c2.fill = FONT_SUBTITLE, FILL_MINT
    c2.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[2].height = 22

    ws.merge_cells("A4:C4")
    ws.cell(4, 1, "ROOM 4: ROOF CORRELATION MATRIX (++ Strong | + Positive | ■ Self)").font = FONT_BOLD
    ws.row_dimensions[4].height = 19
    ws.merge_cells("A5:C5")
    ws.cell(5, 1, "Optimization Direction ->").font = FONT_SUBTITLE
    ws.row_dimensions[5].height = 18

    for idx, (hid, hname, hdir, _, _) in enumerate(HOQ_HOWS):
        c = ws.cell(5, 4 + idx, hdir)
        c.font, c.fill, c.border = FONT_BOLD, FILL_MINT, GRID_BORDER
        c.alignment = Alignment(horizontal="center", vertical="center")

    for r_i, (hid, hname, _, _, _) in enumerate(HOQ_HOWS):
        row = 6 + r_i
        ws.row_dimensions[row].height = 18
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=3)
        lbl = ws.cell(row, 1, f"{hid}: {hname.replace(chr(10), ' ')}")
        lbl.font = Font(name="Calibri", size=8.5, bold=True, color=NAVY)
        lbl.alignment = Alignment(horizontal="right", vertical="center")
        for c_i in range(len(HOQ_HOWS)):
            c = ws.cell(row, 4 + c_i)
            c.border = GRID_BORDER
            c.alignment = Alignment(horizontal="center", vertical="center")
            if r_i == c_i:
                c.value, c.fill, c.font = "■", FILL_NAVY, Font(name="Calibri", size=8, bold=True, color=WHITE)
            elif c_i > r_i:
                sym = ROOF_CORR.get((r_i, c_i), "")
                c.value = sym
                if sym == "++":
                    c.fill, c.font = PatternFill("solid", fgColor=GREEN_BG), Font(name="Calibri", size=8.5, bold=True, color=GREEN_FG)
                elif sym == "+":
                    c.fill, c.font = FILL_MINT, Font(name="Calibri", size=8.5, bold=True, color=NAVY)

    hdr_row = 17
    headers = ["VOC #", "Clubbed Hospital Voice of Customer (WHATs)", "Wt"] + [f"{h[0]}\n{h[1]}" for h in HOQ_HOWS] + ["HMS\nTQM", "Paper\nReg.", "Legacy\nBill", "Impr.\nRatio"]
    ws.row_dimensions[hdr_row].height = 72
    for idx, h in enumerate(headers, 1):
        c = ws.cell(hdr_row, idx, h)
        c.font, c.fill, c.border = FONT_HEADER, FILL_TEAL, GRID_BORDER
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    start_what = hdr_row + 1
    us_c, pap_c, leg_c = get_column_letter(4 + len(HOQ_HOWS)), get_column_letter(5 + len(HOQ_HOWS)), get_column_letter(6 + len(HOQ_HOWS))
    for idx, wrow in enumerate(HOQ_WHATS):
        r = start_what + idx
        wid, grp, wtxt, wt, rels, us, paper, legacy = wrow
        ws.row_dimensions[r].height = 28
        vals = [wid, f"[{grp}] {wtxt}", wt] + rels + [us, paper, legacy, f"={us_c}{r}/MAX({pap_c}{r},{leg_c}{r})"]
        fill = FILL_ZEBRA if r % 2 == 1 else FILL_WHITE
        for c_i, val in enumerate(vals, 1):
            c = ws.cell(r, c_i, val)
            c.font = FONT_BOLD if c_i in (1, 3, 4 + len(HOQ_HOWS)) else FONT_BODY
            c.fill, c.border = fill, GRID_BORDER
            c.alignment = Alignment(horizontal="left" if c_i == 2 else "center", vertical="center", wrap_text=True)
            if 4 <= c_i < 4 + len(HOQ_HOWS):
                if val == 9:
                    c.fill, c.font = PatternFill("solid", fgColor=GREEN_BG), Font(name="Calibri", size=10, bold=True, color=GREEN_FG)
                elif val == 3:
                    c.fill, c.font = FILL_MINT, Font(name="Calibri", size=10, bold=True, color=NAVY)
                elif val == 1:
                    c.fill, c.font = PatternFill("solid", fgColor=AMBER_BG), Font(name="Calibri", size=9.5, color=AMBER_FG)
                elif val == 0:
                    c.value = ""
            if c_i == total_cols:
                c.number_format = "0.0\"x\""

    end_what = start_what + len(HOQ_WHATS) - 1
    r_sec = end_what + 2
    ws.merge_cells(start_row=r_sec, start_column=1, end_row=r_sec, end_column=total_cols)
    sc = ws.cell(r_sec, 1, "ROOM 5: TQM PROCESS PRIORITIES, BENCHMARKS & OWNERS (FORMULA-DRIVEN)")
    sc.font, sc.fill = FONT_HEADER, FILL_NAVY
    ws.row_dimensions[r_sec].height = 24

    r_imp, r_pct, r_rnk, r_tgt, r_own = r_sec + 1, r_sec + 2, r_sec + 3, r_sec + 4, r_sec + 5
    f_col, l_col = get_column_letter(4), get_column_letter(3 + len(HOQ_HOWS))
    for r_no, lbl in [(r_imp, "Absolute Score (SUMPRODUCT)"), (r_pct, "Relative Priority (%)"), (r_rnk, "Priority Rank (1 = Top)"), (r_tgt, "Target Benchmark"), (r_own, "Process Owner")]:
        ws.row_dimensions[r_no].height = 30 if r_no in (r_tgt, r_own) else 22
        ws.merge_cells(start_row=r_no, start_column=1, end_row=r_no, end_column=3)
        c = ws.cell(r_no, 1, lbl)
        c.font, c.fill, c.border = FONT_BOLD, (FILL_MINT if r_no in (r_imp, r_rnk) else FILL_ZEBRA), GRID_BORDER
        c.alignment = Alignment(horizontal="right", vertical="center")

    for i, (hid, hname, hdir, bench, owner) in enumerate(HOQ_HOWS):
        col = 4 + i
        cl = get_column_letter(col)
        c1 = ws.cell(r_imp, col, f"=SUMPRODUCT($C${start_what}:$C${end_what},{cl}${start_what}:{cl}${end_what})")
        c1.font, c1.fill, c1.border = FONT_BOLD, FILL_MINT, GRID_BORDER
        c1.alignment = Alignment(horizontal="center", vertical="center")
        c2 = ws.cell(r_pct, col, f"={cl}{r_imp}/SUM(${f_col}${r_imp}:${l_col}${r_imp})")
        c2.font, c2.border, c2.number_format = FONT_BODY, GRID_BORDER, "0.0%"
        c2.alignment = Alignment(horizontal="center", vertical="center")
        c3 = ws.cell(r_rnk, col, f"=RANK({cl}{r_imp},${f_col}${r_imp}:${l_col}${r_imp})")
        c3.font, c3.fill, c3.border = FONT_BOLD, FILL_MINT, GRID_BORDER
        c3.alignment = Alignment(horizontal="center", vertical="center")
        for r_no, txt in [(r_tgt, bench), (r_own, owner)]:
            c = ws.cell(r_no, col, txt)
            c.font, c.border = Font(name="Calibri", size=9, color="1E293B"), GRID_BORDER
            c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    for i, w in enumerate([9, 48, 6] + [16] * len(HOQ_HOWS) + [8, 8, 8, 9], 1):
        ws.column_dimensions[get_column_letter(i)].width = w

    ch = BarChart()
    ch.type = "col"
    ch.title = "HOQ Priority Ranking: TQM Process Controls (SUMPRODUCT Importance)"
    ch.y_axis.title = "Weighted Score"
    ch.add_data(Reference(ws, min_col=4, max_col=3 + len(HOQ_HOWS), min_row=r_imp, max_row=r_imp), from_rows=True, titles_from_data=False)
    ch.set_categories(Reference(ws, min_col=4, max_col=3 + len(HOQ_HOWS), min_row=hdr_row, max_row=hdr_row))
    ch.legend = None
    ch.width = 24
    ch.height = 10
    ws.add_chart(ch, f"A{r_own + 2}")

    out = OUT_DIR / "TQM_HMS_House_of_Quality_HOQ.xlsx"
    try:
        wb.save(out)
    except PermissionError:
        out = OUT_DIR / "TQM_HMS_House_of_Quality_HOQ_v2.xlsx"
        wb.save(out)
    return out


if __name__ == "__main__":
    p1 = build_single_sheet_master()
    p2 = build_hoq_sheet()
    print(f"GENERATED: {p1} ({p1.stat().st_size} bytes), rows={len(ROWS)}")
    print(f"GENERATED: {p2} ({p2.stat().st_size} bytes)")
