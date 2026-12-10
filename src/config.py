"""
config.py -- Single source of truth for app-wide constants and dropdown value lists.
Centralizing these here (instead of hardcoding in each view) is itself a Q07
data-accuracy control: every screen pulls from the exact same fixed lists.
"""
import os

APP_TITLE = "Hospital Management System | Q07: Improve Data Accuracy"
APP_VERSION = "2.5.0"
DEFAULT_INSECURE_SECRET_KEYS = {
    "",
    "hms_tqm_super_secret_key",
    "dev",
    "secret",
    "changeme",
    "default",
}
WINDOW_SIZE = "1150x680"

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.environ.get("HMS_DB_PATH") or os.path.join(BASE_DIR, "src", "database", "hms.db")

# ---- Institutional Identity & ABDM Alignment -----------------------------
UHID_PREFIX = "UHID-2026-"

# ---- Fixed dropdown lists (Q07 Feature: Dropdown Lists) -------------------
GENDERS = ["Male", "Female", "Other"]
BLOOD_GROUPS = ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"]
DEPARTMENTS = [
    # Clinical Departments
    "Cardiology", "Orthopedics", "Pediatrics", "General Medicine",
    "Neurology", "ENT", "Dermatology", "Gynecology", "Gynecology & Obstetrics",
    "Emergency & Trauma", "Intensive Care Unit (ICU)", "Operation Theatre",
    "Oncology", "Nephrology and Dialysis", "Urology", "Gastroenterology",
    "Pulmonology", "Endocrinology/Diabetology", "Psychiatry", "Ophthalmology",
    "Dental", "Obstetrics and Labour room", "Neonatology/NICU", "Anaesthesiology",
    "Plastic and Burns", "Cardiothoracic surgery", "Vascular surgery",
    "Rheumatology", "Physiotherapy and Rehab", "Pain clinic", "AYUSH",
    "Geriatrics", "Cath Lab", "Endoscopy suite", "General Surgery",
    "Preventive health check-up", "Vaccination", "Telemedicine",
    # Diagnostic Departments
    "Laboratory", "Laboratory & Diagnostics", "Radiology", "Radiology & Imaging",
    "Blood Bank", "Pathology & Histology", "Microbiology", "Nuclear Medicine",
    # Support Departments
    "Housekeeping & Sanitation", "Dietary & Nutrition",
    "Biomedical Engineering", "Ambulance & EMS", "Central Sterile Services (CSSD)",
    "Laundry and Linen", "Mortuary", "Security & Safety", "Medical Gas & Fire Safety",
    "Medical Social Work and Patient Grievance", "Biomedical Waste",
    # New Clinical OPD Departments
    "Paediatric Surgery", "Neurosurgery", "Radiotherapy", "Day Care",
    "Pre-anaesthesia Clinic", "IVF/Fertility", "Audiology and Speech", "Sleep Lab",
    # Administrative Departments
    "Front Desk & Reception", "Billing & Cashier", "Medical Records (MRD)",
    "Quality & Accreditation (NABH)", "Hospital Administration & HR", "Insurance & TPA Desk",
    "IT", "Accounts/Finance", "Purchase"
]
DOCTOR_SPECIALIZATIONS = [
    "Cardiologist", "Interventional Cardiologist", "Orthopedic Surgeon",
    "Joint Replacement Specialist", "Pediatrician", "Neonatologist",
    "General Physician", "Consultant Physician", "Neurologist", "Neurosurgeon",
    "ENT Specialist", "Head & Neck Surgeon", "Dermatologist",
    "Gynecologist", "Emergency Medicine Specialist",
    "Intensivist / Critical Care", "General Surgeon", "Pathologist", "Radiologist"
]
# Aligned with NABH & Base Project Guideline: Requested -> Confirmed -> Checked-in -> Waiting -> In consultation -> Completed / Cancelled / No-show
APPT_STATUS = ["Scheduled", "Confirmed", "Checked-in", "Waiting", "In consultation", "Completed", "Cancelled", "No-show"]
ROOM_TYPES = ["General Ward", "Semi-Private", "Private", "ICU", "Operation Theatre", "Emergency Observation"]
# Aligned with NABH & Base Project Guideline: Available -> Reserved -> Occupied -> Cleaning -> Maintenance / Blocked
ROOM_STATUS = ["Available", "Occupied", "Under Maintenance", "Cleaning / Sanitizing", "Reserved", "Blocked", "Isolation"]
LAB_ORDER_STATUS = ["Ordered", "Billing Pending", "Paid", "Sample Pending", "Collected", "Accepted", "Processing", "Verified", "Released", "Completed", "Cancelled"]
STAFF_ROLES = [
    "Nurse", "Head Nurse", "Ward Manager", "Receptionist", "OPD Desk Attendant",
    "Lab Technician", "Radiology Technician", "Cashier", "Ward Boy", "Administrator"
]
SHIFTS = ["Morning", "Evening", "Night"]
PAYMENT_METHODS = ["Cash", "Card", "UPI", "Insurance"]
PAYMENT_STATUS = ["Paid", "Pending", "Partially Paid"]
MEDICINE_CATEGORIES = ["Tablet", "Syrup", "Injection", "Ointment", "Surgical Item"]
DEFECT_CATEGORIES = ["Data Entry", "UI", "Validation", "Performance", "Other"]
DEFECT_SEVERITY = ["Low", "Medium", "High", "Critical"]
DEFECT_STATUS = ["Open", "Fixed"]

# ---- Clinical Orders & Doctor-Nurse Communication -------------------------
ORDER_TYPES = [
    "Medication", "Lab Test", "Nursing Care", "Vital Sign Monitoring",
    "Diet / Nutrition", "Physiotherapy", "Wound Care", "Discharge Clearance"
]
ORDER_URGENCIES = ["Routine", "Urgent", "STAT (Immediate)"]
ORDER_STATUSES = ["Ordered", "Acknowledged", "In Progress", "Completed", "Discontinued"]
TOKEN_STATUSES = ["Waiting", "Called", "In Consultation", "Completed", "Skipped"]
MESSAGE_URGENCIES = ["Normal", "Urgent", "Code Red"]

# ---- Clinical Poka-Yoke & Patient Safety Controls --------------------------
ALLERGIES = [
    "None",
    "Penicillin",
    "Sulfa Drugs",
    "Aspirin / NSAIDs",
    "Paracetamol",
    "Cephalosporins",
    "Latex",
    "Other"
]

DRUG_CONTRAINDICATION_MAP = {
    "Penicillin": ["amoxicillin", "ampicillin", "penicillin", "augmentin", "moxikind"],
    "Sulfa Drugs": ["bactrim", "sulfamethoxazole", "septra", "sulfa", "cotrimoxazole"],
    "Aspirin / NSAIDs": ["aspirin", "ibuprofen", "diclofenac", "naproxen", "combiflam", "brufen"],
    "Paracetamol": ["paracetamol", "crocin", "calpol", "acetaminophen", "dolo", "pacimol"],
    "Cephalosporins": ["cefixime", "ceftriaxone", "cephalexin", "cefuroxime", "taxim"]
}

STANDARD_APPOINTMENT_SLOTS = [
    "09:00", "09:30", "10:00", "10:30", "11:00", "11:30",
    "12:00", "14:00", "14:30", "15:00", "15:30", "16:00", "16:30", "17:00"
]

VITALS_RANGES = {
    "systolic": {"min": 60, "max": 250, "normal_min": 90, "normal_max": 130},
    "diastolic": {"min": 40, "max": 140, "normal_min": 60, "normal_max": 85},
    "pulse": {"min": 40, "max": 200, "normal_min": 60, "normal_max": 100},
    "temperature": {"min": 93.0, "max": 108.0, "normal_min": 97.0, "normal_max": 99.5},
    "spo2": {"min": 50, "max": 100, "normal_min": 95, "normal_max": 100}
}

# ---- Authentication & Role Management --------------------------------------
USER_ROLES = [
    "System Administrator",
    "Hospital Administrator",
    "Hospital Manager",
    "Hospital Owner",
    "Finance Admin",
    "HR Admin",
    "Compliance Officer",
    "Demo Evaluator",
    "Vendor Support",
    "Doctor",
    "Nurse",
    "Ward Manager",
    "Receptionist",
    "OPD Desk Attendant",
    "Lab Technician",
    "Cashier",
    "Patient",
    "Quality Manager",
    "Radiologist",
    "OT Manager",
    "Blood Bank Technician",
    "Housekeeping Supervisor",
    "Biomedical Engineer",
    "HR Manager",
    "Store/Inventory Manager",
    "Insurance/TPA Desk",
    "Ambulance Dispatcher",
    "Dietitian",
    "MRD Officer",
    "Mortuary Attendant",
    "CSSD Technician",
    "Infection Control Nurse",
    "Physiotherapist",
    "Security Officer",
    "Telemedicine Doctor"
]

# ---- Inpatient Admission & Stays -------------------------------------------
ADMISSION_STATUS = ["Admitted", "Discharged"]

# ---- Prescriptions & Pharmacy Clinical Workflow ----------------------------
DOSAGE_FREQUENCIES = [
    "Once daily (OD)",
    "Twice daily (BD)",
    "Thrice daily (TDS)",
    "Four times daily (QID)",
    "As needed (SOS)"
]
PRESCRIPTION_STATUS = ["Active", "Dispensed", "Completed", "Discontinued"]

# ---- Automated Database Backup ---------------------------------------------
BACKUP_DIR = os.path.join(BASE_DIR, "backups")

# ---- Demo Mode & Environment Helpers (Single Source of Truth) -------
def is_production_mode() -> bool:
    """Returns True when HMS_ENV=production."""
    return os.environ.get("HMS_ENV", "").strip().lower() == "production"


def is_demo_mode() -> bool:
    """
    Returns True if Demo Access Mode is enabled.
    Unconditionally disabled when HMS_ENV=production.
    Otherwise controlled by HMS_DEMO_MODE (defaults to '1' for academic builds).
    """
    if is_production_mode():
        return False
    val = os.environ.get("HMS_DEMO_MODE")
    if val is None:
        val = os.environ.get("HMS_DEMO", "1")
    return str(val).strip().lower() not in ("0", "false", "no", "off", "")


ROLE_LANDING = {
    "System Administrator": "dashboard",
    "Admin": "dashboard",
    "Hospital Administrator": "approvals",
    "Hospital Manager": "dashboard",
    "Hospital Owner": "dashboard",
    "Finance Admin": "billing",
    "HR Admin": "staff",
    "Compliance Officer": "audit",
    "Demo Evaluator": "dashboard",
    "Vendor Support": "audit",
    "Doctor": "emr",
    "Nurse": "nursing",
    "Ward Manager": "bedboard",
    "Receptionist": "patients",
    "OPD Desk Attendant": "opd-desk",
    "Lab Technician": "lab",
    "Cashier": "billing",
    "Patient": "portal",
    "Quality Manager": "audit",
    "Radiologist": "radiology",
    "OT Manager": "ot",
    "Blood Bank Technician": "bloodbank",
    "Housekeeping Supervisor": "housekeeping",
    "Biomedical Engineer": "biomedical",
    "HR Manager": "staff",
    "Store/Inventory Manager": "facility",
    "Insurance/TPA Desk": "insurance",
    "Ambulance Dispatcher": "ambulance",
    "Dietitian": "dietetics",
    "MRD Officer": "mrd",
    "Mortuary Attendant": "mortuary",
    "CSSD Technician": "cssd",
    "Infection Control Nurse": "infection-control",
    "Physiotherapist": "physiotherapy",
    "Security Officer": "security-log",
    "Telemedicine Doctor": "telemedicine",
}


def get_role_landing_tab(role: str) -> str:
    """Returns the SPA landing tab id for a role, defaulting to 'dashboard'."""
    return ROLE_LANDING.get(role, "dashboard")


def get_role_landing_route(role: str) -> str:
    """Returns the full SPA landing route (e.g. '/#emr') for a role."""
    return f"/#{get_role_landing_tab(role)}"


# ---- Role-Specific Dashboard Widgets (Single Source of Truth) --------------
DASHBOARD_WIDGETS = {
    "Receptionist": [
        "today_appointments",
        "checkins_waiting",
        "registrations_today",
        "no_show_rate",
    ],
    "OPD Desk Attendant": [
        "department_queue",
        "opd_waiting_time",
        "next_token",
    ],
    "Doctor": [
        "my_appointments_today",
        "my_queue",
        "my_avg_cycle_time",
        "my_pending_lab_results",
    ],
    "Nurse": [
        "ward_bed_occupancy",
        "pending_nursing_tasks",
        "medication_due",
    ],
    "Ward Manager": [
        "ward_bed_occupancy",
        "pending_nursing_tasks",
        "medication_due",
        "equipment_lifecycle_alerts",
    ],
    "Lab Technician": [
        "pending_samples",
        "lab_tat",
        "lab_tat_breaches",
        "critical_lab_values",
    ],
    "Cashier": [
        "unpaid_bills",
        "today_collections",
        "pending_insurance_claims",
    ],
    "Quality Manager": [
        "opd_waiting_time",
        "lab_tat",
        "no_show_rate",
        "dpmo_sigma",
        "open_capa",
        "capa_overdue_rate",
        "billing_turnaround",
        "bed_turnaround",
        "defect_pareto",
    ],
    "Hospital Administrator": [
        "total_patients",
        "total_doctors",
        "scheduled_appts",
        "available_rooms",
        "opd_queue_waiting",
        "bed_occupancy",
        "appointment_status_breakdown",
        "room_status_breakdown",
        "licences_expiring",
    ],
    "Hospital Manager": [
        "total_patients",
        "total_doctors",
        "scheduled_appts",
        "available_rooms",
        "opd_queue_waiting",
        "total_revenue",
        "opd_waiting_time",
        "doctor_cycle_time",
        "lab_tat",
        "no_show_rate",
        "bed_occupancy",
        "appointment_status_breakdown",
        "room_status_breakdown",
        "dpmo_sigma",
        "billing_turnaround",
        "capa_overdue_rate",
        "bed_turnaround",
        "recent_audit",
        "critical_equipment_out",
        "equipment_lifecycle_alerts",
    ],
    "System Administrator": [
        "total_patients",
        "total_doctors",
        "scheduled_appts",
        "available_rooms",
        "opd_queue_waiting",
        "opd_waiting_time",
        "doctor_cycle_time",
        "lab_tat",
        "no_show_rate",
        "bed_occupancy",
        "appointment_status_breakdown",
        "room_status_breakdown",
        "dpmo_sigma",
        "billing_turnaround",
        "capa_overdue_rate",
        "bed_turnaround",
        "recent_audit",
    ],
    "Hospital Owner": [
        "total_revenue",
        "bed_occupancy",
        "opd_waiting_time",
        "dpmo_sigma",
        "no_show_rate",
        "licences_expiring",
    ],
    "Finance Admin": [
        "unpaid_bills",
        "today_collections",
        "total_revenue",
        "pending_insurance_claims",
    ],
    "HR Admin": [
        "total_doctors",
        "pending_nursing_tasks",
        "welcome_modules",
    ],
    "Compliance Officer": [
        "recent_audit",
        "dpmo_sigma",
        "open_capa",
        "capa_overdue_rate",
        "billing_turnaround",
        "bed_turnaround",
        "defect_pareto",
        "licences_expiring",
    ],
    "Demo Evaluator": [
        "welcome_modules",
        "total_patients",
        "total_doctors",
        "scheduled_appts",
        "available_rooms",
        "opd_waiting_time",
        "dpmo_sigma",
    ],
    "Vendor Support": [
        "welcome_modules",
    ],
    "Biomedical Engineer": [
        "welcome_modules",
        "equipment_lifecycle_alerts",
    ],
    "Insurance/TPA Desk": [
        "unverified_coverages",
        "pending_insurance_claims",
        "welcome_modules",
    ],
    "Patient": [
        "my_upcoming_appointments",
        "my_recent_reports",
        "my_unpaid_bills",
    ],
}

DASHBOARD_TITLES = {
    "Receptionist": "Front Desk Overview",
    "OPD Desk Attendant": "OPD Desk Overview",
    "Doctor": "Clinical Overview",
    "Nurse": "Nursing Station Overview",
    "Ward Manager": "Ward Overview",
    "Lab Technician": "Lab Overview",
    "Cashier": "Billing & Collections Overview",
    "Quality Manager": "Quality & TQM Overview",
    "Hospital Administrator": "Hospital Administration & Approvals Overview",
    "Hospital Manager": "Hospital Operations Overview",
    "System Administrator": "System Administration & Security Overview",
    "Hospital Owner": "Executive Summary (Non-PII Level 1)",
    "Finance Admin": "Financial Control & Revenue Overview",
    "HR Admin": "Workforce & Roster Overview",
    "Compliance Officer": "Audit, Compliance & Break-Glass Overview",
    "Demo Evaluator": "Read-Only Demo Evaluator Tour",
    "Vendor Support": "Technical Support Diagnostic Console",
    "Patient": "My Health Portal Overview",
}

DASHBOARD_WIDGET_ALIASES = {
    "revenue": "total_revenue",
    "quality": "dpmo_sigma",
    "sigma": "dpmo_sigma",
    "dpmo": "dpmo_sigma",
    "audit": "recent_audit",
    "audit_log": "recent_audit",
    "opd_wait": "opd_waiting_time",
    "cycle_time": "doctor_cycle_time",
    "tat": "lab_tat",
    "noshow": "no_show_rate",
    "capa": "open_capa",
    "pareto": "defect_pareto",
}


def resolve_dashboard_widget_name(widget_name: str) -> str:
    """Normalizes widget name aliases to canonical DASHBOARD_WIDGETS keys."""
    key = (widget_name or "").strip().lower().replace("-", "_")
    return DASHBOARD_WIDGET_ALIASES.get(key, key)


def get_dashboard_widgets(role: str) -> list:
    """Returns allowed dashboard widget IDs for a role (or minimal welcome for unlisted roles)."""
    lookup = "System Administrator" if role == "Admin" else role
    if lookup in DASHBOARD_WIDGETS:
        return list(DASHBOARD_WIDGETS[lookup])
    return ["welcome_modules"]


def get_dashboard_title(role: str) -> str:
    """Returns role-tailored Dashboard page title."""
    lookup = "System Administrator" if role == "Admin" else role
    if lookup in DASHBOARD_TITLES:
        return DASHBOARD_TITLES[lookup]
    return f"{role} Workspace Overview" if role else "Workspace Overview"


DEMO_ROLE_GROUPS = [
    "Front Office",
    "Clinical",
    "Diagnostics",
    "Inpatient",
    "Finance",
    "Support",
    "Quality",
    "Administration",
    "Patient Portal",
]

ROLE_UI_METADATA = {
    "Receptionist": {
        "group": "Front Office",
        "icon": "clipboard-user",
        "description": "Register UHID/ABHA patients, book non-overlapping slots, and issue visitor passes.",
    },
    "OPD Desk Attendant": {
        "group": "Front Office",
        "icon": "ticket",
        "description": "Manage department check-in, issue sequential tokens, and call waiting patients.",
    },
    "Patient": {
        "group": "Patient Portal",
        "icon": "user",
        "description": "View personal appointments, verified lab reports, prescriptions, and bills.",
    },
    "Doctor": {
        "group": "Clinical",
        "icon": "stethoscope",
        "description": "Review 360° EMR charts, record SOAP notes, write clinical orders, and e-prescribe.",
    },
    "Telemedicine Doctor": {
        "group": "Clinical",
        "icon": "video",
        "description": "Conduct remote teleconsultations and update virtual encounter records.",
    },
    "OT Manager": {
        "group": "Clinical",
        "icon": "activity",
        "description": "Coordinate surgical schedules and verify WHO Surgical Safety Checklists.",
    },
    "Physiotherapist": {
        "group": "Clinical",
        "icon": "heart-pulse",
        "description": "Log inpatient/outpatient physiotherapy rehabilitation plans and progress sessions.",
    },
    "Dietitian": {
        "group": "Clinical",
        "icon": "utensils",
        "description": "Prescribe therapeutic clinical diets and track allergy-safe meal delivery.",
    },
    "MRD Officer": {
        "group": "Clinical",
        "icon": "folder",
        "description": "Assign ICD diagnostic codes and track medical record archive requests.",
    },
    "Lab Technician": {
        "group": "Diagnostics",
        "icon": "flask",
        "description": "Enforce paid-sample gates, enter quantitative values, and release verified reports.",
    },
    "Radiologist": {
        "group": "Diagnostics",
        "icon": "scan",
        "description": "Review imaging modalities (X-Ray, CT, MRI) and sign diagnostic findings.",
    },
    "Blood Bank Technician": {
        "group": "Diagnostics",
        "icon": "droplet",
        "description": "Screen blood donors, track component inventory, and process cross-match requests.",
    },
    "Nurse": {
        "group": "Inpatient",
        "icon": "syringe",
        "description": "Record ward vitals, execute MAR doses, acknowledge doctor orders, and sign handovers.",
    },
    "Ward Manager": {
        "group": "Inpatient",
        "icon": "bed",
        "description": "Manage ward bed allocation matrix, inpatient transfers, and turnover status.",
    },
    "Infection Control Nurse": {
        "group": "Inpatient",
        "icon": "shield-alert",
        "description": "Monitor HAI surveillance cases and enforce isolation & hygiene audits.",
    },
    "Cashier": {
        "group": "Finance",
        "icon": "credit-card",
        "description": "Generate itemized bills, collect IPD advance deposits, and settle payments.",
    },
    "Insurance/TPA Desk": {
        "group": "Finance",
        "icon": "file-check",
        "description": "Submit cashless TPA pre-authorizations and reconcile insurance claims.",
    },
    "Housekeeping Supervisor": {
        "group": "Support",
        "icon": "sparkles",
        "description": "Coordinate terminal bed sanitization and biohazard cleaning turnaround tasks.",
    },
    "Biomedical Engineer": {
        "group": "Support",
        "icon": "wrench",
        "description": "Track medical equipment preventive maintenance and calibration certificates.",
    },
    "Store/Inventory Manager": {
        "group": "Support",
        "icon": "boxes",
        "description": "Manage hospital infrastructure tickets, consumables, and supply requisitions.",
    },
    "Ambulance Dispatcher": {
        "group": "Support",
        "icon": "truck",
        "description": "Dispatch ALS/BLS emergency ambulances and track active fleet trips.",
    },
    "CSSD Technician": {
        "group": "Support",
        "icon": "shield-check",
        "description": "Log autoclave sterilization cycles and validate chemical indicator passes.",
    },
    "Mortuary Attendant": {
        "group": "Support",
        "icon": "archive",
        "description": "Maintain decedent cold-chamber intake registry and authorized release logs.",
    },
    "Quality Manager": {
        "group": "Quality",
        "icon": "award",
        "description": "Audit NABH checklists, investigate CAPA incidents, inspect logs, and track SPC.",
    },
    "System Administrator": {
        "group": "Administration",
        "icon": "shield",
        "description": "Manage users, roles, technical configuration, backups, and security logs (clinical PII masked).",
    },
    "Hospital Administrator": {
        "group": "Administration",
        "icon": "building",
        "description": "Department setup, staff rosters, nurse assignments, and operational approvals.",
    },
    "Hospital Manager": {
        "group": "Administration",
        "icon": "building",
        "description": "Executive KPI dashboard monitoring, departmental approvals, and operational oversight.",
    },
    "Hospital Owner": {
        "group": "Administration",
        "icon": "trending-up",
        "description": "Read-only Level 1 aggregated KPIs and department trends with zero patient-identifiable data.",
    },
    "Finance Admin": {
        "group": "Administration",
        "icon": "credit-card",
        "description": "Approve service tariffs, billing discounts, refunds, and day-end cash reconciliation.",
    },
    "HR Admin": {
        "group": "Administration",
        "icon": "users",
        "description": "Administer staff directory, shift rosters, leaves, and payroll compliance.",
    },
    "Compliance Officer": {
        "group": "Administration",
        "icon": "file-check",
        "description": "Inspect immutable hash-chained audit trails, SoD approvals, and break-glass access reviews.",
    },
    "Demo Evaluator": {
        "group": "Administration",
        "icon": "eye",
        "description": "Guided read-only system tour across all clinical and operational modules (Demo Mode only).",
    },
    "Vendor Support": {
        "group": "Administration",
        "icon": "wrench",
        "description": "Time-limited, audited technical diagnostics session granted by System Administrator.",
    },
    "HR Manager": {
        "group": "Administration",
        "icon": "users",
        "description": "Administer staff directory, shift duty rosters, and leave approvals.",
    },
    "Security Officer": {
        "group": "Administration",
        "icon": "lock",
        "description": "Monitor campus gate entry logs, emergency incidents, and safety rounds.",
    },
}

# ---- Diagnostic Laboratory & Radiology Testing ----------------------------
LAB_CATEGORIES = ["Hematology", "Biochemistry", "Pathology", "Radiology", "Microbiology"]
LAB_TEST_TEMPLATES = {
    "Hemoglobin": {"category": "Hematology", "unit": "g/dL", "ref_min": 12.0, "ref_max": 17.5},
    "Fasting Blood Sugar": {"category": "Biochemistry", "unit": "mg/dL", "ref_min": 70.0, "ref_max": 99.0},
    "Serum Creatinine": {"category": "Biochemistry", "unit": "mg/dL", "ref_min": 0.6, "ref_max": 1.2},
    "Platelet Count": {"category": "Hematology", "unit": "10^3/uL", "ref_min": 150.0, "ref_max": 450.0},
    "Total Cholesterol": {"category": "Biochemistry", "unit": "mg/dL", "ref_min": 125.0, "ref_max": 200.0},
    "Serum Bilirubin": {"category": "Biochemistry", "unit": "mg/dL", "ref_min": 0.2, "ref_max": 1.2},
    "WBC Count": {"category": "Hematology", "unit": "/mcL", "ref_min": 4000.0, "ref_max": 11000.0},
}

# ---- Honest HIS Coverage Map & Simulated Feature Registry -----------------
COVERAGE_MAP = [
    {"area": "Patient Registration & UHID", "priority": "P0", "status": "Deep", "evidence": "src/models/patient.py, src/api/patients.py (patients, patient_identifiers, patient_merge_history)", "srs_ids": "FR-01..03, FR-33, SR-RBAC-02", "note": "UHID, ABHA masking, duplicate 409 detection, 24h merge undo, SoD soft-deactivate."},
    {"area": "Appointments & OPD Scheduling", "priority": "P0", "status": "Deep", "evidence": "src/models/appointment.py, src/api/appointments.py (appointments, doctor_schedule, appointment_status_history)", "srs_ids": "FR-04..06, FR-31, SR-WF-03", "note": "Partial unique slot lock, BEGIN IMMEDIATE 409, approved doctor-leave slot & booking block."},
    {"area": "OPD Queue & Tokens", "priority": "P0", "status": "Deep", "evidence": "src/models/opd_desk.py, src/api/opd_desk_api.py, src/api/opd_queue.py (opd_queue, opd_desks)", "srs_ids": "FR-27, FR-28", "note": "Sequential <DEPT>-NNN tokens, dept-scoped desks, zero-PII public /display/<dept_code>."},
    {"area": "Consultation & EMR", "priority": "P0", "status": "Deep", "evidence": "src/models/encounter.py, src/api/encounters.py (encounters, encounter_diagnoses, follow_ups)", "srs_ids": "SR-CLN-001, FR-43, SR-NORM-03/04", "note": "SOAP + specialty templates, coded multi-diagnoses, structured follow-ups & 360 timeline."},
    {"area": "Prescription & Medication Safety", "priority": "P0", "status": "Deep", "evidence": "src/models/prescription.py, src/api/prescriptions.py (prescriptions, drug_formulary)", "srs_ids": "FR-07..09, FR-24, SR-CLN-002", "note": "Allergy, DDI, duplicate-therapy, and max-dose Poka-Yoke guards; external retail Rx print."},
    {"area": "Laboratory / LIS", "priority": "P0", "status": "Deep", "evidence": "src/models/lab_test.py, src/api/lab_tests.py (lab_tests, lab_status_history, lab_test_catalog)", "srs_ids": "FR-32, SR-LAB-001..004, SR-WF-01", "note": "SR-LAB-05 billing gate, Accepted specimen receipt, verify-before-release, critical alerts."},
    {"area": "Billing & Payments", "priority": "P0", "status": "Deep", "evidence": "src/models/bill.py, src/api/bills.py, src/api/finance_ext_api.py (bills, bill_items, payments)", "srs_ids": "SR-BIL-001/002, FR-42, SR-NORM-01/02", "note": "Normalized bill_items & payments, partial payments, idempotency, SoD discounts/refunds."},
    {"area": "Security, Audit & Backup", "priority": "P0", "status": "Deep", "evidence": "src/auth/permissions.py, src/api/auth.py, src/api/governance_sod_api.py, scripts/restore_backup.py", "srs_ids": "FR-26, FR-29, FR-30, FR-35, SR-SEC-001..007", "note": "34-role deny-by-default RBAC, CSRF, bcrypt, SHA-256 audit chain, 4-eyes SoD, break-glass."},
    {"area": "Emergency & Triage", "priority": "P1", "status": "Working", "evidence": "src/models/triage.py, src/api/triage.py, src/api/emergency_api.py (triage_assessments, emergency_visits)", "srs_ids": "SR-TRG-001/002", "note": "Physiological vitals validation, Code Red/Yellow/Green triage, NEWS2 escalation alerts."},
    {"area": "IPD / ADT & Beds", "priority": "P1", "status": "Working", "evidence": "src/models/admission.py, src/models/ward_bed.py, src/api/admissions.py, src/api/wards.py (admissions, wards, rooms, bed_transfers)", "srs_ids": "SR-BED-001/002, SR-WF-02", "note": "Ward bed board, admission/transfer/discharge, Isolation bed allocation block."},
    {"area": "Nursing Station & MAR", "priority": "P1", "status": "Working", "evidence": "src/models/nursing.py, src/api/nursing_api.py, src/api/shift_handover.py (nurse_assignments, mar_records)", "srs_ids": "SR-RBAC-03", "note": "Nurse-ward/doctor assignments, MAR administration, vitals, and shift handovers."},
    {"area": "Quality, Incidents & CAPA", "priority": "P1", "status": "Deep", "evidence": "src/models/quality_audit.py, src/api/quality_audit.py, src/api/safety_dqi_api.py (quality_incidents, capa_actions, defect_log)", "srs_ids": "FR-22..25, SR-QI-001..004", "note": "Defect checksheets, SPC c-chart, Six Sigma DPMO, NABH checklists, CAPA SLA tracking."},
    {"area": "Reports & Analytics (KPIs / TQM)", "priority": "P1", "status": "Deep", "evidence": "src/models/kpi.py, src/api/dashboard.py, src/api/export.py", "srs_ids": "FR-34, FR-39, FR-41, FR-45, SR-KPI-001/02", "note": "Timestamp-derived OPD Wait, Lab TAT, Billing Turnaround, CAPA Overdue Rate, SVG charts."},
    {"area": "Radiology / PACS", "priority": "P2", "status": "Working", "evidence": "src/api/radiology_api.py (radiology_orders)", "srs_ids": "SR-RAD-001", "note": "Imaging order & radiologist findings report + critical alerts; DICOM viewer is simulated."},
    {"area": "Blood Bank", "priority": "P2", "status": "Working", "evidence": "src/api/blood_bank_api.py (blood_donors, blood_inventory, blood_requests)", "srs_ids": "SR-BB-001", "note": "Donor registry, component inventory, crossmatch, and unit issue."},
    {"area": "Operation Theatre (OT)", "priority": "P2", "status": "Working", "evidence": "src/api/ot_api.py (ot_schedules)", "srs_ids": "SR-OT-001", "note": "OT scheduling and WHO surgical safety pre-op/time-out checklist."},
    {"area": "ICU Monitoring", "priority": "P2", "status": "Prototype", "evidence": "src/api/wards.py (/api/icu, icu_monitoring_logs)", "srs_ids": "SR-ICU-001", "note": "Basic ventilator, FiO2, GCS, and urine output log without live bedside monitor feeds."},
    {"area": "Insurance & TPA", "priority": "P2", "status": "Working", "evidence": "src/api/finance_ext_api.py, src/models/billing_ext.py (patient_coverages, insurance_claims)", "srs_ids": "SR-INS-001, SR-COV-01", "note": "Coverage cards (masked), simulated PM-JAY/TPA verification, co-pay/sum-insured split, and claims."},
    {"area": "GST & Billing Tax Rules", "priority": "P2", "status": "Working", "evidence": "src/models/billing_ext.py, src/api/bills.py (gst_rules, bill_refunds, hospital_profile.gstin)", "srs_ids": "SR-GST-01", "note": "Configurable GST rules (default exempt), CGST/SGST/IGST breakup, credit-note tax reversals."},
    {"area": "HR, Roster & Payroll", "priority": "P2", "status": "Working", "evidence": "src/api/people_api.py, src/api/staff.py (staff, staff_rosters, staff_leaves, payroll_runs)", "srs_ids": "SR-HR-001", "note": "Staff directory, shift rosters, leave approvals (linked to doctor booking), payroll runs."},
    {"area": "Medical Records & Certificates", "priority": "P2", "status": "Working", "evidence": "src/api/records_phase5_api.py (medical_certificates, mlc_records, medical_records)", "srs_ids": "SR-MRD-001", "note": "Medical/fitness certificates, MLC register, and MRD record indexing."},
    {"area": "Patient Portal & Telemedicine", "priority": "P2", "status": "Working", "evidence": "src/api/patient_portal_api.py, src/api/hospital_services_api.py", "srs_ids": "SR-RBAC-04", "note": "Patient portal cancel/reschedule/reports/pay works; telemedicine video link is simulated."},
    {"area": "Inventory & Procurement", "priority": "P3", "status": "Prototype", "evidence": "src/api/inventory_api.py (inventory_items, ward_requisitions)", "srs_ids": "SR-INV-001", "note": "General store catalog and ward issue requisitions; no full PO/GRN accounting."},
    {"area": "Housekeeping, Laundry, CSSD, Biomedical & Facilities", "priority": "P3", "status": "Working", "evidence": "src/api/support_api.py, src/api/admin_ext_api.py, src/models/admin_ext.py, src/models/equipment_flow.py (biomedical_equipment, equipment_locations, equipment_purchase_orders, equipment_receipts, equipment_movements, equipment_maintenance_log, facility_tickets)", "srs_ids": "SR-SUP-001, SR-SUP-003, SR-EQ-001, SR-EQ-002", "note": "Full equipment lifecycle: PO/GRN receiving, commissioning gate, nurse issue/return desk, open-issue lock, timeline, calibration/AMC/overdue alerts, and downtime KPI."},
    {"area": "Hospital Licences & Accreditation", "priority": "P2", "status": "Working", "evidence": "src/api/admin_ext_api.py, src/models/admin_ext.py (hospital_licenses)", "srs_ids": "SR-ADM-004", "note": "Tracks statutory/accreditation licences, 60/30/7-day expiry alerts, document uploads, and dashboard expiry counts."},
    {"area": "TQM Quality Goals", "priority": "P1", "status": "Working", "evidence": "src/api/admin_ext_api.py, src/models/admin_ext.py (quality_goals)", "srs_ids": "SR-QLT-008", "note": "Live KPI target-vs-actual tracking with FMEA/PDCA linkage and Q07 safety feature drilldowns."},
    {"area": "Diet & Nutrition", "priority": "P3", "status": "Prototype", "evidence": "src/api/support_api.py (diet_orders)", "srs_ids": "SR-SUP-002", "note": "Basic patient diet order and delivery acknowledgement."},
    {"area": "Infection Control", "priority": "P3", "status": "Prototype", "evidence": "src/api/support_api.py, src/api/wards.py", "srs_ids": "SR-WF-02", "note": "Infection-control checklist plus Isolation bed status enforcement."},
    {"area": "Physiotherapy, Dialysis, Maternity & Vaccination", "priority": "P3", "status": "Prototype", "evidence": "src/api/hospital_services_api.py", "srs_ids": "SR-SPC-001", "note": "Specialty session/visit logging forms and tables."},
    {"area": "Mortuary", "priority": "P3", "status": "Prototype", "evidence": "src/api/support_api.py", "srs_ids": "SR-SUP-003", "note": "Basic mortuary release/custody log."},
    {"area": "Pharmacy Dispensing & Stock", "priority": "P4", "status": "Not built", "evidence": "docs/KNOWN_LIMITS.md (legacy medicines/purchase_orders deprecated)", "srs_ids": "FR-24", "note": "Intentionally out of scope; replaced by Drug Formulary & external retail Rx."},
    {"area": "Interoperability (ABDM / FHIR / HL7 / DICOM)", "priority": "P4", "status": "Simulated", "evidence": "src/api/bills.py (/upi-qr), src/static/js/app.js, src/utils/validators.py", "srs_ids": "docs/KNOWN_LIMITS.md", "note": "Local ABHA/UHID formatting, simulated UPI QR, DICOM modal, and offline SMS/video stubs."},
]

SIMULATED_FEATURES = {
    "online_upi_payment": {
        "key": "online_upi_payment",
        "label": "Simulated",
        "note": "Simulated Online / UPI Payment — no real payment gateway connected.",
    },
    "dicom_viewer": {
        "key": "dicom_viewer",
        "label": "Simulated",
        "note": "Simulated Image Viewer — displays order metadata & findings without a live PACS/DICOM server.",
    },
    "sms_whatsapp_gateway": {
        "key": "sms_whatsapp_gateway",
        "label": "Simulated",
        "note": "Offline SMS / WhatsApp Gateway stub — no external messaging carrier connected.",
    },
    "telemedicine_video": {
        "key": "telemedicine_video",
        "label": "Simulated",
        "note": "Simulated Telemedicine Video session — no live WebRTC/video server connected.",
    },
    "abdm_exchange": {
        "key": "abdm_exchange",
        "label": "Simulated",
        "note": "Local ABHA/UHID formatting only — no live national ABDM HIE-CM / FHIR API exchange.",
    },
    "coverage_verification": {
        "key": "coverage_verification",
        "label": "Simulated verification",
        "note": "Simulated Coverage / PM-JAY Verification — checks format, dates, and duplicate cards locally; no live insurer/PM-JAY API.",
    },
}
