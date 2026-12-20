"""
Build the 4 process-oriented TQM deliverables for the Hospital Management System (HMS):
1. TQM/deliverables/TQM_HMS_Stakeholder_Analysis.xlsx
2. TQM/deliverables/TQM_HMS_FMEA_Analysis.xlsx
3. TQM/deliverables/TQM_HMS_House_of_Quality_HOQ.xlsx
4. TQM/deliverables/TQM_HMS_Project_Report_AjayBora.docx

Strictly process-oriented (hospital operations, registers, mistake-proofing gates,
service SLAs, and TQM methodologies) rather than technology-oriented.
"""

from pathlib import Path
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from openpyxl.chart import BarChart, Reference
from openpyxl.drawing.image import Image as XLImage
import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from pptx import Presentation
from pptx.util import Inches as PInches, Pt as PPt
from pptx.dml.color import RGBColor as PRGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR, MSO_AUTO_SIZE
from pptx.enum.shapes import MSO_SHAPE

OUT_DIR = Path("TQM/deliverables")
OUT_DIR.mkdir(parents=True, exist_ok=True)

# Shared TQM Palette (Navy + Teal + Mint)
NAVY = "0A2540"
TEAL = "00A389"
MINT = "E6F6F3"
LIGHT_GRAY = "F4F6F9"
WHITE = "FFFFFF"
BORDER_HEX = "CBD5E1"
RED_BG = "FEE2E2"
RED_FG = "991B1B"
AMBER_BG = "FEF3C7"
AMBER_FG = "92400E"
GREEN_BG = "DCFCE7"
GREEN_FG = "166534"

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


def style_banner(ws, max_col: int, title: str, subtitle: str):
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max_col)
    c1 = ws.cell(1, 1, title)
    c1.font = FONT_TITLE
    c1.fill = FILL_NAVY
    c1.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 30

    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=max_col)
    c2 = ws.cell(2, 1, subtitle)
    c2.font = FONT_SUBTITLE
    c2.fill = FILL_MINT
    c2.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[2].height = 22


def style_table_header(ws, row: int, headers: list[str], fill=FILL_TEAL):
    ws.row_dimensions[row].height = 28
    for idx, text in enumerate(headers, 1):
        cell = ws.cell(row, idx, text)
        cell.font = FONT_HEADER
        cell.fill = fill
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = GRID_BORDER


# ==============================================================================
# 1. STAKEHOLDER ANALYSIS & PROCESS TRACEABILITY WORKBOOK
# ==============================================================================

# All 34 internal HMS roles + 5 external/regulatory stakeholders = 39 total
STAKEHOLDERS = [
    # (ID, Name, Category, Operational Role, Power 1-5, Interest 1-5, Needs, Req IDs, Touchpoint, Poka-Yoke)
    ("STK-01", "Patient", "External — Care Recipient", "OPD/IPD Care & Portal User", 3, 5,
     "Short OPD wait time, error-free registration, transparent itemized billing, safe medicines, and instant access to own reports",
     "SR-PAT-001..003, SR-APT-001, SR-BIL-001", "Reception Desk, OPD Queue Display & Patient Portal",
     "Unique permanent UHID + duplicate check + itemized payer split + portal-only self-scope"),
    ("STK-02", "Receptionist", "Internal — Front Office", "Patient Intake & Appointment Coordinator", 3, 5,
     "Fast patient search before new UHID creation, conflict-free doctor slot booking, and clear follow-up due list",
     "SR-PAT-001..004, SR-APT-001..003", "Patient Registration, Appointment Booking & Follow-ups Desk",
     "Mandatory phone mask (+91-XXXXX-XXXXX) + duplicate alert + approved leave slot block"),
    ("STK-03", "OPD Desk Attendant", "Internal — Front Office", "Department Queue & Token Controller", 3, 5,
     "Department-scoped arrival check-in, sequential <DEPT>-NNN token slip printing, and live waiting room call-next control",
     "SR-OPD-001..003, SR-RBAC-01", "Department OPD Token Desk & Public Waiting Board",
     "Strict department scoping + zero-PII public waiting screen + sequential token lock"),
    ("STK-04", "Doctor", "Internal — Clinical Care", "Attending Physician / Specialist", 5, 5,
     "Complete longitudinal patient history, vitals/NEWS2 alerts, structured multi-diagnosis, safe prescribing, and lab order tracking",
     "SR-CLN-001..005, SR-TRG-002", "Doctor Consultation Desk, Patient 360 Timeline & Prescribing Pad",
     "Allergy, drug-interaction, duplicate-therapy & max-dose hard stops + mandatory override reason"),
    ("STK-05", "Telemedicine Doctor", "Internal — Clinical Care", "Remote Video Consultation Physician", 4, 4,
     "Remote appointment queue, longitudinal chart review, digital e-prescription safety checks, and structured follow-up scheduling",
     "SR-CLN-001..004, SR-TEL-001", "Telemedicine Consultation Desk & Digital Prescription Slip",
     "Same clinical prescribing safety guards + simulated video session label + department scope"),
    ("STK-06", "Nurse", "Internal — Inpatient & OPD Care", "Bedside Nursing & Medication Administration", 4, 5,
     "Clear vitals recording, Medication Administration Record (MAR) schedule, shift handover notes, and ward equipment checkout",
     "SR-NUR-001..003, SR-EQ-003", "Nursing Station, Vitals Chart, MAR & Equipment Desk",
     "Physiological vitals bounds + auto NEWS2 escalation + single-open-issue equipment lock"),
    ("STK-07", "Ward Manager", "Internal — Inpatient Operations", "Ward Capacity & Bed Allocation Lead", 4, 5,
     "Real-time bed state board, conflict-free admission allocation, isolation bed protection, and ward equipment return oversight",
     "SR-BED-001..003, SR-WF-02", "Ward Bed Board Matrix, Admissions & Equipment Return Monitor",
     "Single-active-admission bed lock + isolation bed block + bed turnaround timestamps"),
    ("STK-08", "OT Manager", "Internal — Surgical Operations", "Operation Theatre Scheduling & Safety Lead", 4, 4,
     "Theatre suite scheduling, pre-op clearance, WHO Surgical Safety Checklist sign-off, and OT equipment checkout",
     "SR-OT-001, SR-EQ-003", "Operation Theatre Schedule & WHO Safety Checklist",
     "Mandatory WHO Pre-Op Time-Out verification before theatre progression"),
    ("STK-09", "Lab Technician", "Internal — Diagnostics", "Laboratory Specimen & Result Controller", 3, 5,
     "Clear billing-authorized test queue, formal specimen receipt (Accepted), turnaround tracking, and verification-gated release",
     "SR-LAB-001..005, SR-WF-01", "Laboratory Worklist, Specimen Receipt & Result Entry Desk",
     "Unpaid-order block (SR-LAB-05) + Accepted custody log + pathologist verification gate"),
    ("STK-10", "Radiologist", "Internal — Diagnostics", "Diagnostic Imaging & Findings Specialist", 4, 4,
     "Imaging order queue, structured radiology findings reporting, and 15-minute critical finding escalation",
     "SR-RAD-001, SR-CLN-004", "Radiology Worklist & Findings Report Desk",
     "Billing authorization gate + automated 15m critical-finding safety alert"),
    ("STK-11", "Blood Bank Technician", "Internal — Diagnostics", "Donor, Component & Crossmatch Controller", 4, 4,
     "Traceable donor registry, ABO/Rh grouping, crossmatch verification, and safe blood unit issue tracking",
     "SR-BB-001", "Blood Bank Donor, Inventory & Unit Issue Desk",
     "Mandatory crossmatch & blood-group verification before unit issue"),
    ("STK-12", "Cashier", "Internal — Revenue Cycle", "Billing, Receipts & Payment Desk", 3, 5,
     "Accurate itemized invoice generation, instant insurer/patient split preview, partial payments, and sequential receipt printing",
     "SR-BIL-001..004, SR-INS-001", "Billing Counter, Live Coverage Preview & Receipt Print",
     "Atomic itemized total reconciliation + role discount ceiling + idempotent payment ledger"),
    ("STK-13", "Insurance/TPA Desk", "Internal — Revenue Cycle", "Coverage Verification & Claims Coordinator", 4, 5,
     "Unverified coverage queue, pre-auth tracking, mandatory claim document checklist, and settlement/UTR reconciliation",
     "SR-COV-001, SR-INS-001..003", "Insurance Coverage Verification Queue & Claims Desk",
     "Expired/unverified cashless block + mandatory document checklist before claim submission"),
    ("STK-14", "Finance Admin", "Internal — Financial Governance", "Tariff, Discount, GST & Receivable Controller", 5, 4,
     "Service tariff governance, discount rule thresholds, GST policy configuration, four-eyes waiver approval, and ageing reports",
     "SR-BIL-003, SR-GST-001, SR-SOD-001", "Tariffs, Discount Rules, GST Policy & Receivables Reports",
     "Four-eyes Separation of Duties (SoD) approval queue + proportional tax credit notes"),
    ("STK-15", "Quality Manager", "Internal — Quality & Governance", "TQM, SPC, CAPA & NABH Audit Lead", 4, 5,
     "Live timestamp KPIs, operational vs audit Pareto/SPC charts, incident/CAPA SLA tracking, and TQM quality goals dashboard",
     "SR-QI-001..005, SR-KPI-001..003", "Quality Command Centre, Checksheets, CAPA & Quality Goals",
     "Auto-CAPA (48h SLA) on low patient ratings + live timestamp KPI derivation"),
    ("STK-16", "Hospital Manager", "Internal — Executive Leadership", "Hospital Operations & Capacity Director", 5, 5,
     "Real-time command centre across OPD waits, lab TAT, bed occupancy, critical equipment outages, and overdue CAPAs",
     "SR-KPI-001..003, SR-ROM-001", "Executive Operations Dashboard & KPI Command Centre",
     "Live threshold breach alerts + four-eyes approval oversight without clinical tampering"),
    ("STK-17", "Hospital Administrator", "Internal — Administration", "Institutional Master, Licence & Policy Lead", 5, 4,
     "Department/ward setup, statutory hospital licence renewal tracking, quality goal ownership, and discount policy toggle",
     "SR-ADM-001..004", "Hospital Profile, Statutory Licences & Quality Goals Console",
     "60/30/7-day licence expiry alerts + mandatory inspection pack register"),
    ("STK-18", "Hospital Owner", "Internal — Executive Governance", "Board-Level Non-PII Performance Oversight", 5, 3,
     "Aggregate financial, operational, and licence compliance visibility with zero exposure of individual patient PII",
     "SR-SEC-005, SR-ROM-002", "Executive Summary Dashboard (Redacted Zero-PII)",
     "Server-enforced zero-PII redaction on executive summary views"),
    ("STK-19", "System Administrator", "Internal — Governance & Controls", "User Accounts, RBAC & Backup Custodian", 5, 4,
     "Unique user provisioning, role assignment, tamper-evident audit trail review, and verified backup/restore drills",
     "SR-SEC-001..007", "User Management, Audit Trail & Backup Verification Console",
     "Deny-by-default 34-role RBAC + SHA-256 audit chain + clinical record edit lockout"),
    ("STK-20", "Compliance Officer", "Internal — Regulatory & Legal", "Statutory Licences, Audit & Privacy Oversight", 4, 4,
     "Monitoring of statutory hospital licences, equipment calibration compliance, audit trails, and break-glass access reviews",
     "SR-ADM-004, SR-SEC-004", "Licences & Compliance Register, Audit Log & Equipment View",
     "Automated expiry notifications + immutable break-glass access justification log"),
    ("STK-21", "HR Admin", "Internal — People & Workforce", "Staff Directory, Shift Rosters & Leave Governance", 4, 4,
     "Staff onboarding, shift roster planning, nurse ward assignments, and leave approval linked to doctor appointment slots",
     "SR-HR-001, SR-WF-03", "Staff Directory, Shift Roster & Leave Approval Desk",
     "Approved doctor leave automatically blocks new slots and alerts existing appointments"),
    ("STK-22", "Biomedical Engineer", "Internal — Support & Assets", "Medical Equipment Lifecycle & Calibration Lead", 3, 5,
     "Equipment receiving (GRN), commissioning acceptance, preventive calibration schedule, breakdown tickets, and movement history",
     "SR-EQ-001..004, SR-SUP-001", "Equipment Register, Incoming GRN, Commissioning & Calibration Log",
     "Commissioning gate before use + calibration-due issue block + damaged-return auto-ticket"),
    ("STK-23", "Store/Inventory Manager", "Internal — Supply Chain", "Equipment POs & General Store Requisitions", 3, 4,
     "Equipment purchase order tracking, delayed-delivery flagging, GRN intake, and ward consumable requisition fulfillment",
     "SR-EQ-001, SR-INV-001", "Incoming Equipment POs, GRN Intake & Central Store Desk",
     "Auto-Delayed flag past expected delivery + unit-level asset tag generation at GRN"),
    ("STK-24", "Infection Control Nurse", "Internal — Quality & IPC", "HAI Surveillance & Isolation Bed Control", 4, 4,
     "Healthcare-Associated Infection (CAUTI/CLABSI/VAP/SSI) tracking and immediate Isolation room status locking",
     "SR-WF-02, SR-HIC-001", "Infection Control Surveillance & Bed Isolation Control",
     "Isolation bed state blocks routine patient admission until cleared"),
    ("STK-25", "Housekeeping Supervisor", "Internal — Support Services", "Bed Sanitization & Biohazard Waste Control", 2, 4,
     "Prompt bed cleaning queues after discharge, biohazard waste compliance, and bed-ready timestamp confirmation",
     "SR-BED-003, SR-SUP-002", "Housekeeping Cleaning Queue & Bed Ready Confirmation",
     "Discharge-to-ready turnaround timestamps feed live Bed Turnaround KPI"),
    ("STK-26", "CSSD Technician", "Internal — Support Services", "Sterile Supply & Autoclave Cycle Control", 3, 4,
     "Autoclave cycle logging, Bowie-Dick/chemical indicator verification, and sterile pack release to OT and wards",
     "SR-SUP-003", "CSSD Sterilization Cycle & Pack Release Register",
     "Indicator pass confirmation required prior to sterile pack release"),
    ("STK-27", "Dietitian", "Internal — Clinical Support", "Therapeutic Nutrition & Meal Delivery", 2, 3,
     "Patient nutritional screening, therapeutic diet orders (diabetic/renal/NPO), and ward meal delivery acknowledgement",
     "SR-SUP-002", "Diet & Nutrition Orders Desk",
     "Structured diet categories + delivery acknowledgement timestamp"),
    ("STK-28", "Physiotherapist", "Internal — Clinical Support", "Rehabilitation & Mobility Therapy", 2, 3,
     "Rehabilitation session scheduling, functional mobility progress notes, and therapy completion tracking",
     "SR-SPC-001", "Physiotherapy Session Log",
     "Role-scoped therapy notes without medication prescribing rights"),
    ("STK-29", "MRD Officer", "Internal — Clinical Support", "Medical Records Archiving & ICD-10 Coding", 3, 4,
     "Physical file indexing, ICD-10 diagnosis coding alignment, medical/fitness certificates, and MLC statutory register",
     "SR-MRD-001", "Medical Records Department, Certificates & MLC Register",
     "Read-only clinical indexing without altering doctor prescriptions"),
    ("STK-30", "Ambulance Dispatcher", "Internal — Emergency Logistics", "Fleet Dispatch & Pre-Hospital Triage", 2, 4,
     "Ambulance vehicle readiness, emergency trip dispatch logging, and driver/paramedic assignment tracking",
     "SR-SUP-003", "Ambulance Dispatch Log",
     "Trip status log with simulated telemetry clearly labelled"),
    ("STK-31", "Security Officer", "Internal — Campus Safety", "Gate Pass, Visitor & Incident Control", 2, 3,
     "Campus visitor badge issuance, vehicle entry log, and security incident reporting with zero clinical data access",
     "SR-SUP-003, SR-SEC-003", "Campus Security Gate & Incident Log",
     "Zero access to patient clinical charts, lab reports, or billing ledgers"),
    ("STK-32", "Mortuary Attendant", "Internal — Support Services", "Decedent Custody & Statutory Release", 2, 3,
     "Cold-chamber cabinet assignment, forensic/MLC documentation check, and verified next-of-kin body release",
     "SR-SUP-003", "Mortuary Custody & Release Register",
     "Mandatory next-of-kin verification & statutory clearance before release"),
    ("STK-33", "Demo Evaluator", "Internal — Academic / Review", "Guided TQM & Workflow Reviewer", 3, 4,
     "Quick role-switching across the hospital journey to inspect TQM controls, KPIs, and role boundaries",
     "SR-REV-001", "Demo Login Switcher & System Coverage About Page",
     "100% synthetic data policy + clear Simulated feature badges"),
    ("STK-34", "Vendor Support", "Internal — Maintenance Support", "Controlled Non-Clinical Support Access", 2, 2,
     "Diagnostic review of operational configuration and non-PII health checks without patient chart access",
     "SR-SEC-003", "System Health & Configuration View",
     "Strict clinical & financial mutation lockout"),
    ("STK-35", "NABH Accreditation Assessor", "External — Quality Regulator", "Hospital Quality & Patient Safety Auditor", 5, 3,
     "Verifiable evidence of AAC, COP, MOM, PRE, HIC, PSQ, FMS, HRM, and IMS controls, CAPA closures, and SPC trends",
     "SR-QI-001..005, SR-ADM-004", "Quality Goals, Licences Inspection Pack, FMEA & Audit Trail",
     "Printable A4 Inspection Pack + immutable audit trail + live timestamp KPIs"),
    ("STK-36", "ABDM / Digital Health Auditor", "External — Interoperability Standard", "ABHA & Consent-Ready Identifier Reviewer", 4, 3,
     "Clean separation between internal permanent UHID and national ABHA ID without using Aadhaar as primary key",
     "SR-PAT-001, SR-INT-001", "Patient Identifier Registry & Interoperability Roadmap",
     "14-digit ABHA validation + masked government IDs + UHID primary key"),
    ("STK-37", "PM-JAY / Insurer Verifier", "External — Payer & Scheme", "Cashless Eligibility & Claim Settlement Partner", 4, 4,
     "Accurate package rules, pre-auth compliance, mandatory claim document packs, and UTR settlement reconciliation",
     "SR-INS-001..003, SR-COV-001", "Claims Submission Pack & Receivable Reconciliation Report",
     "Scheme annual-limit lock + pre-auth gate + claim document completeness check"),
    ("STK-38", "Medical Equipment Supplier", "External — Vendor", "PO Fulfillment & Calibration Service Partner", 2, 3,
     "Clear purchase orders, expected delivery dates, GRN condition acknowledgement, and AMC/calibration service logs",
     "SR-EQ-001..002", "Purchase Order, GRN Challan & Maintenance History",
     "On-time delivery KPI tracking + automatic Delayed PO flagging"),
    ("STK-39", "Chartered Accountant / GST Auditor", "External — Statutory Tax", "Tax Compliance & Credit-Note Reviewer", 4, 2,
     "Accurate HSN/SAC mapping, exempt vs taxable tariff rules, CGST/SGST/IGST invoice breakup, and proportional refund credit notes",
     "SR-GST-001", "GST Policy Register, Tax Invoices & GST Summary Export",
     "Accountant-review note on default-exempt GST rules + sequential tax invoices"),
]

TRACE_ROWS = [
    ("TR-01", "Patient / Receptionist", "Prevent duplicate patient registrations and split medical charts", "SR-PAT-002", "Patient Registration & UHID", "Patient Master & Identifier Register", "Server-side duplicate check (name+DOB or phone) + masked phone/ABHA formatters", "Zero duplicate UHIDs in post-Q07 verification"),
    ("TR-02", "Patient / Receptionist", "Eliminate double-booked doctor time slots and clinic crowding", "SR-APT-001", "OPD Scheduling & Slot Engine", "Doctor Schedule & Appointment Register", "Derived slot availability + single-booking lock + approved doctor-leave block", "Concurrent double-booking prevented (100% conflict rejection)"),
    ("TR-03", "OPD Desk Attendant", "Route patients to the right department room without waiting-area confusion", "SR-OPD-001", "Department OPD Token Desk", "OPD Queue & Department Desk Register", "Department-scoped queue + sequential <DEPT>-NNN slip + zero-PII public board", "Clear room/floor routing & measurable OPD wait time"),
    ("TR-04", "Doctor", "Catch drug allergies, interactions, and duplicate therapy before prescribing", "SR-CLN-002", "Clinical Consultation & Prescribing", "Encounter, Diagnosis & Prescription Register", "Allergy, DDI, duplicate-therapy & max-dose hard stops requiring documented override", "Zero unflagged adverse prescribing conflicts"),
    ("TR-05", "Nurse / Doctor", "Detect acute patient deterioration early from recorded vitals", "SR-TRG-002", "Triage & Nursing Vitals Station", "Vitals & Safety Escalation Register", "Physiological range bounds + automated NEWS2 scoring & 15m/30m SLA escalation", "Immediate Code Red / NEWS2 alerting on abnormal vitals"),
    ("TR-06", "Lab Technician / Cashier", "Prevent unpaid diagnostic tests and premature unverified report release", "SR-LAB-005", "Diagnostic Laboratory Workflow", "Lab Order, Payment & Custody Register", "Billing gate before collection + Accepted bench receipt + verification gate before release", "Zero unpaid reagent loss & zero unverified releases"),
    ("TR-07", "Ward Manager / Infection Control Nurse", "Prevent double bed allocation and accidental admission into isolation beds", "SR-BED-002", "Inpatient Ward & Bed Management", "Room, Bed & Admission History Register", "Single-active-admission bed lock + Isolation bed allocation block + turnaround timestamps", "Zero concurrent double bed allocations"),
    ("TR-08", "Cashier / Insurance Desk / Finance Admin", "Ensure accurate insurance splits, governed discounts, and GST compliance", "SR-INS-001", "Billing, Coverage & Claims Desk", "Bill Items, Payments, Coverage & Claims Ledger", "Expired/unverified cashless block + role discount caps + four-eyes SoD + claim doc checklist", "100% itemized & payer-split reconciliation"),
    ("TR-09", "Biomedical Engineer / Nurse", "Prevent use of uncommissioned, overdue-calibration, or damaged equipment", "SR-EQ-002", "Biomedical Equipment Lifecycle", "Equipment Register, GRN & Movement Log", "Commissioning gate + calibration-due issue block + single open issue + damaged-return auto-ticket", "Full asset custody & calibration compliance"),
    ("TR-10", "Hospital Administrator / Quality Manager", "Track statutory licences, live KPIs, and CAPA closures for NABH readiness", "SR-QI-004", "Quality Goals, Licences & CAPA", "Quality Goals, Licences & CAPA Register", "60/30/7-day licence expiry alerts + auto-CAPA (48h SLA) + live timestamp KPIs", "Continuous audit readiness & >90% FMEA RPN reduction"),
    ("TR-11", "Telemedicine Doctor / Patient", "Conduct remote video consultations with full clinical safety checks", "SR-TEL-001", "Telemedicine Consultation Desk", "Appointment, Encounter & Prescription Register", "Same allergy/DDI/max-dose safety guards + simulated video session badge", "Safe remote prescribing & follow-up continuity"),
    ("TR-12", "Radiologist / Doctor", "Escalate critical imaging findings within 15 minutes", "SR-RAD-001", "Radiology Worklist & Reporting", "Radiology Order & Safety Alert Register", "Billing authorization gate + 15m critical-finding escalation alert", "Zero missed critical radiology panic values"),
    ("TR-13", "Blood Bank Technician", "Ensure ABO/Rh compatibility before blood component issue", "SR-BB-001", "Blood Bank Crossmatch Desk", "Donor, Component & Crossmatch Register", "Mandatory crossmatch & blood-group verification lock before unit issue", "Zero incompatible blood unit releases"),
    ("TR-14", "OT Manager / Nurse", "Enforce WHO Surgical Safety Checklist before theatre procedure", "SR-OT-001", "Operation Theatre Scheduling", "OT Schedule & WHO Safety Checklist Register", "Mandatory Pre-Op Time-Out verification sign-off before theatre progression", "100% surgical safety checklist compliance"),
    ("TR-15", "HR Admin / Doctor", "Prevent patient bookings during doctor's approved leave", "SR-HR-001", "Staff Roster & Leave Governance", "Staff Leave & Doctor Schedule Register", "Approved leave automatically hides open slots & alerts overlapping bookings", "Zero clinic disruptions from uncoordinated leave"),
    ("TR-16", "Housekeeping Supervisor", "Track room cleaning and measure bed turnaround time live", "SR-BED-003", "Housekeeping & Bed Sanitization", "Room Status & Cleaning Turnaround Register", "Vacated-to-ready timestamps logged on every cleaning completion", "Bed turnaround time measured live (<= 60m target)"),
    ("TR-17", "CSSD Technician / OT", "Release sterile instrument packs only after indicator pass", "SR-SUP-003", "CSSD Sterilization Desk", "Autoclave Cycle & Pack Release Register", "Bowie-Dick & Class 5/6 indicator pass verification before pack release", "100% verified sterile pack traceability"),
    ("TR-18", "Store/Inventory Manager", "Flag delayed equipment deliveries and fulfill ward requisitions", "SR-EQ-001", "Incoming Equipment PO & Stores", "Equipment PO, GRN & Ward Requisition Register", "Automatic Delayed PO flag past expected date + asset-tag generation at GRN", "Live supplier on-time delivery % KPI"),
    ("TR-19", "MRD Officer / Compliance Officer", "Preserve ICD-10 coding, certificates & statutory MLC records", "SR-MRD-001", "Medical Records & MLC Desk", "MRD Archive, Certificates & MLC Register", "Read-only clinical indexing + break-glass access justification log", "Complete statutory archive without clinical tampering"),
    ("TR-20", "Hospital Owner / NABH Assessor", "Review hospital performance & compliance without patient PII leakage", "SR-SEC-005", "Executive & Inspection Summary", "Quality Goals, Licences & Audit Trail Register", "Server-enforced zero-PII redaction + printable A4 Inspection Pack", "Board-level & accreditation visibility with 0 PII exposure"),
]


def build_stakeholder_workbook():
    wb = openpyxl.Workbook()

    # Sheet 1: Stakeholder Register
    ws1 = wb.active
    ws1.title = "Stakeholder Register"
    style_banner(
        ws1, 14,
        "HMS TQM — COMPREHENSIVE STAKEHOLDER REGISTER (ALL 39 HOSPITAL ECOSYSTEM ROLES)",
        "Process-oriented Power-Interest matrix covering all 34 internal HMS roles and 5 external regulatory/partner stakeholders."
    )
    headers1 = [
        "Stakeholder ID", "Stakeholder Name", "Ecosystem Category", "Operational Role",
        "Power (1-5)", "Interest (1-5)", "Governance Strategy (Formula)", "Priority Tier (Formula)",
        "Why Needed & Primary Process Requirements", "Information Required (Inputs)", "Linked Req. IDs",
        "Hospital Process Touchpoints", "Mistake-Proofing (Poka-Yoke) Control", "Success Measure & KPI"
    ]
    style_table_header(ws1, 4, headers1)

    for idx, s in enumerate(STAKEHOLDERS, start=5):
        sid, name, cat, role, pwr, itr, need, reqs, touch, poka = s
        strat_f = f'=IF(AND(E{idx}>=4,F{idx}>=4),"Manage Closely",IF(AND(E{idx}>=4,F{idx}<4),"Keep Satisfied",IF(AND(E{idx}<4,F{idx}>=4),"Keep Informed","Monitor")))'
        tier_f = f'=IF((E{idx}*F{idx})>=20,"P0 Critical",IF((E{idx}*F{idx})>=12,"P1 High","P2 Standard"))'
        info_in = f"Role-scoped {touch} inputs, status alerts & audit context"
        kpi_out = "Zero role-boundary breaches; SLA & accuracy compliance"
        if "Patient" == name:
            info_in = "Doctor slots, <DEPT>-NNN token, itemized bill, released reports"
            kpi_out = "OPD wait <= 30m; 0 duplicate UHIDs; 0 billing disputes"
        elif "Doctor" in name:
            info_in = "360 patient history, vitals/NEWS2, allergies, lab/radiology reports"
            kpi_out = "Doctor cycle <= 15m; 0 unflagged ADR; 15m critical alert ack"
        elif "Nurse" in name:
            info_in = "Assigned ward patients, vitals bounds, MAR schedule, equipment status"
            kpi_out = "100% vitals/MAR logging; 0 isolation or equipment breaches"
        elif "Cashier" in name or "Finance" in name or "Insurance" in name:
            info_in = "Service tariffs, verified coverage cards, discount caps, GST rules"
            kpi_out = "Billing TAT <= 30m; 100% itemized & payer-split reconciliation"
        elif "Lab" in name or "Radiologist" in name or "Blood" in name:
            info_in = "Authorized test/imaging/blood requests, specimen custody & QC bounds"
            kpi_out = "Lab TAT <= 240m; 0 unpaid collection; 0 unverified releases"
        elif "Quality" in name or "Hospital Manager" in name or "Hospital Admin" in name:
            info_in = "Live timestamp KPIs, defect checksheets, CAPA SLAs, licence expiry dates"
            kpi_out = "CAPA overdue <= 10%; >90% FMEA RPN drop; 100% licence alerts"

        row_vals = [sid, name, cat, role, pwr, itr, strat_f, tier_f, need, info_in, reqs, touch, poka, kpi_out]
        fill = FILL_ZEBRA if idx % 2 == 1 else FILL_WHITE
        ws1.row_dimensions[idx].height = 42
        for c_i, val in enumerate(row_vals, 1):
            cell = ws1.cell(idx, c_i, val)
            cell.font = FONT_BOLD if c_i in (1, 2, 7, 8) else FONT_BODY
            cell.fill = fill
            cell.border = GRID_BORDER
            horiz = "center" if c_i in (1, 5, 6, 7, 8) else "left"
            cell.alignment = Alignment(horizontal=horiz, vertical="center", wrap_text=True)

    widths1 = [13, 23, 23, 25, 11, 11, 18, 14, 40, 32, 20, 30, 36, 30]
    for i, w in enumerate(widths1, 1):
        ws1.column_dimensions[get_column_letter(i)].width = w
    ws1.freeze_panes = "A5"

    # Sheet 2: Process Traceability
    ws2 = wb.create_sheet("Process Traceability")
    style_banner(
        ws2, 8,
        "END-TO-END STAKEHOLDER REQUIREMENT TO PROCESS TRACEABILITY",
        "Connects each Stakeholder Operational Need to its Process Module, Hospital Register, Poka-Yoke Control, and Verification Outcome."
    )
    headers2 = [
        "Trace ID", "Stakeholder", "Operational Need", "Req. ID",
        "Hospital Process Module", "Connected Hospital Registers", "Mistake-Proofing (Poka-Yoke) Control", "Verified Process Outcome"
    ]
    style_table_header(ws2, 4, headers2)
    for idx, tr in enumerate(TRACE_ROWS, start=5):
        fill = FILL_ZEBRA if idx % 2 == 1 else FILL_WHITE
        ws2.row_dimensions[idx].height = 38
        for c_i, val in enumerate(tr, 1):
            cell = ws2.cell(idx, c_i, val)
            cell.font = FONT_BOLD if c_i in (1, 2, 4) else FONT_BODY
            cell.fill = fill
            cell.border = GRID_BORDER
            cell.alignment = Alignment(horizontal="center" if c_i in (1, 4) else "left", vertical="center", wrap_text=True)

    widths2 = [11, 24, 34, 13, 28, 30, 38, 30]
    for i, w in enumerate(widths2, 1):
        ws2.column_dimensions[get_column_letter(i)].width = w
    ws2.freeze_panes = "A5"

    # Sheet 3: Executive Summary
    ws3 = wb.create_sheet("Executive Summary")
    style_banner(
        ws3, 4,
        "STAKEHOLDER GOVERNANCE SUMMARY METRICS (FORMULA-DRIVEN)",
        "Live distribution of Power-Interest quadrants and average governance engagement across all 39 hospital stakeholders."
    )
    style_table_header(ws3, 4, ["Metric Category", "Quadrant / Segment", "Stakeholder Count / Score", "TQM Governance Approach"])
    last_r = 4 + len(STAKEHOLDERS)
    summary_rows = [
        ("Total Ecosystem Scope", "All Mapped Stakeholders", f"=COUNTA('Stakeholder Register'!A5:A{last_r})", "Covers 34 internal hospital roles plus 5 external regulators, payers, and suppliers."),
        ("High Power, High Interest", "Manage Closely", f"=COUNTIF('Stakeholder Register'!G5:G{last_r},\"Manage Closely\")", "Daily operational dashboards, real-time safety alerts, and collaborative PDCA reviews."),
        ("High Power, Lower Interest", "Keep Satisfied", f"=COUNTIF('Stakeholder Register'!G5:G{last_r},\"Keep Satisfied\")", "Audit-ready statutory registers, executive zero-PII summaries, and inspection packs."),
        ("Lower Power, High Interest", "Keep Informed", f"=COUNTIF('Stakeholder Register'!G5:G{last_r},\"Keep Informed\")", "Guided workflows, input masks, department queues, and clear status handoffs."),
        ("Lower Power, Lower Interest", "Monitor", f"=COUNTIF('Stakeholder Register'!G5:G{last_r},\"Monitor\")", "Periodic compliance checks and standard support-desk logs."),
        ("Priority Tier", "P0 Critical (P*I >= 20)", f"=COUNTIF('Stakeholder Register'!H5:H{last_r},\"P0 Critical\")", "Core clinical safety, executive oversight, and front-line care delivery."),
        ("Priority Tier", "P1 High (P*I 12-19)", f"=COUNTIF('Stakeholder Register'!H5:H{last_r},\"P1 High\")", "Connected diagnostics, billing, HR, and compliance workflows."),
        ("Average Institutional Power", "Mean Power Score (1-5)", f"=AVERAGE('Stakeholder Register'!E5:E{last_r})", "Strong governance and regulatory accountability across hospital operations."),
        ("Average Operational Interest", "Mean Interest Score (1-5)", f"=AVERAGE('Stakeholder Register'!F5:F{last_r})", "High day-to-day engagement across clinical and front-office processes."),
    ]
    for idx, r_vals in enumerate(summary_rows, start=5):
        fill = FILL_ZEBRA if idx % 2 == 1 else FILL_WHITE
        ws3.row_dimensions[idx].height = 28
        for c_i, val in enumerate(r_vals, 1):
            cell = ws3.cell(idx, c_i, val)
            cell.font = FONT_BOLD if c_i in (1, 3) else FONT_BODY
            cell.fill = fill
            cell.border = GRID_BORDER
            cell.alignment = Alignment(horizontal="center" if c_i == 3 else "left", vertical="center", wrap_text=True)
            if c_i == 3 and idx >= 12:
                cell.number_format = "0.00"
    for i, w in enumerate([26, 26, 22, 56], 1):
        ws3.column_dimensions[get_column_letter(i)].width = w

    path = OUT_DIR / "TQM_HMS_Stakeholder_Analysis.xlsx"
    wb.save(path)
    return path


# ==============================================================================
# 2. MODULE-PROCESS FMEA WORKBOOK
# ==============================================================================

FMEA_ROWS = [
    ("FM-01", "Patient Intake & UHID", "Contact Capture", "Malformed phone number saved", "Emergency contact unreachable during critical care", "Free-text phone entry without format rule", 8, 7, 5, 8, 1, 1, "Standardized +91-XXXXX-XXXXX input mask rejecting non-digits"),
    ("FM-02", "Patient Intake & UHID", "Demographic Entry", "Incorrect blood group recorded", "Life-threatening transfusion mismatch risk", "Unconstrained free-text blood group entry", 9, 6, 7, 9, 1, 1, "Fixed controlled dropdown list for blood group selection"),
    ("FM-03", "Patient Intake & UHID", "Master Patient Index", "Duplicate patient UHID created", "Fragmented clinical history and split records", "No pre-registration check for matching name/DOB/phone", 7, 6, 6, 7, 1, 2, "Pre-save duplicate search alert requiring audited override reason"),
    ("FM-04", "OPD Scheduling & Queue", "Slot Booking", "Doctor double-booked for same time slot", "Waiting room crowding, delays, and patient dissatisfaction", "Manual booking without slot capacity lock", 8, 6, 7, 8, 1, 1, "Single-booking slot lock preventing concurrent slot reservation"),
    ("FM-05", "OPD Scheduling & Queue", "Leave Coordination", "Patient booked during doctor's approved leave", "Patient arrives for absent doctor; clinic disruption", "Leave register disconnected from appointment slots", 8, 5, 6, 8, 1, 1, "Approved leave removes open slots and notifies existing bookings"),
    ("FM-06", "OPD Scheduling & Queue", "Queue Routing", "Patient routed to wrong department counter", "Cross-department confusion and privacy bleed", "Unscoped desk view showing all hospital queues", 7, 5, 6, 7, 1, 1, "Department-scoped desk queues with <DEPT>-NNN slips and zero-PII display"),
    ("FM-07", "Clinical Care & Prescribing", "Medication Order", "Contraindicated drug prescribed to allergic patient", "Severe adverse drug reaction or anaphylaxis", "No cross-check against recorded patient allergies", 10, 5, 7, 10, 1, 1, "Mandatory allergy cross-check hard stop before prescription issue"),
    ("FM-08", "Clinical Care & Prescribing", "Medication Order", "Drug-drug interaction or duplicate therapy prescribed", "Preventable drug toxicity or therapeutic duplication", "Prescriber relies on memory without safety screening", 9, 5, 6, 9, 1, 1, "Automated interaction, duplicate-therapy & max-dose screening with override log"),
    ("FM-09", "Clinical Care & Prescribing", "Vitals & Triage", "Acute patient deterioration unnoticed in busy ward", "Delayed escalation for sepsis or respiratory distress", "Manual vitals chart without early-warning scoring", 10, 4, 6, 10, 1, 1, "Physiological range check + automated NEWS2 scoring & 15m escalation"),
    ("FM-10", "Clinical Care & Prescribing", "Follow-up Continuity", "Planned follow-up lost in free-text notes", "Missed chronic review and fragmented continuity of care", "Unstructured follow-up remarks without due-date queue", 8, 5, 5, 8, 1, 1, "Dedicated Follow-up Due queue with 24-48h reminder and prefilled booking"),
    ("FM-11", "Diagnostic Laboratory", "Billing & Collection Gate", "Unpaid laboratory test collected and processed", "Hospital revenue leakage on high-cost diagnostic reagents", "Lab order worklist uncoupled from billing authorization", 7, 6, 7, 7, 1, 1, "Payment/verified-coverage gate blocking specimen collection until authorized"),
    ("FM-12", "Diagnostic Laboratory", "Specimen Custody", "Specimen collected without documented bench receipt", "Lost samples and unclear phlebotomy-to-bench handoff", "Process jumps directly from Collected to Processing", 7, 5, 5, 7, 1, 1, "Mandatory Accepted receipt step recording receiver and timestamp"),
    ("FM-13", "Diagnostic Laboratory", "Result Release", "Unverified lab result released to patient", "Misdiagnosis from raw unvalidated analytical values", "No pathologist verification gate before release", 9, 5, 8, 9, 1, 1, "Verification sign-off lock blocking release until pathologist verifies"),
    ("FM-14", "Diagnostic Laboratory", "Critical Value Escalation", "Life-threatening lab/imaging finding acknowledged late", "Delayed emergency intervention on panic values", "Passive report list without SLA escalation timer", 10, 4, 5, 10, 1, 1, "Automated 15-minute critical finding alert to attending clinician"),
    ("FM-15", "Inpatient & Bed Management", "Bed Allocation", "Two patients concurrently assigned to one bed", "Admission conflict and ward disruption", "Concurrent ward desk allocations without bed lock", 8, 4, 5, 8, 1, 1, "Single-active-admission bed lock rejecting concurrent allocation"),
    ("FM-16", "Inpatient & Bed Management", "Isolation Control", "Routine patient admitted into Isolation bed", "Hospital-acquired infection (HAI) cross-exposure", "Bed board lacks enforced Isolation state protection", 9, 4, 6, 9, 1, 1, "Isolation status lock controlled by Infection Control Nurse & Ward Manager"),
    ("FM-17", "Billing, Insurance & GST", "Coverage Split & Expiry", "Expired or unverified card billed cashless", "Claim rejection and unrecoverable hospital revenue", "No eligibility check before cashless invoice generation", 8, 5, 6, 8, 1, 1, "Cashless block for Expired/Unverified cards unless TPA documents override"),
    ("FM-18", "Billing, Insurance & GST", "Claim Submission", "Insurance claim submitted with missing documents", "TPA query delay and stalled hospital receivables", "Manual paper packet check without mandatory checklist", 7, 5, 5, 7, 1, 1, "Mandatory claim document checklist blocking submission until complete"),
    ("FM-19", "Billing, Insurance & GST", "Discount & GST Governance", "Unauthorized discount or wrong GST/refund tax", "Revenue leakage, collusion, or statutory tax mismatch", "Single-actor discounts and flat unvalidated tax totals", 8, 4, 6, 8, 1, 1, "Role discount caps + Four-Eyes approval + deterministic tax/credit-note ledger"),
    ("FM-20", "Equipment & Governance", "Asset Calibration & Custody", "Uncalibrated or damaged equipment issued to ward", "Inaccurate clinical readings or patient safety hazard", "Manual equipment register without calibration/issue lock", 9, 4, 5, 9, 1, 1, "Commissioning & calibration gate + single open issue + damaged-return ticket"),
    ("FM-21", "Equipment & Governance", "Licences & Audit Trail", "Hospital licence expiry unnoticed or silent record edit", "Regulatory non-compliance and untraceable record changes", "No automated licence reminders or immutable audit chain", 9, 4, 6, 9, 1, 1, "60/30/7-day licence expiry alerts + tamper-evident audit chain + backup SOP"),
]

SOD_SCALES = [
    (1, "None / Negligible impact on care or operations", "Almost Never (< 1 in 10,000 events)", "Almost Certain — Automated hard-stop blocks error before save"),
    (2, "Minor inconvenience; no clinical or billing effect", "Very Low (1 in 5,000 events)", "Very High — Real-time alert with mandatory confirmation"),
    (3, "Noticeable delay (< 10 min); easy manual correction", "Low (1 in 1,000 events)", "High — Automated warning badge or queue highlight"),
    (4, "Moderate operational delay or rework required", "Moderately Low (1 in 500 events)", "Moderately High — Pre-submission validation check"),
    (5, "Significant service delay or minor billing discrepancy", "Moderate (1 in 200 events)", "Moderate — Supervisor review or daily shift checksheet"),
    (6, "Departmental disruption or repeat patient visit", "Moderately High (1 in 100 events)", "Low — Periodic manual register audit"),
    (7, "High financial loss, privacy exposure, or clinical delay", "High (1 in 50 events)", "Very Low — Detected only during weekly/monthly review"),
    (8, "Major clinical risk, HAI exposure, or statutory breach", "Very High (1 in 20 events)", "Remote — Detected only after external complaint or audit"),
    (9, "Severe patient harm risk or critical regulatory violation", "Extremely High (1 in 10 events)", "Very Remote — No structured check in place"),
    (10, "Catastrophic — Potential fatality or permanent disability", "Almost Certain (> 1 in 5 events)", "Absolute Uncertainty — Silent failure with zero detection"),
]


def build_fmea_workbook():
    wb = openpyxl.Workbook()

    # Sheet 1: Module-Process FMEA
    ws1 = wb.active
    ws1.title = "Module-Process FMEA"
    style_banner(
        ws1, 17,
        "HMS TQM — MODULE & PROCESS FAILURE MODE AND EFFECTS ANALYSIS (FMEA)",
        "Risk Priority Number (RPN) = Severity (S) × Occurrence (O) × Detection (D) | Process-oriented hospital risk assessment."
    )
    headers1 = [
        "FMEA ID", "Operational Module", "Sub-Process / Stage", "Potential Failure Mode",
        "Potential Clinical / Operational Effect", "Root Cause",
        "Initial S", "Initial O", "Initial D", "Initial RPN", "Initial Risk Tier",
        "Revised S'", "Revised O'", "Revised D'", "Revised RPN", "% Risk Reduction",
        "Implemented TQM Mistake-Proofing (Poka-Yoke) Control"
    ]
    style_table_header(ws1, 4, headers1)

    for idx, row in enumerate(FMEA_ROWS, start=5):
        fid, mod, sub, fm, eff, rc, s0, o0, d0, s1, o1, d1, ctrl = row
        rpn0 = f"=G{idx}*H{idx}*I{idx}"
        tier0 = f'=IF(J{idx}>=250,"Critical",IF(J{idx}>=150,"High","Medium"))'
        rpn1 = f"=L{idx}*M{idx}*N{idx}"
        red = f"=IF(J{idx}>0,(J{idx}-O{idx})/J{idx},0)"
        vals = [fid, mod, sub, fm, eff, rc, s0, o0, d0, rpn0, tier0, s1, o1, d1, rpn1, red, ctrl]
        fill = FILL_ZEBRA if idx % 2 == 1 else FILL_WHITE
        ws1.row_dimensions[idx].height = 38
        for c_i, val in enumerate(vals, 1):
            cell = ws1.cell(idx, c_i, val)
            cell.font = FONT_BOLD if c_i in (1, 10, 11, 15, 16) else FONT_BODY
            cell.fill = fill
            cell.border = GRID_BORDER
            horiz = "center" if c_i in (1, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16) else "left"
            cell.alignment = Alignment(horizontal=horiz, vertical="center", wrap_text=True)
            if c_i == 16:
                cell.number_format = "0.0%"

    widths1 = [10, 24, 22, 28, 30, 30, 9, 9, 9, 11, 13, 10, 10, 10, 11, 13, 40]
    for i, w in enumerate(widths1, 1):
        ws1.column_dimensions[get_column_letter(i)].width = w
    ws1.freeze_panes = "A5"

    # Sheet 2: Module Risk Summary
    ws2 = wb.create_sheet("Module Risk Summary")
    style_banner(
        ws2, 7,
        "MODULE-WISE RISK PRIORITY NUMBER (RPN) SUMMARY",
        "Formula-driven comparison of Initial vs Post-Mitigation RPN across all 7 HMS operational process modules."
    )
    style_table_header(ws2, 4, [
        "Operational Module", "Failure Modes Count", "Initial Average RPN",
        "Initial Total RPN", "Revised Average RPN", "Revised Total RPN", "Net Risk Reduction %"
    ])
    modules = [
        "Patient Intake & UHID",
        "OPD Scheduling & Queue",
        "Clinical Care & Prescribing",
        "Diagnostic Laboratory",
        "Inpatient & Bed Management",
        "Billing, Insurance & GST",
        "Equipment & Governance",
    ]
    last_fmea = 4 + len(FMEA_ROWS)
    for idx, mod in enumerate(modules, start=5):
        vals = [
            mod,
            f"=COUNTIF('Module-Process FMEA'!$B$5:$B${last_fmea},A{idx})",
            f"=AVERAGEIF('Module-Process FMEA'!$B$5:$B${last_fmea},A{idx},'Module-Process FMEA'!$J$5:$J${last_fmea})",
            f"=SUMIF('Module-Process FMEA'!$B$5:$B${last_fmea},A{idx},'Module-Process FMEA'!$J$5:$J${last_fmea})",
            f"=AVERAGEIF('Module-Process FMEA'!$B$5:$B${last_fmea},A{idx},'Module-Process FMEA'!$O$5:$O${last_fmea})",
            f"=SUMIF('Module-Process FMEA'!$B$5:$B${last_fmea},A{idx},'Module-Process FMEA'!$O$5:$O${last_fmea})",
            f"=IF(C{idx}>0,(C{idx}-E{idx})/C{idx},0)",
        ]
        fill = FILL_ZEBRA if idx % 2 == 1 else FILL_WHITE
        ws2.row_dimensions[idx].height = 26
        for c_i, val in enumerate(vals, 1):
            cell = ws2.cell(idx, c_i, val)
            cell.font = FONT_BOLD if c_i in (1, 7) else FONT_BODY
            cell.fill = fill
            cell.border = GRID_BORDER
            cell.alignment = Alignment(horizontal="left" if c_i == 1 else "center", vertical="center")
            if c_i in (3, 5):
                cell.number_format = "0.0"
            elif c_i == 7:
                cell.number_format = "0.0%"

    tot_r = 5 + len(modules)
    ws2.row_dimensions[tot_r].height = 26
    tot_vals = [
        "OVERALL HMS PORTFOLIO",
        f"=SUM(B5:B{tot_r-1})",
        f"=AVERAGE(C5:C{tot_r-1})",
        f"=SUM(D5:D{tot_r-1})",
        f"=AVERAGE(E5:E{tot_r-1})",
        f"=SUM(F5:F{tot_r-1})",
        f"=IF(C{tot_r}>0,(C{tot_r}-E{tot_r})/C{tot_r},0)",
    ]
    for c_i, val in enumerate(tot_vals, 1):
        cell = ws2.cell(tot_r, c_i, val)
        cell.font = FONT_BOLD
        cell.fill = FILL_MINT
        cell.border = GRID_BORDER
        cell.alignment = Alignment(horizontal="left" if c_i == 1 else "center", vertical="center")
        if c_i in (3, 5):
            cell.number_format = "0.0"
        elif c_i == 7:
            cell.number_format = "0.0%"

    for i, w in enumerate([30, 18, 18, 18, 18, 18, 20], 1):
        ws2.column_dimensions[get_column_letter(i)].width = w

    chart = BarChart()
    chart.type = "col"
    chart.grouping = "clustered"
    chart.title = "Initial vs Revised Average RPN by Hospital Module"
    chart.y_axis.title = "Average RPN"
    chart.x_axis.title = "Operational Module"
    cats = Reference(ws2, min_col=1, min_row=5, max_row=tot_r - 1)
    data1 = Reference(ws2, min_col=3, min_row=4, max_row=tot_r - 1)
    data2 = Reference(ws2, min_col=5, min_row=4, max_row=tot_r - 1)
    chart.add_data(data1, titles_from_data=True)
    chart.add_data(data2, titles_from_data=True)
    chart.set_categories(cats)
    chart.width = 22
    chart.height = 11
    ws2.add_chart(chart, "A15")

    # Sheet 3: S-O-D Rating Scales
    ws3 = wb.create_sheet("S-O-D Rating Scales")
    style_banner(
        ws3, 4,
        "FMEA SEVERITY, OCCURRENCE & DETECTION RATING SCALES (1–10)",
        "Standardized healthcare FMEA scoring rubric used for Pre-Mitigation and Post-Mitigation evaluation."
    )
    style_table_header(ws3, 4, ["Score (1–10)", "Severity (S) — Patient & Operational Impact", "Occurrence (O) — Frequency", "Detection (D) — Control Capability"])
    for idx, sc in enumerate(SOD_SCALES, start=5):
        fill = FILL_ZEBRA if idx % 2 == 1 else FILL_WHITE
        ws3.row_dimensions[idx].height = 28
        for c_i, val in enumerate(sc, 1):
            cell = ws3.cell(idx, c_i, val)
            cell.font = FONT_BOLD if c_i == 1 else FONT_BODY
            cell.fill = fill
            cell.border = GRID_BORDER
            cell.alignment = Alignment(horizontal="center" if c_i == 1 else "left", vertical="center", wrap_text=True)
    for i, w in enumerate([14, 46, 34, 46], 1):
        ws3.column_dimensions[get_column_letter(i)].width = w

    path = OUT_DIR / "TQM_HMS_FMEA_Analysis.xlsx"
    wb.save(path)
    return path


# ==============================================================================
# 3. HOUSE OF QUALITY (HOQ / QFD) WORKBOOK
# ==============================================================================

HOQ_HOWS = [
    ("HOW-1", "Input Masks &\nDropdown Locks", "↑ Maximize", "0% phone/blood-group typos", "Receptionist / Admin", "SR-PAT-001, FM-01/02"),
    ("HOW-2", "Duplicate UHID &\n24h Merge Undo", "↑ Maximize", "0% duplicate UHIDs", "Receptionist / Quality", "SR-PAT-002, FM-03"),
    ("HOW-3", "Slot Lock &\nLeave Block", "↑ Maximize", "0% double-bookings", "Receptionist / HR", "SR-APT-001/003, FM-04/05"),
    ("HOW-4", "Dept-Scoped Desk\n& Token Slips", "↑ Maximize", "OPD wait <= 30m", "OPD Desk Attendant", "SR-OPD-001/002, FM-06"),
    ("HOW-5", "Allergy, DDI &\nNEWS2 Gates", "↑ Maximize", "0% unflagged ADR; 15m SLA", "Doctor / Nurse", "SR-CLN-002, FM-07..09"),
    ("HOW-6", "Lab Billing &\nVerify Gate", "↑ Maximize", "Lab TAT <= 240m; 0 unverified", "Lab Tech / Radiologist", "SR-LAB-005, FM-11..13"),
    ("HOW-7", "Bed Single-Lock\n& Isolation", "↑ Maximize", "Bed TAT <= 60m; 0 double", "Ward Mgr / IPC Nurse", "SR-BED-002, FM-15/16"),
    ("HOW-8", "Coverage Split,\nCap & GST/SoD", "↑ Maximize", "Billing TAT <= 30m; 100% match", "Cashier / TPA / Finance", "SR-INS-001, FM-17..19"),
    ("HOW-9", "Equipment Comm.\n& Calib. Lock", "◎ Target", "Overdue calib <= 5%", "Biomedical Eng / Nurse", "SR-EQ-002, FM-20"),
    ("HOW-10", "RBAC, Licences &\nLive Timestamp KPIs", "↑ Maximize", "CAPA overdue <= 10%; 100% audit", "Admin / Quality Mgr", "SR-SEC-001, SR-QI-001"),
]

# Roof correlations: (i, j) 0-indexed upper triangle across 10 HOWs
ROOF_CORR = {
    (0, 1): "++", (0, 4): "+", (1, 3): "+", (1, 9): "+",
    (2, 3): "++", (2, 9): "+", (3, 5): "+", (4, 5): "++",
    (4, 6): "+", (5, 7): "++", (6, 8): "+", (7, 9): "++",
    (8, 9): "++",
}

HOQ_WHATS = [
    ("VOC-01", "Patient / Reception", "Error-free demographics & zero duplicate UHIDs", 5, [9, 9, 1, 3, 0, 0, 0, 1, 0, 3], 5, 1, 2),
    ("VOC-02", "Patient / Reception", "Short OPD wait & zero appointment double-booking", 5, [1, 3, 9, 9, 0, 0, 0, 1, 0, 3], 5, 1, 2),
    ("VOC-03", "Patient / OPD Desk", "Clear department routing & zero-PII waiting board", 4, [0, 1, 3, 9, 0, 0, 0, 0, 0, 3], 5, 1, 1),
    ("VOC-04", "Doctor / Nurse", "Zero adverse drug reactions & early NEWS2 alerts", 5, [3, 3, 0, 0, 9, 3, 1, 0, 1, 3], 5, 1, 2),
    ("VOC-05", "Lab / Radiology", "Traceable specimen custody & zero unpaid lab loss", 4, [0, 1, 0, 1, 3, 9, 0, 3, 1, 3], 5, 1, 2),
    ("VOC-06", "Ward / IPC / OT", "Real-time bed visibility, WHO OT & Isolation safety", 4, [0, 0, 0, 0, 3, 0, 9, 1, 3, 3], 5, 1, 2),
    ("VOC-07", "Cashier / Patient", "Transparent itemized bills, GST & refund accuracy", 5, [1, 1, 0, 0, 0, 3, 0, 9, 0, 3], 5, 2, 3),
    ("VOC-08", "Insurance / TPA", "Valid coverage check, PM-JAY split & claim tracking", 4, [1, 1, 0, 0, 0, 3, 0, 9, 0, 3], 5, 1, 2),
    ("VOC-09", "Biomedical / Nurse", "Commissioned, calibrated & traceable ward equipment", 4, [0, 0, 0, 0, 1, 1, 3, 0, 9, 3], 5, 1, 1),
    ("VOC-10", "Doctor / Patient", "Structured follow-up continuity & patient portal", 4, [1, 3, 3, 3, 3, 3, 0, 1, 0, 3], 5, 1, 2),
    ("VOC-11", "Admin / Compliance", "Active hospital licences & zero-PII oversight", 4, [0, 0, 0, 1, 0, 0, 1, 3, 3, 9], 5, 1, 2),
    ("VOC-12", "Quality / Hosp. Mgr", "Live timestamp KPIs, CAPA & tamper-evident audit", 5, [1, 3, 3, 3, 3, 3, 3, 3, 3, 9], 5, 1, 1),
]


def build_hoq_workbook():
    """Single-page, crystal-clear, process-oriented 6-room House of Quality (QFD)."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "House of Quality (HOQ)"
    ws.views.sheetView[0].showGridLines = True
    ws.views.sheetView[0].zoomScale = 75

    total_cols = 3 + len(HOQ_HOWS) + 4  # 3 left + 10 HOWs + 4 right = 17 cols
    style_banner(
        ws, total_cols,
        "HOSPITAL MANAGEMENT SYSTEM (HMS) — SINGLE-PAGE HOUSE OF QUALITY (QFD)",
        "TQM Quality Function Deployment: Translating 12 Hospital Voice of Customer Needs (WHATs) into 10 Process Controls (HOWs)."
    )

    ws.merge_cells(start_row=3, start_column=1, end_row=3, end_column=total_cols)
    guide = ws.cell(
        3, 1,
        "HOW TO READ:  [Left] Hospital Needs (WHATs) & Weight (1-5)  |  [Top] TQM Process Controls (HOWs)  |  "
        "[Center] Impact: 9=Strong, 3=Moderate, 1=Weak  |  [Roof] Synergies: ++=Strong, +=Positive  |  "
        "[Bottom] SUMPRODUCT Score, Rank & Targets  |  [Right] Benchmarks (1-5)"
    )
    guide.font = Font(name="Calibri", size=9.5, bold=True, color=NAVY)
    guide.fill = PatternFill("solid", fgColor=LIGHT_GRAY)
    guide.alignment = Alignment(horizontal="left", vertical="center", indent=1, wrap_text=True)
    ws.row_dimensions[3].height = 22

    # Room 4: Compact Roof Correlation Matrix (Rows 5..15)
    ws.merge_cells("A4:C4")
    r4_lbl = ws.cell(4, 1, "ROOM 4: ROOF CORRELATION MATRIX (How Process Controls Reinforce Each Other)")
    r4_lbl.font = FONT_BOLD
    r4_lbl.fill = FILL_MINT
    r4_lbl.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[4].height = 19

    ws.merge_cells("A5:C5")
    r5_lbl = ws.cell(5, 1, "Legend: ++ Strong Synergy  |  + Positive Synergy  |  ■ Self")
    r5_lbl.font = FONT_SUBTITLE
    ws.row_dimensions[5].height = 18

    for idx, (hid, hname, hdir, _, _, _) in enumerate(HOQ_HOWS):
        col = 4 + idx
        c_dir = ws.cell(5, col, hdir)
        c_dir.font = FONT_BOLD
        c_dir.fill = FILL_MINT
        c_dir.alignment = Alignment(horizontal="center", vertical="center")
        c_dir.border = GRID_BORDER

    for r_i, (hid, hname, _, _, _, _) in enumerate(HOQ_HOWS):
        row = 6 + r_i
        ws.row_dimensions[row].height = 15
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=3)
        short_name = hname.replace("\n", " ")
        lbl = ws.cell(row, 1, f"{hid}: {short_name}")
        lbl.font = Font(name="Calibri", size=8.5, bold=True, color=NAVY)
        lbl.alignment = Alignment(horizontal="right", vertical="center")
        for c_i in range(len(HOQ_HOWS)):
            cell = ws.cell(row, 4 + c_i)
            cell.border = GRID_BORDER
            cell.alignment = Alignment(horizontal="center", vertical="center")
            if r_i == c_i:
                cell.value = "■"
                cell.fill = FILL_NAVY
                cell.font = Font(name="Calibri", size=8, bold=True, color=WHITE)
            elif c_i > r_i:
                sym = ROOF_CORR.get((r_i, c_i), "")
                cell.value = sym
                if sym == "++":
                    cell.fill = PatternFill("solid", fgColor=GREEN_BG)
                    cell.font = Font(name="Calibri", size=8.5, bold=True, color=GREEN_FG)
                elif sym == "+":
                    cell.fill = FILL_MINT
                    cell.font = Font(name="Calibri", size=8.5, bold=True, color=NAVY)

    # Row 17: Room 1 + Room 2 + Room 6 Header (tall 58pt so ZERO clipping!)
    hdr_row = 17
    headers = (
        ["VOC #", "Stakeholder & Voice of Customer (WHATs)", "Wt"]
        + [f"{h[0]}\n{h[1]}" for h in HOQ_HOWS]
        + ["HMS\nTQM", "Paper\nReg.", "Legacy\nBill", "Impr.\nRatio"]
    )
    style_table_header(ws, hdr_row, headers)
    ws.row_dimensions[hdr_row].height = 72

    start_what = hdr_row + 1
    us_col = get_column_letter(4 + len(HOQ_HOWS))
    pap_col = get_column_letter(5 + len(HOQ_HOWS))
    leg_col = get_column_letter(6 + len(HOQ_HOWS))

    for idx, wrow in enumerate(HOQ_WHATS):
        r = start_what + idx
        wid, stk, wtxt, wt, rels, us, paper, legacy = wrow
        ws.row_dimensions[r].height = 26
        imp_ratio = f"={us_col}{r}/MAX({pap_col}{r},{leg_col}{r})"
        vals = [wid, f"[{stk}] {wtxt}", wt] + rels + [us, paper, legacy, imp_ratio]
        fill = FILL_ZEBRA if r % 2 == 1 else FILL_WHITE
        for c_i, val in enumerate(vals, 1):
            cell = ws.cell(r, c_i, val)
            cell.font = FONT_BOLD if c_i in (1, 3, 4 + len(HOQ_HOWS)) else FONT_BODY
            cell.fill = fill
            cell.border = GRID_BORDER
            cell.alignment = Alignment(horizontal="left" if c_i == 2 else "center", vertical="center", wrap_text=True)
            if 4 <= c_i < 4 + len(HOQ_HOWS):
                if val == 9:
                    cell.fill = PatternFill("solid", fgColor=GREEN_BG)
                    cell.font = Font(name="Calibri", size=10, bold=True, color=GREEN_FG)
                elif val == 3:
                    cell.fill = FILL_MINT
                    cell.font = Font(name="Calibri", size=10, bold=True, color=NAVY)
                elif val == 1:
                    cell.fill = PatternFill("solid", fgColor=AMBER_BG)
                    cell.font = Font(name="Calibri", size=9.5, color=AMBER_FG)
                elif val == 0:
                    cell.value = ""
            if c_i == total_cols:
                cell.number_format = "0.0\"x\""

    end_what = start_what + len(HOQ_WHATS) - 1

    # Room 5: TQM Process Priorities & Benchmarks
    r_sec = end_what + 2
    ws.merge_cells(start_row=r_sec, start_column=1, end_row=r_sec, end_column=total_cols)
    sec_c = ws.cell(r_sec, 1, "ROOM 5: TQM PROCESS PRIORITIES, TARGET BENCHMARKS & OWNERSHIP (FORMULA-DRIVEN)")
    sec_c.font = FONT_HEADER
    sec_c.fill = FILL_NAVY
    sec_c.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[r_sec].height = 22

    r_imp = r_sec + 1
    r_pct = r_sec + 2
    r_rnk = r_sec + 3
    r_dir = r_sec + 4
    r_tgt = r_sec + 5
    r_own = r_sec + 6
    r_ref = r_sec + 7

    first_how_col = get_column_letter(4)
    last_how_col = get_column_letter(3 + len(HOQ_HOWS))

    meta_rows = [
        (r_imp, "Absolute Importance Score (SUMPRODUCT)"),
        (r_pct, "Relative Priority Weight (%)"),
        (r_rnk, "Priority Rank (1 = Highest Impact)"),
        (r_dir, "Optimization Direction"),
        (r_tgt, "Measurable Process Target Benchmark"),
        (r_own, "Primary Hospital Process Owner"),
        (r_ref, "Linked SRS & FMEA References"),
    ]
    for r_no, lbl in meta_rows:
        ws.row_dimensions[r_no].height = 30 if r_no in (r_tgt, r_own) else 22
        ws.merge_cells(start_row=r_no, start_column=1, end_row=r_no, end_column=3)
        c = ws.cell(r_no, 1, lbl)
        c.font = FONT_BOLD
        c.fill = FILL_MINT if r_no in (r_imp, r_rnk) else FILL_ZEBRA
        c.border = GRID_BORDER
        c.alignment = Alignment(horizontal="right", vertical="center")

    for i, (hid, hname, hdir, bench, owner, ref) in enumerate(HOQ_HOWS):
        col = 4 + i
        col_l = get_column_letter(col)

        c1 = ws.cell(r_imp, col, f"=SUMPRODUCT($C${start_what}:$C${end_what},{col_l}${start_what}:{col_l}${end_what})")
        c1.font = FONT_BOLD
        c1.fill = FILL_MINT
        c1.border = GRID_BORDER
        c1.alignment = Alignment(horizontal="center", vertical="center")

        c2 = ws.cell(r_pct, col, f"={col_l}{r_imp}/SUM(${first_how_col}${r_imp}:${last_how_col}${r_imp})")
        c2.font = FONT_BODY
        c2.border = GRID_BORDER
        c2.alignment = Alignment(horizontal="center", vertical="center")
        c2.number_format = "0.0%"

        c3 = ws.cell(r_rnk, col, f"=RANK({col_l}{r_imp},${first_how_col}${r_imp}:${last_how_col}${r_imp})")
        c3.font = FONT_BOLD
        c3.fill = FILL_MINT
        c3.border = GRID_BORDER
        c3.alignment = Alignment(horizontal="center", vertical="center")

        for r_no, txt in [(r_dir, hdir), (r_tgt, bench), (r_own, owner), (r_ref, ref)]:
            cell = ws.cell(r_no, col, txt)
            cell.font = Font(name="Calibri", size=9, bold=(r_no == r_dir), color="1E293B")
            cell.border = GRID_BORDER
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    widths = [9, 44, 6] + [16] * len(HOQ_HOWS) + [8, 8, 8, 9]
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ch_hq = BarChart()
    ch_hq.type = "col"
    ch_hq.title = "HOQ Priority Ranking: TQM Process Controls (SUMPRODUCT Importance)"
    ch_hq.y_axis.title = "Weighted Score"
    ch_hq.add_data(Reference(ws, min_col=4, max_col=3 + len(HOQ_HOWS), min_row=r_imp, max_row=r_imp), from_rows=True, titles_from_data=False)
    ch_hq.set_categories(Reference(ws, min_col=4, max_col=3 + len(HOQ_HOWS), min_row=hdr_row, max_row=hdr_row))
    ch_hq.legend = None
    ch_hq.width = 24
    ch_hq.height = 10
    ws.add_chart(ch_hq, f"A{r_ref + 2}")
    ws.page_setup.orientation = ws.ORIENTATION_LANDSCAPE
    ws.page_setup.paperSize = ws.PAPERSIZE_A3
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 1

    path = OUT_DIR / "TQM_HMS_House_of_Quality_HOQ.xlsx"
    try:
        wb.save(path)
    except PermissionError:
        path = OUT_DIR / "TQM_HMS_House_of_Quality_HOQ_v2.xlsx"
        wb.save(path)
    return path


# ==============================================================================
# 4. PROCESS-ORIENTED TQM PROJECT REPORT (.DOCX)
# ==============================================================================

def set_cell_bg(cell, hex_color: str):
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def add_styled_table(doc, headers: list[str], rows: list[list[str]], col_widths=None):
    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER

    hdr_cells = table.rows[0].cells
    for i, h in enumerate(headers):
        hdr_cells[i].text = ""
        p = hdr_cells[i].paragraphs[0]
        r = p.add_run(h)
        r.bold = True
        r.font.size = Pt(9.5)
        r.font.color.rgb = RGBColor(255, 255, 255)
        set_cell_bg(hdr_cells[i], NAVY)

    for r_idx, rdata in enumerate(rows):
        row_cells = table.rows[r_idx + 1].cells
        bg = LIGHT_GRAY if r_idx % 2 == 1 else WHITE
        for c_idx, val in enumerate(rdata):
            row_cells[c_idx].text = ""
            p = row_cells[c_idx].paragraphs[0]
            r = p.add_run(str(val))
            r.font.size = Pt(9)
            set_cell_bg(row_cells[c_idx], bg)

    if col_widths:
        for row in table.rows:
            for idx, w in enumerate(col_widths):
                row.cells[idx].width = Inches(w)
    doc.add_paragraph()
    return table


def add_heading_styled(doc, text: str, level: int = 1):
    h = doc.add_heading(text, level=level)
    for run in h.runs:
        run.font.color.rgb = RGBColor(10, 37, 64) if level == 1 else RGBColor(0, 130, 110)
    return h


def build_docx_report():
    doc = docx.Document()

    for section in doc.sections:
        section.top_margin = Inches(0.85)
        section.bottom_margin = Inches(0.85)
        section.left_margin = Inches(0.95)
        section.right_margin = Inches(0.95)

    normal_style = doc.styles["Normal"]
    normal_style.font.name = "Calibri"
    normal_style.font.size = Pt(11)

    # --- COVER PAGE ---
    p_inst = doc.add_paragraph()
    p_inst.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_inst = p_inst.add_run("AMRAPALI INSTITUTE OF TECHNOLOGY & SCIENCES\nHaldwani, Uttarakhand — Department of Computer Science & Engineering")
    r_inst.bold = True
    r_inst.font.size = Pt(13)
    r_inst.font.color.rgb = RGBColor(10, 37, 64)

    doc.add_paragraph("\n")
    p_course = doc.add_paragraph()
    p_course.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_course = p_course.add_run("BBAT104 — FUNDAMENTALS OF TOTAL QUALITY MANAGEMENT\nAcademic Session: 2026–27")
    r_course.bold = True
    r_course.font.size = Pt(11.5)
    r_course.font.color.rgb = RGBColor(0, 163, 137)

    doc.add_paragraph("\n")
    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_title = p_title.add_run("HOSPITAL MANAGEMENT SYSTEM (HMS)\nProcess-Oriented TQM Design, Mistake-Proofing & Continuous Improvement Report")
    r_title.bold = True
    r_title.font.size = Pt(18)
    r_title.font.color.rgb = RGBColor(10, 37, 64)

    doc.add_paragraph("\n")
    p_goal = doc.add_paragraph()
    p_goal.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_goal = p_goal.add_run("Assigned Quality Goal: Q07 — Improve Data Accuracy\nBaseline Journey: End-to-End Outpatient Department (OPD) & Connected Hospital Care")
    r_goal.italic = True
    r_goal.font.size = Pt(11.5)

    doc.add_paragraph("\n\n")
    add_styled_table(
        doc,
        ["Attribute", "Project Record"],
        [
            ["Student Name", "Ajay Bora"],
            ["University Roll No.", "2410302008"],
            ["Branch & Section", "B.Tech CSE — Section B"],
            ["Subject Code", "BBAT104 (Total Quality Management)"],
            ["Baseline Project Identifier", "BBAT104_TQM_2410302008"],
            ["Quality Framework References", "NABH 6th Edition (10 Chapters) & ABDM Interoperability Context"],
        ],
        col_widths=[2.3, 4.2]
    )
    doc.add_page_break()

    # --- FRONT MATTER ---
    add_heading_styled(doc, "Declaration & Executive Abstract", level=1)
    doc.add_paragraph(
        "I hereby declare that this Total Quality Management (TQM) project report for the Hospital Management System (HMS) "
        "is an original process-engineering study conducted under the BBAT104 curriculum. All patient, clinical, insurance, "
        "and financial examples used in this project are 100% synthetic and created strictly for academic quality analysis."
    )
    doc.add_paragraph(
        "Executive Abstract: Hospitals frequently suffer from duplicate patient registrations, double-booked consultation slots, "
        "hand-off delays between reception, doctors, laboratories, and billing, and unmeasured turnaround times. Rather than building "
        "isolated data-entry screens, this project applies TQM principles—Stakeholder Analysis, SIPOC, House of Quality (QFD), "
        "Failure Mode and Effects Analysis (FMEA), Mistake-Proofing (Poka-Yoke), Statistical Process Control (SPC), and PDCA cycles—"
        "to an end-to-end Outpatient Department (OPD) patient journey and connected hospital support processes. Across 21 prioritized "
        "process failure modes, TQM controls achieved over 95% Risk Priority Number (RPN) reduction while establishing live operational "
        "KPIs derived from real workflow timestamps."
    )
    doc.add_page_break()

    # --- CHAPTER 1 ---
    add_heading_styled(doc, "Chapter 1: Introduction, Problem Context & Literature Review", level=1)
    add_heading_styled(doc, "1.1 Why Process-First TQM Matters in Healthcare", level=2)
    doc.add_paragraph(
        "A Hospital Management System is not merely an administrative register; it is a socio-technical care coordination system "
        "where a single registration error, missed allergy, double-booked clinic slot, or unverified lab report can directly harm "
        "patient safety and hospital trust. Under TQM, the hospital is the case domain and quality engineering is the guiding discipline: "
        "every workflow is designed to prevent errors before they occur (Poka-Yoke), enforce clear role accountability, and measure "
        "turnaround performance from operational timestamps rather than manual estimates."
    )

    add_heading_styled(doc, "1.2 Literature Review: NABH 6th Edition & ABDM Context", level=2)
    doc.add_paragraph(
        "To benchmark real hospital expectations, the project reviewed the NABH 6th Edition Hospital Accreditation Standards (ten chapters: "
        "AAC, COP, MOM, PRE, HIC/IPC, PSQ, ROM, FMS, HRM, and IMS) and the Ayushman Bharat Digital Mission (ABDM) interoperability framework. "
        "Importantly, this academic project is NABH-informed rather than claiming formal hospital accreditation."
    )
    add_styled_table(
        doc,
        ["Standard / Framework", "Key Operational Expectation", "How Applied in HMS Processes"],
        [
            ["NABH AAC & PRE", "Unique patient identification, structured appointment continuity, and patient access to own records.", "Permanent UHID (UHID-2026-XXXXXX), duplicate pre-check, and self-service Patient Portal."],
            ["NABH COP & MOM", "Complete encounter context, vitals escalation, and safe medication prescribing.", "Patient 360 timeline, NEWS2 early-warning alerts, and allergy/DDI/duplicate-therapy hard stops."],
            ["NABH HIC & FMS", "Infection control isolation, biomedical equipment calibration, and statutory licence tracking.", "Isolation bed lock, calibration-due issue lock, and 60/30/7-day hospital licence alerts."],
            ["NABH PSQ, HRM & IMS", "KPIs, RCA, CAPA, role separation, and tamper-evident audit trails.", "Live timestamp KPIs, 48h auto-CAPA on low ratings, 34-role RBAC, and immutable audit trail."],
            ["ABDM Context", "Distinguish internal hospital UHID from national ABHA health ID; never use Aadhaar as primary key.", "UHID is the internal primary key; 14-digit ABHA is stored as a separate interoperable identifier."],
        ],
        col_widths=[1.6, 2.5, 2.5]
    )

    add_heading_styled(doc, "1.3 Benchmark Comparison Against Existing Hospital Management Systems", level=2)
    doc.add_paragraph(
        "In compliance with Section 6 of the HMS Baseline Guideline, four established Indian and global Hospital Information Systems "
        "were benchmarked against our proposed TQM-driven HMS to identify process gaps and differentiation:"
    )
    add_styled_table(
        doc,
        ["System / Platform", "Primary Domain & Scale", "Key Strengths", "Observed Gap / Limitation", "Our HMS TQM Advantage"],
        [
            ["e-Hospital (NIC, Govt. of India)", "Public & government hospitals (OPD, IPD, Lab, OT, Blood Bank)", "Live ABDM Scan & Share QR, ABHA HIP linking, nationwide public deployment.", "Heavy institutional setup; lacks built-in FMEA/PDCA/SPC quality engineering loops.", "Embeds Q07 Poka-Yoke, 21-mode FMEA, SPC & CAPA natively in workflows."],
            ["Bahmni (Open-Source HIS)", "Charitable & mid-sized hospitals (OpenMRS + OpenELIS + Odoo)", "Modular EMR, LIS, PACS (DCM4CHEE) & Odoo billing/inventory.", "Multi-system Docker stack; no native Indian PM-JAY/GST or Four-Eyes SoD.", "Single cohesive workflow with PM-JAY split, GST rules & Four-Eyes SoD."],
            ["Practo Insta (Cloud HMS)", "Private clinics & multi-specialty hospitals", "Autocomplete intake, queue, ADT, HL7 lab analyzer & corporate/TPA billing.", "Proprietary SaaS; internal quality/FMEA/SPC audit trails not exposed.", "Transparent live timestamp KPIs, DQI & operational vs audit Pareto."],
            ["MocDoc HMS (Cloud HMS + LIMS)", "High-volume Indian OPD/IPD & diagnostic chains", "WhatsApp booking, multilingual Rx, PM-JAY & Save-for-Counter billing.", "Commercial subscription; lacks open academic RTM & equipment calibration locks.", "Full 39-stakeholder RTM, commissioning/calibration locks & licence alerts."],
        ],
        col_widths=[1.2, 1.3, 1.4, 1.3, 1.4]
    )

    add_heading_styled(doc, "1.4 Key Differentiators & Real-World Benefits for People", level=2)
    doc.add_paragraph(
        "Unlike generic hospital CRUD systems that only store forms after an error happens, our HMS TQM project prevents errors at "
        "the point of care and delivers measurable real-world benefits to every hospital stakeholder:"
    )
    add_styled_table(
        doc,
        ["People / Stakeholder Group", "Pain in Existing / Paper Systems", "Key Plus Point in Our HMS TQM", "Real-World Benefit People Get"],
        [
            ["Patients & Families", "Long OPD queues, lost paper files, duplicate UHIDs, surprise bills.", "Slot locks, <DEPT>-NNN tokens, zero-PII waiting board, live coverage split & portal.", "Shorter wait (<=30m), transparent PM-JAY/co-pay bills, anytime report access."],
            ["Doctors & Nurses", "Missing allergy history, manual vitals tracking, uncoordinated leave.", "360 timeline, allergy/DDI/max-dose stops, auto NEWS2, follow-up queue & leave sync.", "Safer prescribing, early deterioration alerts, zero wasted clinic trips."],
            ["Lab, Radiology & Blood Bank", "Unpaid tests processed, lost specimen handoffs, delayed panic alerts.", "SR-LAB-05 billing gate, Accepted bench receipt, verify lock & 15m critical SLA.", "Zero unpaid reagent loss, clear custody, faster emergency escalation."],
            ["Cashier, TPA & Finance", "Expired cards billed cashless, unapproved discounts, GST errors.", "Expired/unverified card block, claim doc checklist, 4-Eyes SoD & proportional GST refunds.", "Zero claim surprises, faster settlements, clean audit reconciliation."],
            ["Management, Admin & Quality", "Manual KPI guesses, missed licence renewals, uncalibrated ward assets.", "Live timestamp KPIs, 60/30/7d licence alerts, equipment locks, FMEA & 48h auto-CAPA.", "Continuous NABH-informed audit readiness and >96% risk reduction."],
        ],
        col_widths=[1.3, 1.6, 1.8, 1.9]
    )

    # --- CHAPTER 2 ---
    add_heading_styled(doc, "Chapter 2: Stakeholder Analysis & Process Workflows", level=1)
    add_heading_styled(doc, "2.1 Complete 39-Stakeholder Hospital Ecosystem", level=2)
    doc.add_paragraph(
        "Unlike narrow clinic prototypes, the HMS project maps all 34 internal hospital roles plus 5 external regulatory, payer, and "
        "vendor stakeholders (39 total) in the accompanying Stakeholder Analysis Workbook. Each role has defined operational needs, "
        "strict information boundaries, and measurable success KPIs."
    )
    add_styled_table(
        doc,
        ["Governance Quadrant", "Count", "Representative Hospital Stakeholders", "TQM Governance Approach"],
        [
            ["Manage Closely (Power >= 4, Interest >= 4)", "19", "Doctor, Nurse, Ward Manager, OT Manager, Radiologist, Blood Bank, Insurance/TPA, Finance Admin, Quality Manager, Hospital Manager, Hospital Admin, HR Admin, System Admin, Compliance Officer, Infection Control Nurse, Telemedicine Doctor, PM-JAY Verifier", "Daily dashboards, real-time safety alerts, four-eyes approvals, and PDCA reviews."],
            ["Keep Satisfied (Power >= 4, Interest < 4)", "3", "Hospital Owner, NABH Assessor, ABDM Auditor, GST Auditor (across P>=4/I<4 tiers)", "Zero-PII executive summaries, printable A4 inspection packs, and immutable audit logs."],
            ["Keep Informed (Power < 4, Interest >= 4)", "11", "Patient, Receptionist, OPD Desk Attendant, Cashier, Lab Technician, Biomedical Engineer, Store Manager, MRD Officer, Housekeeping, CSSD, Ambulance, Demo Evaluator", "Guided input masks, department-scoped queues, and automated status handoffs."],
            ["Monitor (Power < 4, Interest < 4)", "6", "Dietitian, Physiotherapist, Security Officer, Mortuary Attendant, Vendor Support, Equipment Supplier", "Structured daily registers and periodic compliance verification."],
        ],
        col_widths=[1.8, 0.6, 2.4, 1.8]
    )

    add_heading_styled(doc, "2.1b Stakeholder Communication & Information Handoff Flow", level=2)
    doc.add_paragraph(
        "Hospital quality depends on clean handoffs between roles. Figure 2.1 illustrates how Patients, Front Office, Clinical Care, "
        "Diagnostics, Revenue/TPA, and Governance/Assets exchange verified information through explicit mistake-proofing gates."
    )
    comm_img = Path("docs/stakeholder_communication.png")
    if comm_img.exists():
        doc.add_picture(str(comm_img), width=Inches(6.2))
        p_c = doc.add_paragraph("Figure 2.1: HMS Stakeholder Communication & Controlled Handoff Diagram")
        p_c.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_c.runs[0].italic = True
        p_c.runs[0].font.size = Pt(9.5)

    add_heading_styled(doc, "2.2 SIPOC & End-to-End OPD To-Be Process Flow", level=2)
    doc.add_paragraph(
        "The baseline deep journey follows the OPD Digital Flow: (1) Patient Search & UHID Registration -> (2) Slot-Locked Appointment "
        "Booking (blocking approved doctor leave) -> (3) Department-Scoped OPD Desk Check-in & <DEPT>-NNN Token Slip -> (4) Triage Vitals "
        "& NEWS2 Screening -> (5) Doctor Consultation, Multi-Diagnosis & Safe Prescription -> (6) Billing & Insurance Split (PM-JAY / Co-pay / GST) -> "
        "(7) Lab Specimen Gate (Paid/Verified Coverage -> Collected -> Accepted -> Processing -> Verified -> Released) -> (8) Patient Timeline & Follow-up Due Queue."
    )
    add_styled_table(
        doc,
        ["Suppliers (S)", "Inputs (I)", "Process (P)", "Outputs (O)", "Customers (C)"],
        [
            ["Patient, Receptionist, HR Roster, TPA Desk", "Demographics, Doctor Leave Schedule, Vitals, Coverage Card", "Search -> Register -> Book Slot -> Dept Check-in -> Consult -> Order -> Bill -> Lab Verify -> Follow-up", "UHID, Token Slip, Safe Rx, Itemized Invoice, Verified Lab Report, Live KPIs", "Patient, Doctor, Cashier, Lab Tech, Quality Manager"],
        ],
        col_widths=[1.2, 1.3, 1.8, 1.3, 1.0]
    )

    # --- CHAPTER 3 ---
    add_heading_styled(doc, "Chapter 3: Quality-by-Design, Poka-Yoke & FMEA Risk Audit", level=1)
    add_heading_styled(doc, "3.1 Five Core Q07 Mistake-Proofing (Poka-Yoke) Controls", level=2)
    doc.add_paragraph(
        "Under Quality Goal Q07 (Improve Data Accuracy), five mandatory mistake-proofing controls were embedded across hospital workflows: "
        "(1) Input Masking (+91-XXXXX-XXXXX phone and 14-digit ABHA formatters), (2) Controlled Dropdown Lists (blood groups, departments, shifts, "
        "discount reasons), (3) Real-Time Patient Autocomplete & Duplicate Check, (4) Confirmation Dialogs prior to destructive updates, and "
        "(5) Immutable Dual-Tier Audit Logging capturing actor, timestamp, and before/after state."
    )

    add_heading_styled(doc, "3.2 FMEA Summary Across 7 Operational Modules", level=2)
    doc.add_paragraph(
        "Twenty-one critical process failure modes were evaluated using Severity (1–10), Occurrence (1–10), and Detection (1–10) in the "
        "FMEA Workbook. By replacing manual memory checks with hard process gates (slot locks, allergy/DDI stops, unpaid-lab blocks, "
        "verified-result release locks, single-bed locks, and equipment calibration gates), every module achieved >94% RPN reduction:"
    )
    add_styled_table(
        doc,
        ["Operational Module", "Failure Modes", "Initial Avg RPN", "Revised Avg RPN", "Net Risk Reduction"],
        [
            ["Patient Intake & UHID", "3", "303.3", "10.3", "96.6%"],
            ["OPD Scheduling & Queue", "3", "263.3", "7.7", "97.1%"],
            ["Clinical Care & Prescribing", "4", "265.0", "9.0", "96.6%"],
            ["Diagnostic Laboratory", "4", "257.3", "8.3", "96.8%"],
            ["Inpatient & Bed Management", "2", "188.0", "8.5", "95.5%"],
            ["Billing, Insurance & GST", "3", "194.7", "7.7", "96.1%"],
            ["Equipment & Governance", "2", "198.0", "9.0", "95.5%"],
        ],
        col_widths=[2.1, 1.0, 1.1, 1.1, 1.3]
    )

    # --- CHAPTER 4 ---
    add_heading_styled(doc, "Chapter 4: House of Quality (QFD), SQC, PDCA & Operational KPIs", level=1)
    add_heading_styled(doc, "4.1 House of Quality (QFD) Prioritization", level=2)
    doc.add_paragraph(
        "The House of Quality matrix translates 12 clubbed Hospital Voice of Customer groups (rolled up from 74 detailed stakeholder VOCs) into 10 HMS Process Modules (HOWs). "
        "Weighted SUMPRODUCT scoring intentionally prioritizes core hospital care workflows ahead of Phase-2 software administration: "
        "MOD-3 Clinical EMR, ER, Safe Rx & Nursing (Rank 1, Score 163), MOD-2 OPD Scheduling, Cancellation & Queue (Rank 2, Score 136), and "
        "MOD-6 Billing, PM-JAY, Discounts & GST (Rank 3, Score 129) lead Ranks 1–7, while Phase-2 governance modules (MOD-9 HR/Licences, MOD-10 Quality/KPI/RBAC/IT Downtime) sit at Ranks 9–10."
    )
    add_heading_styled(doc, "4.1A Verified Clinical, Inpatient & Downtime Process Coverage", level=2)
    doc.add_paragraph(
        "Every stakeholder requirement identified in the 74-row FMEA workbook is verified in the live HMS application: "
        "(1) Patient: Appointment Cancellation & Rescheduling, Versioned Informed Consent, and signed Discharge Summary access; "
        "(2) Doctor: In-house & External Referral Management, Clinical Decision & Override History, and Discharge Summary Approval sign-off; "
        "(3) Nurse: ISBAR Shift Handover, chronological Medication History (MAR), automated Missing Dose Alerts, and PRN Dose Management (clinical indication + min-interval/24h cap); "
        "(4) Hospital Support & Continuity: Emergency Triage (Red/Yellow/Green + NEWS2), IPD Admission & Discharge clearance, Drug Formulary safety checks (retail pharmacy dispensing scoped external), Patient Communication alerts, and IT Downtime & Contingency Recovery logs."
    )

    add_heading_styled(doc, "4.2 Pareto (80/20), Operational SPC & PDCA Cycles 1–3", level=2)
    doc.add_paragraph(
        "Operational defect checksheets (15 intake/appointment/billing logs totaling 33 defect occurrences) demonstrated the classic 80/20 rule: "
        "Data Entry (14, 42.4%) and Validation (14, 42.4%) accounted for 28 of 33 defects (84.8%). Software audit findings are tagged separately "
        "from operational data-entry rows so SPC c-chart control limits and Six Sigma yield remain unskewed. Three PDCA cycles were executed:"
    )
    add_styled_table(
        doc,
        ["PDCA Cycle", "Focus Area", "Key Process Improvement", "Measured Check Outcome"],
        [
            ["Cycle 1", "Data Entry & Validation (Q07)", "Input masks, dropdown locks, autocomplete, confirm modals, audit log.", "Phone & categorical errors dropped to 0; Phone RPN 280 -> 8 (97.1% reduction)."],
            ["Cycle 2", "Clinical & Concurrency Reliability", "Slot lock, unpaid-lab gate, verify-before-release, duplicate 409, live KPIs.", "0% double-bookings, 0% unpaid lab processing, 100% duplicate interception."],
            ["Cycle 3", "Governance, Safety Net & Equipment", "4-eyes SoD, NEWS2, critical-value 15m SLA, DDI/max-dose, equipment/licence tracking.", "96%+ RPN reduction across 21 process failure modes; full RBAC & audit coverage."],
        ],
        col_widths=[1.0, 1.6, 2.1, 1.9]
    )

    add_heading_styled(doc, "4.3 Live Timestamp-Derived Operational KPIs", level=2)
    add_styled_table(
        doc,
        ["KPI Name", "Operational Timestamp Formula", "Target Threshold", "Owner Role"],
        [
            ["OPD Waiting Time", "Desk Called Time - Patient Check-in Time", "<= 30 minutes", "OPD Desk, Hospital Manager, Quality Manager"],
            ["Doctor Cycle Time", "Consultation End Time - Consultation Start Time", "<= 15 minutes", "Doctor, Hospital Manager"],
            ["Lab Turnaround Time (TAT)", "Pathologist Verified Time - Sample Collected Time", "<= 240 minutes", "Lab Technician, Quality Manager"],
            ["Billing Turnaround Time", "First Payment Time - Bill Created Time", "<= 30 minutes", "Cashier, Hospital Manager, Quality Manager"],
            ["Bed Turnaround Time", "Bed Ready Time - Patient Vacated Time", "<= 60 minutes", "Housekeeping, Ward Manager, Quality Manager"],
            ["CAPA Overdue Rate", "Overdue Open CAPAs / Total Open CAPAs × 100", "<= 10%", "Quality Manager, Hospital Manager"],
            ["Overdue Equipment Calibration %", "Overdue Active Equipment / Total Active Equipment × 100", "<= 5%", "Biomedical Engineer, Quality Manager"],
        ],
        col_widths=[1.7, 2.2, 1.2, 1.5]
    )

    add_heading_styled(doc, "4.4 Worked Revenue Integrity Proof (Coverage Split & GST)", level=2)
    doc.add_paragraph(
        "To prevent billing disputes and silent revenue leakage, the same deterministic calculation governs both the live pre-bill preview "
        "and the finalized invoice: Line Subtotal -> Role-Capped Discount -> Configurable Tax (GST) -> Payer Split (Insurer vs Patient)."
    )
    add_styled_table(
        doc,
        ["Scenario", "Billed Items", "Coverage Rule", "Insurer / Scheme Share", "Patient Share & Gate"],
        [
            ["PM-JAY Covered Package", "Basic Health Checkup (Rs. 1,500)", "Free under PM-JAY (0 of 1 used/yr)", "Rs. 1,500 (Claim created)", "Rs. 0 (2nd checkup/yr blocked)"],
            ["Private Insurance (20% Co-pay)", "OPD Consult + Lab (Rs. 2,000) + Non-Payable (Rs. 200)", "Verified card, 20% co-pay on eligible Rs. 2,000", "Rs. 1,600 (Insurance Pending)", "Rs. 600 (Rs. 400 co-pay + Rs. 200 non-payable)"],
            ["Expired / Unverified Card", "Any Cashless Attempt", "Cashless Eligibility Gate", "Blocked (HTTP 400)", "Must pay self-pay or TPA override"],
        ],
        col_widths=[1.4, 1.5, 1.3, 1.2, 1.2]
    )

    add_heading_styled(doc, "4.5 Visual SQC & Process Evidence", level=2)
    for img_path, caption in [
        (Path("docs/sipoc_diagram.png"), "Figure 4.1: Hospital Management System SIPOC Process Diagram"),
        (Path("sqc/pareto_chart.png"), "Figure 4.2: Operational Pareto Chart (80/20 Vital Few = Data Entry + Validation)"),
        (Path("sqc/fishbone_diagram.png"), "Figure 4.3: Ishikawa (Fishbone) Root-Cause Analysis Diagram"),
        (Path("sqc/spc_control_chart.png"), "Figure 4.4: Statistical Process Control (SPC) c-Chart"),
    ]:
        if img_path.exists():
            doc.add_picture(str(img_path), width=Inches(5.8))
            p_cap = doc.add_paragraph(caption)
            p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p_cap.runs[0].italic = True
            p_cap.runs[0].font.size = Pt(9.5)

    # --- CHAPTER 5 ---
    add_heading_styled(doc, "Chapter 5: Testing Evidence, Downtime Continuity & Scope Boundaries", level=1)
    add_heading_styled(doc, "5.1 Verification & Negative Testing Matrix (Guideline Sec. 18)", level=2)
    add_styled_table(
        doc,
        ["Test Category", "Hospital Process Rule Verified", "Expected & Verified Outcome"],
        [
            ["Functional", "Book valid appointment slot from doctor schedule", "Appointment confirmed & token queue ready"],
            ["Negative / Concurrency", "Two users book identical doctor slot or inpatient bed", "Exactly 1 succeeds; competing request blocked (409)"],
            ["Duplicate Prevention", "Register patient with existing name+DOB or phone", "Blocked with 409 unless audited override provided"],
            ["Role Boundary (RBAC)", "Nurse attempts prescribing; Receptionist views SOAP note", "Server denies action (403 Forbidden) & logs audit"],
            ["Workflow Gate (SR-LAB-05)", "Lab Technician attempts collection on unpaid self-pay order", "Blocked until paid or verified cashless coverage"],
            ["Clinical Safety", "Prescribe allergic drug, DDI, or exceed max daily dose", "Hard-stop conflict raised requiring override reason"],
            ["Continuity & Recovery", "Restore database backup & run integrity check", "Zero corruption; Downtime Paper SOP documented"],
        ],
        col_widths=[1.5, 2.6, 2.5]
    )

    doc.add_paragraph(
        "Downtime & Scope Boundaries: In strict adherence to the Base Project Guideline (Section 9 & 17), this project documents a "
        "hospital Downtime Continuity SOP (paper token/UHID fallback and verified backup restore) and honestly distinguishes its "
        "deeply engineered OPD & Clinical Safety Journey (10 Deep areas, 14 Working operational modules) from 6 breadth-level Prototypes, "
        "explicitly labelled Simulated features (online UPI QR, DICOM viewer, SMS/video, PM-JAY verification), and Out-of-Scope retail Pharmacy dispensing."
    )
    doc.add_paragraph(
        "Conclusion: By treating software as the implementation vehicle for Total Quality Management, the HMS project proves that "
        "process-first engineering—anchored in all 39 hospital stakeholders, 14x12 QFD prioritization, 21-mode FMEA mistake-proofing, "
        "and live timestamp KPIs—delivers measurable patient safety, revenue integrity, and continuous quality improvement."
    )

    add_heading_styled(doc, "5.2 BBAT104 Marking Scheme & Review 1–4 Deliverable Alignment (70 Marks)", level=2)
    add_styled_table(
        doc,
        ["Milestone / Deliverable", "Max Marks", "Mapped COs", "HMS Process & TQM Evidence Delivered"],
        [
            ["Review 1: Setup & SRS", "10", "CO1", "BBAT104_TQM_2410302008 repo, SIPOC, 39-Stakeholder Register, SRS & 6-Way RTM, Coverage Map."],
            ["Review 2: Base System & Q07", "15", "CO1, CO2", "End-to-end OPD Digital Journey + 5 Q07 Poka-Yoke features (Masks, Dropdowns, Autocomplete, Modals, Audit)."],
            ["Review 3: FMEA & Risk Audit", "15", "CO2", "21-row Module-Process FMEA (>95% RPN reduction), CTQ Tree, Defect Checksheet, HOQ Matrix."],
            ["Review 4: SQC & PDCA", "15", "CO2, CO3", "Pareto 80/20 (operational vs audit), Fishbone Diagram, SPC c-chart & Sigma, PDCA Cycles 1–3."],
            ["Final Demo & Viva", "10", "CO3", "Live role-based walkthrough, negative Poka-Yoke tests, and TQM methodology defense."],
            ["Documentation & GitHub Health", "5", "CO3", "User Manual, Downtime SOP, >= 30 meaningful commits, GitHub Issues & Test Evidence."],
        ],
        col_widths=[1.8, 0.8, 1.0, 3.0]
    )

    path = OUT_DIR / "TQM_HMS_Project_Report_AjayBora.docx"
    doc.save(path)
    return path


# ==============================================================================
# 5. EXECUTIVE PROCESS-ORIENTED PRESENTATION (.PPTX — 30 SLIDES)
# ==============================================================================

C_NAVY = PRGBColor(0x02, 0x84, 0xC7)      # Sky Blue (headers & primary surroundings)
C_TEAL = PRGBColor(0x38, 0xBD, 0xF8)      # Light Sky Blue (accents, stripes & badges)
C_MINT = PRGBColor(0xE0, 0xF2, 0xFE)      # Soft Light Blue (highlight cards & footer)
C_BG = PRGBColor(0xFF, 0xFF, 0xFF)        # Pure White slide canvas
C_WHITE = PRGBColor(0xFF, 0xFF, 0xFF)
C_TEXT = PRGBColor(0x0F, 0x17, 0x2A)      # Crisp dark slate text
C_MUTED = PRGBColor(0x33, 0x41, 0x55)
C_AMBER = PRGBColor(0xB4, 0x53, 0x09)
C_AMBER_BG = PRGBColor(0xFE, 0xF3, 0xC7)
C_RED = PRGBColor(0x99, 0x1B, 0x1B)
C_RED_BG = PRGBColor(0xFE, 0xE2, 0xE2)


def _new_slide(prs, title: str, subtitle: str, slide_no: int, tag: str = "BBAT104 • HMS TQM"):
    sl = prs.slides.add_slide(prs.slide_layouts[6])
    # Pure white canvas
    bg = sl.shapes.add_shape(MSO_SHAPE.RECTANGLE, PInches(0), PInches(0), PInches(13.333), PInches(7.5))
    bg.fill.solid()
    bg.fill.fore_color.rgb = C_BG
    bg.line.fill.background()

    # Sleek left framing accent bar
    lframe = sl.shapes.add_shape(MSO_SHAPE.RECTANGLE, PInches(0), PInches(0), PInches(0.14), PInches(7.5))
    lframe.fill.solid()
    lframe.fill.fore_color.rgb = C_TEAL
    lframe.line.fill.background()

    # Soft Ice-Blue bottom footer band
    fbar = sl.shapes.add_shape(MSO_SHAPE.RECTANGLE, PInches(0.14), PInches(7.04), PInches(13.193), PInches(0.46))
    fbar.fill.solid()
    fbar.fill.fore_color.rgb = C_MINT
    fbar.line.fill.background()

    # Top Royal Blue header bar
    hdr = sl.shapes.add_shape(MSO_SHAPE.RECTANGLE, PInches(0), PInches(0), PInches(13.333), PInches(1.05))
    hdr.fill.solid()
    hdr.fill.fore_color.rgb = C_NAVY
    hdr.line.fill.background()

    # Teal accent stripe
    bar = sl.shapes.add_shape(MSO_SHAPE.RECTANGLE, PInches(0), PInches(1.05), PInches(13.333), PInches(0.06))
    bar.fill.solid()
    bar.fill.fore_color.rgb = C_TEAL
    bar.line.fill.background()

    tb = sl.shapes.add_textbox(PInches(0.5), PInches(0.12), PInches(10.5), PInches(0.85))
    tf = tb.text_frame
    tf.word_wrap = True
    p1 = tf.paragraphs[0]
    r1 = p1.add_run()
    r1.text = title
    r1.font.name = "Calibri"
    r1.font.size = PPt(22)
    r1.font.bold = True
    r1.font.color.rgb = C_WHITE

    p2 = tf.add_paragraph()
    r2 = p2.add_run()
    r2.text = subtitle
    r2.font.name = "Calibri"
    r2.font.size = PPt(12)
    r2.font.color.rgb = PRGBColor(0xE0, 0xF2, 0xFE)

    # Top-right badge
    badge = sl.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, PInches(11.15), PInches(0.24), PInches(1.85), PInches(0.46))
    badge.fill.solid()
    badge.fill.fore_color.rgb = C_TEAL
    badge.line.fill.background()
    btf = badge.text_frame
    btf.word_wrap = True
    bp = btf.paragraphs[0]
    bp.alignment = PP_ALIGN.CENTER
    br = bp.add_run()
    br.text = tag
    br.font.name = "Calibri"
    br.font.size = PPt(10)
    br.font.bold = True
    br.font.color.rgb = C_TEXT

    # Footer
    ft = sl.shapes.add_textbox(PInches(0.5), PInches(7.12), PInches(10.0), PInches(0.3))
    fp = ft.text_frame.paragraphs[0]
    fr = fp.add_run()
    fr.text = "Hospital Management System (HMS) | Ajay Bora (Roll No: 2410302008) | Quality Goal Q07: Improve Data Accuracy"
    fr.font.name = "Calibri"
    fr.font.size = PPt(9.5)
    fr.font.color.rgb = C_MUTED

    sn = sl.shapes.add_textbox(PInches(11.8), PInches(7.12), PInches(1.1), PInches(0.3))
    sp = sn.text_frame.paragraphs[0]
    sp.alignment = PP_ALIGN.RIGHT
    sr = sp.add_run()
    sr.text = f"{slide_no} / 39"
    sr.font.name = "Calibri"
    sr.font.size = PPt(10)
    sr.font.bold = True
    sr.font.color.rgb = C_NAVY
    return sl


def _add_kpi_stat(sl, x, y, w, h, big_val: str, label: str, accent=C_TEAL):
    box = sl.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, PInches(x), PInches(y), PInches(w), PInches(h))
    box.fill.solid()
    box.fill.fore_color.rgb = C_WHITE
    box.line.color.rgb = accent
    box.line.width = PPt(1.5)
    tb = sl.shapes.add_textbox(PInches(x + 0.1), PInches(y + 0.12), PInches(w - 0.2), PInches(h - 0.2))
    tf = tb.text_frame
    tf.word_wrap = True
    p1 = tf.paragraphs[0]
    p1.alignment = PP_ALIGN.CENTER
    r1 = p1.add_run()
    r1.text = big_val
    r1.font.name = "Calibri"
    r1.font.size = PPt(26)
    r1.font.bold = True
    r1.font.color.rgb = accent
    p2 = tf.add_paragraph()
    p2.alignment = PP_ALIGN.CENTER
    p2.space_before = PPt(2)
    r2 = p2.add_run()
    r2.text = label
    r2.font.name = "Calibri"
    r2.font.size = PPt(10)
    r2.font.bold = True
    r2.font.color.rgb = C_NAVY


def _add_chevron_flow(sl, x, y, total_w, h, steps: list[str]):
    n = len(steps)
    gap = 0.08
    w = (total_w - gap * (n - 1)) / n
    for i, txt in enumerate(steps):
        shp = sl.shapes.add_shape(MSO_SHAPE.CHEVRON, PInches(x + i * (w + gap)), PInches(y), PInches(w), PInches(h))
        shp.fill.solid()
        shp.fill.fore_color.rgb = C_NAVY if i % 2 == 0 else C_TEAL
        shp.line.fill.background()
        tf = shp.text_frame
        tf.word_wrap = True
        p = tf.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        r = p.add_run()
        r.text = txt
        r.font.name = "Calibri"
        r.font.size = PPt(9.5)
        r.font.bold = True
        r.font.color.rgb = C_WHITE


def _add_card(sl, x, y, w, h, heading: str, bullets: list[str], accent=C_TEAL, bg_color=C_WHITE, head_color=C_NAVY):
    card = sl.shapes.add_shape(MSO_SHAPE.RECTANGLE, PInches(x), PInches(y), PInches(w), PInches(h))
    card.fill.solid()
    card.fill.fore_color.rgb = bg_color
    card.line.color.rgb = PRGBColor(0xCB, 0xD5, 0xE1)
    card.line.width = PPt(1)

    stripe = sl.shapes.add_shape(MSO_SHAPE.RECTANGLE, PInches(x), PInches(y), PInches(w), PInches(0.08))
    stripe.fill.solid()
    stripe.fill.fore_color.rgb = accent
    stripe.line.fill.background()

    tb = sl.shapes.add_textbox(PInches(x + 0.16), PInches(y + 0.14), PInches(w - 0.42), PInches(h - 0.24))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.auto_size = MSO_AUTO_SIZE.NONE
    tf.margin_left = PInches(0.02)
    tf.margin_right = PInches(0.08)
    tf.margin_top = PInches(0.02)
    tf.margin_bottom = PInches(0.02)
    p0 = tf.paragraphs[0]
    r0 = p0.add_run()
    r0.text = heading
    r0.font.name = "Calibri"
    r0.font.size = PPt(13.0)
    r0.font.bold = True
    r0.font.color.rgb = head_color

    for b in bullets:
        p = tf.add_paragraph()
        p.space_before = PPt(4.0)
        r = p.add_run()
        clean_b = b.replace("/", " / ")
        r.text = f"• {clean_b}" if not clean_b.startswith("•") else clean_b
        r.font.name = "Calibri"
        r.font.size = PPt(10.2)
        r.font.color.rgb = C_TEXT


def _add_link_pill(sl, x, y, w, label: str, target_file: str):
    pill = sl.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, PInches(x), PInches(y), PInches(w), PInches(0.36))
    pill.fill.solid()
    pill.fill.fore_color.rgb = C_NAVY
    pill.line.fill.background()
    tf = pill.text_frame
    tf.word_wrap = False
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = label
    r.font.name = "Calibri"
    r.font.size = PPt(9.5)
    r.font.bold = True
    r.font.color.rgb = C_WHITE
    r.hyperlink.address = target_file


def _add_table(sl, x, y, w, h, headers: list[str], rows: list[list[str]], font_sz: float = 9.5):
    tbl_shape = sl.shapes.add_table(1 + len(rows), len(headers), PInches(x), PInches(y), PInches(w), PInches(h))
    tbl = tbl_shape.table
    for c_i, htxt in enumerate(headers):
        cell = tbl.cell(0, c_i)
        cell.fill.solid()
        cell.fill.fore_color.rgb = C_NAVY
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = cell.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        r = p.add_run()
        r.text = htxt
        r.font.name = "Calibri"
        r.font.size = PPt(font_sz)
        r.font.bold = True
        r.font.color.rgb = C_WHITE

    for r_i, rdata in enumerate(rows, start=1):
        bg = C_WHITE if r_i % 2 == 1 else PRGBColor(0xEB, 0xF2, 0xF7)
        for c_i, val in enumerate(rdata):
            cell = tbl.cell(r_i, c_i)
            cell.fill.solid()
            cell.fill.fore_color.rgb = bg
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT
            r = p.add_run()
            r.text = str(val)
            r.font.name = "Calibri"
            r.font.size = PPt(font_sz - 0.3)
            r.font.color.rgb = C_TEXT
    return tbl


def build_pptx_presentation():
    prs = Presentation()
    prs.slide_width = PInches(13.333)
    prs.slide_height = PInches(7.5)

    # SLIDE 1: Cover Slide
    s1 = prs.slides.add_slide(prs.slide_layouts[6])
    bg = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, PInches(0), PInches(0), PInches(13.333), PInches(7.5))
    bg.fill.solid()
    bg.fill.fore_color.rgb = C_NAVY
    bg.line.fill.background()

    accent = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, PInches(0), PInches(0), PInches(0.32), PInches(7.5))
    accent.fill.solid()
    accent.fill.fore_color.rgb = C_TEAL
    accent.line.fill.background()

    tb1 = s1.shapes.add_textbox(PInches(0.9), PInches(1.1), PInches(11.4), PInches(3.2))
    tf1 = tb1.text_frame
    tf1.word_wrap = True
    p = tf1.paragraphs[0]
    r = p.add_run()
    r.text = "BBAT104 — FUNDAMENTALS OF TOTAL QUALITY MANAGEMENT"
    r.font.name = "Calibri"
    r.font.size = PPt(14)
    r.font.bold = True
    r.font.color.rgb = C_TEAL

    p2 = tf1.add_paragraph()
    p2.space_before = PPt(14)
    r2 = p2.add_run()
    r2.text = "Hospital Management System (HMS)"
    r2.font.name = "Calibri"
    r2.font.size = PPt(40)
    r2.font.bold = True
    r2.font.color.rgb = C_WHITE

    p3 = tf1.add_paragraph()
    p3.space_before = PPt(10)
    r3 = p3.add_run()
    r3.text = "From Stakeholder Requirements -> SRS -> Process Workflow -> Quality Controls -> Continuous Improvement\nAssigned Baseline System: Digit 2 (HMS)  |  Quality Goal: Q07 — Improve Data Accuracy"
    r3.font.name = "Calibri"
    r3.font.size = PPt(16)
    r3.font.color.rgb = PRGBColor(0xCB, 0xD5, 0xE1)

    _add_card(s1, 0.9, 4.65, 5.5, 2.0, "Presenter & Academic Record", [
        "Student: Ajay Bora (Roll No: 2410302008)",
        "Branch: B.Tech CSE — Section B (Session 2026–27)",
        "Institute: Amrapali Institute of Technology & Sciences, Haldwani",
        "Repository: BBAT104_TQM_2410302008",
    ], accent=C_TEAL)
    _add_card(s1, 6.7, 4.65, 5.7, 2.0, "Core TQM Philosophy", [
        "Hospital is the case domain; TQM is the method of thinking",
        "Deep End-to-End OPD Digital Journey before breadth",
        "NABH 6th Edition & ABDM-informed process governance",
        "100% synthetic data; measurable timestamp-driven KPIs",
    ], accent=C_TEAL)

    # SLIDE 2: Project Allotment & Quality Goal
    s2 = _new_slide(prs, "Course Project Allotment & Quality Goal (BBAT104)", "Baseline System Assignment (Digit 2) & Assigned Quality Goal Q07", 2, "REVIEW 1")
    _add_card(s2, 0.5, 1.35, 6.0, 2.65, "Baseline Assignment Rule (Roll No Ending in 8 -> Digit 2)", [
        "Assigned System: Hospital Management System (Digit 2)",
        "Core TQM Mission: Reduce patient wait times & prevent record duplication",
        "Primary Journey: OPD Appointment -> Check-in -> Consultation -> Prescription/Lab -> Billing -> Follow-up",
        "Guided by 16-Page HMS Baseline Guideline & 70-Mark BBAT104 Rubric",
    ])
    _add_card(s2, 6.8, 1.35, 6.0, 2.65, "Assigned Quality Goal: Q07 — Improve Data Accuracy", [
        "Feature 1: Input Masking (+91-XXXXX-XXXXX phone, 14-digit ABHA)",
        "Feature 2: Controlled Dropdown Lists (Blood Group, Dept, Shift, Reason)",
        "Feature 3: Real-Time Patient Autocomplete & Duplicate UHID Prevention",
        "Feature 4: Mandatory Confirmation Modals before Update/Delete",
        "Feature 5: Immutable Dual-Tier Audit Logs capturing every mutation",
    ])
    _add_table(s2, 0.5, 4.25, 12.3, 2.6,
               ["Milestone", "Marks", "COs", "Core TQM & Process Deliverables"],
               [
                   ["Review 1: Setup & SRS", "10", "CO1", "Repo, Stakeholder Register (39 roles), SRS, 6-Way RTM, SIPOC, Architecture"],
                   ["Review 2: Base System & Q07", "15", "CO1, CO2", "End-to-end OPD Journey + all 5 Q07 Poka-Yoke features + Negative Tests"],
                   ["Review 3: FMEA & Risk Audit", "15", "CO2", "21-Mode FMEA Workbook (>95% RPN reduction), CTQ Tree, HOQ Matrix"],
                   ["Review 4: SQC, PDCA & Viva", "30", "CO2, CO3", "Pareto 80/20, Fishbone, SPC/KPIs, PDCA Cycles 1–3, Live Demo & GitHub Health"],
               ])

    # SLIDE 3: Hospital Operational Pain Points (As-Is)
    s3 = _new_slide(prs, "Hospital Operational Problems (As-Is Baseline)", "Why hospitals need process-first TQM rather than isolated CRUD forms", 3, "PROBLEM")
    _add_card(s3, 0.5, 1.4, 3.9, 2.6, "1. Duplicate & Malformed Intake", [
        "Free-text phone & blood group fields cause typos",
        "Variant spellings create split patient UHIDs",
        "Fragmented history risks unsafe clinical care",
    ], accent=C_RED, bg_color=C_RED_BG, head_color=C_RED)
    _add_card(s3, 4.7, 1.4, 3.9, 2.6, "2. Scheduling & Queue Chaos", [
        "Concurrent booking causes double-booked slots",
        "Patients booked during doctor's approved leave",
        "Unscoped desks confuse room/floor routing",
    ], accent=C_RED, bg_color=C_RED_BG, head_color=C_RED)
    _add_card(s3, 8.9, 1.4, 3.9, 2.6, "3. Clinical & Lab Safety Gaps", [
        "Allergies, DDIs & duplicate drugs missed manually",
        "Unpaid lab tests processed (reagent leakage)",
        "Unverified lab reports released prematurely",
    ], accent=C_RED, bg_color=C_RED_BG, head_color=C_RED)
    _add_card(s3, 0.5, 4.3, 6.0, 2.5, "4. Bed, Equipment & Billing Friction", [
        "Concurrent bed allocation & missing isolation locks",
        "Expired/unverified insurance cards billed cashless",
        "Uncalibrated or damaged ward equipment re-issued",
    ], accent=C_AMBER, bg_color=C_AMBER_BG, head_color=C_AMBER)
    _add_card(s3, 6.8, 4.3, 6.0, 2.5, "5. Invisible Turnaround & Quality Drift", [
        "Wait times and Lab TAT guessed instead of measured",
        "Low patient feedback not escalated to CAPA",
        "Statutory hospital licence renewals missed silently",
    ], accent=C_AMBER, bg_color=C_AMBER_BG, head_color=C_AMBER)

    # SLIDE 4: Measurable TQM Targets
    s4 = _new_slide(prs, "Measurable Quality Targets Aligned with TQM", "Every target is derived from stored operational timestamps or empirical audits", 4, "TARGETS")
    _add_table(s4, 0.5, 1.35, 12.3, 5.45,
               ["TQM Target Area", "Operational Formula / Basis", "Target Threshold", "Responsible Owner Roles"],
               [
                   ["Data Accuracy (Q07)", "Phone/Blood-group typos & duplicate UHIDs", "0% format errors; 0 duplicates", "Receptionist, Quality Manager"],
                   ["OPD Waiting Time", "Desk Called Time - Patient Check-in Time", "<= 30 minutes", "OPD Desk Attendant, Hospital Manager"],
                   ["Doctor Cycle Time", "Consultation End - Consultation Start", "<= 15 minutes", "Doctor, Hospital Manager"],
                   ["Lab Turnaround Time", "Pathologist Verified - Sample Collected", "<= 240 minutes (4 hrs)", "Lab Technician, Quality Manager"],
                   ["Billing Turnaround Time", "First Payment Time - Bill Created Time", "<= 30 minutes", "Cashier, Finance Admin"],
                   ["Bed Turnaround Time", "Bed Ready Time - Patient Vacated Time", "<= 60 minutes", "Housekeeping, Ward Manager"],
                   ["CAPA Overdue Rate", "Overdue Open CAPAs / Total Open CAPAs", "<= 10% (48h auto-CAPA)", "Quality Manager, Hospital Manager"],
                   ["FMEA Risk Reduction", "(Initial RPN - Revised RPN) / Initial RPN", "> 90% RPN reduction", "All Operational Module Owners"],
               ], font_sz=10.0)

    # SLIDE 5: Literature Review (NABH & ABDM)
    s5 = _new_slide(prs, "Literature Review: NABH 6th Ed. & ABDM Context", "Benchmarking hospital accreditation standards and Indian digital health design", 5, "LITERATURE")
    _add_table(s5, 0.5, 1.35, 7.6, 5.45,
               ["NABH Chapter", "Hospital Quality Focus Applied in HMS"],
               [
                   ["AAC (Access & Continuity)", "Permanent UHID, duplicate check, structured follow-up queue"],
                   ["COP (Care of Patients)", "Patient 360 timeline, NEWS2 alerts, OT WHO checklist"],
                   ["MOM (Medication Mgmt)", "Allergy, DDI, duplicate-therapy & max-dose prescribing locks"],
                   ["PRE (Patient Rights)", "Transparent itemized bills & self-service Patient Portal"],
                   ["HIC/IPC (Infection Control)", "HAI surveillance & enforced Isolation bed lock"],
                   ["PSQ & ROM (Safety & Mgmt)", "Live timestamp KPIs, CAPA SLAs, executive dashboards"],
                   ["FMS & HRM (Facilities & HR)", "Equipment calibration lock, 60/30/7d licences, doctor leave block"],
                   ["IMS (Information Mgmt)", "34-role server-enforced access, audit chain, backup SOP"],
               ], font_sz=9.5)
    _add_card(s5, 8.35, 1.35, 4.45, 2.6, "ABDM & Identifier Design", [
        "UHID: Internal permanent hospital key (UHID-2026-XXXXXX)",
        "ABHA: 14-digit national digital health identifier (interoperable)",
        "Government ID: Masked KYC only — never used as primary key",
        "100% synthetic data for academic prototype safety",
    ])
    _add_card(s5, 8.35, 4.15, 4.45, 2.65, "Honest Accreditation Boundary", [
        "Project is NABH-informed, not claiming NABH accreditation",
        "Benchmarked against clinician-built Indian digital hospitals",
        "ABDM / FHIR / UPI / DICOM boundaries documented honestly",
    ], bg_color=C_MINT)

    # SLIDE 6: Stakeholder Identification (39 Roles + Quadrant Chart)
    s6 = _new_slide(prs, "Stakeholder Identification & Power-Interest Matrix (39 Roles)", "34 internal HMS roles + 5 external regulators, payers, and vendors", 6, "STAKEHOLDERS")
    q_img = Path("docs/stakeholder_quadrant_chart.png")
    if q_img.exists():
        s6.shapes.add_picture(str(q_img), PInches(0.45), PInches(1.35), width=PInches(6.1))
    _add_card(s6, 6.75, 1.35, 5.95, 2.65, "Manage Closely (17) & Keep Satisfied (4)", [
        "Manage Closely: Doctor, Telemed, Nurse, Ward, OT, Rad, Blood, IPC, Hosp/Quality/Finance/HR/Sys Admin, Compliance, TPA, PM-JAY",
        "Keep Satisfied: Hospital Owner (zero-PII), NABH Assessor, ABDM Auditor, GST Auditor",
    ])
    _add_card(s6, 6.75, 4.2, 5.95, 2.2, "Keep Informed (12) & Monitor (6)", [
        "Keep Informed: Patient, Reception, OPD Desk, Cashier, Lab, Biomed, Store, MRD, Housekeeping, CSSD, Ambulance, Demo Evaluator",
        "Monitor: Dietitian, Physio, Security, Mortuary, Vendor Support & Suppliers",
    ], bg_color=C_MINT)
    _add_link_pill(s6, 6.75, 6.52, 5.95, "Open Stakeholder & FMEA Sheet (TQM_HMS_Stakeholder_Process_FMEA.xlsx) ->", "TQM_HMS_Stakeholder_Process_FMEA.xlsx")

    # SLIDE 7: Role Execution Pipelines
    s7 = _new_slide(prs, "Review 1: Core Role Execution Pipelines", "How frontline hospital roles hand off work without duplication or leakage", 7, "PROCESS FLOW")
    _add_table(s7, 0.5, 1.35, 12.3, 5.45,
               ["Role", "Step-by-Step Operational Pipeline", "Key Hand-Off & Gate"],
               [
                   ["Receptionist", "Search patient -> Verify no duplicate UHID -> Register/Select -> Book available doctor slot", "Approved leave & slot lock"],
                   ["OPD Desk Attendant", "View dept-scoped arrivals -> Assign triage priority -> Print <DEPT>-NNN token -> Call next", "Dept scope + zero-PII board"],
                   ["Triage / Ward Nurse", "Record vitals -> Auto NEWS2 -> MAR & Missing-Dose alerts -> PRN guard -> ISBAR handover", "Bounds + PRN interval + issue lock"],
                   ["Doctor", "Review 360 timeline & decisions -> In-house/ext referrals -> Prescribe -> Sign Discharge Summary", "Allergy/DDI/max-dose + sign-off"],
                   ["Cashier / TPA Desk", "Verify coverage card -> Preview payer/GST split -> Apply capped discount -> Collect patient share", "Expired card & SoD block"],
                   ["Lab Technician", "Check billing gate -> Collect sample -> Mark Accepted at bench -> Process -> Pathologist Verify -> Release", "SR-LAB-05 & verify gate"],
                   ["Quality Manager", "Monitor timestamp KPIs -> Tag operational vs audit checksheets -> Run SPC/Pareto -> Close CAPA", "48h auto-CAPA on rating <= 2"],
               ], font_sz=9.5)

    # SLIDE 8: Layered Process Governance
    s8 = _new_slide(prs, "Layered Process Governance & Authority Blueprint", "No frontline desk can bypass business rules or tamper with permanent records", 8, "GOVERNANCE")
    _add_chevron_flow(s8, 0.5, 1.32, 12.3, 0.72, [
        "Tier 1: Frontline Desk", "Tier 2: Authority Gate", "Tier 3: Poka-Yoke Rules", "Tier 4: Registers & Audit"
    ])
    _add_card(s8, 0.5, 2.22, 2.9, 3.3, "1. Frontline Desk", [
        "Reception, OPD Desk, Nursing, Lab, Billing, Biomedical",
        "Guided forms with Q07 input masks & dropdowns",
        "Department-scoped visibility (<DEPT>-NNN)",
        "Zero-PII public waiting room board",
    ])
    _add_card(s8, 3.63, 2.22, 2.9, 3.3, "2. Authority Gate", [
        "34-role deny-by-default permissions",
        "Server-enforced patient-scope isolation",
        "Break-glass emergency read requires reason",
        "Admin cannot edit clinical notes/Rx",
    ])
    _add_card(s8, 6.76, 2.22, 2.9, 3.3, "3. Poka-Yoke Rules", [
        "Duplicate UHID & concurrent slot locks",
        "Allergy, DDI, duplicate & max-dose stops",
        "Unpaid-lab gate (SR-LAB-05) & verify lock",
        "Four-Eyes SoD approvals for waivers",
    ])
    _add_card(s8, 9.9, 2.22, 2.9, 3.3, "4. Audit & KPIs", [
        "Normalized operational registers",
        "Tamper-evident audit chain (actor/time)",
        "Live timestamp KPI calculation",
        "Auto-CAPA (48h SLA) on low ratings",
    ], bg_color=C_MINT)
    _add_card(s8, 0.5, 5.7, 12.3, 1.15, "Core Governance Principle (Guideline Sec. 11 & 14)", [
        "Security is never hidden-button only: every role boundary, workflow gate, and Four-Eyes approval is enforced before any record is saved.",
    ], bg_color=C_MINT)

    # SLIDE 9: Process & Service Requirements (SRS)
    s9 = _new_slide(prs, "Process & Service Requirements Specification (SRS)", "Numbered, testable operational requirements mapped to verification checks", 9, "SRS")
    _add_table(s9, 0.5, 1.35, 12.3, 5.05,
               ["Req. ID", "Testable Operational Requirement Statement", "Priority", "Verification"],
               [
                   ["SR-PAT-001/002", "Generate permanent UHID & block duplicate patient registration unless audited override given.", "P0", "Duplicate 409 check"],
                   ["SR-APT-001/003", "Derive slots from doctor schedule; block double-booking and approved doctor leave dates.", "P0", "Concurrency & leave check"],
                   ["SR-OPD-001/002", "Scope OPD desks to assigned department; issue <DEPT>-NNN slips & zero-PII waiting board.", "P0", "Dept isolation check"],
                   ["SR-CLN-001/002", "Record structured multi-diagnoses, follow-ups, and enforce allergy/DDI/duplicate-Rx stops.", "P0", "Safety conflict check"],
                   ["SR-LAB-001/005", "Block unpaid lab collection (SR-LAB-05), enforce Accepted receipt, and block unverified release.", "P0", "State machine check"],
                   ["SR-BIL-001/INS", "Reconcile itemized bill lines, payments, verified coverage split, discount caps, and GST.", "P0/P2", "Ledger reconciliation"],
                   ["SR-BED-001/002", "Prevent concurrent double bed allocation and block routine admission into Isolation beds.", "P1", "Bed lock check"],
                   ["SR-QI-001/EQ", "Compute timestamp KPIs, enforce equipment commissioning/calibration, and alert licence expiry.", "P1/P2", "KPI & alert check"],
               ], font_sz=9.5)
    _add_link_pill(s9, 0.5, 6.52, 6.2, "Open Linked Stakeholder VOC & SRS Sheet (TQM_HMS_Stakeholder_Process_FMEA.xlsx) ->", "TQM_HMS_Stakeholder_Process_FMEA.xlsx")

    # SLIDE 10: Honest Scope & Coverage Map
    s10 = _new_slide(prs, "Honest Scope & Prioritization (P0–P4 Coverage Map)", "Deep OPD & Clinical Safety focus; zero overclaiming on prototypes or stubs", 10, "SCOPE")
    _add_card(s10, 0.5, 1.4, 5.9, 2.55, "Deeply Engineered (10 P0/P1 Areas)", [
        "Patient Registration & UHID, OPD Scheduling & Leave Block",
        "OPD Queue & Tokens, Consultation/EMR & Follow-ups",
        "Medication Safety, Laboratory LIS, Itemized Billing & Payments",
        "Quality/CAPA, Live KPIs & 34-Role Security/Audit/Backup",
    ])
    _add_card(s10, 6.8, 1.4, 6.0, 2.55, "Working Operational Modules (14 Areas)", [
        "Emergency/Triage (NEWS2), IPD Admission/Discharge Sign-Off, Isolation",
        "Nursing MAR (Missing-Dose Alerts, PRN Guard, ISBAR Handover), Referrals",
        "Radiology, Blood Bank, OT (WHO), TPA/GST, Consent, Equipment, Licences & IT Downtime",
    ])
    _add_card(s10, 0.5, 4.2, 5.9, 2.55, "Breadth Prototypes (6 Areas)", [
        "ICU Monitoring Logs, Diet & Nutrition Orders",
        "Infection Control Checklists, General Store Requisitions",
        "Physiotherapy/Dialysis/Maternity/Vaccination & Mortuary",
    ], accent=C_AMBER, bg_color=C_AMBER_BG, head_color=C_AMBER)
    _add_card(s10, 6.8, 4.2, 6.0, 2.55, "Simulated & Out-of-Scope (Honest Boundaries)", [
        "Simulated (badged): Online UPI QR, DICOM viewer, SMS/Video, PM-JAY card verification",
        "Not Built (Out of Scope): Retail Pharmacy stock dispensing (replaced by Drug Formulary & external Rx print)",
    ], accent=C_RED, bg_color=C_RED_BG, head_color=C_RED)

    # SLIDE 11: Five Q07 Poka-Yoke Controls
    s11 = _new_slide(prs, "Five Core Q07 Mistake-Proofing (Poka-Yoke) Controls", "Preventing human data-entry and workflow errors before they enter hospital records", 11, "Q07 POKA-YOKE")
    _add_table(s11, 0.5, 1.35, 12.3, 5.45,
               ["#", "Q07 Control", "Operational Problem Prevented", "Measured Hospital Impact"],
               [
                   ["1", "Input Masking", "Malformed phone numbers & invalid 14-digit ABHA IDs", "Phone formatting errors dropped from 5 to 0"],
                   ["2", "Controlled Dropdown Lists", "Free-text blood group, department & discount-reason typos", "Categorical spelling errors reduced to 0%"],
                   ["3", "Patient Autocomplete & Dup Check", "Duplicate UHID creation from variant name/phone entry", "Duplicate registrations intercepted before save (409)"],
                   ["4", "Confirmation Modals", "Accidental update or deletion of active patient/billing records", "Zero unintended record mutations"],
                   ["5", "Dual-Tier Audit Logs", "Silent unattributed edits to clinical, billing, or admin records", "100% mutation traceability (actor, role, timestamp)"],
               ], font_sz=10.0)

    # SLIDE 12: Connected Hospital Registers
    s12 = _new_slide(prs, "Connected Hospital Operational Registers", "Normalized relational registers preventing isolated data silos", 12, "DATA MODEL")
    _add_card(s12, 0.5, 1.35, 3.9, 4.1, "OPD & Clinical Registers", [
        "Patient Master & Identifier Register (UHID + masked ABHA)",
        "Doctor Schedule & Approved Leave Register",
        "Appointment & Status Transition History",
        "Department OPD Queue & <DEPT>-NNN Tokens",
        "Encounter, Multi-Diagnosis, Referrals & Decision History",
        "Prescription, Drug Formulary & Versioned Patient Consent",
        "MAR Missing-Dose Alerts, PRN Guards & IT Downtime Log",
    ])
    _add_card(s12, 4.7, 1.35, 3.9, 4.1, "Diagnostics & Inpatient Registers", [
        "Lab Order, Specimen Custody (Accepted) & Result",
        "Radiology Order, Findings & 15m Critical Alerts",
        "Blood Bank Donor, Component & Crossmatch Log",
        "Ward, Bed, Isolation & Status History",
        "Admission, Transfer & Nursing MAR Log",
        "OT Schedule & WHO Surgical Safety Checklist",
    ])
    _add_card(s12, 8.9, 1.35, 3.9, 4.1, "Revenue, Assets & Quality", [
        "Itemized Bill Lines, Payments & Tax Credit Notes",
        "Coverage Cards, Claims, Docs & GST Rules",
        "Equipment PO, GRN, Movement & Calibration Log",
        "Statutory Hospital Licences & Inspection Pack",
        "Quality Goals, Incidents & 48h CAPA Register",
        "Defect Checksheet & Tamper-Evident Audit Log",
    ], bg_color=C_MINT)
    _add_card(s12, 0.5, 5.65, 12.3, 1.2, "Relational Design Compliance (Guideline Sec. 12)", [
        "No flat 'one huge patient table': encounters, diagnoses, follow-ups, bill items, payments, and status histories are cleanly normalized with UHID as internal key.",
    ], bg_color=C_MINT)

    # SLIDE 13: Transaction Integrity & Cross-Register Validation
    s13 = _new_slide(prs, "Transaction Integrity & Cross-Register Validation", "All-or-nothing operational handoffs across billing, lab, beds, and equipment", 13, "INTEGRITY")
    _add_card(s13, 0.5, 1.4, 6.0, 2.55, "1. Atomic Billing & Payment Write-Through", [
        "Invoice header, itemized lines, and payment ledger update together",
        "Approved discounts & proportional GST credit notes stay reconciled",
        "Idempotency keys prevent accidental duplicate payment posting",
    ])
    _add_card(s13, 6.8, 1.4, 6.0, 2.55, "2. Concurrent Slot & Bed Locking", [
        "Single-booking slot lock rejects simultaneous appointments (409)",
        "Single-active-admission bed lock prevents double bed assignment",
        "Single-open-issue equipment lock prevents double ward checkout",
    ])
    _add_card(s13, 0.5, 4.2, 6.0, 2.55, "3. Revenue-to-Lab Gate (SR-LAB-05)", [
        "Self-pay unpaid lab orders cannot enter specimen collection",
        "Verified cashless/PM-JAY bills authorize lab & radiology cleanly",
        "Expired or unverified coverage cards remain blocked",
    ])
    _add_card(s13, 6.8, 4.2, 6.0, 2.55, "4. Status History & Authorship", [
        "Every appointment, lab, bed, admission, and claim transition logged",
        "Created-by, updated-by, and timestamp preserved on core records",
        "24-hour Patient Merge Undo protects against merge mistakes",
    ])

    # SLIDE 14: Role-Based Access & Separation of Duties
    s14 = _new_slide(prs, "Role-Based Access & Separation of Duties (SoD)", "34 server-enforced roles + Four-Eyes approval prevents single-actor abuse", 14, "RBAC & SOD")
    _add_table(s14, 0.5, 1.35, 12.3, 5.45,
               ["Role Domain", "Permitted Operational Actions", "Enforced Hard Boundary (Deny by Default)"],
               [
                   ["Front Office (Reception, OPD Desk)", "UHID intake, slot booking, dept-scoped check-in & token slips", "Cannot view/edit clinical SOAP notes or prescribe"],
                   ["Clinicians (Doctor, Telemedicine)", "Assigned encounters, diagnoses, safe Rx, lab orders, follow-ups", "Cannot alter verified lab results or hospital bills"],
                   ["Nursing (Nurse, Ward & OT Mgr)", "Vitals, MAR, bed/isolation management, WHO OT checklist, equipment", "Cannot author doctor prescriptions or discharge bills"],
                   ["Diagnostics (Lab, Radiology, Blood)", "Sample receipt (Accepted), result entry, verify & release, crossmatch", "Cannot process unpaid self-pay tests or edit Rx"],
                   ["Revenue (Cashier, TPA, Finance Admin)", "Billing, coverage verification, claims, discount/GST governance", "Cannot view clinical diagnosis text or edit medical charts"],
                   ["Governance (Admin, Owner, Quality)", "Users, licences, quality goals, CAPA, zero-PII executive views", "Cannot self-approve waivers (Four-Eyes SoD) or edit clinical notes"],
               ], font_sz=9.5)

    # SLIDE 15: Ergonomic Workstation Design
    s15 = _new_slide(prs, "Ergonomic Multi-Device Hospital Workstation Design", "Designed for busy OPD counters, bedside tablets, and zero-PII waiting halls", 15, "USABILITY")
    _add_card(s15, 0.5, 1.35, 3.9, 3.8, "Multi-Device Responsive", [
        "Desktop (1440px): Collapsible sidebar, patient banner, multi-column cards",
        "Tablet (820px): Adaptive bedside/ward layout for nurses & doctors",
        "Mobile (390px): Off-canvas drawer & clean single-column cards",
    ])
    _add_card(s15, 4.7, 1.35, 3.9, 3.8, "Visual & Accessibility Standards", [
        "Light & Dark themes meeting WCAG AA >= 4.5:1 contrast",
        "Core tasks completed in <= 5 clicks across primary roles",
        "Coloured text status badges (never colour alone)",
    ])
    _add_card(s15, 8.9, 1.35, 3.9, 3.8, "Department & Privacy Ergonomics", [
        "OPD Desk sees only own department's doctors, queue & follow-ups",
        "One-click Print Token (<DEPT>-NNN + Room/Floor)",
        "Public Waiting Display hides patient names (zero-PII tokens)",
    ], bg_color=C_MINT)
    _add_kpi_stat(s15, 0.5, 5.4, 2.9, 1.4, "<= 5", "Clicks for Core Tasks", C_NAVY)
    _add_kpi_stat(s15, 3.63, 5.4, 2.9, 1.4, ">= 44px", "Mobile Touch Targets", C_TEAL)
    _add_kpi_stat(s15, 6.76, 5.4, 2.9, 1.4, "4.5 : 1", "WCAG AA Contrast", C_NAVY)
    _add_kpi_stat(s15, 9.9, 5.4, 2.9, 1.4, "0 px", "Horizontal Overflow", C_TEAL)

    # SLIDE 16: End-to-End OPD To-Be Workflow
    s16 = _new_slide(prs, "End-to-End OPD Digital Journey (12-Stage To-Be Chain)", "Coherent patient flow eliminating waiting waste, re-entry, and hand-off failures", 16, "OPD WORKFLOW")
    _add_card(s16, 0.5, 1.4, 6.0, 2.55, "Phase I: Arrival & Queue (Stages 1–4)", [
        "1. Patient Search & Duplicate Check -> Permanent UHID",
        "2. Schedule-Derived Slot Booking (approved leave blocked)",
        "3. Dept-Scoped OPD Desk Check-in -> <DEPT>-NNN Token Slip",
        "4. Triage Vitals Entry -> Physiological bounds & NEWS2 check",
    ])
    _add_card(s16, 6.8, 1.4, 6.0, 2.55, "Phase II: Clinical & Orders (Stages 5–8)", [
        "5. Doctor Reviews 360 Longitudinal Timeline",
        "6. Encounter with Structured Multi-Diagnosis & Follow-up Date",
        "7. Safe Prescribing (Allergy, DDI, Duplicate & Max-Dose check)",
        "8. Diagnostic Lab / Radiology Order Linked to Encounter",
    ])
    _add_card(s16, 0.5, 4.2, 12.3, 2.55, "Phase III: Billing, Diagnostics & Continuity (Stages 9–12)", [
        "9. Itemized Billing with Live Coverage Preview (PM-JAY / Insurance Co-pay / GST) & Capped Discount",
        "10. Payment Ledger / Insurance Pending Authorizes Lab (SR-LAB-05) -> Collected -> Accepted -> Verified -> Released",
        "11. Patient Views Released Reports, Prescriptions & Invoices in Self-Service Portal",
        "12. Follow-up Due Queue & 24–48h Reminders Ensure Zero Lost Chronic Reviews",
    ], bg_color=C_MINT)

    # SLIDE 17: Controlled State Machines
    s17 = _new_slide(prs, "Controlled Hospital State Machines", "Every state transition records actor, reason, and timestamp", 17, "STATE MACHINES")
    _add_card(s17, 0.5, 1.4, 12.3, 1.65, "Appointment Lifecycle", [
        "Scheduled / Confirmed -> Checked-in -> Waiting -> In consultation -> Completed  (or Cancelled / No-show)",
        "Leave approval notifies overlapping appointments without silent auto-cancellation; slot lock blocks double booking.",
    ])
    _add_card(s17, 0.5, 3.3, 12.3, 1.65, "Laboratory Specimen & Report Lifecycle", [
        "Ordered -> Billing Pending -> Paid / Verified Coverage -> Sample Pending -> Collected -> Accepted -> Processing -> Verified -> Released",
        "Unpaid self-pay orders blocked at collection; unverified results blocked at release; 15m critical-value SLA alert.",
    ])
    _add_card(s17, 0.5, 5.2, 12.3, 1.65, "Inpatient Bed & Insurance Claim Lifecycles", [
        "Bed: Available -> Reserved -> Occupied -> Cleaning -> Available  (plus Maintenance / Isolation lock)",
        "Claim: Pre-auth requested -> Approved / Query / Rejected -> Claim submitted (doc checklist) -> Settled / Partial",
    ])

    # SLIDE 18: Worked Traceability Proof (TQM Chain)
    s18 = _new_slide(prs, "Worked Proof: Complete TQM Chain (Guideline Sec. 25)", "Traceable end-to-end example: Eliminating Duplicate Patient Registrations", 18, "TQM CHAIN")
    _add_table(s18, 0.5, 1.35, 12.3, 5.45,
               ["TQM Chain Step", "Applied Evidence in HMS Project"],
               [
                   ["1. Stakeholder Voice", "Patient & Receptionist need zero repeat registrations and unified medical history."],
                   ["2. Requirement (SRS)", "SR-PAT-002: System shall search matching patient before creating a new UHID."],
                   ["3. Process & Risk (FMEA)", "Registration Intake -> FM-03 Duplicate Patient (Initial RPN = 252)."],
                   ["4. Prevention (Poka-Yoke)", "Live autocomplete + server-side name/DOB/phone duplicate check (409) + audited override."],
                   ["5. Transaction & KPI", "Checksheet logged 3 duplicate-risk entries; live Data Quality Index (DQI) & duplicate rate."],
                   ["6. Abnormality -> RCA -> CAPA", "Pareto showed Data Entry + Validation = 84.8%; Fishbone isolated free-text & missing pre-check."],
                   ["7. Verification & Improvement", "PDCA Cycle 1 & 3 reduced FM-03 RPN from 252 to 14 (94.4% reduction); 24h Merge Undo added."],
               ], font_sz=9.8)

    # SLIDE 19: Clinical Safety Net
    s19 = _new_slide(prs, "Clinical Safety Net & Prescribing Guards", "Proactive mistake-proofing protecting patients from medication and vitals risks", 19, "CLINICAL SAFETY")
    _add_card(s19, 0.5, 1.4, 6.0, 2.55, "Prescribing Safety Checks", [
        "Allergy Cross-Check against patient allergy profile",
        "Drug-Drug Interaction (DDI) & Duplicate Therapy detection",
        "Maximum Daily Dose bound verification",
        "Requires documented override reason before proceeding",
    ])
    _add_card(s19, 6.8, 1.4, 6.0, 2.55, "NEWS2, Nursing MAR & PRN Safety", [
        "Physiological range bounds + auto NEWS2 score on vitals",
        "Medication History (MAR), Missing Dose Alerts & PRN interval/24h guard",
        "ISBAR Shift Handover + Code Red 15m/30m emergency escalation",
    ])
    _add_card(s19, 0.5, 4.2, 6.0, 2.55, "Critical SLA & Discharge Sign-Off", [
        "Panic lab & critical radiology alerts (15m clinician SLA)",
        "Doctor-approved Discharge Summary sign-off & in-house/external referrals",
        "Versioned patient consent & 24h Patient Merge Undo safety",
    ])
    _add_card(s19, 6.8, 4.2, 6.0, 2.55, "Follow-up & IT Downtime Continuity", [
        "Structured Follow-up Due queue (24–48h in-app reminders)",
        "Integrity-checked SQLite backups + IT Downtime & back-entry sync log",
        "Chronological clinical decision & override audit history",
    ])

    # SLIDE 20: Revenue Cycle, Insurance & GST
    s20 = _new_slide(prs, "Revenue Cycle, Insurance (PM-JAY/TPA) & GST Governance", "Transparent payer splits, four-eyes discount control, and tax compliance", 20, "BILLING & TPA")
    _add_card(s20, 0.5, 1.4, 6.0, 2.55, "Inline Coverage & Live Payer Split", [
        "Masked card numbers (last 4 digits) on lists & printed invoices",
        "TPA Verification Queue (Simulated) with Unverified badge count",
        "PM-JAY covered packages set patient share = 0; Co-pay & sum-insured caps applied identically in preview & bill",
    ])
    _add_card(s20, 6.8, 1.4, 6.0, 2.55, "Claims Lifecycle & Receivables", [
        "Expired/unverified cards blocked from cashless unless TPA overrides",
        "Mandatory Claim Document Checklist before submission",
        "Settlement records UTR, deductions & closes ageing receivable",
    ])
    _add_card(s20, 0.5, 4.2, 6.0, 2.55, "Governed Discounts (Four-Eyes SoD)", [
        "Role limits: Cashier (5% / 500), Hospital Mgr (20%), Finance Admin (100%)",
        "Requests above limit route to Four-Eyes approval queue",
        "Hospital-wide Discounts Switch + PM-JAY covered-line protection",
    ])
    _add_card(s20, 6.8, 4.2, 6.0, 2.55, "Configurable GST & Refunds", [
        "Default GST Exempt; configurable HSN/SAC & CGST/SGST/IGST rules",
        "Proportional tax reversal via credit-note refund entries",
        "Hospital GSTIN & Licence No. printed on sequential tax invoices",
    ])

    # SLIDE 21: Biomedical Equipment & Statutory Licences
    s21 = _new_slide(prs, "Biomedical Equipment Lifecycle & Hospital Licences", "Asset custody from PO/GRN to ward checkout, plus statutory inspection readiness", 21, "ASSETS & LICENCES")
    _add_card(s21, 0.5, 1.35, 6.0, 3.85, "Biomedical Equipment Lifecycle", [
        "Incoming POs with automatic Delayed flag past expected date",
        "GRN Receipt creates unit-level asset tags in Receiving Store",
        "Mandatory Biomedical Commissioning gate before ward use",
        "Nurse Equipment Desk: Issue/Return with single-open-issue lock",
        "Calibration-overdue blocked; damaged return opens repair ticket",
    ])
    _add_card(s21, 6.8, 1.35, 6.0, 3.85, "Statutory Licences & Quality Goals", [
        "Tracks NABH, NABL, AERB Radiology, Blood Bank, PCPNDT, Fire NOC, Biomedical Waste & Pollution consents",
        "Legal holder name, responsible person & authority contact recorded",
        "Automated 60 / 30 / 7-day & expiry alerts to Admin & Compliance",
        "Printable A4 Inspection Pack (Licences + Equipment Calibration)",
        "Admin > Quality Goals tracks live KPI targets vs actuals",
    ], bg_color=C_MINT)
    _add_kpi_stat(s21, 0.5, 5.4, 2.9, 1.4, "<= 5%", "Overdue Calibration Target", C_NAVY)
    _add_kpi_stat(s21, 3.63, 5.4, 2.9, 1.4, ">= 85%", "Supplier On-Time Delivery", C_TEAL)
    _add_kpi_stat(s21, 6.76, 5.4, 2.9, 1.4, "60/30/7d", "Licence Expiry Alert Tiers", C_NAVY)
    _add_kpi_stat(s21, 9.9, 5.4, 2.9, 1.4, "0", "Overdue Equipment Returns", C_TEAL)

    # SLIDE 22: Pareto & Fishbone
    s22 = _new_slide(prs, "TQM Quality Analytics: Pareto (80/20) & Fishbone", "Separating operational data-entry defects from software audit findings", 22, "SQC ANALYTICS")
    _add_card(s22, 0.5, 1.35, 6.0, 3.85, "Pareto Analysis (80/20 Vital Few)", [
        "15 operational intake/appointment/billing logs = 33 total defects",
        "Data Entry (14, 42.4%) + Validation (14, 42.4%) = 28/33 (84.8%)",
        "Just 2 of 4 categories cross the 80% Pareto threshold",
        "Software audit findings tagged separately in their own Pareto chart",
        "Post-Q07 controls reduced operational intake defects by 100%",
    ])
    _add_card(s22, 6.8, 1.35, 6.0, 3.85, "Ishikawa (Fishbone) 4M Root Causes", [
        "People: Peak-hour rush & operator fatigue at registration desk",
        "Process: Missing duplicate pre-check & uncoupled billing-lab flow",
        "Forms / Controls: Free-text phone/blood fields & missing confirm steps",
        "Measurement: Absence of live timestamp KPIs & defect checksheets",
        "Every Fishbone branch mapped directly to a Q07 / FMEA countermeasure",
    ], bg_color=C_MINT)
    _add_kpi_stat(s22, 0.5, 5.4, 2.9, 1.4, "84.8%", "Vital Few (28 / 33 Defects)", C_NAVY)
    _add_kpi_stat(s22, 3.63, 5.4, 2.9, 1.4, "100%", "Post-Q07 Intake Reduction", C_TEAL)
    _add_kpi_stat(s22, 6.76, 5.4, 2.9, 1.4, "4M", "Fishbone Root-Cause Pillars", C_NAVY)
    _add_kpi_stat(s22, 9.9, 5.4, 2.9, 1.4, "2 Charts", "Operational vs Audit Pareto", C_TEAL)

    # SLIDE 23: SPC & Operational KPIs
    s23 = _new_slide(prs, "Statistical Process Control (SPC) & Timestamp KPIs", "Measuring stability and turnaround strictly from stored event timestamps", 23, "SPC & KPIS")
    _add_card(s23, 0.5, 1.4, 5.8, 2.55, "SPC c-Chart & Six Sigma Capability", [
        "Operational defect checksheet drives live SPC c-chart (UCL/CL/LCL)",
        "Post-intervention points remain strictly In Control",
        "DPMO & Process Sigma calculated from operational yield",
    ])
    _add_card(s23, 6.6, 1.4, 6.2, 2.55, "Auto-CAPA & Quality Loop", [
        "Patient satisfaction ratings <= 2 trigger auto-CAPA (48h SLA)",
        "CAPA Overdue Rate monitors open overdue actions (<= 10%)",
        "Quality Goals dashboard compares target vs live KPI actuals",
    ])
    _add_table(s23, 0.5, 4.2, 12.3, 2.6,
               ["KPI", "Timestamp Derivation", "Threshold"],
               [
                   ["OPD Waiting Time / Doctor Cycle", "Called - Checked-in (<=30m)  |  Completed - Started (<=15m)", "<= 30m / <= 15m"],
                   ["Lab TAT / Billing TAT / Bed TAT", "Verified - Collected (<=240m) | Paid - Created (<=30m) | Ready - Vacated (<=60m)", "<= 240m / 30m / 60m"],
                   ["Equipment & Claims KPIs", "Overdue Calib <= 5% | On-Time Delivery >= 85% | Overdue Returns = 0", "Live operational feed"],
               ], font_sz=9.5)

    # SLIDE 24: Deming PDCA Cycles 1-3
    s24 = _new_slide(prs, "Deming PDCA Continuous Improvement (Cycles 1, 2 & 3)", "Iterative quality improvement verified with before/after measurements", 24, "PDCA CYCLES")
    _add_card(s24, 0.5, 1.35, 3.9, 3.9, "Cycle 1: Data Entry (Q07)", [
        "PLAN: Pareto showed 84.8% defects in Data Entry & Validation",
        "DO: Deployed Input Masks, Dropdowns, Autocomplete, Confirm Modals & Audit Logs",
        "CHECK: Phone errors 5 -> 0; Phone RPN 280 -> 8 (97.1% drop)",
        "ACT: Standardized Q07 controls across all HMS forms",
    ])
    _add_card(s24, 4.7, 1.35, 3.9, 3.9, "Cycle 2: Clinical & Concurrency", [
        "PLAN: Identified double-booking, unpaid lab leakage & duplicate UHIDs",
        "DO: Added slot locks, SR-LAB-05 gate, verify-before-release & timestamp KPIs",
        "CHECK: 0% double-bookings; 100% unpaid lab block; 100% dup interception",
        "ACT: Added Backup/Restore drill & Downtime SOP",
    ])
    _add_card(s24, 8.9, 1.35, 3.9, 3.9, "Cycle 3: Governance & Safety Net", [
        "PLAN: Needed Four-Eyes SoD, NEWS2, DDI checks & asset governance",
        "DO: Built SoD queue, NEWS2, 15m critical SLA, DDI/max-dose, equipment/licences",
        "CHECK: >96% RPN drop across 21 modes; 34-role RBAC 0 failures",
        "ACT: Continuous monitoring via Quality Goals & checksheets",
    ], bg_color=C_MINT)
    _add_card(s24, 0.5, 5.45, 12.3, 1.35, "Cumulative Kaizen Standardization Outcome", [
        "All 3 PDCA cycles are logged with empirical before/after metrics in TQM/PDCA.md and enforced continuously via live timestamp KPIs & 48h auto-CAPA.",
    ], bg_color=C_MINT)

    # SLIDE 25: Deliverable FMEA Part 1
    s25 = _new_slide(prs, "Deliverable: TQM_HMS_FMEA_Analysis.xlsx (Part 1)", "Intake, OPD Scheduling, Clinical Care & Diagnostic Lab Failure Modes", 25, "FMEA PART 1")
    _add_table(s25, 0.5, 1.35, 12.3, 5.45,
               ["ID", "Module", "Potential Failure Mode", "Pre RPN", "Post RPN", "% Drop", "Poka-Yoke Control"],
               [
                   ["FM-01", "Intake & UHID", "Malformed phone number saved", "280", "8", "97.1%", "+91-XXXXX-XXXXX input mask"],
                   ["FM-02", "Intake & UHID", "Incorrect blood group recorded", "378", "9", "97.6%", "Controlled blood group dropdown"],
                   ["FM-03", "Intake & UHID", "Duplicate patient UHID created", "252", "14", "94.4%", "Pre-save duplicate alert + override log"],
                   ["FM-04", "OPD Scheduling", "Doctor double-booked for same slot", "336", "8", "97.6%", "Single-booking slot lock"],
                   ["FM-05", "OPD Scheduling", "Booked during doctor's approved leave", "240", "8", "96.7%", "Approved leave removes open slots"],
                   ["FM-07", "Clinical Care", "Contraindicated drug prescribed (Allergy)", "350", "10", "97.1%", "Mandatory allergy cross-check hard stop"],
                   ["FM-08", "Clinical Care", "DDI or duplicate therapy prescribed", "270", "9", "96.7%", "Automated DDI/duplicate/max-dose screen"],
                   ["FM-11", "Diagnostic Lab", "Unpaid lab test collected & processed", "294", "7", "97.6%", "Billing/verified-coverage gate (SR-LAB-05)"],
                   ["FM-13", "Diagnostic Lab", "Unverified lab result released", "360", "9", "97.5%", "Pathologist verification lock"],
               ], font_sz=9.0)

    # SLIDE 26: Deliverable FMEA Part 2 + Visual RPN Chart
    s26 = _new_slide(prs, "Master Workbook: Module-Process FMEA (Part 2 & Risk Chart)", "Inpatient Beds, Billing/GST, Equipment & Governance + Module RPN Drop", 26, "FMEA PART 2")
    _add_table(s26, 0.5, 1.32, 12.3, 2.55,
               ["ID", "Module", "Potential Failure Mode", "Pre RPN", "Post RPN", "% Drop", "Poka-Yoke Control"],
               [
                   ["FM-15", "Beds & Ward", "Two patients assigned to one bed", "160", "8", "95.0%", "Single-active-admission bed lock"],
                   ["FM-16", "Beds & Ward", "Routine patient admitted to Isolation", "216", "9", "95.8%", "Enforced Isolation status lock"],
                   ["FM-17", "Billing & TPA", "Expired/unverified card billed cashless", "240", "8", "96.7%", "Cashless block + TPA override log"],
                   ["FM-19", "Billing & GST", "Unauthorized discount or wrong GST", "192", "8", "95.8%", "Role caps + SoD + tax ledger"],
                   ["FM-20", "Equipment", "Uncalibrated/damaged unit issued", "180", "9", "95.0%", "Commissioning & calibration lock"],
                   ["FM-21", "Governance", "Licence expiry unnoticed / silent edit", "216", "9", "95.8%", "60/30/7d alerts + audit chain"],
               ], font_sz=8.8)
    fmea_img = Path("docs/fmea_rpn_chart.png")
    if fmea_img.exists():
        s26.shapes.add_picture(str(fmea_img), PInches(0.5), PInches(4.0), width=PInches(6.2))
    _add_card(s26, 6.9, 4.0, 5.9, 2.38, "Overall FMEA Risk Reduction (>96%)", [
        "All 74 VOC processes mapped to FMEA right before Poka-Yoke",
        "Covers ER, Admission/Discharge, MAR/PRN, Referrals, Consent & IT Downtime",
        "Live S x O x D formulas in single-sheet Excel workbook",
    ], bg_color=C_MINT)
    _add_link_pill(s26, 6.9, 6.50, 5.9, "Open FMEA Sheet (TQM_HMS_Stakeholder_Process_FMEA.xlsx) ->", "TQM_HMS_Stakeholder_Process_FMEA.xlsx")

    # SLIDE 27: Deliverable Stakeholder + Process + FMEA Single Worksheet
    s27 = _new_slide(prs, "Deliverable: Single-Sheet Stakeholder, Process & FMEA", "74 Detailed Stakeholder VOC Processes with FMEA (RPN) & Clubbed HOQ Links", 27, "STAKEHOLDER XLS")
    _add_card(s27, 0.5, 1.35, 5.9, 3.4, "Unified 1-Sheet Structure (74 Rows)", [
        "Covers all areas: OPD, ER, Admission/Discharge, Formulary, Consent/Comms & IT Downtime",
        "Deep role needs: Cancel/Reschedule, Referrals, Decision History, MAR/PRN & Missing-Dose Alerts",
        "FMEA sits directly before Poka-Yoke; Clubbed HOQ Voice maps all 74 rows into VOC-01..12",
    ])
    _add_card(s27, 6.7, 1.35, 6.1, 3.4, "Live Formulas & Quality Traceability", [
        "Initial RPN (=S*O*D), Revised RPN (=S'*O'*D') & % Risk Reduction calculated live",
        "Covers all 34 internal hospital roles + 5 external regulators/payers/vendors",
        "Auto-filter on row 4 lets reviewers filter by Stakeholder or HOQ Voice",
    ], bg_color=C_MINT)
    _add_link_pill(s27, 0.5, 4.9, 12.3, "Click to Open: TQM_HMS_Stakeholder_Process_FMEA.xlsx (Single Worksheet) ->", "TQM_HMS_Stakeholder_Process_FMEA.xlsx")
    _add_kpi_stat(s27, 0.5, 5.4, 2.9, 1.4, "74", "Atomic VOC + Process Rows", C_NAVY)
    _add_kpi_stat(s27, 3.63, 5.4, 2.9, 1.4, "1 Sheet", "Zero Complicated Tabs", C_TEAL)
    _add_kpi_stat(s27, 6.76, 5.4, 2.9, 1.4, "12", "Clubbed HOQ Voice Groups", C_NAVY)
    _add_kpi_stat(s27, 9.9, 5.4, 2.9, 1.4, ">96%", "Live FMEA RPN Reduction", C_TEAL)

    # SLIDE 28: Deliverable House of Quality + Module Prioritization
    s28 = _new_slide(prs, "House of Quality (HOQ): Module Prioritization from VOC", "Core hospital process modules (Ranks 1–7) prioritized above Phase-2 Admin (Ranks 9–10)", 28, "HOQ / QFD")
    hoq_img = Path("docs/hoq_priority_chart.png")
    if hoq_img.exists():
        s28.shapes.add_picture(str(hoq_img), PInches(0.5), PInches(1.35), width=PInches(6.2))
    _add_table(s28, 6.9, 1.35, 5.9, 4.9,
               ["Rank", "Prioritized HMS Module (HOW)", "Score", "Phase / Priority"],
               [
                   ["1", "MOD-3: Clinical EMR, ER, Safe Rx & Nursing", "163", "Top 3 Core"],
                   ["2", "MOD-2: OPD Scheduling, Cancel & Queue", "136", "Top 3 Core"],
                   ["3", "MOD-6: Billing, PM-JAY, Discounts & GST", "129", "Top 3 Core"],
                   ["4", "MOD-1: Patient Intake, UHID & Consent", "128", "Core Flow"],
                   ["5", "MOD-5: IPD Admission, Beds, OT & Discharge", "119", "Core Flow"],
                   ["6", "MOD-7: Patient Portal, Follow-up & Comms", "105", "Core Flow"],
                   ["7", "MOD-4: Diagnostic Lab, Rad & Blood Bank", "95", "Core Flow"],
                   ["9-10", "MOD-9/10: HR, Quality, RBAC & Downtime", "59 / 55", "Phase-2 Admin"],
               ], font_sz=8.8)
    _add_link_pill(s28, 6.9, 6.4, 5.9, "Click to Open: TQM_HMS_House_of_Quality_HOQ.xlsx ->", "TQM_HMS_House_of_Quality_HOQ.xlsx")

    # SLIDE 29: HMS Scale vs Single-Domain Pharmacy System
    s29 = _new_slide(prs, "Hospital Ecosystem Scale vs Single-Domain Pharmacy", "Why a Hospital Management System requires multi-department TQM governance", 29, "SCALE & DEPTH")
    _add_kpi_stat(s29, 0.5, 1.35, 2.3, 1.25, "39", "Hospital Stakeholders\n(34 Internal + 5 Ext.)", C_NAVY)
    _add_kpi_stat(s29, 3.0, 1.35, 2.3, 1.25, "32", "HIS Coverage Areas\n(10 Deep + 14 Working)", C_TEAL)
    _add_kpi_stat(s29, 5.5, 1.35, 2.3, 1.25, "21", "FMEA Failure Modes\n(>96% RPN Drop)", C_NAVY)
    _add_kpi_stat(s29, 8.0, 1.35, 2.3, 1.25, "12+", "Live Timestamp KPIs\n(OPD, Lab, Bed, Equip)", C_TEAL)
    _add_kpi_stat(s29, 10.5, 1.35, 2.3, 1.25, "12x10", "Single-Page QFD\n(House of Quality)", C_NAVY)
    _add_chevron_flow(s29, 0.5, 2.85, 12.3, 0.95, [
        "1. Intake & UHID", "2. Dept OPD Queue", "3. Consult & Safety Rx",
        "4. Lab / Rad / Blood", "5. IPD / OT / ICU", "6. TPA / GST Billing", "7. KPIs & CAPA"
    ])
    _add_card(s29, 0.5, 4.05, 6.0, 2.75, "Pharmacy System Scope (Reference Benchmark)", [
        "Single retail/dispensary domain (~6–10 stakeholder personas)",
        "Focused on medicine stock, FEFO expiry, cold-chain & POS billing",
        "No inpatient wards, OT checklists, lab custody, or TPA claims",
    ], accent=C_MUTED)
    _add_card(s29, 6.8, 4.05, 6.0, 2.75, "HMS Project Scope (Multi-Department Hospital)", [
        "Coordinates 59 departments across OPD, IPD, OT, Lab, Radiology, Blood Bank & Biomedical Assets",
        "Enforces clinical safety nets (NEWS2, 15m critical SLA, DDI, Isolation beds) & statutory hospital licences",
    ], bg_color=C_MINT)

    # SLIDE 30: SIPOC Process Map (Visual Diagram)
    s30 = _new_slide(prs, "SIPOC Process Map (Review 3 Core Artifact)", "Suppliers -> Inputs -> Process -> Outputs -> Customers across Hospital Care", 30, "SIPOC")
    sipoc_img = Path("docs/sipoc_diagram.png")
    if sipoc_img.exists():
        s30.shapes.add_picture(str(sipoc_img), PInches(0.55), PInches(1.35), width=PInches(8.1))
    _add_card(s30, 8.85, 1.35, 3.95, 5.45, "SIPOC Process Highlights", [
        "Suppliers: Patient, Receptionist, HR Roster, TPA Desk, Equipment Vendors",
        "Inputs: Demographics, Doctor Schedule/Leave, Vitals, Coverage Cards",
        "Process: Search -> UHID -> Slot -> Dept Token -> Consult -> Bill -> Lab -> Follow-up",
        "Outputs: Token Slip, Safe Rx, Itemized/GST Invoice, Verified Report, Live KPIs",
        "Customers: Patient, Clinicians, Cashier, Quality & Hospital Managers",
    ], bg_color=C_MINT)

    # SLIDE 31: Hospital-Wide Clinical Depth (IPD, Nursing, OT, Rad, Blood Bank)
    s31 = _new_slide(prs, "Hospital-Wide Clinical Depth Beyond OPD", "Connected inpatient, surgical, diagnostic & blood-safety workflows", 31, "CLINICAL DEPTH")
    _add_card(s31, 0.5, 1.4, 6.0, 2.55, "Inpatient Ward, Bed & Nursing MAR", [
        "Real-time Ward Bed Board (Available, Reserved, Occupied, Cleaning, Isolation)",
        "Single-active-admission bed lock prevents concurrent double occupancy",
        "Nurse Station: Vitals, NEWS2 alerts, Medication Administration Record (MAR) & shift handovers",
    ])
    _add_card(s31, 6.8, 1.4, 6.0, 2.55, "Operation Theatre (OT) & WHO Checklist", [
        "Surgical suite scheduling with pre-op & PAC clearance tracking",
        "Mandatory WHO Surgical Safety Time-Out checklist sign-off",
        "OT Manager equipment checkout linked to Biomedical commissioning gate",
    ])
    _add_card(s31, 0.5, 4.2, 6.0, 2.55, "Radiology & 15-Minute Critical Findings", [
        "X-Ray / CT / MRI / USG orders gated by billing / verified coverage",
        "Structured radiologist findings report with simulated DICOM viewer badge",
        "Panic radiology & lab findings trigger 15m clinician acknowledgement SLA",
    ])
    _add_card(s31, 6.8, 4.2, 6.0, 2.55, "Blood Bank & Infection Control (HIC)", [
        "Donor registry, ABO/Rh grouping, crossmatch verification & component issue",
        "Infection Control Nurse tracks HAI (CAUTI/CLABSI/VAP/SSI) & locks Isolation beds",
    ])

    # SLIDE 32: Worked Coverage Split & GST Reconciliation Proof
    s32 = _new_slide(prs, "Worked Revenue Proof: Coverage Split, Discounts & GST", "Single deterministic calculation shared between live preview and saved invoice", 32, "REVENUE PROOF")
    _add_table(s32, 0.5, 1.35, 12.3, 3.15,
               ["Hospital Billing Scenario", "Line Items", "Rule Applied", "Insurer / Scheme", "Patient Pays", "Gate / Audit"],
               [
                   ["1. PM-JAY Package", "Basic Checkup (Rs. 1,500)", "Free annual checkup (0/1 used)", "Rs. 1,500 (Claim)", "Rs. 0", "2nd free checkup/yr -> 409"],
                   ["2. Private Insurance (20% Co-pay)", "Consult+Lab (Rs. 2,000) + Non-Payable (Rs. 200)", "20% co-pay on eligible Rs. 2,000", "Rs. 1,600 (Pending)", "Rs. 600 (400+200)", "Claim doc checklist required"],
                   ["3. Expired / Unverified Card", "Any Cashless Attempt", "Eligibility Gate", "Blocked (400)", "Self-pay only", "TPA override requires reason"],
                   ["4. Cashier Discount > 5%/500", "Rs. 2,000 Bill -> 15% Request", "Four-Eyes SoD Queue", "Pending Approval", "Locked until Mgr", "Self-approval blocked (403)"],
               ], font_sz=9.0)
    _add_card(s32, 0.5, 4.75, 12.3, 2.05, "GST & Proportional Credit-Note Integrity", [
        "Calculation Order: Line Subtotal -> Role-Capped Discount -> Taxable Amount -> CGST/SGST/IGST -> Rounded Total",
        "Hospital profile prints GSTIN & Licence Registration No. on sequential invoices; refunds mirror tax proportionally",
    ], bg_color=C_MINT)

    # SLIDE 33: Visual SQC — Operational Pareto & Fishbone Charts
    s33 = _new_slide(prs, "Visual SQC Evidence: Pareto (80/20) & Fishbone Charts", "Empirical defect charts generated from operational checksheet logs", 33, "SQC CHARTS")
    p_img = Path("sqc/pareto_chart.png")
    f_img = Path("sqc/fishbone_diagram.png")
    if p_img.exists():
        s33.shapes.add_picture(str(p_img), PInches(0.5), PInches(1.35), width=PInches(6.05))
    if f_img.exists():
        s33.shapes.add_picture(str(f_img), PInches(6.75), PInches(1.35), width=PInches(6.05))
    _add_card(s33, 0.5, 5.75, 12.3, 1.15, "Key SQC Takeaway (Operational vs Software Audit Separation)", [
        "Data Entry (14) + Validation (14) = 28 of 33 operational defects (84.8% Vital Few); software audit defects are plotted in a separate Pareto chart.",
    ], bg_color=C_MINT)

    # SLIDE 34: Visual SQC — SPC Control Chart, Testing & Downtime SOP
    s34 = _new_slide(prs, "SPC Control Chart, Negative Testing & Downtime Continuity", "Proving process stability, error rejection, and hospital continuity", 34, "SPC & TESTING")
    spc_img = Path("sqc/spc_control_chart.png")
    if spc_img.exists():
        s34.shapes.add_picture(str(spc_img), PInches(0.5), PInches(1.35), width=PInches(6.2))
    _add_card(s34, 6.9, 1.35, 5.9, 2.75, "10-Category Testing Matrix (Guideline Sec. 18)", [
        "Functional, Negative (409 double-book/dup), Role (403 RBAC)",
        "Validation (masks/bounds), Workflow (SR-LAB-05), Integration",
        "Data Integrity, Concurrency, Audit Trail & Backup Recovery",
    ])
    _add_card(s34, 6.9, 4.3, 5.9, 2.5, "Continuity, Backup & GitHub Health", [
        "Automated backup + integrity verification + Downtime Paper SOP",
        "100% synthetic data; >= 30 meaningful commits & GitHub Issues",
    ], bg_color=C_MINT)

    # SLIDE 35: Benchmark Comparison Against Existing HMS Platforms
    s35 = _new_slide(prs, "Benchmark Comparison: Existing HMS Platforms vs Our Project", "Real-world comparison per HMS Baseline Guideline Section 6", 35, "BENCHMARK")
    _add_table(s35, 0.5, 1.35, 12.3, 4.35,
               ["System / Platform", "Target Scale", "Core Strengths", "Observed Gap", "Our HMS TQM Advantage"],
               [
                   ["e-Hospital (NIC, Govt. of India)", "Public / Govt. Hospitals", "ABDM Scan & Share QR, ABHA HIP, OPD/IPD/Lab/OT", "Lacks built-in FMEA/PDCA/SPC quality loops", "Native Q07 Poka-Yoke, 21-mode FMEA & SPC"],
                   ["Bahmni (OpenMRS + OpenELIS + Odoo)", "NGO / Charitable Hospitals", "Modular EMR, LIS, PACS & ERP billing/stock", "Complex multi-stack; no native PM-JAY/GST SoD", "Unified flow with PM-JAY, GST & 4-Eyes SoD"],
                   ["Practo Insta (Cloud HMS)", "Private & Multi-Specialty", "Autocomplete intake, HL7 lab, corporate/TPA billing", "Proprietary; no open FMEA/SPC quality audit trail", "Live timestamp KPIs, DQI & dual Pareto charts"],
                   ["MocDoc HMS (Cloud + LIMS)", "OPD/IPD & Diagnostic Chains", "WhatsApp booking, multilingual Rx, PM-JAY, Save-for-Counter", "Subscription SaaS; no asset commissioning lock", "39-stakeholder RTM, calibration & licence locks"],
               ], font_sz=9.0)
    _add_card(s35, 0.5, 5.85, 12.3, 1.05, "Benchmark Gap Addressed by Our Project", [
        "Commercial & open-source HIS tools digitize forms, whereas our HMS embeds TQM quality engineering (QFD, FMEA, Poka-Yoke, SPC, CAPA & PDCA) directly into hospital workflows.",
    ], bg_color=C_MINT)

    # SLIDE 36: Stakeholder Communication & Handoff Diagram
    s36 = _new_slide(prs, "Stakeholder Communication & Handoff Diagram", "How 34 hospital roles & 5 external stakeholders exchange verified information", 36, "COMMUNICATION")
    comm_img = Path("docs/stakeholder_communication.png")
    if comm_img.exists():
        s36.shapes.add_picture(str(comm_img), PInches(0.5), PInches(1.32), width=PInches(8.15))
    _add_card(s36, 8.85, 1.32, 3.95, 5.5, "Key Communication Gates", [
        "Patient <-> Front Office: Duplicate 409 check, slot lock & <DEPT>-NNN slip",
        "Front Office <-> Clinical: Dept-scoped queue, vitals & Follow-up Due list",
        "Clinical <-> Diagnostics: Lab/Rad orders, SR-LAB-05 auth & 15m panic alert",
        "Patient <-> Revenue/TPA: Masked coverage verify, PM-JAY split & GST invoice",
        "Clinical <-> Governance: Leave sync, equipment calib. lock & 48h auto-CAPA",
    ], bg_color=C_MINT)

    # SLIDE 37: Key Plus Points & Real-World Benefits (What People Get)
    s37 = _new_slide(prs, "Key Plus Points & Real-World Benefits (What People Get)", "How our TQM-driven HMS improves real hospital outcomes over legacy tools", 37, "REAL-WORLD VALUE")
    _add_table(s37, 0.5, 1.35, 12.3, 4.35,
               ["People / Stakeholder", "Problem in Legacy / Paper Systems", "Our Key Plus Point", "Real-World Benefit Delivered"],
               [
                   ["Patients & Families", "Long queues, duplicate UHIDs, surprise bills", "Slot lock, <DEPT>-NNN board, live payer split & portal", "Wait <= 30m, transparent PM-JAY bills, anytime reports"],
                   ["Doctors & Nurses", "Missed allergies, manual vitals, leave clashes", "Allergy/DDI/max-dose stops, auto NEWS2 & leave sync", "Safer prescribing, early alerts, zero wasted visits"],
                   ["Lab, Rad & Blood Bank", "Unpaid reagent loss, lost custody, late panic values", "SR-LAB-05 gate, Accepted step, verify lock & 15m SLA", "Zero unpaid tests, clear custody, faster emergencies"],
                   ["Cashier, TPA & Finance", "Expired cashless bills, discount abuse, tax errors", "Card block, doc checklist, 4-Eyes SoD & GST refunds", "Clean claims, zero collusion, accurate tax ledger"],
                   ["Admin & Quality Mgr", "Guessed KPIs, missed licences, faulty assets", "Live timestamp KPIs, 60/30/7d alerts, calib. lock & CAPA", "Continuous NABH readiness & >96% FMEA risk drop"],
               ], font_sz=9.0)
    _add_card(s37, 0.5, 5.85, 12.3, 1.0, "Summary Plus Point vs Existing HMS", [
        "Existing tools only digitize data entry; our HMS embeds Mistake-Proofing (Poka-Yoke), FMEA, QFD, SPC & Timestamp KPIs into every hospital handoff.",
    ], bg_color=C_MINT)

    # SLIDE 38: Review 1-4 Readiness Checklist
    s38 = _new_slide(prs, "BBAT104 Review 1–4 Readiness & Deliverable Checklist", "Complete alignment with Course Guidelines (70 Raw Marks) & HMS Baseline", 38, "READINESS")
    _add_table(s38, 0.5, 1.35, 12.3, 4.7,
               ["Review / Artifact", "Requirement from Guidelines", "Delivered File / Evidence", "Status"],
               [
                   ["Review 1 (10M)", "SRS, Stakeholder Map, Process Flows, RBAC, Scope", "TQM_HMS_Project_Report_AjayBora.docx + Stakeholder_Process_FMEA.xlsx", "Ready"],
                   ["Review 2 (15M)", "End-to-end OPD Journey + 5 Q07 Features + Negative Tests", "Live HMS OPD Flow (Top 3 HOQ Modules) + Smoke/RBAC Audits", "Ready"],
                   ["Review 3 (15M)", "FMEA Matrix (RPN), SIPOC, CTQ Tree, Defect Log, HOQ", "TQM_HMS_Stakeholder_Process_FMEA.xlsx + House_of_Quality_HOQ.xlsx", "Ready"],
                   ["Review 4 (15M)", "Pareto (80/20), Fishbone, Checksheets, SPC & PDCA Log", "TQM/PDCA.md, Pareto.md, Fishbone.md, sqc/ charts", "Ready"],
                   ["Viva & GitHub (15M)", "Live Demo, Bug Defense, >= 30 Commits, Manual & Issues", "TQM_HMS_Presentation_AjayBora.pptx + GitHub Repo", "Ready"],
               ], font_sz=10.0)
    _add_link_pill(s38, 0.5, 6.25, 6.0, "Open TQM_HMS_Stakeholder_Process_FMEA.xlsx ->", "TQM_HMS_Stakeholder_Process_FMEA.xlsx")
    _add_link_pill(s38, 6.8, 6.25, 6.0, "Open TQM_HMS_House_of_Quality_HOQ.xlsx ->", "TQM_HMS_House_of_Quality_HOQ.xlsx")

    # SLIDE 39: Thank You
    s39 = prs.slides.add_slide(prs.slide_layouts[6])
    bg39 = s39.shapes.add_shape(MSO_SHAPE.RECTANGLE, PInches(0), PInches(0), PInches(13.333), PInches(7.5))
    bg39.fill.solid()
    bg39.fill.fore_color.rgb = C_NAVY
    bg39.line.fill.background()

    accent39 = s39.shapes.add_shape(MSO_SHAPE.RECTANGLE, PInches(0), PInches(0), PInches(0.32), PInches(7.5))
    accent39.fill.solid()
    accent39.fill.fore_color.rgb = C_TEAL
    accent39.line.fill.background()

    tb39 = s39.shapes.add_textbox(PInches(1.0), PInches(2.0), PInches(11.3), PInches(3.2))
    tf39 = tb39.text_frame
    tf39.word_wrap = True
    p_ty = tf39.paragraphs[0]
    p_ty.alignment = PP_ALIGN.CENTER
    r_ty = p_ty.add_run()
    r_ty.text = "Thank You"
    r_ty.font.name = "Calibri"
    r_ty.font.size = PPt(48)
    r_ty.font.bold = True
    r_ty.font.color.rgb = C_WHITE

    p_sub = tf39.add_paragraph()
    p_sub.alignment = PP_ALIGN.CENTER
    p_sub.space_before = PPt(14)
    r_sub = p_sub.add_run()
    r_sub.text = "Hospital Management System (HMS) — BBAT104 Total Quality Management\nAjay Bora (Roll No: 2410302008) | B.Tech CSE Sec B | Quality Goal Q07: Improve Data Accuracy\nReady for Live Demonstration & Viva Defense"
    r_sub.font.name = "Calibri"
    r_sub.font.size = PPt(16)
    r_sub.font.color.rgb = PRGBColor(0xCB, 0xD5, 0xE1)

    path = OUT_DIR / "TQM_HMS_Presentation_AjayBora.pptx"
    for candidate in [path, OUT_DIR / "TQM_HMS_Presentation_AjayBora_v2.xlsx", OUT_DIR / "TQM_HMS_Presentation_AjayBora_v2.pptx", OUT_DIR / "TQM_HMS_Presentation_AjayBora_v3.pptx"]:
        if str(candidate).endswith(".xlsx"):
            continue
        try:
            prs.save(candidate)
            return candidate
        except PermissionError:
            continue
    return path


def _write_simple_sheet(wb, title: str, banner_title: str, banner_sub: str, headers: list[str], rows: list[list], widths: list[int]):
    ws = wb.create_sheet(title)
    style_banner(ws, len(headers), banner_title, banner_sub)
    style_table_header(ws, 4, headers)
    for idx, rdata in enumerate(rows, start=5):
        fill = FILL_ZEBRA if idx % 2 == 1 else FILL_WHITE
        max_lines = max(
            1 + len(str(val)) // max(10, int(widths[c_i - 1] * 0.85))
            for c_i, val in enumerate(rdata, 1)
        )
        ws.row_dimensions[idx].height = max(36, min(95, max_lines * 16 + 8))
        for c_i, val in enumerate(rdata, 1):
            cell = ws.cell(idx, c_i, val)
            cell.font = FONT_BOLD if c_i in (1, 2) else FONT_BODY
            cell.fill = fill
            cell.border = GRID_BORDER
            cell.alignment = Alignment(horizontal="center" if c_i == 1 and len(str(val)) <= 10 else "left", vertical="center", wrap_text=True)
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "A5"
    return ws


def build_master_workbook():
    """Single unified HMS TQM Master Excel Workbook combining Stakeholders, FMEA, HOQ & Operational Catalogues."""
    wb = openpyxl.Workbook()
    # 1. Read Me & Scope (active first sheet)
    ws_rm = wb.active
    ws_rm.title = "Read Me & Scope"
    style_banner(ws_rm, 2, "HMS TQM MASTER WORKBOOK — READ ME & HONEST SCOPE", "Unified BBAT104 process-oriented workbook combining Stakeholders, FMEA, House of Quality (HOQ), Workflows, KPIs & Benchmarks.")
    style_table_header(ws_rm, 4, ["Topic", "Explanation & Workbook Guide"])
    rm_rows = [
        ["Purpose", "Combines all TQM & operational documentation for the Hospital Management System (HMS) into one master workbook for Review 3, Review 4 & Viva."],
        ["Included Core TQM Sheets", "Stakeholder Register (39 roles), Process Traceability (20 chains), Executive Summary, Module-Process FMEA (21 modes), Module Risk Summary (with chart), S-O-D Scales, and Single-Page House of Quality (HOQ)."],
        ["Included Operational Catalogues", "Project Overview, Role & Dashboard Catalogue, Module Feature Catalogue (32 HIS areas), Cross-Department Workflows, TQM KPI Register, Security & Poka-Yoke, HMS Benchmark Comparison & Proposed Improvements."],
        ["Assigned Baseline & Goal", "BBAT104 Digit 2 (Hospital Management System) | Quality Goal Q07: Improve Data Accuracy (Input Masking, Dropdowns, Autocomplete, Confirm Modals, Audit Logs)."],
        ["Honest Scope Policy", "Deeply engineers the OPD & Clinical Safety Journey (10 Deep + 14 Working areas), clearly distinguishes 6 breadth Prototypes, labels Simulated stubs (UPI QR, DICOM, SMS/Video, PM-JAY verification), and excludes retail Pharmacy dispensing."],
        ["Synthetic Data Policy", "100% synthetic patients (UHID-2026-XXXXXX), synthetic contacts (+91-XXXXX-XXXXX), and synthetic licences/claims. Never Aadhaar as primary key."],
    ]
    for idx, rdata in enumerate(rm_rows, start=5):
        fill = FILL_ZEBRA if idx % 2 == 1 else FILL_WHITE
        ws_rm.row_dimensions[idx].height = 36
        for c_i, val in enumerate(rdata, 1):
            c = ws_rm.cell(idx, c_i, val)
            c.font = FONT_BOLD if c_i == 1 else FONT_BODY
            c.fill = fill
            c.border = GRID_BORDER
            c.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
    ws_rm.column_dimensions["A"].width = 28
    ws_rm.column_dimensions["B"].width = 96
    ws_rm.freeze_panes = "A5"

    # 2. Project Overview
    _write_simple_sheet(
        wb, "Project Overview",
        "HMS PROJECT OVERVIEW — HOSPITAL MANAGEMENT SYSTEM (BBAT104)",
        "Process-oriented institutional profile, scope metrics, and TQM governance baseline.",
        ["Category", "Attribute", "Hospital Management System (HMS) Value"],
        [
            ["Identity", "Project Title", "Hospital Management System (HMS) — TQM-Driven Healthcare Informatics"],
            ["Course", "Subject & Student", "BBAT104 (TQM) | Ajay Bora | Roll No: 2410302008 | B.Tech CSE Sec B"],
            ["Assignment", "Baseline & Quality Goal", "Digit 2 (Hospital Management System) | Q07 — Improve Data Accuracy"],
            ["Stakeholders", "Total Ecosystem", "39 Stakeholders (34 internal hospital roles + 5 external regulators/payers/vendors)"],
            ["Hospital Scope", "Coverage Inventory", "32 HIS Areas: 10 Deep (OPD/Safety), 14 Working, 6 Prototypes, 1 Simulated, 1 Out-of-Scope"],
            ["Departments", "Hospital Units", "59 hospital departments with dedicated department-scoped OPD Desk counters"],
            ["Risk Audit", "FMEA Portfolio", "21 process failure modes across 7 operational modules (>96% average RPN reduction)"],
            ["QFD Matrix", "House of Quality", "12 Hospital Voice of Customer needs (WHATs) x 10 TQM Process Controls (HOWs)"],
            ["KPIs", "Timestamp Metrics", "12+ live operational KPIs derived strictly from stored workflow timestamps"],
            ["SQC Analytics", "Defect & Control Charts", "Operational Pareto (84.8% Vital Few), separate Software Audit Pareto, Fishbone & SPC c-chart"],
            ["Standards", "Framework Alignment", "NABH 6th Edition (10 chapters: AAC–IMS) & ABDM (UHID internal key vs 14-digit ABHA)"],
        ],
        [18, 28, 76]
    )

    # 3. Stakeholder Register (from existing data)
    ws_sr = wb.create_sheet("Stakeholder Register")
    style_banner(ws_sr, 14, "HMS TQM — COMPREHENSIVE STAKEHOLDER REGISTER (ALL 39 HOSPITAL ECOSYSTEM ROLES)",
                 "Power-Interest matrix covering all 34 internal HMS roles and 5 external stakeholders with explicit requirements & KPIs.")
    style_table_header(ws_sr, 4, [
        "Stakeholder ID", "Stakeholder Name", "Ecosystem Category", "Operational Role",
        "Power (1-5)", "Interest (1-5)", "Governance Strategy (Formula)", "Priority Tier (Formula)",
        "Why Needed & Primary Process Requirements", "Information Required (Inputs)", "Linked Req. IDs",
        "Hospital Process Touchpoints", "Mistake-Proofing (Poka-Yoke) Control", "Success Measure & KPI"
    ])
    for idx, s in enumerate(STAKEHOLDERS, start=5):
        sid, name, cat, role, pwr, itr, need, reqs, touch, poka = s
        strat_f = f'=IF(AND(E{idx}>=4,F{idx}>=4),"Manage Closely",IF(AND(E{idx}>=4,F{idx}<4),"Keep Satisfied",IF(AND(E{idx}<4,F{idx}>=4),"Keep Informed","Monitor")))'
        tier_f = f'=IF((E{idx}*F{idx})>=20,"P0 Critical",IF((E{idx}*F{idx})>=12,"P1 High","P2 Standard"))'
        info_in = f"Role-scoped {touch} inputs, status alerts & audit context"
        kpi_out = "Zero role-boundary breaches; SLA & accuracy compliance"
        if name == "Patient":
            info_in, kpi_out = "Doctor slots, <DEPT>-NNN token, itemized bill, released reports", "OPD wait <= 30m; 0 duplicate UHIDs; 0 billing disputes"
        elif "Doctor" in name:
            info_in, kpi_out = "360 patient history, vitals/NEWS2, allergies, lab/radiology reports", "Doctor cycle <= 15m; 0 unflagged ADR; 15m critical alert ack"
        elif "Nurse" in name:
            info_in, kpi_out = "Assigned ward patients, vitals bounds, MAR schedule, equipment status", "100% vitals/MAR logging; 0 isolation or equipment breaches"
        elif "Cashier" in name or "Finance" in name or "Insurance" in name:
            info_in, kpi_out = "Service tariffs, verified coverage cards, discount caps, GST rules", "Billing TAT <= 30m; 100% itemized & payer-split reconciliation"
        elif "Lab" in name or "Radiologist" in name or "Blood" in name:
            info_in, kpi_out = "Authorized test/imaging/blood requests, specimen custody & QC bounds", "Lab TAT <= 240m; 0 unpaid collection; 0 unverified releases"
        elif "Quality" in name or "Hospital Manager" in name or "Hospital Admin" in name:
            info_in, kpi_out = "Live timestamp KPIs, defect checksheets, CAPA SLAs, licence expiry dates", "CAPA overdue <= 10%; >90% FMEA RPN drop; 100% licence alerts"
        row_vals = [sid, name, cat, role, pwr, itr, strat_f, tier_f, need, info_in, reqs, touch, poka, kpi_out]
        fill = FILL_ZEBRA if idx % 2 == 1 else FILL_WHITE
        ws_sr.row_dimensions[idx].height = 54
        for c_i, val in enumerate(row_vals, 1):
            c = ws_sr.cell(idx, c_i, val)
            c.font = FONT_BOLD if c_i in (1, 2, 7, 8) else FONT_BODY
            c.fill = fill
            c.border = GRID_BORDER
            c.alignment = Alignment(horizontal="center" if c_i in (1, 5, 6, 7, 8) else "left", vertical="center", wrap_text=True)
    for i, w in enumerate([13, 23, 23, 25, 11, 11, 18, 14, 40, 32, 20, 30, 36, 30], 1):
        ws_sr.column_dimensions[get_column_letter(i)].width = w
    ws_sr.freeze_panes = "A5"

    # 4. Process Traceability
    _write_simple_sheet(
        wb, "Process Traceability",
        "END-TO-END STAKEHOLDER REQUIREMENT TO PROCESS TRACEABILITY (TR-01 TO TR-20)",
        "Connects Stakeholder Operational Needs to Process Modules, Hospital Registers, Poka-Yoke Controls & Verified Outcomes.",
        ["Trace ID", "Stakeholder", "Operational Need", "Req. ID", "Hospital Process Module", "Connected Hospital Registers", "Mistake-Proofing (Poka-Yoke) Control", "Verified Process Outcome"],
        [list(r) for r in TRACE_ROWS],
        [11, 24, 34, 13, 28, 30, 38, 30]
    )

    # 5. Stakeholder Summary
    ws_ss = wb.create_sheet("Stakeholder Summary")
    style_banner(ws_ss, 4, "STAKEHOLDER GOVERNANCE SUMMARY METRICS (FORMULA-DRIVEN)",
                 "Live distribution of Power-Interest quadrants across all 39 hospital stakeholders.")
    style_table_header(ws_ss, 4, ["Metric Category", "Quadrant / Segment", "Count / Score", "TQM Governance Approach"])
    last_sr = 4 + len(STAKEHOLDERS)
    for idx, r_vals in enumerate([
        ("Total Ecosystem Scope", "All Mapped Stakeholders", f"=COUNTA('Stakeholder Register'!A5:A{last_sr})", "34 internal hospital roles + 5 external regulators, payers & vendors."),
        ("High Power, High Interest", "Manage Closely", f"=COUNTIF('Stakeholder Register'!G5:G{last_sr},\"Manage Closely\")", "Daily operational dashboards, safety alerts & PDCA reviews."),
        ("High Power, Lower Interest", "Keep Satisfied", f"=COUNTIF('Stakeholder Register'!G5:G{last_sr},\"Keep Satisfied\")", "Audit-ready statutory registers, zero-PII summaries & inspection packs."),
        ("Lower Power, High Interest", "Keep Informed", f"=COUNTIF('Stakeholder Register'!G5:G{last_sr},\"Keep Informed\")", "Guided workflows, input masks, department queues & clear handoffs."),
        ("Lower Power, Lower Interest", "Monitor", f"=COUNTIF('Stakeholder Register'!G5:G{last_sr},\"Monitor\")", "Structured daily registers & periodic compliance checks."),
        ("Average Institutional Power", "Mean Power Score (1-5)", f"=AVERAGE('Stakeholder Register'!E5:E{last_sr})", "Strong governance & regulatory accountability."),
        ("Average Operational Interest", "Mean Interest Score (1-5)", f"=AVERAGE('Stakeholder Register'!F5:F{last_sr})", "High day-to-day engagement across hospital workflows."),
    ], start=5):
        fill = FILL_ZEBRA if idx % 2 == 1 else FILL_WHITE
        ws_ss.row_dimensions[idx].height = 28
        for c_i, val in enumerate(r_vals, 1):
            c = ws_ss.cell(idx, c_i, val)
            c.font = FONT_BOLD if c_i in (1, 3) else FONT_BODY
            c.fill = fill
            c.border = GRID_BORDER
            c.alignment = Alignment(horizontal="center" if c_i == 3 else "left", vertical="center", wrap_text=True)
            if c_i == 3 and idx >= 10:
                c.number_format = "0.00"
    for i, w in enumerate([26, 26, 20, 56], 1):
        ws_ss.column_dimensions[get_column_letter(i)].width = w
    ch_ss = BarChart()
    ch_ss.type = "col"
    ch_ss.title = "Hospital Stakeholders by Power-Interest Quadrant"
    ch_ss.y_axis.title = "Stakeholder Count"
    ch_ss.add_data(Reference(ws_ss, min_col=3, min_row=5, max_row=9), titles_from_data=False)
    ch_ss.set_categories(Reference(ws_ss, min_col=2, min_row=6, max_row=9))
    ch_ss.legend = None
    ch_ss.width = 18
    ch_ss.height = 9
    ws_ss.add_chart(ch_ss, "A13")

    # 6. Module-Process FMEA
    ws_fm = wb.create_sheet("Module-Process FMEA")
    style_banner(ws_fm, 17, "HMS TQM — MODULE & PROCESS FMEA (21 HOSPITAL FAILURE MODES)",
                 "Risk Priority Number (RPN) = Severity (S) x Occurrence (O) x Detection (D) | Process-oriented hospital risk assessment.")
    style_table_header(ws_fm, 4, [
        "FMEA ID", "Operational Module", "Sub-Process / Stage", "Potential Failure Mode",
        "Potential Clinical / Operational Effect", "Root Cause",
        "Initial S", "Initial O", "Initial D", "Initial RPN", "Initial Risk Tier",
        "Revised S'", "Revised O'", "Revised D'", "Revised RPN", "% Risk Reduction",
        "Implemented TQM Mistake-Proofing (Poka-Yoke) Control"
    ])
    for idx, row in enumerate(FMEA_ROWS, start=5):
        fid, mod, sub, fm, eff, rc, s0, o0, d0, s1, o1, d1, ctrl = row
        vals = [fid, mod, sub, fm, eff, rc, s0, o0, d0, f"=G{idx}*H{idx}*I{idx}",
                f'=IF(J{idx}>=250,"Critical",IF(J{idx}>=150,"High","Medium"))',
                s1, o1, d1, f"=L{idx}*M{idx}*N{idx}", f"=IF(J{idx}>0,(J{idx}-O{idx})/J{idx},0)", ctrl]
        fill = FILL_ZEBRA if idx % 2 == 1 else FILL_WHITE
        ws_fm.row_dimensions[idx].height = 38
        for c_i, val in enumerate(vals, 1):
            c = ws_fm.cell(idx, c_i, val)
            c.font = FONT_BOLD if c_i in (1, 10, 11, 15, 16) else FONT_BODY
            c.fill = fill
            c.border = GRID_BORDER
            c.alignment = Alignment(horizontal="center" if c_i in (1, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16) else "left", vertical="center", wrap_text=True)
            if c_i == 16:
                c.number_format = "0.0%"
    for i, w in enumerate([10, 24, 22, 28, 30, 30, 9, 9, 9, 11, 13, 10, 10, 10, 11, 13, 40], 1):
        ws_fm.column_dimensions[get_column_letter(i)].width = w
    ws_fm.freeze_panes = "A5"

    # 7. Module Risk Summary (with Bar Chart)
    ws_rs = wb.create_sheet("Module Risk Summary")
    style_banner(ws_rs, 7, "MODULE-WISE RISK PRIORITY NUMBER (RPN) SUMMARY",
                 "Formula-driven comparison of Initial vs Post-Mitigation RPN across all 7 HMS operational process modules.")
    style_table_header(ws_rs, 4, ["Operational Module", "Failure Modes Count", "Initial Average RPN", "Initial Total RPN", "Revised Average RPN", "Revised Total RPN", "Net Risk Reduction %"])
    mods = ["Patient Intake & UHID", "OPD Scheduling & Queue", "Clinical Care & Prescribing", "Diagnostic Laboratory", "Inpatient & Bed Management", "Billing, Insurance & GST", "Equipment & Governance"]
    last_fm = 4 + len(FMEA_ROWS)
    for idx, mod in enumerate(mods, start=5):
        vals = [
            mod,
            f"=COUNTIF('Module-Process FMEA'!$B$5:$B${last_fm},A{idx})",
            f"=AVERAGEIF('Module-Process FMEA'!$B$5:$B${last_fm},A{idx},'Module-Process FMEA'!$J$5:$J${last_fm})",
            f"=SUMIF('Module-Process FMEA'!$B$5:$B${last_fm},A{idx},'Module-Process FMEA'!$J$5:$J${last_fm})",
            f"=AVERAGEIF('Module-Process FMEA'!$B$5:$B${last_fm},A{idx},'Module-Process FMEA'!$O$5:$O${last_fm})",
            f"=SUMIF('Module-Process FMEA'!$B$5:$B${last_fm},A{idx},'Module-Process FMEA'!$O$5:$O${last_fm})",
            f"=IF(C{idx}>0,(C{idx}-E{idx})/C{idx},0)",
        ]
        fill = FILL_ZEBRA if idx % 2 == 1 else FILL_WHITE
        ws_rs.row_dimensions[idx].height = 26
        for c_i, val in enumerate(vals, 1):
            c = ws_rs.cell(idx, c_i, val)
            c.font = FONT_BOLD if c_i in (1, 7) else FONT_BODY
            c.fill = fill
            c.border = GRID_BORDER
            c.alignment = Alignment(horizontal="left" if c_i == 1 else "center", vertical="center")
            if c_i in (3, 5):
                c.number_format = "0.0"
            elif c_i == 7:
                c.number_format = "0.0%"
    tot_r = 5 + len(mods)
    ws_rs.row_dimensions[tot_r].height = 26
    for c_i, val in enumerate(["OVERALL HMS PORTFOLIO", f"=SUM(B5:B{tot_r-1})", f"=AVERAGE(C5:C{tot_r-1})", f"=SUM(D5:D{tot_r-1})", f"=AVERAGE(E5:E{tot_r-1})", f"=SUM(F5:F{tot_r-1})", f"=IF(C{tot_r}>0,(C{tot_r}-E{tot_r})/C{tot_r},0)"], 1):
        c = ws_rs.cell(tot_r, c_i, val)
        c.font = FONT_BOLD
        c.fill = FILL_MINT
        c.border = GRID_BORDER
        c.alignment = Alignment(horizontal="left" if c_i == 1 else "center", vertical="center")
        if c_i in (3, 5):
            c.number_format = "0.0"
        elif c_i == 7:
            c.number_format = "0.0%"
    for i, w in enumerate([30, 18, 18, 18, 18, 18, 20], 1):
        ws_rs.column_dimensions[get_column_letter(i)].width = w
    ch = BarChart()
    ch.type = "col"
    ch.grouping = "clustered"
    ch.title = "Initial vs Revised Average RPN by Hospital Module"
    ch.y_axis.title = "Average RPN"
    ch.x_axis.title = "Operational Module"
    ch.add_data(Reference(ws_rs, min_col=3, min_row=4, max_row=tot_r - 1), titles_from_data=True)
    ch.add_data(Reference(ws_rs, min_col=5, min_row=4, max_row=tot_r - 1), titles_from_data=True)
    ch.set_categories(Reference(ws_rs, min_col=1, min_row=5, max_row=tot_r - 1))
    ch.width = 22
    ch.height = 11
    ws_rs.add_chart(ch, "A15")

    # 8. S-O-D Rating Scales
    _write_simple_sheet(
        wb, "S-O-D Rating Scales",
        "FMEA SEVERITY, OCCURRENCE & DETECTION RATING SCALES (1–10)",
        "Standardized healthcare FMEA scoring rubric used for Pre-Mitigation and Post-Mitigation evaluation.",
        ["Score (1–10)", "Severity (S) — Patient & Operational Impact", "Occurrence (O) — Frequency", "Detection (D) — Control Capability"],
        [list(r) for r in SOD_SCALES],
        [14, 46, 34, 46]
    )

    # 9. House of Quality (HOQ) — exact copy of our readable 1-page HOQ
    ws_hq = wb.create_sheet("House of Quality (HOQ)")
    ws_hq.views.sheetView[0].zoomScale = 75
    total_cols = 3 + len(HOQ_HOWS) + 4
    style_banner(ws_hq, total_cols, "HOSPITAL MANAGEMENT SYSTEM (HMS) — HOUSE OF QUALITY (QFD)",
                 "Translates 12 Hospital Voice of Customer Needs (WHATs) into 10 TQM Process Controls (HOWs) across all 6 QFD Rooms.")
    ws_hq.merge_cells(start_row=3, start_column=1, end_row=3, end_column=total_cols)
    g = ws_hq.cell(3, 1, "HOW TO READ: [Left] Hospital Needs (WHATs) & Wt (1-5) | [Top] TQM Controls (HOWs) | [Center] 9=Strong, 3=Moderate, 1=Weak | [Roof] ++=Strong, +=Positive | [Bottom] SUMPRODUCT Score, Rank & Targets | [Right] Benchmarks")
    g.font = Font(name="Calibri", size=9.5, bold=True, color=NAVY)
    g.fill = PatternFill("solid", fgColor=LIGHT_GRAY)
    ws_hq.row_dimensions[3].height = 22
    ws_hq.merge_cells("A4:C4")
    ws_hq.cell(4, 1, "ROOM 4: ROOF CORRELATION MATRIX").font = FONT_BOLD
    ws_hq.merge_cells("A5:C5")
    ws_hq.cell(5, 1, "Legend: ++ Strong | + Positive | ■ Self").font = FONT_SUBTITLE
    for idx, (hid, hname, hdir, _, _, _) in enumerate(HOQ_HOWS):
        c_d = ws_hq.cell(5, 4 + idx, hdir)
        c_d.font = FONT_BOLD
        c_d.fill = FILL_MINT
        c_d.alignment = Alignment(horizontal="center", vertical="center")
        c_d.border = GRID_BORDER
    for r_i, (hid, hname, _, _, _, _) in enumerate(HOQ_HOWS):
        row = 6 + r_i
        ws_hq.row_dimensions[row].height = 18
        ws_hq.merge_cells(start_row=row, start_column=1, end_row=row, end_column=3)
        lbl = ws_hq.cell(row, 1, f"{hid}: {hname.replace(chr(10), ' ')}")
        lbl.font = Font(name="Calibri", size=8.5, bold=True, color=NAVY)
        lbl.alignment = Alignment(horizontal="right", vertical="center")
        for c_i in range(len(HOQ_HOWS)):
            c = ws_hq.cell(row, 4 + c_i)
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
    style_table_header(ws_hq, hdr_row, ["VOC #", "Stakeholder & Voice of Customer (WHATs)", "Wt"] + [f"{h[0]}\n{h[1]}" for h in HOQ_HOWS] + ["HMS\nTQM", "Paper\nReg.", "Legacy\nBill", "Impr.\nRatio"])
    ws_hq.row_dimensions[hdr_row].height = 72
    start_what = hdr_row + 1
    us_col, pap_col, leg_col = get_column_letter(4 + len(HOQ_HOWS)), get_column_letter(5 + len(HOQ_HOWS)), get_column_letter(6 + len(HOQ_HOWS))
    for idx, wrow in enumerate(HOQ_WHATS):
        r = start_what + idx
        wid, stk, wtxt, wt, rels, us, paper, legacy = wrow
        ws_hq.row_dimensions[r].height = 26
        vals = [wid, f"[{stk}] {wtxt}", wt] + rels + [us, paper, legacy, f"={us_col}{r}/MAX({pap_col}{r},{leg_col}{r})"]
        fill = FILL_ZEBRA if r % 2 == 1 else FILL_WHITE
        for c_i, val in enumerate(vals, 1):
            c = ws_hq.cell(r, c_i, val)
            c.font = FONT_BOLD if c_i in (1, 3, 4 + len(HOQ_HOWS)) else FONT_BODY
            c.fill = fill
            c.border = GRID_BORDER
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
    ws_hq.merge_cells(start_row=r_sec, start_column=1, end_row=r_sec, end_column=total_cols)
    sc = ws_hq.cell(r_sec, 1, "ROOM 5: TQM PROCESS PRIORITIES, TARGET BENCHMARKS & OWNERSHIP (FORMULA-DRIVEN)")
    sc.font, sc.fill = FONT_HEADER, FILL_NAVY
    r_imp, r_pct, r_rnk, r_dir, r_tgt, r_own, r_ref = r_sec + 1, r_sec + 2, r_sec + 3, r_sec + 4, r_sec + 5, r_sec + 6, r_sec + 7
    f_col, l_col = get_column_letter(4), get_column_letter(3 + len(HOQ_HOWS))
    for r_no, lbl in [(r_imp, "Absolute Score (SUMPRODUCT)"), (r_pct, "Relative Weight (%)"), (r_rnk, "Priority Rank (1=Top)"), (r_dir, "Direction"), (r_tgt, "Target Benchmark"), (r_own, "Process Owner"), (r_ref, "SRS / FMEA")]:
        ws_hq.row_dimensions[r_no].height = 30 if r_no in (r_tgt, r_own) else 22
        ws_hq.merge_cells(start_row=r_no, start_column=1, end_row=r_no, end_column=3)
        c = ws_hq.cell(r_no, 1, lbl)
        c.font, c.fill, c.border = FONT_BOLD, (FILL_MINT if r_no in (r_imp, r_rnk) else FILL_ZEBRA), GRID_BORDER
        c.alignment = Alignment(horizontal="right", vertical="center")
    for i, (hid, hname, hdir, bench, owner, ref) in enumerate(HOQ_HOWS):
        col = 4 + i
        cl = get_column_letter(col)
        c1 = ws_hq.cell(r_imp, col, f"=SUMPRODUCT($C${start_what}:$C${end_what},{cl}${start_what}:{cl}${end_what})")
        c1.font, c1.fill, c1.border = FONT_BOLD, FILL_MINT, GRID_BORDER
        c1.alignment = Alignment(horizontal="center", vertical="center")
        c2 = ws_hq.cell(r_pct, col, f"={cl}{r_imp}/SUM(${f_col}${r_imp}:${l_col}${r_imp})")
        c2.font, c2.border, c2.number_format = FONT_BODY, GRID_BORDER, "0.0%"
        c2.alignment = Alignment(horizontal="center", vertical="center")
        c3 = ws_hq.cell(r_rnk, col, f"=RANK({cl}{r_imp},${f_col}${r_imp}:${l_col}${r_imp})")
        c3.font, c3.fill, c3.border = FONT_BOLD, FILL_MINT, GRID_BORDER
        c3.alignment = Alignment(horizontal="center", vertical="center")
        for r_no, txt in [(r_dir, hdir), (r_tgt, bench), (r_own, owner), (r_ref, ref)]:
            c = ws_hq.cell(r_no, col, txt)
            c.font, c.border = Font(name="Calibri", size=9, bold=(r_no == r_dir), color="1E293B"), GRID_BORDER
            c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    for i, w in enumerate([9, 44, 6] + [16] * len(HOQ_HOWS) + [8, 8, 8, 9], 1):
        ws_hq.column_dimensions[get_column_letter(i)].width = w
    # Do NOT freeze D18 (it traps half the screen); keep sheet freely scrollable
    ch_hq = BarChart()
    ch_hq.type = "col"
    ch_hq.title = "HOQ Priority Ranking: TQM Process Controls (SUMPRODUCT Importance)"
    ch_hq.y_axis.title = "Weighted Score"
    ch_hq.add_data(Reference(ws_hq, min_col=4, max_col=3 + len(HOQ_HOWS), min_row=r_imp, max_row=r_imp), from_rows=True, titles_from_data=False)
    ch_hq.set_categories(Reference(ws_hq, min_col=4, max_col=3 + len(HOQ_HOWS), min_row=hdr_row, max_row=hdr_row))
    ch_hq.legend = None
    ch_hq.width = 24
    ch_hq.height = 10
    ws_hq.add_chart(ch_hq, f"A{r_ref + 2}")

    # 10. Role & Dashboard Catalogue
    _write_simple_sheet(
        wb, "Role & Dashboard Catalogue",
        "HMS ROLE & WORKSTATION CATALOGUE (34 INTERNAL ROLES)",
        "Operational landing desks, permitted workflows, and hard role boundaries.",
        ["#", "Role Name", "Domain", "Primary Landing Desk", "Key Operational Scope", "Hard Restriction / Boundary"],
        [
            [i + 1, s[1], s[2].replace("Internal — ", ""), s[8], s[6], s[9]]
            for i, s in enumerate(STAKEHOLDERS[:34])
        ],
        [6, 24, 24, 34, 42, 38]
    )

    # 11. Cross-Department Workflows
    _write_simple_sheet(
        wb, "Cross-Department Workflows",
        "END-TO-END CROSS-DEPARTMENT HOSPITAL WORKFLOWS (WF-01 TO WF-10)",
        "Process triggers, approval gates, destination registers, and Poka-Yoke safeguards across hospital departments.",
        ["Workflow ID", "Workflow Name", "Trigger / Initiator", "Operational Steps", "Control Gate / Approval", "Outcome & Poka-Yoke Safeguard"],
        [
            ["WF-01", "OPD Intake & Registration", "Patient / Receptionist", "Search patient -> Duplicate check -> Generate UHID -> Mask phone/ABHA", "Duplicate 409 check", "Permanent UHID; 0% duplicate charts"],
            ["WF-02", "Appointment & Leave Sync", "Receptionist / HR Admin", "Select doctor -> Derive open slots -> Book slot (leave dates excluded)", "Slot lock & leave block", "0% double-bookings; overlapping leave alerts"],
            ["WF-03", "Dept OPD Queue & Tokens", "OPD Desk Attendant", "Dept-scoped arrival check-in -> Triage -> Print <DEPT>-NNN -> Call next", "Dept scope & zero-PII board", "Clear room/floor routing; live OPD wait KPI"],
            ["WF-04", "Clinical Consult & Safe Rx", "Doctor / Nurse", "Vitals/NEWS2 -> 360 history -> Multi-diagnosis & follow-up -> Prescribe", "Allergy, DDI, duplicate, max-dose", "0% unflagged ADR; 15m critical escalation"],
            ["WF-05", "Diagnostic Lab Custody", "Doctor / Lab Tech", "Order -> Billing/coverage check -> Collect -> Accepted -> Verify -> Release", "SR-LAB-05 & verify gate", "0 unpaid reagent loss; 0 unverified releases"],
            ["WF-06", "Inpatient Bed & Isolation", "Ward Mgr / IPC / Housekeeping", "Admit -> Lock bed -> Clean on discharge -> Mark ready (Isolation blocked)", "Single-active-bed & Isolation lock", "0 double allocations; live Bed Turnaround KPI"],
            ["WF-07", "Billing, PM-JAY & GST", "Cashier / TPA / Finance", "Verify card -> Preview split -> Apply capped discount -> Collect -> Settle claim", "Expired card & Four-Eyes SoD", "100% itemized & tax credit-note reconciliation"],
            ["WF-08", "Biomedical Asset Lifecycle", "Store / Biomedical / Nurse", "PO -> Delayed flag -> GRN -> Commission -> Nurse Issue/Return -> Calibrate", "Commission & calib-due lock", "Single open issue; damaged return auto-ticket"],
            ["WF-09", "Statutory Licences & Audit", "Hospital Admin / Compliance", "Register licence + holder -> 60/30/7d alerts -> Print A4 Inspection Pack", "Expiry alerts & audit chain", "100% statutory readiness; zero silent edits"],
            ["WF-10", "Quality KPIs & Auto-CAPA", "Quality Mgr / Patient", "Log feedback/defects -> Compute timestamp KPIs -> Auto-CAPA on rating <= 2", "48h CAPA SLA & dual Pareto", "Operational SPC unskewed; >96% RPN reduction"],
        ],
        [12, 26, 22, 42, 24, 38]
    )

    # 12. TQM KPI Register
    _write_simple_sheet(
        wb, "TQM KPI Register",
        "HOSPITAL TQM KPI REGISTER (TIMESTAMP-DERIVED METRICS)",
        "All operational KPIs computed deterministically from stored workflow timestamps.",
        ["Category", "KPI Name", "Operational Formula", "Target Threshold", "Owner Roles"],
        [
            ["OPD Flow", "OPD Waiting Time", "Desk Called Time - Patient Check-in Time", "<= 30 minutes", "OPD Desk, Hospital Mgr, Quality Mgr"],
            ["OPD Flow", "Doctor Cycle Time", "Consultation End - Consultation Start", "<= 15 minutes", "Doctor, Hospital Mgr"],
            ["Diagnostics", "Lab Turnaround Time (TAT)", "Pathologist Verified - Sample Collected", "<= 240 minutes", "Lab Tech, Quality Mgr"],
            ["Revenue", "Billing Turnaround Time", "First Payment Time - Bill Created Time", "<= 30 minutes", "Cashier, Finance Admin, Quality Mgr"],
            ["Inpatient", "Bed Turnaround Time", "Bed Ready Time - Patient Vacated Time", "<= 60 minutes", "Housekeeping, Ward Mgr, Quality Mgr"],
            ["Quality", "CAPA Overdue Rate", "Overdue Open CAPAs / Open CAPAs x 100", "<= 10%", "Quality Mgr, Hospital Mgr"],
            ["Quality", "Process Sigma & DPMO", "Operational defect checksheet yield & Sigma", ">= 3.0 Sigma", "Quality Mgr, Hospital Mgr"],
            ["Biomedical", "Overdue Calibration %", "Overdue Active Units / Active Units x 100", "<= 5%", "Biomedical Engineer, Quality Mgr"],
            ["Biomedical", "Supplier On-Time Delivery %", "On-Time GRNs / Received POs x 100", ">= 85%", "Store Mgr, Biomedical Engineer"],
            ["Biomedical", "Overdue Equipment Returns", "Open Issue Movements Past Expected Return", "0", "Biomedical Engineer, Ward Mgr"],
        ],
        [14, 26, 40, 18, 34]
    )

    # 13. Security & Poka-Yoke
    _write_simple_sheet(
        wb, "Security & Poka-Yoke",
        "SECURITY, RBAC & MISTAKE-PROOFING (POKA-YOKE) CONTROLS",
        "Server-enforced access boundaries and error-prevention gates across hospital processes.",
        ["Control Area", "Rule / Mechanism", "Where Applied", "Expected Enforcement", "Risk Prevented"],
        [
            ["Q07 Input Masking", "+91-XXXXX-XXXXX & 14-digit ABHA", "Registration & Profile", "Rejects malformed digits at entry", "Unreachable emergency contacts & bad IDs"],
            ["Duplicate Guard", "Name+DOB or 10-digit phone check", "Patient Registration", "Blocks save (409) unless audited override", "Split charts & duplicate UHIDs"],
            ["Slot & Leave Lock", "Schedule-derived slots + leave check", "Appointments & Portal", "Hides leave slots; blocks double-book (409)", "Clinic crowding & absent-doctor visits"],
            ["34-Role RBAC", "Deny-by-default role permissions", "All hospital modules", "Returns 403 Forbidden + audit log", "Privilege creep & unauthorized clinical edits"],
            ["Four-Eyes SoD", "Maker-Checker approval queue", "Waivers, Discounts, Deactivate", "Self-approval blocked (403)", "Financial collusion & unauthorized waivers"],
            ["Clinical Safety", "Allergy, DDI, Duplicate, Max-Dose, NEWS2", "Prescribing & Vitals", "Hard stop requiring documented override", "Adverse drug reactions & missed sepsis"],
            ["SR-LAB-05 Gate", "Billing/verified-coverage check", "Lab & Radiology", "Blocks collection on unpaid self-pay", "Diagnostic reagent revenue leakage"],
            ["Bed & Asset Locks", "Single active admission & open issue", "Wards, Isolation & Equipment", "Blocks double bed, Isolation & uncalib issue", "HAI cross-exposure & faulty asset use"],
        ],
        [20, 28, 22, 34, 34]
    )

    # 14. Stakeholder Communication (Diagram + Handoff Table)
    ws_sc = _write_simple_sheet(
        wb, "Stakeholder Communication",
        "STAKEHOLDER COMMUNICATION & CONTROLLED INFORMATION HANDOFFS",
        "Shows how hospital roles communicate across care stages and which Poka-Yoke gate verifies each handoff.",
        ["From Stakeholder Hub", "To Stakeholder Hub", "Information Exchanged", "Poka-Yoke / Verification Gate", "Real-World Benefit"],
        [
            ["Patient / Portal", "Reception & OPD Desk", "Demographics, slot request, arrival", "Duplicate 409 check + slot/leave lock", "0 duplicate UHIDs; no double-bookings"],
            ["OPD Desk Attendant", "Doctor & Nurse", "Dept-scoped queue, <DEPT>-NNN token, vitals", "Department scope + zero-PII display + NEWS2", "Clear room routing; early deterioration alert"],
            ["Doctor", "Lab, Radiology & Blood Bank", "Lab/imaging orders, blood crossmatch request", "SR-LAB-05 billing/coverage authorization", "Zero unpaid reagent loss; traceable orders"],
            ["Lab & Radiology", "Doctor & Patient Portal", "Verified diagnostic results & panic values", "Verification lock + 15m critical alert SLA", "No unverified releases; rapid panic response"],
            ["Cashier & TPA Desk", "Patient & Finance Admin", "Itemized bill, coverage split, discount/claim", "Expired card block + doc checklist + 4-Eyes SoD", "Transparent bills; faster claim settlement"],
            ["HR, Store & Biomedical", "Clinical & Ward Teams", "Approved leave, commissioned & calibrated assets", "Leave slot block + calibration/issue lock", "No absent-doctor bookings; safe ward equipment"],
            ["All Operational Hubs", "Quality, Admin & NABH", "Timestamps, defect checksheets, licences, audit", "Live KPIs + 60/30/7d alerts + 48h auto-CAPA", "Continuous audit readiness & >96% RPN drop"],
        ],
        [22, 22, 34, 34, 34]
    )
    comm_xl = Path("docs/stakeholder_communication.png")
    if comm_xl.exists():
        img = XLImage(str(comm_xl))
        img.width = 960
        img.height = 530
        ws_sc.add_image(img, "A14")

    # 15. HMS Benchmark & Real-World Benefits
    ws_bm = _write_simple_sheet(
        wb, "HMS Benchmark & Benefits",
        "EXISTING HMS BENCHMARK COMPARISON & REAL-WORLD BENEFITS (WHAT PEOPLE GET)",
        "Compares existing hospital systems with our TQM-driven HMS and summarizes tangible benefits for every stakeholder group.",
        ["System / Platform", "Target Scale", "Key Strengths", "Observed Gap / Limitation", "Our HMS TQM Key Plus Point"],
        [
            ["Manual Paper Registers", "Small Clinics / Legacy Wards", "Zero IT setup cost", "High typos, duplicate files, lost labs, no KPIs", "Q07 masks, duplicate 409, live timestamp KPIs"],
            ["e-Hospital (NIC, Govt. of India)", "Public & Govt. Hospitals", "ABDM Scan & Share QR, ABHA HIP, OPD/IPD/Lab/OT", "Heavy setup; lacks native FMEA/PDCA/SPC loops", "Native Q07 Poka-Yoke, 21-mode FMEA, SPC & CAPA"],
            ["Bahmni (OpenMRS + OpenELIS + Odoo)", "NGO & Charitable Hospitals", "Modular EMR, LIS, PACS & Odoo billing/stock", "Complex multi-stack; no native PM-JAY/GST SoD", "Unified flow with PM-JAY, GST & 4-Eyes SoD"],
            ["Practo Insta (Cloud HMS)", "Private & Multi-Specialty", "Autocomplete intake, HL7 lab, corporate/TPA billing", "Proprietary SaaS; FMEA/SPC audit trails hidden", "Transparent live KPIs, DQI & dual Pareto charts"],
            ["MocDoc HMS (Cloud + LIMS)", "OPD/IPD & Diagnostic Chains", "WhatsApp booking, multilingual Rx, PM-JAY", "Subscription SaaS; no asset commissioning gate", "39-stakeholder RTM, calibration & licence locks"],
        ],
        [26, 22, 34, 34, 36]
    )
    # Section B on same sheet: Real-World Benefits — What People Get
    b_hdr_row = 12
    ws_bm.merge_cells(start_row=b_hdr_row, start_column=1, end_row=b_hdr_row, end_column=5)
    b_banner = ws_bm.cell(b_hdr_row, 1, "REAL-WORLD BENEFITS: WHAT PEOPLE GET FROM OUR HMS TQM SYSTEM")
    b_banner.font, b_banner.fill = FONT_HEADER, FILL_NAVY
    b_banner.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws_bm.row_dimensions[b_hdr_row].height = 24
    style_table_header(ws_bm, b_hdr_row + 1, ["People / Stakeholder Group", "Problem Before", "Our Key Plus Point", "Measurable Target", "Real-World Benefit People Get"])
    benefits_rows = [
        ["Patients & Families", "Long OPD queues, duplicate UHIDs, surprise bills", "Slot locks, <DEPT>-NNN board, live payer split & portal", "Wait <= 30m; 0 dup UHIDs", "Shorter waiting, transparent PM-JAY/co-pay bills, anytime reports"],
        ["Doctors & Nurses", "Missing allergy history, manual vitals, leave clashes", "360 timeline, allergy/DDI/max-dose stops, NEWS2 & leave sync", "Cycle <= 15m; 15m SLA", "Safer prescribing, early deterioration alerts, zero wasted clinic trips"],
        ["Lab, Radiology & Blood", "Unpaid tests processed, lost custody, late panic alerts", "SR-LAB-05 gate, Accepted step, verify lock & 15m SLA", "Lab TAT <= 240m", "Zero unpaid reagent loss, clear custody, faster emergency action"],
        ["Cashier, TPA & Finance", "Expired cards billed cashless, discount abuse, GST errors", "Card block, doc checklist, 4-Eyes SoD & proportional GST refunds", "Billing TAT <= 30m", "Clean claim submissions, zero collusion, accurate tax ledger"],
        ["Management & Quality", "Manual KPI guesses, missed licences, faulty ward assets", "Live timestamp KPIs, 60/30/7d alerts, calib. lock & 48h CAPA", ">96% FMEA RPN drop", "Continuous NABH-informed readiness & evidence-based improvement"],
    ]
    for idx, rdata in enumerate(benefits_rows, start=b_hdr_row + 2):
        fill = FILL_ZEBRA if idx % 2 == 1 else FILL_WHITE
        ws_bm.row_dimensions[idx].height = 44
        for c_i, val in enumerate(rdata, 1):
            c = ws_bm.cell(idx, c_i, val)
            c.font = FONT_BOLD if c_i == 1 else FONT_BODY
            c.fill, c.border = fill, GRID_BORDER
            c.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)

    path = OUT_DIR / "TQM_HMS_Master_Workbook.xlsx"
    for candidate in [path, OUT_DIR / "TQM_HMS_Master_Workbook_v2.xlsx", OUT_DIR / "TQM_HMS_Master_Workbook_v3.xlsx"]:
        try:
            wb.save(candidate)
            return candidate
        except PermissionError:
            continue
    return path


if __name__ == "__main__":
    for label, fn in [
        ("DOCX", build_docx_report),
        ("PPTX", build_pptx_presentation),
    ]:
        try:
            p = fn()
            print(f"GENERATED: {p} ({p.stat().st_size} bytes)")
        except PermissionError as exc:
            print(f"SKIPPED ({label} locked/open in another app): {exc.filename}")
