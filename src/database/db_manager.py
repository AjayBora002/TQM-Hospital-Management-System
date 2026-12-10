"""
db_manager.py -- Connection handling + schema creation for every HMS module.
Models (src/models/*.py) call get_connection(); nothing outside this package
talks to sqlite3 directly, so the schema has exactly one source of truth.
"""
import sqlite3
import sys
import os
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config  # noqa: E402


def get_connection():
    conn = sqlite3.connect(config.DB_PATH, timeout=30.0)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.row_factory = sqlite3.Row
    return conn


# Single source of truth for seeded academic/demo users across DB and Auth UI
SEEDED_DEMO_USERS = [
    ("admin", "admin123", "System Administrator", "Dr. Ajay Bora (System Admin)", "admin@hospital.local"),
    ("owner", "owner123", "Hospital Owner", "Shri Vikramaditya Birla (Hospital Owner)", "owner@hospital.local"),
    ("hospital_manager", "hosp123", "Hospital Manager", "Dr. Sunita Rao (Medical Superintendent)", "manager@hospital.local"),
    ("hospital_admin", "hospadm123", "Hospital Administrator", "Dr. Meera Kulkarni (Hospital Administrator)", "hospital.admin@hospital.local"),
    ("fin_admin", "fin123", "Finance Admin", "CA Meera Deshpande (Finance Admin)", "finance.admin@hospital.local"),
    ("hr_admin", "hradmin123", "HR Admin", "Anjali Verma (HR Admin)", "hr.admin@hospital.local"),
    ("compliance", "comp123", "Compliance Officer", "Adv. R. Subramanian (Compliance Officer)", "compliance@hospital.local"),
    ("evaluator", "demo123", "Demo Evaluator", "TQM Jury Evaluator (Read-Only Demo)", "evaluator@hospital.local"),
    ("vendor_support", "vendor123", "Vendor Support", "Kiran Patel (L3 Vendor Support)", "support@vendor.local"),
    ("doctor", "doctor123", "Doctor", "Dr. Rajesh Sharma (Lead Cardiologist)", "doctor@hospital.local"),
    ("receptionist", "recep123", "Receptionist", "Priya Verma (Front Desk Lead)", "reception@hospital.local"),
    ("nurse", "nurse123", "Nurse", "Sister Sunita Patel (In-Charge Nurse)", "nurse@hospital.local"),
    ("ward_manager", "ward123", "Ward Manager", "Vikram Joshi (Central Ward Supervisor)", "ward@hospital.local"),
    ("lab_tech", "lab123", "Lab Technician", "Anil Kumar (Senior Medical Lab Tech)", "lab@hospital.local"),
    ("desk_ent", "desk123", "OPD Desk Attendant", "Rajesh Kumar (ENT OPD Desk)", "desk.ent@hospital.local"),
    ("desk_general", "desk123", "OPD Desk Attendant", "Sunil Varma (General OPD Desk)", "desk.general@hospital.local"),
    ("cashier", "cash123", "Cashier", "Ramesh Gupta (Senior Billing Officer)", "cashier@hospital.local"),
    ("patient", "patient123", "Patient", "Rohan Sharma (Patient Portal)", "rohan.patient@example.com"),
    ("quality_mgr", "quality123", "Quality Manager", "Dr. Ananya Roy (NABH Quality Director)", "quality@hospital.local"),
    ("radiologist", "radio123", "Radiologist", "Dr. Deepak Varma (Chief Radiologist)", "radiology@hospital.local"),
    ("ot_mgr", "ot123", "OT Manager", "Dr. Sanjay Malhotra (OT Coordinator)", "ot@hospital.local"),
    ("blood_tech", "blood123", "Blood Bank Technician", "Kavita Nair (Blood Bank Officer)", "bloodbank@hospital.local"),
    ("housekeeping_sup", "clean123", "Housekeeping Supervisor", "Mohan Lal (Sanitation Supervisor)", "housekeeping@hospital.local"),
    ("biomed_eng", "biomed123", "Biomedical Engineer", "Eng. Suresh Nair (Bio-Medical Lead)", "biomed@hospital.local"),
    ("store_mgr", "store123", "Store/Inventory Manager", "Alok Mathur (Central Stores Incharge)", "stores@hospital.local"),
    ("tpa_desk", "tpa123", "Insurance/TPA Desk", "Neha Kothari (TPA & Claims Coordinator)", "insurance@hospital.local"),
    ("ambulance_dispatch", "ems123", "Ambulance Dispatcher", "Gopal Singh (Emergency Dispatch Lead)", "ambulance@hospital.local"),
    ("dietitian", "diet123", "Dietitian", "Dt. Shalini Menon (Chief Clinical Dietitian)", "dietetics@hospital.local"),
    ("mrd_officer", "mrd123", "MRD Officer", "Suman Lata (MRD Officer)", "mrd@hospital.local"),
    ("mortuary_attendant", "mort123", "Mortuary Attendant", "Dinesh Rawat (Mortuary Attendant)", "mortuary@hospital.local"),
    ("cssd_tech", "cssd123", "CSSD Technician", "Ravi Shankar (Sterilization Tech)", "cssd@hospital.local"),
    ("infection_control", "ic123", "Infection Control Nurse", "Sister Mary Thomas (Infection Control)", "infection@hospital.local"),
    ("physiotherapist", "physio123", "Physiotherapist", "Dr. Shalini Menon (Lead PT)", "physio@hospital.local"),
    ("security_officer", "sec123", "Security Officer", "Insp. Balram Yadav (Security Chief)", "security@hospital.local"),
    ("telemed_doc", "tele123", "Telemedicine Doctor", "Dr. Ajay Bora (Virtual Health)", "telemed@hospital.local"),
]


SCHEMA = """
CREATE TABLE IF NOT EXISTS patients (
    patient_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    uhid           TEXT UNIQUE,
    abha_number    TEXT,
    full_name      TEXT NOT NULL,
    gender         TEXT NOT NULL CHECK(gender IN ('Male','Female','Other')),
    dob            TEXT NOT NULL,
    blood_group    TEXT NOT NULL CHECK(blood_group IN ('A+','A-','B+','B-','AB+','AB-','O+','O-')),
    phone          TEXT NOT NULL,
    address        TEXT,
    allergies      TEXT NOT NULL DEFAULT 'None',
    room_id        INTEGER,
    created_at     TEXT NOT NULL,
    updated_at     TEXT NOT NULL,
    FOREIGN KEY (room_id) REFERENCES rooms(room_id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS patient_identifiers (
    identifier_id  INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id     INTEGER NOT NULL,
    id_type        TEXT NOT NULL,
    id_value       TEXT NOT NULL,
    verified_at    TEXT,
    created_at     TEXT NOT NULL,
    FOREIGN KEY (patient_id) REFERENCES patients(patient_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS doctors (
    doctor_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name      TEXT NOT NULL,
    department     TEXT NOT NULL,
    phone          TEXT NOT NULL,
    created_at     TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS appointments (
    appointment_id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id     INTEGER NOT NULL,
    doctor_id      INTEGER NOT NULL,
    appt_date      TEXT NOT NULL,
    appt_time      TEXT NOT NULL,
    status         TEXT NOT NULL DEFAULT 'Scheduled' CHECK(status IN ('Scheduled', 'Confirmed', 'Checked-in', 'Waiting', 'In consultation', 'Completed', 'Cancelled', 'No-show')),
    notes          TEXT,
    created_at     TEXT NOT NULL,
    FOREIGN KEY (patient_id) REFERENCES patients(patient_id) ON DELETE CASCADE,
    FOREIGN KEY (doctor_id)  REFERENCES doctors(doctor_id)  ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS appointment_status_history (
    history_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    appointment_id INTEGER NOT NULL,
    from_status    TEXT,
    to_status      TEXT NOT NULL,
    changed_by     TEXT NOT NULL DEFAULT 'system',
    changed_at     TEXT NOT NULL,
    reason         TEXT,
    FOREIGN KEY (appointment_id) REFERENCES appointments(appointment_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS doctor_schedule (
    schedule_id  INTEGER PRIMARY KEY AUTOINCREMENT,
    doctor_id    INTEGER NOT NULL,
    weekday      INTEGER NOT NULL CHECK(weekday BETWEEN 0 AND 6),
    start_time   TEXT NOT NULL,
    end_time     TEXT NOT NULL,
    slot_minutes INTEGER NOT NULL DEFAULT 15,
    created_at   TEXT NOT NULL,
    FOREIGN KEY (doctor_id) REFERENCES doctors(doctor_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS rooms (
    room_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    room_number    TEXT NOT NULL UNIQUE,
    room_type      TEXT NOT NULL,
    status         TEXT NOT NULL DEFAULT 'Available',
    rate_per_day   REAL NOT NULL DEFAULT 0,
    ward_id        INTEGER
);

CREATE TABLE IF NOT EXISTS staff (
    staff_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name      TEXT NOT NULL,
    role           TEXT NOT NULL,
    shift          TEXT NOT NULL,
    phone          TEXT NOT NULL,
    created_at     TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS medicines (
    medicine_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    name           TEXT NOT NULL,
    category       TEXT NOT NULL,
    stock_qty      INTEGER NOT NULL DEFAULT 0,
    unit_price     REAL NOT NULL DEFAULT 0,
    reorder_level  INTEGER NOT NULL DEFAULT 10,
    batch_no       TEXT NOT NULL DEFAULT 'BAT-2026-01',
    expiry_date    TEXT NOT NULL DEFAULT '2027-12-31'
);

CREATE TABLE IF NOT EXISTS bills (
    bill_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id     INTEGER NOT NULL,
    room_charges   REAL NOT NULL DEFAULT 0,
    consultation_charges REAL NOT NULL DEFAULT 0,
    medicine_charges REAL NOT NULL DEFAULT 0,
    total_amount   REAL NOT NULL DEFAULT 0,
    payment_method TEXT NOT NULL,
    payment_status TEXT NOT NULL DEFAULT 'Pending',
    created_at     TEXT NOT NULL,
    FOREIGN KEY (patient_id) REFERENCES patients(patient_id) ON DELETE CASCADE
);

-- Q07 Feature: Audit Logs -- immutable trail of every data-changing action, any table
CREATE TABLE IF NOT EXISTS audit_log (
    log_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    table_name     TEXT NOT NULL,
    record_id      INTEGER,
    action         TEXT NOT NULL CHECK(action IN ('INSERT','UPDATE','DELETE')),
    details        TEXT,
    performed_by   TEXT NOT NULL DEFAULT 'front_desk_user',
    timestamp      TEXT NOT NULL
);

-- Step 6: Defect / bug checksheet, feeds the Pareto chart
CREATE TABLE IF NOT EXISTS defect_log (
    defect_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    category       TEXT NOT NULL,
    description    TEXT NOT NULL,
    severity       TEXT NOT NULL,
    status         TEXT NOT NULL DEFAULT 'Open',
    logged_at      TEXT NOT NULL
);

-- Clinical Poka-Yoke: Triage Vitals Log with physiological boundaries
CREATE TABLE IF NOT EXISTS vitals_log (
    vital_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id     INTEGER NOT NULL,
    systolic       INTEGER,
    diastolic      INTEGER,
    pulse          INTEGER,
    temperature    REAL,
    spo2           INTEGER,
    triage_status  TEXT NOT NULL DEFAULT 'Normal',
    recorded_at    TEXT NOT NULL,
    recorded_by    TEXT NOT NULL DEFAULT 'front_desk_user',
    FOREIGN KEY (patient_id) REFERENCES patients(patient_id) ON DELETE CASCADE
);

-- Authentication & Role-Based Access Control (All 10 Stakeholder Roles)
CREATE TABLE IF NOT EXISTS users (
    user_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role          TEXT NOT NULL,
    full_name     TEXT NOT NULL,
    email         TEXT,
    created_at    TEXT NOT NULL
);

-- Inpatient Admission & Bed Stay Tracking Workflow
CREATE TABLE IF NOT EXISTS admissions (
    admission_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id      INTEGER NOT NULL,
    room_id         INTEGER NOT NULL,
    admission_date  TEXT NOT NULL,
    discharge_date  TEXT,
    status          TEXT NOT NULL DEFAULT 'Admitted' CHECK(status IN ('Admitted','Discharged')),
    diagnosis       TEXT,
    discharge_notes TEXT,
    created_at      TEXT NOT NULL,
    FOREIGN KEY (patient_id) REFERENCES patients(patient_id) ON DELETE CASCADE,
    FOREIGN KEY (room_id) REFERENCES rooms(room_id) ON DELETE RESTRICT
);

-- Prescriptions & Clinical Medical History per Visit
CREATE TABLE IF NOT EXISTS prescriptions (
    prescription_id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id      INTEGER NOT NULL,
    doctor_id       INTEGER NOT NULL,
    appointment_id  INTEGER,
    medicine_id     INTEGER NOT NULL,
    dosage          TEXT NOT NULL,
    frequency       TEXT NOT NULL,
    duration_days   INTEGER NOT NULL DEFAULT 5,
    instructions    TEXT,
    prescribed_date TEXT NOT NULL,
    status          TEXT NOT NULL DEFAULT 'Active' CHECK(status IN ('Active','Dispensed','Completed','Discontinued')),
    FOREIGN KEY (patient_id) REFERENCES patients(patient_id) ON DELETE CASCADE,
    FOREIGN KEY (doctor_id) REFERENCES doctors(doctor_id) ON DELETE CASCADE,
    FOREIGN KEY (appointment_id) REFERENCES appointments(appointment_id) ON DELETE SET NULL,
    FOREIGN KEY (medicine_id) REFERENCES medicines(medicine_id) ON DELETE RESTRICT
);

-- Diagnostic Laboratory & Radiology Testing Module
CREATE TABLE IF NOT EXISTS lab_tests (
    test_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id     INTEGER NOT NULL,
    doctor_id      INTEGER NOT NULL,
    test_name      TEXT NOT NULL,
    category       TEXT NOT NULL,
    result_value   REAL,
    unit           TEXT NOT NULL,
    ref_min        REAL NOT NULL,
    ref_max        REAL NOT NULL,
    status         TEXT NOT NULL DEFAULT 'Ordered' CHECK(status IN ('Ordered', 'Billing Pending', 'Paid', 'Sample Pending', 'Collected', 'Accepted', 'Processing', 'Verified', 'Released', 'Completed', 'Cancelled', 'Pending')),
    abnormal_flag  INTEGER NOT NULL DEFAULT 0 CHECK(abnormal_flag IN (0, 1)),
    notes          TEXT,
    sample_collected_at TEXT,
    verified_by    TEXT,
    verified_at    TEXT,
    bill_id        INTEGER,
    created_at     TEXT NOT NULL,
    completed_at   TEXT,
    FOREIGN KEY (patient_id) REFERENCES patients(patient_id) ON DELETE CASCADE,
    FOREIGN KEY (doctor_id)  REFERENCES doctors(doctor_id)  ON DELETE CASCADE,
    FOREIGN KEY (bill_id)    REFERENCES bills(bill_id)      ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS lab_status_history (
    history_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    test_id      INTEGER NOT NULL,
    from_status  TEXT,
    to_status    TEXT NOT NULL,
    changed_by   TEXT NOT NULL DEFAULT 'system',
    changed_at   TEXT NOT NULL,
    reason       TEXT,
    FOREIGN KEY (test_id) REFERENCES lab_tests(test_id) ON DELETE CASCADE
);

-- Automated Pharmacy Purchase Orders for Low-Stock Replenishment
CREATE TABLE IF NOT EXISTS purchase_orders (
    po_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    medicine_id    INTEGER NOT NULL,
    supplier_name  TEXT NOT NULL,
    order_qty      INTEGER NOT NULL,
    unit_cost      REAL NOT NULL,
    total_cost     REAL NOT NULL,
    status         TEXT NOT NULL DEFAULT 'Pending' CHECK(status IN ('Pending','Received','Cancelled')),
    order_date     TEXT NOT NULL,
    received_date  TEXT,
    FOREIGN KEY (medicine_id) REFERENCES medicines(medicine_id) ON DELETE CASCADE
);

-- NABH & ISO 9001 Hospital Quality Inspection Audit Checklist
CREATE TABLE IF NOT EXISTS quality_audits (
    audit_id           INTEGER PRIMARY KEY AUTOINCREMENT,
    department         TEXT NOT NULL,
    standard_code      TEXT NOT NULL,
    criterion          TEXT NOT NULL,
    score              INTEGER NOT NULL CHECK(score BETWEEN 0 AND 10),
    max_score          INTEGER NOT NULL DEFAULT 10,
    compliance_status  TEXT NOT NULL CHECK(compliance_status IN ('Compliant','Minor Non-Conformance','Major Non-Conformance')),
    audited_by         TEXT NOT NULL,
    audit_date         TEXT NOT NULL,
    corrective_action  TEXT
);

-- ================= NEW HOSPITAL SYSTEM TABLES =================

-- Hospital Departments Master
CREATE TABLE IF NOT EXISTS departments (
    department_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT NOT NULL UNIQUE,
    code            TEXT NOT NULL UNIQUE,
    description     TEXT,
    head_doctor_id  INTEGER,
    location        TEXT,
    phone           TEXT,
    has_opd         INTEGER NOT NULL DEFAULT 1,
    has_ipd         INTEGER NOT NULL DEFAULT 1,
    created_at      TEXT NOT NULL
);

-- Specialized Doctor Profiles & Credentials
CREATE TABLE IF NOT EXISTS doctor_profiles (
    profile_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    doctor_id          INTEGER NOT NULL UNIQUE,
    user_id            INTEGER,
    specialization     TEXT NOT NULL,
    qualifications     TEXT NOT NULL,
    experience_years   INTEGER NOT NULL DEFAULT 5,
    consultation_fee   REAL NOT NULL DEFAULT 500.0,
    room_number        TEXT,
    max_daily_patients INTEGER NOT NULL DEFAULT 30,
    is_available       INTEGER NOT NULL DEFAULT 1,
    FOREIGN KEY (doctor_id) REFERENCES doctors(doctor_id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE SET NULL
);

-- Inpatient Wards & Unit Management
CREATE TABLE IF NOT EXISTS wards (
    ward_id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name               TEXT NOT NULL UNIQUE,
    department_id      INTEGER,
    ward_type          TEXT NOT NULL,
    floor_number       INTEGER NOT NULL DEFAULT 1,
    total_beds         INTEGER NOT NULL DEFAULT 10,
    manager_user_id    INTEGER,
    in_charge_nurse_id INTEGER,
    created_at         TEXT NOT NULL,
    FOREIGN KEY (department_id) REFERENCES departments(department_id) ON DELETE SET NULL,
    FOREIGN KEY (manager_user_id) REFERENCES users(user_id) ON DELETE SET NULL
);

-- Nurse Profiles & Ward Assignments
CREATE TABLE IF NOT EXISTS nurse_profiles (
    nurse_profile_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    staff_id           INTEGER,
    user_id            INTEGER NOT NULL UNIQUE,
    ward_id            INTEGER,
    department         TEXT NOT NULL,
    shift              TEXT NOT NULL DEFAULT 'Morning',
    qualifications     TEXT,
    assigned_patients  TEXT DEFAULT '',
    FOREIGN KEY (staff_id) REFERENCES staff(staff_id) ON DELETE SET NULL,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
    FOREIGN KEY (ward_id) REFERENCES wards(ward_id) ON DELETE SET NULL
);

-- Read-Only Drug Formulary (Prescription Autocomplete without stock lookup)
CREATE TABLE IF NOT EXISTS formulary (
    formulary_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    name           TEXT NOT NULL,
    form           TEXT NOT NULL,
    strength       TEXT NOT NULL,
    category       TEXT NOT NULL,
    allergy_class  TEXT,
    created_at     TEXT NOT NULL
);

-- User Department Assignments (Department-Level Scoping for OPD Desks & Doctors)
CREATE TABLE IF NOT EXISTS user_departments (
    user_id        INTEGER NOT NULL,
    department_id  INTEGER NOT NULL,
    PRIMARY KEY (user_id, department_id),
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
    FOREIGN KEY (department_id) REFERENCES departments(department_id) ON DELETE CASCADE
);

-- User Ward Assignments (Ward-Level Scoping for Nurses & Ward Managers)
CREATE TABLE IF NOT EXISTS user_wards (
    user_id        INTEGER NOT NULL,
    ward_id        INTEGER NOT NULL,
    PRIMARY KEY (user_id, ward_id),
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
    FOREIGN KEY (ward_id) REFERENCES wards(ward_id) ON DELETE CASCADE
);

-- OPD Queue & Token Desk
CREATE TABLE IF NOT EXISTS opd_queue (
    queue_id           INTEGER PRIMARY KEY AUTOINCREMENT,
    appointment_id     INTEGER,
    patient_id         INTEGER NOT NULL,
    doctor_id          INTEGER NOT NULL,
    department_id      INTEGER,
    token_number       INTEGER NOT NULL,
    token_display      TEXT NOT NULL DEFAULT '',
    queue_date         TEXT NOT NULL,
    status             TEXT NOT NULL DEFAULT 'Waiting' CHECK(status IN ('Waiting','Called','In Consultation','Completed','Skipped','Recalled','No-Show')),
    check_in_time      TEXT NOT NULL,
    call_time          TEXT,
    consult_start_time TEXT,
    consult_end_time   TEXT,
    complete_time      TEXT,
    vital_id           INTEGER,
    priority           TEXT NOT NULL DEFAULT 'Normal' CHECK(priority IN ('Normal','Urgent','Emergency')),
    FOREIGN KEY (patient_id) REFERENCES patients(patient_id) ON DELETE CASCADE,
    FOREIGN KEY (doctor_id) REFERENCES doctors(doctor_id) ON DELETE CASCADE,
    FOREIGN KEY (department_id) REFERENCES departments(department_id) ON DELETE SET NULL
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_opd_queue_appt_day ON opd_queue (appointment_id, queue_date) WHERE appointment_id IS NOT NULL;

-- Clinical Orders (Doctor -> Nurse Clinical Workflow)
CREATE TABLE IF NOT EXISTS clinical_orders (
    order_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id      INTEGER NOT NULL,
    doctor_id       INTEGER NOT NULL,
    doctor_name     TEXT,
    order_type      TEXT NOT NULL,
    order_text      TEXT NOT NULL,
    urgency         TEXT NOT NULL DEFAULT 'Routine' CHECK(urgency IN ('Routine','Urgent','STAT (Immediate)')),
    status          TEXT NOT NULL DEFAULT 'Ordered' CHECK(status IN ('Ordered','Acknowledged','In Progress','Completed','Discontinued')),
    ward_id         INTEGER,
    bed_number      TEXT,
    ordered_at      TEXT NOT NULL,
    acknowledged_by TEXT,
    acknowledged_at TEXT,
    completed_by    TEXT,
    completed_at    TEXT,
    execution_notes TEXT,
    FOREIGN KEY (patient_id) REFERENCES patients(patient_id) ON DELETE CASCADE,
    FOREIGN KEY (doctor_id) REFERENCES doctors(doctor_id) ON DELETE CASCADE
);

-- Doctor <-> Nurse Clinical Communication & Urgent Alerts
CREATE TABLE IF NOT EXISTS doctor_nurse_messages (
    message_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id        INTEGER,
    sender_user_id    INTEGER NOT NULL,
    sender_name       TEXT NOT NULL,
    sender_role       TEXT NOT NULL,
    recipient_role    TEXT NOT NULL DEFAULT 'All',
    recipient_user_id INTEGER,
    department        TEXT,
    subject           TEXT NOT NULL,
    message_body      TEXT NOT NULL,
    urgency           TEXT NOT NULL DEFAULT 'Normal' CHECK(urgency IN ('Normal','Urgent','Code Red')),
    is_read           INTEGER NOT NULL DEFAULT 0,
    created_at        TEXT NOT NULL,
    FOREIGN KEY (sender_user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

-- Nursing & Medical Shift Handover Protocol
CREATE TABLE IF NOT EXISTS shift_handovers (
    handover_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    ward_id             INTEGER,
    department          TEXT NOT NULL,
    shift_from          TEXT NOT NULL,
    shift_to            TEXT NOT NULL,
    handover_date       TEXT NOT NULL,
    outgoing_nurse_name TEXT NOT NULL,
    incoming_nurse_name TEXT NOT NULL,
    critical_patients   TEXT,
    pending_orders      TEXT,
    general_notes       TEXT,
    status              TEXT NOT NULL DEFAULT 'Completed',
    created_at          TEXT NOT NULL
);

-- Outpatient Clinical Encounters & SOAP Notes
CREATE TABLE IF NOT EXISTS encounters (
    encounter_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id      INTEGER NOT NULL,
    doctor_id       INTEGER NOT NULL,
    appointment_id  INTEGER,
    encounter_date  TEXT NOT NULL,
    chief_complaint TEXT NOT NULL,
    history_illness TEXT,
    examination     TEXT,
    diagnosis       TEXT NOT NULL,
    plan            TEXT,
    doctor_notes    TEXT,
    follow_up_date  TEXT,
    created_at      TEXT NOT NULL,
    FOREIGN KEY (patient_id) REFERENCES patients(patient_id) ON DELETE CASCADE,
    FOREIGN KEY (doctor_id) REFERENCES doctors(doctor_id) ON DELETE CASCADE
);

-- Visitor Management
CREATE TABLE IF NOT EXISTS visitor_logs (
    visitor_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    visitor_name   TEXT NOT NULL,
    phone          TEXT NOT NULL,
    patient_id     INTEGER NOT NULL,
    pass_number    TEXT NOT NULL UNIQUE,
    purpose        TEXT NOT NULL DEFAULT 'Patient Visit',
    check_in       TEXT NOT NULL,
    check_out      TEXT,
    status         TEXT NOT NULL DEFAULT 'Active' CHECK(status IN ('Active','Checked Out')),
    FOREIGN KEY (patient_id) REFERENCES patients(patient_id) ON DELETE CASCADE
);

-- Emergency & Trauma Management
CREATE TABLE IF NOT EXISTS emergency_cases (
    emergency_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id     INTEGER,
    patient_name   TEXT NOT NULL,
    triage_color   TEXT NOT NULL CHECK(triage_color IN ('Red','Yellow','Green','Black')),
    chief_complaint TEXT NOT NULL,
    vitals_summary TEXT,
    trauma_details TEXT,
    attending_doctor_id INTEGER,
    arrival_mode   TEXT NOT NULL DEFAULT 'Walk-in',
    arrival_time   TEXT NOT NULL,
    disposition    TEXT,
    status         TEXT NOT NULL DEFAULT 'Active' CHECK(status IN ('Active','Transferred to ICU','Admitted','Discharged','Deceased')),
    FOREIGN KEY (patient_id) REFERENCES patients(patient_id) ON DELETE SET NULL,
    FOREIGN KEY (attending_doctor_id) REFERENCES doctors(doctor_id) ON DELETE SET NULL
);

-- ICU Monitoring & Critical Care Chart
CREATE TABLE IF NOT EXISTS icu_monitoring_logs (
    log_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id      INTEGER NOT NULL,
    bed_id          INTEGER,
    ventilator_mode TEXT,
    fio2            REAL,
    peep            REAL,
    cvp             REAL,
    gcs_score       INTEGER CHECK(gcs_score BETWEEN 3 AND 15),
    urine_output_ml REAL,
    infusion_rates  TEXT,
    recorded_at     TEXT NOT NULL,
    recorded_by     TEXT NOT NULL,
    FOREIGN KEY (patient_id) REFERENCES patients(patient_id) ON DELETE CASCADE
);

-- Operation Theatre (OT) Scheduling & Checklist
CREATE TABLE IF NOT EXISTS ot_schedules (
    ot_id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id            INTEGER NOT NULL,
    procedure_name        TEXT NOT NULL,
    surgeon_id            INTEGER NOT NULL,
    anesthetist_name      TEXT NOT NULL,
    ot_room               TEXT NOT NULL,
    scheduled_start       TEXT NOT NULL,
    scheduled_end         TEXT NOT NULL,
    pre_op_checklist_ok   INTEGER NOT NULL DEFAULT 0,
    post_op_checklist_ok  INTEGER NOT NULL DEFAULT 0,
    anesthesia_type       TEXT NOT NULL DEFAULT 'General',
    status                TEXT NOT NULL DEFAULT 'Scheduled' CHECK(status IN ('Scheduled','In Progress','Completed','Cancelled','Delayed')),
    notes                 TEXT,
    FOREIGN KEY (patient_id) REFERENCES patients(patient_id) ON DELETE CASCADE,
    FOREIGN KEY (surgeon_id) REFERENCES doctors(doctor_id) ON DELETE CASCADE
);

-- Diagnostic Radiology & Imaging Workflow
CREATE TABLE IF NOT EXISTS radiology_orders (
    order_id            INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id          INTEGER NOT NULL,
    doctor_id           INTEGER NOT NULL,
    modality            TEXT NOT NULL CHECK(modality IN ('X-Ray','CT Scan','MRI','Ultrasound','Mammography','DEXA')),
    body_part           TEXT NOT NULL,
    clinical_indication TEXT,
    urgency             TEXT NOT NULL DEFAULT 'Routine' CHECK(urgency IN ('Routine','Urgent','STAT')),
    status              TEXT NOT NULL DEFAULT 'Ordered' CHECK(status IN ('Ordered','Scheduled','Scan In Progress','Reported','Verified')),
    radiologist_id      INTEGER,
    findings            TEXT,
    impression          TEXT,
    dicom_link          TEXT,
    ordered_at          TEXT NOT NULL,
    reported_at         TEXT,
    FOREIGN KEY (patient_id) REFERENCES patients(patient_id) ON DELETE CASCADE,
    FOREIGN KEY (doctor_id) REFERENCES doctors(doctor_id) ON DELETE CASCADE
);

-- Blood Bank: Donors, Units, Requests & Cross-matching
CREATE TABLE IF NOT EXISTS blood_donors (
    donor_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name        TEXT NOT NULL,
    blood_group      TEXT NOT NULL CHECK(blood_group IN ('A+','A-','B+','B-','AB+','AB-','O+','O-')),
    phone            TEXT NOT NULL,
    age              INTEGER NOT NULL,
    weight_kg        REAL NOT NULL,
    hemoglobin       REAL NOT NULL,
    donation_date    TEXT NOT NULL,
    screening_status TEXT NOT NULL DEFAULT 'Passed' CHECK(screening_status IN ('Passed','Deferred','Pending Screening')),
    deferral_reason  TEXT
);

CREATE TABLE IF NOT EXISTS blood_inventory (
    unit_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    donor_id         INTEGER,
    blood_group      TEXT NOT NULL CHECK(blood_group IN ('A+','A-','B+','B-','AB+','AB-','O+','O-')),
    component_type   TEXT NOT NULL CHECK(component_type IN ('Whole Blood','Packed Red Cells (PRBC)','Fresh Frozen Plasma (FFP)','Platelet Concentrate','Cryoprecipitate')),
    bag_number       TEXT NOT NULL UNIQUE,
    collection_date  TEXT NOT NULL,
    expiry_date      TEXT NOT NULL,
    storage_location TEXT NOT NULL DEFAULT 'Refrigerator A (2-6 C)',
    status           TEXT NOT NULL DEFAULT 'Available' CHECK(status IN ('Available','Reserved','Crossmatched','Transfused','Expired','Discarded')),
    FOREIGN KEY (donor_id) REFERENCES blood_donors(donor_id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS blood_requests (
    request_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id       INTEGER NOT NULL,
    doctor_id        INTEGER NOT NULL,
    blood_group      TEXT NOT NULL CHECK(blood_group IN ('A+','A-','B+','B-','AB+','AB-','O+','O-')),
    component_type   TEXT NOT NULL,
    units_requested  INTEGER NOT NULL DEFAULT 1,
    urgency          TEXT NOT NULL DEFAULT 'Routine' CHECK(urgency IN ('Routine','Urgent','Immediate Emergency')),
    status           TEXT NOT NULL DEFAULT 'Requested' CHECK(status IN ('Requested','Crossmatched','Issued','Completed','Cancelled')),
    requested_at     TEXT NOT NULL,
    issued_unit_id   INTEGER,
    FOREIGN KEY (patient_id) REFERENCES patients(patient_id) ON DELETE CASCADE,
    FOREIGN KEY (doctor_id) REFERENCES doctors(doctor_id) ON DELETE CASCADE,
    FOREIGN KEY (issued_unit_id) REFERENCES blood_inventory(unit_id) ON DELETE SET NULL
);

-- Inpatient Medication Administration Record (MAR)
CREATE TABLE IF NOT EXISTS nursing_mar (
    mar_id            INTEGER PRIMARY KEY AUTOINCREMENT,
    admission_id      INTEGER,
    patient_id        INTEGER NOT NULL,
    prescription_id   INTEGER,
    medicine_name     TEXT NOT NULL,
    dosage            TEXT NOT NULL,
    route             TEXT NOT NULL DEFAULT 'Oral',
    scheduled_time    TEXT NOT NULL,
    administered_time TEXT,
    administered_by   TEXT,
    status            TEXT NOT NULL DEFAULT 'Scheduled' CHECK(status IN ('Scheduled','Given','Refused','Held','Missed')),
    vital_check       TEXT,
    notes             TEXT,
    FOREIGN KEY (patient_id) REFERENCES patients(patient_id) ON DELETE CASCADE,
    FOREIGN KEY (prescription_id) REFERENCES prescriptions(prescription_id) ON DELETE SET NULL
);

-- Inpatient Bed Transfers
CREATE TABLE IF NOT EXISTS bed_transfers (
    transfer_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    admission_id      INTEGER NOT NULL,
    patient_id        INTEGER NOT NULL,
    from_room_id      INTEGER NOT NULL,
    to_room_id        INTEGER NOT NULL,
    transfer_reason   TEXT NOT NULL,
    requested_by      TEXT NOT NULL,
    transfer_date     TEXT NOT NULL,
    status            TEXT NOT NULL DEFAULT 'Completed',
    FOREIGN KEY (admission_id) REFERENCES admissions(admission_id) ON DELETE CASCADE,
    FOREIGN KEY (patient_id) REFERENCES patients(patient_id) ON DELETE CASCADE
);

-- General Stores & Inventory Management
CREATE TABLE IF NOT EXISTS inventory_items (
    item_id           INTEGER PRIMARY KEY AUTOINCREMENT,
    item_code         TEXT NOT NULL UNIQUE,
    item_name         TEXT NOT NULL,
    category          TEXT NOT NULL CHECK(category IN ('Surgical Item','Consumable','Linen','Sanitation','Stationery','Lab Reagent','Medical Gas')),
    unit              TEXT NOT NULL DEFAULT 'Pieces',
    stock_qty         INTEGER NOT NULL DEFAULT 0,
    reorder_level     INTEGER NOT NULL DEFAULT 20,
    unit_cost         REAL NOT NULL DEFAULT 0,
    location          TEXT NOT NULL DEFAULT 'Central Store Rack A',
    last_restocked    TEXT
);

CREATE TABLE IF NOT EXISTS inventory_transactions (
    txn_id            INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id           INTEGER NOT NULL,
    txn_type          TEXT NOT NULL CHECK(txn_type IN ('ISSUE_TO_WARD','RECEIPT','ADJUSTMENT','DISCARD')),
    qty               INTEGER NOT NULL,
    ward_id           INTEGER,
    reference_no      TEXT,
    performed_by      TEXT NOT NULL,
    notes             TEXT,
    txn_date          TEXT NOT NULL,
    FOREIGN KEY (item_id) REFERENCES inventory_items(item_id) ON DELETE CASCADE
);

-- Patient Advance Deposits
CREATE TABLE IF NOT EXISTS advance_deposits (
    deposit_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id        INTEGER NOT NULL,
    admission_id      INTEGER,
    amount            REAL NOT NULL,
    payment_method    TEXT NOT NULL CHECK(payment_method IN ('Cash','Card','UPI','Bank Transfer')),
    transaction_ref   TEXT,
    received_by       TEXT NOT NULL,
    receipt_date      TEXT NOT NULL,
    notes             TEXT,
    FOREIGN KEY (patient_id) REFERENCES patients(patient_id) ON DELETE CASCADE
);

-- Insurance & TPA Claims Management
CREATE TABLE IF NOT EXISTS insurance_claims (
    claim_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id        INTEGER NOT NULL,
    bill_id           INTEGER,
    tpa_name          TEXT NOT NULL,
    policy_number     TEXT NOT NULL,
    claim_amount      REAL NOT NULL,
    approved_amount   REAL DEFAULT 0,
    pre_auth_status   TEXT NOT NULL DEFAULT 'Pending' CHECK(pre_auth_status IN ('Pending','Approved','Rejected','Queried')),
    pre_auth_number   TEXT,
    claim_status      TEXT NOT NULL DEFAULT 'Draft' CHECK(claim_status IN ('Draft','Submitted','In Review','Settled','Rejected')),
    submission_date   TEXT,
    settled_date      TEXT,
    notes             TEXT,
    FOREIGN KEY (patient_id) REFERENCES patients(patient_id) ON DELETE CASCADE,
    FOREIGN KEY (bill_id) REFERENCES bills(bill_id) ON DELETE SET NULL
);

-- Housekeeping & Sanitation Tasks
CREATE TABLE IF NOT EXISTS housekeeping_tasks (
    task_id           INTEGER PRIMARY KEY AUTOINCREMENT,
    room_id           INTEGER,
    ward_id           INTEGER,
    area_name         TEXT NOT NULL,
    task_type         TEXT NOT NULL CHECK(task_type IN ('Terminal Clean','Routine Sanitization','Biohazard Spill','Discharge Preparation','Linen Change')),
    priority          TEXT NOT NULL DEFAULT 'Routine' CHECK(priority IN ('Routine','Urgent','Immediate')),
    status            TEXT NOT NULL DEFAULT 'Pending' CHECK(status IN ('Pending','In Progress','Completed','Inspected')),
    assigned_to       TEXT,
    requested_by      TEXT NOT NULL,
    requested_at      TEXT NOT NULL,
    completed_at      TEXT,
    notes             TEXT,
    FOREIGN KEY (room_id) REFERENCES rooms(room_id) ON DELETE SET NULL
);

-- Clinical Dietetics & Nutrition Orders
CREATE TABLE IF NOT EXISTS diet_orders (
    order_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id        INTEGER NOT NULL,
    admission_id      INTEGER,
    diet_type         TEXT NOT NULL CHECK(diet_type IN ('Normal / Standard','Diabetic','Low Sodium / Cardiac','Renal / Low Protein','Soft / Pureed','Clear Liquid','NPO (Nil Per Os)')),
    meal_type         TEXT NOT NULL CHECK(meal_type IN ('Breakfast','Lunch','Dinner','Evening Snacks','Full Day Plan')),
    allergies         TEXT,
    calories_kcal     INTEGER DEFAULT 1800,
    dietitian_notes   TEXT,
    status            TEXT NOT NULL DEFAULT 'Ordered' CHECK(status IN ('Ordered','Prepared','Delivered','Cancelled')),
    delivery_date     TEXT NOT NULL,
    dietitian_id      INTEGER,
    FOREIGN KEY (patient_id) REFERENCES patients(patient_id) ON DELETE CASCADE
);

-- Ambulance & Emergency Fleet Dispatch
CREATE TABLE IF NOT EXISTS ambulance_trips (
    trip_id           INTEGER PRIMARY KEY AUTOINCREMENT,
    vehicle_number    TEXT NOT NULL,
    driver_name       TEXT NOT NULL,
    paramedic_name    TEXT,
    trip_type         TEXT NOT NULL CHECK(trip_type IN ('Emergency Pickup','Inter-facility Transfer','Discharge Drop','Critical Neonatal Transport')),
    patient_name      TEXT NOT NULL,
    pickup_location   TEXT NOT NULL,
    drop_location     TEXT NOT NULL,
    status            TEXT NOT NULL DEFAULT 'Dispatched' CHECK(status IN ('Dispatched','En Route','Patient Onboard','Arrived at Hospital','Completed','Cancelled')),
    dispatch_time     TEXT NOT NULL,
    completion_time   TEXT,
    notes             TEXT
);

-- Biomedical Equipment & Asset Tracking
CREATE TABLE IF NOT EXISTS biomedical_equipment (
    equip_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    equipment_name    TEXT NOT NULL,
    model             TEXT NOT NULL,
    serial_number     TEXT NOT NULL UNIQUE,
    department_id     INTEGER,
    location          TEXT NOT NULL,
    status            TEXT NOT NULL DEFAULT 'Operational' CHECK(status IN ('Operational','Under Maintenance','Calibrated','Breakdown','Decommissioned')),
    last_service_date TEXT,
    next_service_date TEXT,
    calibration_due   TEXT,
    vendor_contact    TEXT
);

-- Facility Tickets & Maintenance
CREATE TABLE IF NOT EXISTS facility_tickets (
    ticket_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    department_id     INTEGER,
    ward_id           INTEGER,
    location          TEXT NOT NULL,
    issue_category    TEXT NOT NULL CHECK(issue_category IN ('Electrical','Plumbing','HVAC / Air Conditioning','Medical Gas / Oxygen','Carpentry','IT / Network')),
    description       TEXT NOT NULL,
    urgency           TEXT NOT NULL DEFAULT 'Medium' CHECK(urgency IN ('Low','Medium','High','Critical Emergency')),
    status            TEXT NOT NULL DEFAULT 'Open' CHECK(status IN ('Open','Assigned','In Progress','Resolved','Closed')),
    reported_by       TEXT NOT NULL,
    assigned_to       TEXT,
    reported_at       TEXT NOT NULL,
    resolved_at       TEXT
);

-- Staff Rostering & Leaves (HR)
CREATE TABLE IF NOT EXISTS staff_shifts (
    shift_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    staff_id          INTEGER,
    user_id           INTEGER,
    shift_date        TEXT NOT NULL,
    shift_type        TEXT NOT NULL CHECK(shift_type IN ('Morning','Evening','Night','General')),
    department        TEXT NOT NULL,
    notes             TEXT,
    FOREIGN KEY (staff_id) REFERENCES staff(staff_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS staff_leaves (
    leave_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    staff_id          INTEGER NOT NULL,
    leave_type        TEXT NOT NULL CHECK(leave_type IN ('Casual Leave','Sick Leave','Earned Leave','Maternity/Paternity','Compensatory Off')),
    start_date        TEXT NOT NULL,
    end_date          TEXT NOT NULL,
    reason            TEXT NOT NULL,
    status            TEXT NOT NULL DEFAULT 'Pending' CHECK(status IN ('Pending','Approved','Rejected')),
    approved_by       TEXT,
    created_at        TEXT NOT NULL,
    FOREIGN KEY (staff_id) REFERENCES staff(staff_id) ON DELETE CASCADE
);

-- Quality Incidents & Corrective/Preventive Actions (CAPA)
CREATE TABLE IF NOT EXISTS quality_incidents (
    incident_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    incident_type     TEXT NOT NULL CHECK(incident_type IN ('Medication Error','Patient Fall','Needlestick Injury','Surgical Near Miss','Hospital Acquired Infection','Equipment Failure','Documentation Defect','Patient Identification Mismatch')),
    department        TEXT NOT NULL,
    severity          TEXT NOT NULL CHECK(severity IN ('Near Miss','Minor (No Harm)','Moderate (Temporary Harm)','Severe (Permanent Harm)','Sentinel Event')),
    description       TEXT NOT NULL,
    reported_by       TEXT NOT NULL,
    reported_at       TEXT NOT NULL,
    status            TEXT NOT NULL DEFAULT 'Reported' CHECK(status IN ('Reported','Under Investigation','Root Cause Analyzed','CAPA Initiated','Closed'))
);

CREATE TABLE IF NOT EXISTS capa_actions (
    capa_id           INTEGER PRIMARY KEY AUTOINCREMENT,
    incident_id       INTEGER NOT NULL,
    root_cause        TEXT NOT NULL,
    corrective_action TEXT NOT NULL,
    preventive_action TEXT NOT NULL,
    assigned_to       TEXT NOT NULL,
    due_date          TEXT NOT NULL,
    status            TEXT NOT NULL DEFAULT 'Open' CHECK(status IN ('Open','In Progress','Completed','Verified Effective')),
    verified_by       TEXT,
    completed_at      TEXT,
    FOREIGN KEY (incident_id) REFERENCES quality_incidents(incident_id) ON DELETE CASCADE
);

-- System Notifications
CREATE TABLE IF NOT EXISTS notifications (
    notification_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id           INTEGER,
    role              TEXT NOT NULL DEFAULT 'All',
    title             TEXT NOT NULL,
    message           TEXT NOT NULL,
    type              TEXT NOT NULL DEFAULT 'INFO' CHECK(type IN ('INFO','WARNING','CRITICAL','ORDER')),
    is_read           INTEGER NOT NULL DEFAULT 0,
    link              TEXT,
    created_at        TEXT NOT NULL
);

-- User Login Security & Account Lockout
CREATE TABLE IF NOT EXISTS login_attempts (
    username       TEXT PRIMARY KEY,
    failed_count   INTEGER NOT NULL DEFAULT 0,
    last_failed_at REAL NOT NULL,
    locked_until   REAL NOT NULL DEFAULT 0
);

-- Extended Modules Schema
CREATE TABLE IF NOT EXISTS medical_records (
    record_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    uhid           TEXT NOT NULL,
    patient_name   TEXT NOT NULL,
    icd_code       TEXT,
    diagnosis      TEXT,
    location_shelf TEXT NOT NULL,
    status         TEXT NOT NULL DEFAULT 'Archived',
    requested_by   TEXT,
    issue_date     TEXT,
    created_at     TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS mortuary_register (
    case_id            INTEGER PRIMARY KEY AUTOINCREMENT,
    deceased_uhid      TEXT,
    patient_name       TEXT NOT NULL,
    age                INTEGER,
    gender             TEXT,
    cause_of_death     TEXT,
    date_time_of_death TEXT NOT NULL,
    freezer_number     TEXT NOT NULL,
    claimant_name      TEXT,
    id_proof_type      TEXT,
    release_date       TEXT,
    status             TEXT NOT NULL DEFAULT 'Admitted',
    created_at         TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS cssd_cycles (
    cycle_id           INTEGER PRIMARY KEY AUTOINCREMENT,
    set_name           TEXT NOT NULL,
    set_code           TEXT NOT NULL,
    department_name    TEXT NOT NULL,
    autoclave_id       TEXT NOT NULL,
    cycle_type         TEXT NOT NULL,
    temp_c             REAL NOT NULL,
    pressure_psi       REAL NOT NULL,
    bio_indicator      TEXT NOT NULL DEFAULT 'Passed (Negative)',
    status             TEXT NOT NULL DEFAULT 'Sterile - Released',
    operator_name      TEXT NOT NULL,
    cycle_date         TEXT NOT NULL,
    created_at         TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS laundry_linen (
    linen_id           INTEGER PRIMARY KEY AUTOINCREMENT,
    ward_name          TEXT NOT NULL,
    linen_type         TEXT NOT NULL,
    qty_clean          INTEGER NOT NULL DEFAULT 0,
    qty_soiled         INTEGER NOT NULL DEFAULT 0,
    qty_dispatched     INTEGER NOT NULL DEFAULT 0,
    status             TEXT NOT NULL DEFAULT 'In Circulation',
    updated_at         TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS infection_control_surveillance (
    surveillance_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    uhid               TEXT NOT NULL,
    patient_name       TEXT NOT NULL,
    infection_type     TEXT NOT NULL,
    organism_isolated  TEXT,
    ward_name          TEXT NOT NULL,
    isolation_flag     TEXT NOT NULL DEFAULT 'Contact Precaution',
    status             TEXT NOT NULL DEFAULT 'Active Surveillance',
    onset_date         TEXT NOT NULL,
    reported_by        TEXT NOT NULL,
    created_at         TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS dialysis_sessions (
    session_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    uhid               TEXT NOT NULL,
    patient_name       TEXT NOT NULL,
    machine_no         TEXT NOT NULL,
    dialyzer_type      TEXT NOT NULL,
    pre_weight         REAL,
    post_weight        REAL,
    heparin_units      INTEGER,
    session_date       TEXT NOT NULL,
    doctor_name        TEXT NOT NULL,
    status             TEXT NOT NULL DEFAULT 'Scheduled',
    bill_id            INTEGER,
    created_at         TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS maternity_nursery (
    delivery_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    mother_uhid        TEXT NOT NULL,
    mother_name        TEXT NOT NULL,
    baby_gender        TEXT NOT NULL,
    birth_weight_kg    REAL NOT NULL,
    birth_datetime     TEXT NOT NULL,
    apgar_1min         INTEGER,
    apgar_5min         INTEGER,
    delivery_type      TEXT NOT NULL,
    pediatrician_name  TEXT NOT NULL,
    nursery_bed        TEXT NOT NULL,
    status             TEXT NOT NULL DEFAULT 'Delivered',
    created_at         TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS physiotherapy_sessions (
    session_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    uhid               TEXT NOT NULL,
    patient_name       TEXT NOT NULL,
    diagnosis          TEXT NOT NULL,
    protocol           TEXT NOT NULL,
    session_number     INTEGER NOT NULL DEFAULT 1,
    total_sessions     INTEGER NOT NULL DEFAULT 10,
    therapist_name     TEXT NOT NULL,
    status             TEXT NOT NULL DEFAULT 'Scheduled',
    bill_id            INTEGER,
    created_at         TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS health_packages (
    package_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    package_name       TEXT NOT NULL,
    code               TEXT NOT NULL UNIQUE,
    description        TEXT,
    price              REAL NOT NULL,
    tests_included     TEXT NOT NULL,
    active             INTEGER NOT NULL DEFAULT 1,
    created_at         TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS vaccination_register (
    vac_id             INTEGER PRIMARY KEY AUTOINCREMENT,
    uhid               TEXT NOT NULL,
    patient_name       TEXT NOT NULL,
    vaccine_name       TEXT NOT NULL,
    dose_number        INTEGER NOT NULL DEFAULT 1,
    batch_number       TEXT NOT NULL,
    expiry_date        TEXT NOT NULL,
    administered_by    TEXT NOT NULL,
    administration_date TEXT NOT NULL,
    next_due_date      TEXT,
    status             TEXT NOT NULL DEFAULT 'Administered',
    bill_id            INTEGER,
    created_at         TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS referrals (
    referral_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    uhid               TEXT NOT NULL,
    patient_name       TEXT NOT NULL,
    referral_type      TEXT NOT NULL,
    partner_hospital   TEXT NOT NULL,
    doctor_name        TEXT NOT NULL,
    specialty          TEXT NOT NULL,
    clinical_reason    TEXT NOT NULL,
    status             TEXT NOT NULL DEFAULT 'Pending',
    created_at         TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS patient_feedback (
    feedback_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    uhid               TEXT,
    patient_name       TEXT,
    department         TEXT NOT NULL,
    rating             INTEGER NOT NULL,
    comments           TEXT NOT NULL,
    category           TEXT NOT NULL DEFAULT 'Care Quality',
    status             TEXT NOT NULL DEFAULT 'Open',
    resolution_notes   TEXT,
    created_at         TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS telemedicine_appointments (
    telemed_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    uhid               TEXT NOT NULL,
    patient_name       TEXT NOT NULL,
    doctor_id          INTEGER,
    doctor_name        TEXT NOT NULL,
    appointment_datetime TEXT NOT NULL,
    platform_link      TEXT NOT NULL,
    chief_complaint    TEXT,
    status             TEXT NOT NULL DEFAULT 'Scheduled',
    created_at         TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS security_gate_log (
    log_id             INTEGER PRIMARY KEY AUTOINCREMENT,
    visitor_name       TEXT NOT NULL,
    badge_no           TEXT NOT NULL,
    vehicle_no         TEXT,
    entry_gate         TEXT NOT NULL,
    purpose            TEXT NOT NULL,
    patient_uhid       TEXT,
    entry_time         TEXT NOT NULL,
    exit_time          TEXT,
    status             TEXT NOT NULL DEFAULT 'Inside',
    created_at         TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS pharmacy_returns (
    return_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    bill_id            INTEGER,
    patient_id         INTEGER,
    uhid               TEXT NOT NULL,
    medicine_name      TEXT NOT NULL,
    qty_returned       INTEGER NOT NULL,
    refund_amount      REAL NOT NULL,
    return_reason      TEXT NOT NULL,
    approved_by        TEXT NOT NULL,
    status             TEXT NOT NULL DEFAULT 'Approved',
    created_at         TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS morbid_mortality_reviews (
    review_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    uhid               TEXT NOT NULL,
    patient_name       TEXT NOT NULL,
    death_date         TEXT NOT NULL,
    department         TEXT NOT NULL,
    primary_diagnosis  TEXT NOT NULL,
    complication       TEXT NOT NULL,
    root_cause         TEXT NOT NULL,
    preventability     TEXT NOT NULL DEFAULT 'Potentially Preventable',
    committee_chair    TEXT NOT NULL,
    status             TEXT NOT NULL DEFAULT 'Under Review',
    created_at         TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS facility_safety_checklists (
    check_id               INTEGER PRIMARY KEY AUTOINCREMENT,
    inspection_date        TEXT NOT NULL,
    inspector_name         TEXT NOT NULL,
    o2_manifold_psi        REAL NOT NULL,
    n2o_psi                REAL NOT NULL,
    vacuum_bar             REAL NOT NULL,
    fire_extinguishers_ok  INTEGER NOT NULL DEFAULT 1,
    smoke_alarms_ok        INTEGER NOT NULL DEFAULT 1,
    emergency_exits_clear  INTEGER NOT NULL DEFAULT 1,
    status                 TEXT NOT NULL DEFAULT 'Compliant',
    remarks                TEXT,
    created_at             TEXT NOT NULL
);
"""


def _hash_pw(password: str) -> str:
    from werkzeug.security import generate_password_hash
    return generate_password_hash(password)


def _check_pw(stored_hash: str, plain_password: str) -> bool:
    from werkzeug.security import check_password_hash
    import hashlib
    if stored_hash.startswith("scrypt:") or stored_hash.startswith("pbkdf2:"):
        try:
            return check_password_hash(stored_hash, plain_password)
        except Exception:
            return False
    # Legacy SHA-256 fallback
    return hashlib.sha256(plain_password.encode("utf-8")).hexdigest() == stored_hash


def init_db(seed_defaults=None):
    os.makedirs(os.path.dirname(config.DB_PATH), exist_ok=True)
    conn = get_connection()
    conn.executescript(SCHEMA)

    if seed_defaults is None:
        seed_defaults = not config.is_production_mode()

    # 1. Backward compatibility check & migration for users table CHECK constraint
    try:
        conn.execute("INSERT INTO users (username, password_hash, role, full_name, created_at) VALUES ('__probe__', 'x', 'Nurse', 'x', 'x')")
        conn.execute("DELETE FROM users WHERE username = '__probe__'")
    except sqlite3.IntegrityError:
        # Recreate users table without the restrictive CHECK constraint
        conn.execute("PRAGMA foreign_keys = OFF")
        conn.execute("ALTER TABLE users RENAME TO users_old")
        conn.execute("""
        CREATE TABLE users (
            user_id       INTEGER PRIMARY KEY AUTOINCREMENT,
            username      TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            role          TEXT NOT NULL,
            full_name     TEXT NOT NULL,
            email         TEXT,
            created_at    TEXT NOT NULL
        )""")
        conn.execute("INSERT INTO users (user_id, username, password_hash, role, full_name, email, created_at) SELECT user_id, username, password_hash, role, full_name, email, created_at FROM users_old")
        conn.execute("DROP TABLE users_old")
        conn.execute("PRAGMA foreign_keys = ON")

    # 2. Backward compatibility migration for patients.allergies
    cols = [r["name"] for r in conn.execute("PRAGMA table_info(patients)").fetchall()]
    if "allergies" not in cols:
        conn.execute("ALTER TABLE patients ADD COLUMN allergies TEXT NOT NULL DEFAULT 'None'")

    # 3. Backward compatibility migration for medicines
    med_cols = [r["name"] for r in conn.execute("PRAGMA table_info(medicines)").fetchall()]
    if "batch_no" not in med_cols:
        conn.execute("ALTER TABLE medicines ADD COLUMN batch_no TEXT NOT NULL DEFAULT 'BAT-2026-01'")
    if "expiry_date" not in med_cols:
        conn.execute("ALTER TABLE medicines ADD COLUMN expiry_date TEXT NOT NULL DEFAULT '2027-12-31'")

    # 4. Backward compatibility migration for rooms.ward_id
    room_cols = [r["name"] for r in conn.execute("PRAGMA table_info(rooms)").fetchall()]
    if "ward_id" not in room_cols:
        conn.execute("ALTER TABLE rooms ADD COLUMN ward_id INTEGER")

    # 4b. Backward compatibility migration for opd_queue columns
    q_cols = [r["name"] for r in conn.execute("PRAGMA table_info(opd_queue)").fetchall()]
    if "department_id" not in q_cols:
        conn.execute("ALTER TABLE opd_queue ADD COLUMN department_id INTEGER")
    if "token_display" not in q_cols:
        conn.execute("ALTER TABLE opd_queue ADD COLUMN token_display TEXT NOT NULL DEFAULT ''")
    if "consult_start_time" not in q_cols:
        conn.execute("ALTER TABLE opd_queue ADD COLUMN consult_start_time TEXT")
    if "consult_end_time" not in q_cols:
        conn.execute("ALTER TABLE opd_queue ADD COLUMN consult_end_time TEXT")
    conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_opd_queue_appt_day ON opd_queue (appointment_id, queue_date) WHERE appointment_id IS NOT NULL")

    # 4b-2. Backward compatibility migration for appointments status CHECK & partial UNIQUE index
    # First, recover if previous partial migration left appointments_old
    table_names = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
    if "appointments_old" in table_names and "appointments" not in table_names:
        conn.execute("ALTER TABLE appointments_old RENAME TO appointments")

    # Deduplicate / cancel historical overlapping slots so partial unique index can be created cleanly
    conn.execute("""
    UPDATE appointments 
    SET status = 'Cancelled' 
    WHERE appointment_id NOT IN (
        SELECT MIN(appointment_id) 
        FROM appointments 
        WHERE status NOT IN ('Cancelled', 'No-show')
        GROUP BY doctor_id, appt_date, appt_time
    ) AND status NOT IN ('Cancelled', 'No-show')
    """)

    appt_sql_row = conn.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='appointments'").fetchone()
    appt_sql = appt_sql_row[0] if appt_sql_row else ""
    if "CHECK" not in appt_sql or "status IN" not in appt_sql:
        conn.execute("PRAGMA foreign_keys = OFF")
        conn.execute("PRAGMA legacy_alter_table = ON")
        conn.execute("ALTER TABLE appointments RENAME TO _appointments_migration_old")
        appt_check = ", ".join(f"'{s}'" for s in config.APPT_STATUS)
        conn.execute(f"""
        CREATE TABLE appointments (
            appointment_id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id     INTEGER NOT NULL,
            doctor_id      INTEGER NOT NULL,
            appt_date      TEXT NOT NULL,
            appt_time      TEXT NOT NULL,
            status         TEXT NOT NULL DEFAULT 'Scheduled' CHECK(status IN ({appt_check})),
            notes          TEXT,
            created_at     TEXT NOT NULL,
            FOREIGN KEY (patient_id) REFERENCES patients(patient_id) ON DELETE CASCADE,
            FOREIGN KEY (doctor_id)  REFERENCES doctors(doctor_id)  ON DELETE CASCADE
        )""")
        conn.execute("""
        INSERT INTO appointments (appointment_id, patient_id, doctor_id, appt_date, appt_time, status, notes, created_at)
        SELECT appointment_id, patient_id, doctor_id, appt_date, appt_time, status, notes, created_at FROM _appointments_migration_old
        """)
        conn.execute("DROP TABLE _appointments_migration_old")
        conn.execute("PRAGMA legacy_alter_table = OFF")
        conn.execute("PRAGMA foreign_keys = ON")

    conn.execute("""
    CREATE UNIQUE INDEX IF NOT EXISTS idx_appointments_doc_slot 
    ON appointments(doctor_id, appt_date, appt_time) 
    WHERE status NOT IN ('Cancelled', 'No-show')
    """)

    # Ensure appointment_status_history references appointments (not appointments_old)
    ash_sql_row = conn.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='appointment_status_history'").fetchone()
    ash_sql = ash_sql_row[0] if ash_sql_row else ""
    if "appointments_old" in ash_sql:
        conn.execute("DROP TABLE IF EXISTS appointment_status_history")
        conn.execute("""
        CREATE TABLE IF NOT EXISTS appointment_status_history (
            history_id     INTEGER PRIMARY KEY AUTOINCREMENT,
            appointment_id INTEGER NOT NULL,
            from_status    TEXT,
            to_status      TEXT NOT NULL,
            changed_by     TEXT NOT NULL DEFAULT 'system',
            changed_at     TEXT NOT NULL,
            reason         TEXT,
            FOREIGN KEY (appointment_id) REFERENCES appointments(appointment_id) ON DELETE CASCADE
        )""")

    # Ensure prescriptions references appointments (not appointments_old)
    rx_sql_row = conn.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='prescriptions'").fetchone()
    rx_sql = rx_sql_row[0] if rx_sql_row else ""
    if "appointments_old" in rx_sql:
        conn.execute("PRAGMA foreign_keys = OFF")
        conn.execute("PRAGMA legacy_alter_table = ON")
        conn.execute("ALTER TABLE prescriptions RENAME TO _rx_old")
        conn.execute("""
        CREATE TABLE prescriptions (
            prescription_id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id      INTEGER NOT NULL,
            doctor_id       INTEGER NOT NULL,
            appointment_id  INTEGER,
            medicine_id     INTEGER NOT NULL,
            dosage          TEXT NOT NULL,
            frequency       TEXT NOT NULL,
            duration_days   INTEGER NOT NULL DEFAULT 5,
            instructions    TEXT,
            prescribed_date TEXT NOT NULL,
            status          TEXT NOT NULL DEFAULT 'Active' CHECK(status IN ('Active','Dispensed','Completed','Discontinued')),
            FOREIGN KEY (patient_id) REFERENCES patients(patient_id) ON DELETE CASCADE,
            FOREIGN KEY (doctor_id) REFERENCES doctors(doctor_id) ON DELETE CASCADE,
            FOREIGN KEY (appointment_id) REFERENCES appointments(appointment_id) ON DELETE SET NULL,
            FOREIGN KEY (medicine_id) REFERENCES medicines(medicine_id) ON DELETE RESTRICT
        )""")
        conn.execute("""
        INSERT INTO prescriptions (
            prescription_id, patient_id, doctor_id, appointment_id, medicine_id,
            dosage, frequency, duration_days, instructions, prescribed_date, status
        )
        SELECT 
            prescription_id, patient_id, doctor_id, appointment_id, medicine_id,
            dosage, frequency, duration_days, instructions, prescribed_date, status
        FROM _rx_old
        """)
        conn.execute("DROP TABLE _rx_old")
        conn.execute("PRAGMA legacy_alter_table = OFF")
        conn.execute("PRAGMA foreign_keys = ON")

    # Ensure nursing_mar references prescriptions (not _rx_old)
    mar_sql_row = conn.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='nursing_mar'").fetchone()
    mar_sql = mar_sql_row[0] if mar_sql_row else ""
    if "_rx_old" in mar_sql:
        conn.execute("PRAGMA foreign_keys = OFF")
        conn.execute("ALTER TABLE nursing_mar RENAME TO _mar_old")
        conn.execute("""
        CREATE TABLE nursing_mar (
            mar_id            INTEGER PRIMARY KEY AUTOINCREMENT,
            admission_id      INTEGER,
            patient_id        INTEGER NOT NULL,
            prescription_id   INTEGER,
            medicine_name     TEXT NOT NULL,
            dosage            TEXT NOT NULL,
            route             TEXT NOT NULL DEFAULT 'Oral',
            scheduled_time    TEXT NOT NULL,
            administered_time TEXT,
            administered_by   TEXT,
            status            TEXT NOT NULL DEFAULT 'Scheduled' CHECK(status IN ('Scheduled','Given','Refused','Held','Missed')),
            vital_check       TEXT,
            notes             TEXT,
            FOREIGN KEY (patient_id) REFERENCES patients(patient_id) ON DELETE CASCADE,
            FOREIGN KEY (prescription_id) REFERENCES prescriptions(prescription_id) ON DELETE SET NULL
        )""")
        conn.execute("""
        INSERT INTO nursing_mar (
            mar_id, admission_id, patient_id, prescription_id, medicine_name, dosage,
            route, scheduled_time, administered_time, administered_by, status, vital_check, notes
        )
        SELECT 
            mar_id, admission_id, patient_id, prescription_id, medicine_name, dosage,
            route, scheduled_time, administered_time, administered_by, status, vital_check, notes
        FROM _mar_old
        """)
        conn.execute("DROP TABLE _mar_old")
        conn.execute("PRAGMA foreign_keys = ON")

    # 4b-3. Seed doctor_schedule for existing doctors if table is empty
    sched_count = conn.execute("SELECT COUNT(*) as c FROM doctor_schedule").fetchone()["c"]
    if sched_count == 0:
        docs = conn.execute("SELECT doctor_id FROM doctors").fetchall()
        now_ts = datetime.now().isoformat(timespec="seconds")
        seed_sched = []
        for d in docs:
            doc_id = d["doctor_id"]
            for wd in range(5):  # Mon-Fri
                seed_sched.append((doc_id, wd, "09:00", "17:00", 15, now_ts))
            seed_sched.append((doc_id, 5, "09:00", "13:00", 15, now_ts))  # Saturday
        if seed_sched:
            conn.executemany(
                "INSERT INTO doctor_schedule (doctor_id, weekday, start_time, end_time, slot_minutes, created_at) "
                "VALUES (?,?,?,?,?,?)",
                seed_sched
            )

    # 4b-4. Backward compatibility migration for lab_tests & lab_status_history
    lab_sql_row = conn.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='lab_tests'").fetchone()
    lab_sql = lab_sql_row[0] if lab_sql_row else ""
    if "Ordered" not in lab_sql or "sample_collected_at" not in lab_sql:
        conn.execute("PRAGMA foreign_keys = OFF")
        conn.execute("PRAGMA legacy_alter_table = ON")
        conn.execute("ALTER TABLE lab_tests RENAME TO _lab_tests_old")
        all_lab_statuses = sorted(list(set(config.LAB_ORDER_STATUS) | {'Pending'}))
        lab_check = ", ".join(f"'{s}'" for s in all_lab_statuses)
        conn.execute(f"""
        CREATE TABLE lab_tests (
            test_id        INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id     INTEGER NOT NULL,
            doctor_id      INTEGER NOT NULL,
            test_name      TEXT NOT NULL,
            category       TEXT NOT NULL,
            result_value   REAL,
            unit           TEXT NOT NULL,
            ref_min        REAL NOT NULL,
            ref_max        REAL NOT NULL,
            status         TEXT NOT NULL DEFAULT 'Ordered' CHECK(status IN ({lab_check})),
            abnormal_flag  INTEGER NOT NULL DEFAULT 0 CHECK(abnormal_flag IN (0, 1)),
            notes          TEXT,
            sample_collected_at TEXT,
            verified_by    TEXT,
            verified_at    TEXT,
            bill_id        INTEGER,
            created_at     TEXT NOT NULL,
            completed_at   TEXT,
            FOREIGN KEY (patient_id) REFERENCES patients(patient_id) ON DELETE CASCADE,
            FOREIGN KEY (doctor_id)  REFERENCES doctors(doctor_id)  ON DELETE CASCADE,
            FOREIGN KEY (bill_id)    REFERENCES bills(bill_id)      ON DELETE SET NULL
        )""")
        old_cols = [r["name"] for r in conn.execute("PRAGMA table_info(_lab_tests_old)").fetchall()]
        sample_col = "sample_collected_at" if "sample_collected_at" in old_cols else "NULL"
        v_by_col = "verified_by" if "verified_by" in old_cols else "NULL"
        v_at_col = "verified_at" if "verified_at" in old_cols else "NULL"
        bill_col = "bill_id" if "bill_id" in old_cols else "NULL"
        conn.execute(f"""
        INSERT INTO lab_tests (
            test_id, patient_id, doctor_id, test_name, category, result_value,
            unit, ref_min, ref_max, status, abnormal_flag, notes,
            sample_collected_at, verified_by, verified_at, bill_id, created_at, completed_at
        )
        SELECT 
            test_id, patient_id, doctor_id, test_name, category, result_value,
            unit, ref_min, ref_max, status, abnormal_flag, notes,
            {sample_col}, {v_by_col}, {v_at_col}, {bill_col}, created_at, completed_at
        FROM _lab_tests_old
        """)
        conn.execute("DROP TABLE _lab_tests_old")
        conn.execute("PRAGMA legacy_alter_table = OFF")
        conn.execute("PRAGMA foreign_keys = ON")

    # Ensure lab_status_history references lab_tests (not _lab_tests_old)
    lsh_sql_row = conn.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='lab_status_history'").fetchone()
    lsh_sql = lsh_sql_row[0] if lsh_sql_row else ""
    if "_lab_tests_old" in lsh_sql:
        conn.execute("DROP TABLE IF EXISTS lab_status_history")
        conn.execute("""
        CREATE TABLE IF NOT EXISTS lab_status_history (
            history_id   INTEGER PRIMARY KEY AUTOINCREMENT,
            test_id      INTEGER NOT NULL,
            from_status  TEXT,
            to_status    TEXT NOT NULL,
            changed_by   TEXT NOT NULL DEFAULT 'system',
            changed_at   TEXT NOT NULL,
            reason       TEXT,
            FOREIGN KEY (test_id) REFERENCES lab_tests(test_id) ON DELETE CASCADE
        )""")

    # 4e. Backward compatibility migration for patients.uhid & abha_number
    pat_cols = [r["name"] for r in conn.execute("PRAGMA table_info(patients)").fetchall()]
    if "uhid" not in pat_cols:
        conn.execute("ALTER TABLE patients ADD COLUMN uhid TEXT")
    if "abha_number" not in pat_cols:
        conn.execute("ALTER TABLE patients ADD COLUMN abha_number TEXT")

    # Backfill uhid for existing patients
    unfilled = conn.execute("SELECT patient_id FROM patients WHERE uhid IS NULL OR uhid = ''").fetchall()
    for row in unfilled:
        pid = row["patient_id"]
        uhid_str = f"{config.UHID_PREFIX}{int(pid):05d}"
        conn.execute("UPDATE patients SET uhid = ? WHERE patient_id = ?", (uhid_str, pid))

    conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_patients_uhid ON patients(uhid) WHERE uhid IS NOT NULL")

    # Apply ordered idempotent schema migrations (schema_version tracking)
    from database.migrations import apply_migrations, seed_master_catalogs
    apply_migrations(conn)

    if not seed_defaults:
        # Fresh production/first-run DB: keep users & hospital_profile empty so /setup wizard triggers
        conn.commit()
        conn.close()
        return

    # 4c. Seed Read-Only Drug Formulary if table empty
    form_count = conn.execute("SELECT COUNT(*) as c FROM formulary").fetchone()["c"]
    if form_count == 0:
        now_ts = datetime.now().isoformat(timespec="seconds")
        seed_formulary = [
            ("Amoxicillin", "Capsule", "500mg", "Antibiotic", "Penicillins"),
            ("Paracetamol", "Tablet", "650mg", "Analgesic / Antipyretic", "None"),
            ("Azithromycin", "Tablet", "500mg", "Macrolide Antibiotic", "Macrolides"),
            ("Metformin", "Tablet", "500mg", "Antidiabetic", "Biguanides"),
            ("Atorvastatin", "Tablet", "20mg", "Lipid-Lowering", "Statins"),
            ("Pantoprazole", "Tablet", "40mg", "Proton Pump Inhibitor", "PPIs"),
            ("Cetirizine", "Tablet", "10mg", "Antihistamine", "Antihistamines"),
            ("Ibuprofen", "Tablet", "400mg", "NSAID Analgesic", "NSAIDs"),
            ("Salbutamol Inhaler", "Inhaler", "100mcg", "Bronchodilator", "Beta-2 Agonists"),
            ("Insulin Glargine", "Injection", "100IU/ml", "Long-Acting Insulin", "Insulins"),
            ("Ciprofloxacin", "Tablet", "500mg", "Fluoroquinolone", "Fluoroquinolones"),
            ("Telmisartan", "Tablet", "40mg", "Antihypertensive (ARB)", "ARBs"),
        ]
        conn.executemany(
            "INSERT INTO formulary (name, form, strength, category, allergy_class, created_at) VALUES (?,?,?,?,?,?)",
            [(f[0], f[1], f[2], f[3], f[4], now_ts) for f in seed_formulary]
        )

    # 5. Seed initial medicines if table empty
    med_count = conn.execute("SELECT COUNT(*) as c FROM medicines").fetchone()["c"]
    if med_count == 0:
        seed_meds = [
            ("Paracetamol 650mg", "Tablet", 120, 2.50, 20, "BAT-PCM-01", "2027-10-31"),
            ("Amoxicillin 500mg", "Capsule", 85, 12.00, 15, "BAT-AMX-02", "2027-08-15"),
            ("Azithromycin 500mg", "Tablet", 40, 25.00, 10, "BAT-AZM-03", "2027-12-01"),
            ("Cough Syrup 100ml", "Syrup", 30, 85.00, 10, "BAT-SYR-04", "2027-05-20"),
            ("Normal Saline 500ml", "Injection", 50, 45.00, 15, "BAT-INJ-05", "2028-01-10"),
            ("Pantoprazole 40mg", "Tablet", 95, 8.50, 20, "BAT-PAN-06", "2027-11-15"),
            ("Atorvastatin 20mg", "Tablet", 60, 18.00, 15, "BAT-ATV-07", "2028-02-28"),
            ("Metformin 500mg", "Tablet", 110, 4.00, 25, "BAT-MET-08", "2027-09-30"),
            ("Expired Batch Sample (Doxycycline)", "Capsule", 10, 18.00, 5, "BAT-EXP-00", "2024-01-01"),
        ]
        conn.executemany(
            "INSERT INTO medicines (name, category, stock_qty, unit_price, reorder_level, batch_no, expiry_date) "
            "VALUES (?,?,?,?,?,?,?)",
            seed_meds
        )

    # 6. Seed all demo user accounts from SEEDED_DEMO_USERS (single source of truth)
    conn.execute("UPDATE users SET role = 'System Administrator' WHERE role = 'Admin'")
    now_str = datetime.now().isoformat(timespec="seconds")
    for username, raw_pw, role, full_name, email in SEEDED_DEMO_USERS:
        pw_hash = _hash_pw(raw_pw)
        exists = conn.execute("SELECT 1 FROM users WHERE username = ?", (username,)).fetchone()
        if not exists:
            conn.execute(
                "INSERT INTO users (username, password_hash, role, full_name, email, created_at) VALUES (?,?,?,?,?,?)",
                (username, pw_hash, role, full_name, email, now_str)
            )
        else:
            # Update password and role to ensure consistency
            conn.execute(
                "UPDATE users SET password_hash = ?, role = ?, full_name = ?, email = ? WHERE username = ?",
                (pw_hash, role, full_name, email, username)
            )

    # 7. Seed Departments & Ensure Columns
    dept_cols = [r["name"] for r in conn.execute("PRAGMA table_info(departments)").fetchall()]
    if "type" not in dept_cols:
        conn.execute("ALTER TABLE departments ADD COLUMN type TEXT NOT NULL DEFAULT 'Clinical'")
    if "head_of_dept" not in dept_cols:
        conn.execute("ALTER TABLE departments ADD COLUMN head_of_dept TEXT NOT NULL DEFAULT ''")
    if "active" not in dept_cols:
        conn.execute("ALTER TABLE departments ADD COLUMN active INTEGER NOT NULL DEFAULT 1")

    all_seed_depts = [
        # Clinical
        ("Cardiology", "CARD", "Comprehensive cardiovascular care, ECG, ECHO, and Catheterization", "Dr. Rajesh Sharma", "Wing A - 2nd Floor", "+91-98765-10001", "Clinical", 1, 1),
        ("Orthopedics", "ORTH", "Bone, joint, spine, and trauma care with arthroscopy unit", "Dr. Preeti Deshmukh", "Wing B - 3rd Floor", "+91-98765-10002", "Clinical", 1, 1),
        ("Pediatrics", "PED", "Neonatal and child healthcare with pediatric intensive care", "Dr. Sneha Kulkarni", "Wing A - 1st Floor", "+91-98765-10003", "Clinical", 1, 1),
        ("General Medicine", "MED", "Internal medicine, chronic illness, and general outpatient clinics", "Dr. Amit Mehra", "Ground Floor - OPD", "+91-98765-10004", "Clinical", 1, 1),
        ("Neurology", "NEUR", "Brain, nerve, stroke unit, and neurosurgery consultation", "Dr. Arvind Kejriwal", "Wing C - 2nd Floor", "+91-98765-10005", "Clinical", 1, 1),
        ("ENT", "ENT", "Ear, Nose, Throat diagnosis and microsurgical procedures", "Dr. Farhan Akhtar", "Ground Floor - OPD", "+91-98765-10006", "Clinical", 1, 0),
        ("Dermatology", "DERM", "Skin, allergy, cosmetology, and laser dermatology", "Dr. Pooja Chopra", "Ground Floor - OPD", "+91-98765-10007", "Clinical", 1, 0),
        ("Gynecology & Obstetrics", "GYN", "Maternity care, antenatal clinics, and women's health", "Dr. Kavita Reddy", "Wing B - 1st Floor", "+91-98765-10008", "Clinical", 1, 1),
        ("Emergency & Trauma", "EMER", "24/7 emergency resuscitation, trauma triage, and critical intake", "Dr. Sameer Khan", "Ground Floor - ER Bay", "+91-98765-10009", "Clinical", 1, 1),
        ("Intensive Care Unit (ICU)", "ICU", "High-dependency multi-parameter critical care life support", "Dr. Rajesh Sharma", "Wing A - 4th Floor", "+91-98765-10010", "Clinical", 0, 1),
        ("Operation Theatre", "OT", "State-of-the-art sterile surgical suites", "Dr. Sanjay Malhotra", "Wing C - 3rd Floor", "+91-98765-10011", "Clinical", 0, 1),
        ("Oncology", "ONCO", "Medical and surgical oncology with day-care chemotherapy", "Dr. Vikram Seth", "Wing D - 1st Floor", "+91-98765-10015", "Clinical", 1, 1),
        ("Nephrology and Dialysis", "NEPH", "Renal disease management and hemodialysis unit", "Dr. Priya Nair", "Wing D - 2nd Floor", "+91-98765-10016", "Clinical", 1, 1),
        ("Urology", "UROL", "Urinary tract and male reproductive system care", "Dr. Sunil Gupta", "Wing B - 2nd Floor", "+91-98765-10017", "Clinical", 1, 1),
        ("Gastroenterology", "GAST", "Digestive system, liver clinic, and endoscopy", "Dr. Ramesh Patel", "Wing C - 1st Floor", "+91-98765-10018", "Clinical", 1, 1),
        ("Pulmonology", "PULM", "Respiratory diseases, asthma, and sleep lab", "Dr. Meera Sen", "Wing A - 3rd Floor", "+91-98765-10019", "Clinical", 1, 1),
        ("Endocrinology/Diabetology", "ENDO", "Diabetes, thyroid, and metabolic disorders", "Dr. Anita Joshi", "Ground Floor - OPD", "+91-98765-10020", "Clinical", 1, 0),
        ("Psychiatry", "PSYC", "Mental health, counseling, and behavioral therapy", "Dr. Rahul Bose", "Wing D - Ground Floor", "+91-98765-10021", "Clinical", 1, 0),
        ("Ophthalmology", "OPHT", "Comprehensive eye care, cataract surgery, and retinal clinic", "Dr. Deepa Rao", "Ground Floor - OPD", "+91-98765-10022", "Clinical", 1, 0),
        ("Dental", "DENT", "Oral surgery, orthodontics, and restorative dentistry", "Dr. Sanjay Roy", "Ground Floor - OPD", "+91-98765-10023", "Clinical", 1, 0),
        ("Obstetrics and Labour room", "LBR", "Labour delivery recovery suites and fetal monitoring", "Dr. Kavita Reddy", "Wing B - 2nd Floor", "+91-98765-10024", "Clinical", 0, 1),
        ("Neonatology/NICU", "NICU", "Level III neonatal intensive care with incubators", "Dr. Sneha Kulkarni", "Wing A - 2nd Floor", "+91-98765-10025", "Clinical", 0, 1),
        ("Anaesthesiology", "ANES", "Perioperative anaesthesia and acute pain service", "Dr. Alok Verma", "Wing C - OT Block", "+91-98765-10026", "Clinical", 0, 1),
        ("Plastic and Burns", "PLAS", "Reconstructive plastic surgery and burns ICU", "Dr. Shweta Singh", "Wing D - 3rd Floor", "+91-98765-10027", "Clinical", 1, 1),
        ("Cardiothoracic surgery", "CTVS", "Open heart, bypass, and thoracic procedures", "Dr. Rajesh Sharma", "Wing C - 4th Floor", "+91-98765-10028", "Clinical", 0, 1),
        ("Vascular surgery", "VASC", "Arterial and venous disease management", "Dr. Mohan Das", "Wing C - 4th Floor", "+91-98765-10029", "Clinical", 1, 1),
        ("Rheumatology", "RHEU", "Arthritis, lupus, and autoimmune disorders", "Dr. Vandana Jain", "Ground Floor - OPD", "+91-98765-10030", "Clinical", 1, 0),
        ("Physiotherapy and Rehab", "PHYS", "Musculoskeletal rehab, neuro-rehab, and electrotherapy", "Dr. Shalini Menon", "Basement - Level 1", "+91-98765-10031", "Clinical", 1, 1),
        ("Pain clinic", "PAIN", "Interventional pain management and palliative support", "Dr. Alok Verma", "Ground Floor - OPD", "+91-98765-10032", "Clinical", 1, 0),
        ("AYUSH", "AYUS", "Ayurveda, Yoga, and integrative wellness therapies", "Dr. Vinod Sharma", "Ground Floor - AYUSH Wing", "+91-98765-10033", "Clinical", 1, 0),
        ("Geriatrics", "GERI", "Specialized elder healthcare and chronic disease care", "Dr. Amit Mehra", "Wing A - Ground Floor", "+91-98765-10034", "Clinical", 1, 1),
        ("Cath Lab", "CATH", "Coronary angiography, angioplasty, and pacemaker implants", "Dr. Rajesh Sharma", "Wing C - 2nd Floor", "+91-98765-10035", "Clinical", 0, 1),
        ("Endoscopy suite", "ENDO-S", "Upper GI endoscopy, colonoscopy, and ERCP", "Dr. Ramesh Patel", "Wing C - 1st Floor", "+91-98765-10036", "Clinical", 0, 1),
        ("General Surgery", "SURG", "Laparoscopic and open abdominal procedures", "Dr. Preeti Deshmukh", "Wing B - 3rd Floor", "+91-98765-10037", "Clinical", 1, 1),
        ("Preventive health check-up", "PREV", "Master health checkups and corporate wellness", "Dr. Amit Mehra", "Ground Floor - Wellness", "+91-98765-10038", "Clinical", 1, 0),
        ("Vaccination", "VACC", "Pediatric and adult immunization clinic", "Dr. Sneha Kulkarni", "Ground Floor - Pediatrics", "+91-98765-10039", "Clinical", 1, 0),
        ("Telemedicine", "TELE", "Virtual consultations and digital triage", "Dr. Ajay Bora", "Admin Block - Level 2", "+91-98765-10040", "Clinical", 1, 0),
        # Diagnostic
        ("Laboratory & Diagnostics", "LAB", "Automated clinical pathology, hematology, and biochemistry", "Anil Kumar", "Basement - Level 1", "+91-98765-10012", "Diagnostic", 0, 0),
        ("Radiology & Imaging", "RAD", "Digital X-Ray, CT Scan, MRI, and Ultrasonography", "Dr. Deepak Varma", "Basement - Level 1", "+91-98765-10013", "Diagnostic", 0, 0),
        ("Blood Bank", "BLD", "Voluntary blood donation, component separation, and testing", "Kavita Nair", "Basement - Level 1", "+91-98765-10041", "Diagnostic", 0, 0),
        ("Pathology & Histology", "PATH", "Surgical biopsy and tissue examination", "Dr. Swati Ghosh", "Basement - Level 1", "+91-98765-10042", "Diagnostic", 0, 0),
        ("Microbiology", "MICR", "Bacterial culture, antibiotic sensitivity, and serology", "Dr. Rajiv Bansal", "Basement - Level 1", "+91-98765-10043", "Diagnostic", 0, 0),
        ("Nuclear Medicine", "NUCL", "PET-CT and radioisotope diagnostic imaging", "Dr. Harish Rao", "Basement - Level 2", "+91-98765-10044", "Diagnostic", 0, 0),
        # Support
        ("Housekeeping & Sanitation", "HK", "Hospital hygiene, biomedical waste handling, and terminal cleaning", "Mohan Lal", "Service Block - B1", "+91-98765-10045", "Support", 0, 0),
        ("Dietary & Nutrition", "DIET", "Therapeutic meal preparation and inpatient nutrition planning", "Dt. Shalini Menon", "Service Block - Ground", "+91-98765-10046", "Support", 0, 0),
        ("Biomedical Engineering", "BIOM", "Medical equipment calibration, maintenance, and safety", "Eng. Suresh Nair", "Service Block - B2", "+91-98765-10047", "Support", 0, 0),
        ("Ambulance & EMS", "AMB", "Advanced life-support emergency ambulances and patient transport", "Gopal Singh", "Emergency Gate 1", "+91-98765-10048", "Support", 0, 0),
        ("Central Sterile Services (CSSD)", "CSSD", "Decontamination and autoclave sterilization of surgical packs", "Ravi Shankar", "Wing C - Basement", "+91-98765-10049", "Support", 0, 0),
        ("Laundry and Linen", "LAUN", "Linen washing, infection barrier handling, and ward circulation", "Santosh Yadav", "Service Block - B1", "+91-98765-10050", "Support", 0, 0),
        ("Mortuary", "MORT", "Dignified decedent preservation and cold-chamber storage", "Dinesh Rawat", "Basement - Level 2", "+91-98765-10051", "Support", 0, 0),
        ("Security & Safety", "SEC", "24/7 campus surveillance, visitor badges, and access control", "Insp. Balram Yadav", "Gate 1 Guardhouse", "+91-98765-10052", "Support", 0, 0),
        ("Medical Gas & Fire Safety", "MGPS", "Central O2 pipeline monitoring, vacuum pumps, and fire drills", "Eng. Vinay Patil", "Utility Plant", "+91-98765-10053", "Support", 0, 0),
        ("Medical Social Work and Patient Grievance", "MSW", "Patient counseling, financial aid coordination, and grievance redressal", "MSW Asha Kulkarni", "Ground Floor - Lobby", "+91-98765-10060", "Support", 0, 0),
        ("Biomedical Waste", "BMW", "Color-coded biomedical waste segregation, manifest tracking, and disposal", "Sup. Rakesh Tiwari", "Service Yard - B2", "+91-98765-10061", "Support", 0, 0),
        # New Specialized Clinical OPD Departments (Phase 4)
        ("Paediatric Surgery", "PSURG", "Neonatal and pediatric congenital surgical procedures", "Dr. Vikram Deshpande", "Wing A - 2nd Floor", "+91-98765-10062", "Clinical", 1, 1),
        ("Neurosurgery", "NSURG", "Cranial, spinal, and neurovascular surgical interventions", "Dr. Ritu Bhargava", "Wing C - 3rd Floor", "+91-98765-10063", "Clinical", 1, 1),
        ("Radiotherapy", "RTHP", "Linear accelerator IMRT/IGRT radiation oncology clinic", "Dr. Prakash Iyer", "Wing D - Basement", "+91-98765-10064", "Clinical", 1, 1),
        ("Day Care", "DAYC", "Short-stay infusions, minor procedures, and same-day recovery", "Dr. Nandini Rao", "Wing B - Ground Floor", "+91-98765-10065", "Clinical", 1, 0),
        ("Pre-anaesthesia Clinic", "PAC", "Pre-operative fitness, airway risk, and ASA grading evaluation", "Dr. Alok Verma", "Wing C - Ground Floor", "+91-98765-10066", "Clinical", 1, 0),
        ("IVF/Fertility", "IVF", "Assisted reproductive endocrinology, IUI, and embryology lab", "Dr. Meenakshi Roy", "Wing B - 2nd Floor", "+91-98765-10067", "Clinical", 1, 0),
        ("Audiology and Speech", "AUDI", "Pure-tone audiometry, BERA, and speech therapy rehabilitation", "Dr. Siddharth Jain", "Ground Floor - OPD", "+91-98765-10068", "Clinical", 1, 0),
        ("Sleep Lab", "SLEP", "Overnight polysomnography and sleep apnea titration clinic", "Dr. Meera Sen", "Wing A - 3rd Floor", "+91-98765-10069", "Clinical", 1, 0),
        # Administrative
        ("Front Desk & Reception", "FDESK", "Patient registration, appointment scheduling, and inquiries", "Priya Verma", "Ground Floor - Lobby", "+91-98765-10054", "Administrative", 0, 0),
        ("Billing & Cashier", "CASH", "OPD/IPD estimation, cashiering, and insurance settlements", "Ramesh Gupta", "Ground Floor - Billing", "+91-98765-10055", "Administrative", 0, 0),
        ("Medical Records (MRD)", "MRD", "Physical/electronic case-sheet archiving, ICD coding, and audits", "Suman Lata", "Basement - Archive Wing", "+91-98765-10056", "Administrative", 0, 0),
        ("Quality & Accreditation (NABH)", "QUAL", "Clinical audit, incident monitoring, and NABH compliance", "Dr. Ananya Roy", "Admin Block - Level 3", "+91-98765-10057", "Administrative", 0, 0),
        ("Hospital Administration & HR", "ADMIN", "Staff credentials, shift rosters, and general governance", "Pooja Hegde", "Admin Block - Level 2", "+91-98765-10058", "Administrative", 0, 0),
        ("Insurance & TPA Desk", "TPA", "Cashless claim pre-authorizations and government schemes", "Neha Kothari", "Ground Floor - TPA", "+91-98765-10059", "Administrative", 0, 0),
        ("IT", "IT", "Hospital network, HIS infrastructure, backups, and endpoint security", "Dr. Ajay Bora", "Admin Block - Level 4", "+91-98765-10070", "Administrative", 0, 0),
        ("Accounts/Finance", "FIN", "General ledger, tariff controls, day-end reconciliation, and payouts", "CA Meera Deshpande", "Admin Block - Level 2", "+91-98765-10071", "Administrative", 0, 0),
        ("Purchase", "PURC", "Medical equipment and non-drug hospital procurement", "Alok Mathur", "Service Block - Ground", "+91-98765-10072", "Administrative", 0, 0),
    ]

    for d in all_seed_depts:
        exists = conn.execute("SELECT department_id FROM departments WHERE name = ?", (d[0],)).fetchone()
        if not exists:
            conn.execute(
                "INSERT INTO departments (name, code, description, head_of_dept, location, phone, type, has_opd, has_ipd, active, created_at) VALUES (?,?,?,?,?,?,?,?,?,1,?)",
                (d[0], d[1], d[2], d[3], d[4], d[5], d[6], d[7], d[8], now_str)
            )
        else:
            conn.execute(
                "UPDATE departments SET head_of_dept = ?, location = ?, type = ?, has_opd = ?, has_ipd = ?, active = 1 WHERE name = ?",
                (d[3], d[4], d[6], d[7], d[8], d[0])
            )

    # 8. Seed Doctors across diverse specializations
    doc_count = conn.execute("SELECT COUNT(*) as c FROM doctors").fetchone()["c"]
    if doc_count == 0:
        seed_doctors = [
            ("Dr. Rajesh Sharma", "Cardiology", "+91-98765-43210"),
            ("Dr. Preeti Deshmukh", "Orthopedics", "+91-98765-43211"),
            ("Dr. Arvind Kejriwal", "Neurology", "+91-98765-43212"),
            ("Dr. Sneha Kulkarni", "Pediatrics", "+91-98765-43213"),
            ("Dr. Amit Mehra", "General Medicine", "+91-98765-43214"),
            ("Dr. Kavita Reddy", "Gynecology & Obstetrics", "+91-98765-43215"),
            ("Dr. Farhan Akhtar", "ENT", "+91-98765-43216"),
            ("Dr. Pooja Chopra", "Dermatology", "+91-98765-43217"),
            ("Dr. Sameer Khan", "Emergency & Trauma", "+91-98765-43218"),
        ]
        conn.executemany(
            "INSERT INTO doctors (full_name, department, phone, created_at) VALUES (?,?,?,?)",
            [(d[0], d[1], d[2], now_str) for d in seed_doctors]
        )

    # 8b. Guarantee EVERY OPD-enabled department has at least one synthetic active doctor
    opd_depts = conn.execute(
        "SELECT department_id, name, code, head_of_dept, phone FROM departments WHERE has_opd = 1 AND active = 1"
    ).fetchall()
    for idx_opd, od in enumerate(opd_depts, start=1):
        has_doc = conn.execute(
            "SELECT 1 FROM doctors WHERE department = ? AND COALESCE(is_active, 1) = 1 LIMIT 1",
            (od["name"],),
        ).fetchone()
        if not has_doc:
            base_name = (od["head_of_dept"] or "").strip()
            if not base_name.startswith("Dr."):
                doc_name = f"Dr. Demo {od['code']} Consultant"
            else:
                doc_name = f"{base_name} (Demo {od['code']})"
            synth_phone = f"+91-98765-{20000 + od['department_id']:05d}"
            conn.execute(
                "INSERT INTO doctors (full_name, department, phone, is_active, created_at) VALUES (?,?,?,1,?)",
                (doc_name, od["name"], synth_phone, now_str),
            )

    # 9. Seed Doctor Profiles & Weekly Schedules for all doctors missing one
    doc_rows = conn.execute("SELECT doctor_id, full_name, department FROM doctors").fetchall()
    doc_specs = {
        "Dr. Rajesh Sharma": ("Cardiologist", "MBBS, MD (Medicine), DM (Cardiology)", 14, 800.0, "OPD-101"),
        "Dr. Preeti Deshmukh": ("Orthopedic Surgeon", "MBBS, MS (Orthopedics), MCh", 11, 700.0, "OPD-102"),
        "Dr. Arvind Kejriwal": ("Neurologist", "MBBS, MD, DM (Neurology)", 16, 900.0, "OPD-103"),
        "Dr. Sneha Kulkarni": ("Pediatrician", "MBBS, MD (Pediatrics), DCH", 9, 600.0, "OPD-104"),
        "Dr. Amit Mehra": ("General Physician", "MBBS, MD (Internal Medicine)", 8, 500.0, "OPD-105"),
        "Dr. Kavita Reddy": ("Gynecologist & Obstetrician", "MBBS, MS (OBG), DGO", 12, 750.0, "OPD-106"),
        "Dr. Farhan Akhtar": ("ENT Specialist", "MBBS, MS (ENT)", 7, 650.0, "OPD-107"),
        "Dr. Pooja Chopra": ("Dermatologist", "MBBS, MD (Dermatology)", 6, 700.0, "OPD-108"),
        "Dr. Sameer Khan": ("Emergency Medicine Specialist", "MBBS, MEM (Emergency Medicine)", 10, 500.0, "ER-01"),
    }
    u_row = conn.execute("SELECT user_id FROM users WHERE username = 'doctor'").fetchone()
    doc_user_id = u_row["user_id"] if u_row else None
    for d in doc_rows:
        spec_info = doc_specs.get(d["full_name"], (f"{d['department']} Specialist", "MBBS, MD / MS (Demo)", 6, 600.0, f"OPD-{d['doctor_id']:03d}"))
        u_id = doc_user_id if d["full_name"] == "Dr. Rajesh Sharma" else None
        prof_exists = conn.execute("SELECT 1 FROM doctor_profiles WHERE doctor_id = ?", (d["doctor_id"],)).fetchone()
        if not prof_exists:
            conn.execute(
                "INSERT INTO doctor_profiles (doctor_id, user_id, specialization, qualifications, experience_years, consultation_fee, room_number, max_daily_patients, is_available) "
                "VALUES (?,?,?,?,?,?,?,?,1)",
                (d["doctor_id"], u_id, spec_info[0], spec_info[1], spec_info[2], spec_info[3], spec_info[4], 30)
            )
        sched_exists = conn.execute("SELECT 1 FROM doctor_schedule WHERE doctor_id = ? LIMIT 1", (d["doctor_id"],)).fetchone()
        if not sched_exists:
            seed_sched = [(d["doctor_id"], wd, "09:00", "17:00", 15, now_str) for wd in range(5)]
            seed_sched.append((d["doctor_id"], 5, "09:00", "13:00", 15, now_str))
            conn.executemany(
                "INSERT INTO doctor_schedule (doctor_id, weekday, start_time, end_time, slot_minutes, created_at) VALUES (?,?,?,?,?,?)",
                seed_sched,
            )

    # 10. Seed Wards
    ward_count = conn.execute("SELECT COUNT(*) as c FROM wards").fetchone()["c"]
    if ward_count == 0:
        seed_wards = [
            ("Cardiac Care Ward (CCW)", 1, "Cardiac Care Ward", 2, 8),
            ("Ortho Trauma Ward (OTW)", 2, "Ortho Trauma Ward", 3, 10),
            ("General Medical Ward (GMW)", 4, "General Medical Ward", 1, 12),
            ("Pediatric Care Ward (PED)", 3, "Pediatric Ward", 2, 8),
            ("Maternity Care Ward (MAT)", 8, "Maternity Ward", 3, 8),
            ("Intensive Care Unit (ICU)", 10, "Intensive Care Unit (ICU)", 4, 6),
            ("Emergency Observation Bay (ER)", 9, "Emergency Observation Ward", 1, 10),
        ]
        conn.executemany(
            "INSERT INTO wards (name, department_id, ward_type, floor_number, total_beds, created_at) VALUES (?,?,?,?,?,?)",
            [(w[0], w[1], w[2], w[3], w[4], now_str) for w in seed_wards]
        )

    # 11. Seed Nurse Profiles
    nurse_count = conn.execute("SELECT COUNT(*) as c FROM nurse_profiles").fetchone()["c"]
    if nurse_count == 0:
        nurse_user = conn.execute("SELECT user_id FROM users WHERE username = 'nurse'").fetchone()
        if nurse_user:
            ccw_ward = conn.execute("SELECT ward_id FROM wards WHERE name LIKE '%Cardiac%'").fetchone()
            w_id = ccw_ward["ward_id"] if ccw_ward else 1
            conn.execute(
                "INSERT INTO nurse_profiles (staff_id, user_id, ward_id, department, shift, qualifications, assigned_patients) "
                "VALUES (NULL, ?, ?, 'Cardiology', 'Morning', 'B.Sc Nursing, Critical Care Certified', 'Bed 101, Bed 102')",
                (nurse_user["user_id"], w_id)
            )

    # 11b. Seed user_departments mappings (Department Scoping)
    dept_mappings = [
        ("desk_ent", "ENT"),
        ("desk_general", "MED"),
        ("doctor", "CARD"),
    ]
    for username, dept_code in dept_mappings:
        u = conn.execute("SELECT user_id FROM users WHERE username = ?", (username,)).fetchone()
        d = conn.execute("SELECT department_id FROM departments WHERE code = ?", (dept_code,)).fetchone()
        if u and d:
            exists = conn.execute("SELECT 1 FROM user_departments WHERE user_id = ? AND department_id = ?", (u["user_id"], d["department_id"])).fetchone()
            if not exists:
                conn.execute("INSERT INTO user_departments (user_id, department_id) VALUES (?,?)", (u["user_id"], d["department_id"]))

    # 11b-ii. Seed dedicated OPD Desks & OPD Desk Attendant accounts for all active OPD departments
    # (Kept outside SEEDED_DEMO_USERS so Demo Login / Switch Role UI stays at 2 OPD desk cards.)
    import re as _re
    desk_pw_hash = _hash_pw("desk123")
    for uname, dcode in (("desk_ent", "DESK-ENT"), ("desk_general", "DESK-GEN")):
        u = conn.execute("SELECT user_id FROM users WHERE username = ?", (uname,)).fetchone()
        dk = conn.execute("SELECT desk_id FROM opd_desks WHERE desk_code = ?", (dcode,)).fetchone()
        if u and dk:
            conn.execute("INSERT OR IGNORE INTO opd_desk_users (desk_id, user_id) VALUES (?, ?)", (dk["desk_id"], u["user_id"]))

    opd_depts = conn.execute(
        "SELECT department_id, name, code, location FROM departments WHERE active = 1 AND has_opd = 1 ORDER BY department_id"
    ).fetchall()
    for dept in opd_depts:
        d_code = (dept["code"] or "").strip().upper()
        if not d_code or d_code in ("ENT", "MED"):
            continue
        slug = _re.sub(r"[^a-z0-9]+", "_", d_code.lower()).strip("_")
        uname = f"desk_{slug}"
        desk_code = f"DESK-{d_code}"
        desk_name = f"{dept['name']} OPD Desk"
        desk_loc = dept["location"] or "Ground Floor - OPD"

        dk = conn.execute("SELECT desk_id FROM opd_desks WHERE desk_code = ?", (desk_code,)).fetchone()
        if not dk:
            conn.execute(
                "INSERT INTO opd_desks (desk_code, desk_name, location, is_general_fallback, is_active, created_at) "
                "VALUES (?, ?, ?, 0, 1, ?)",
                (desk_code, desk_name, desk_loc, now_str),
            )
            dk = conn.execute("SELECT desk_id FROM opd_desks WHERE desk_code = ?", (desk_code,)).fetchone()
        if dk:
            conn.execute(
                "INSERT OR IGNORE INTO opd_desk_departments (desk_id, department_id) VALUES (?, ?)",
                (dk["desk_id"], dept["department_id"]),
            )

        u = conn.execute("SELECT user_id FROM users WHERE username = ?", (uname,)).fetchone()
        if not u:
            conn.execute(
                "INSERT INTO users (username, password_hash, role, full_name, email, is_active, created_at) "
                "VALUES (?, ?, 'OPD Desk Attendant', ?, ?, 1, ?)",
                (uname, desk_pw_hash, f"{dept['name']} OPD Desk Attendant", f"desk.{slug}@hospital.local", now_str),
            )
            u = conn.execute("SELECT user_id FROM users WHERE username = ?", (uname,)).fetchone()
        if u and dk:
            conn.execute("INSERT OR IGNORE INTO opd_desk_users (desk_id, user_id) VALUES (?, ?)", (dk["desk_id"], u["user_id"]))
            conn.execute("INSERT OR IGNORE INTO user_departments (user_id, department_id) VALUES (?, ?)", (u["user_id"], dept["department_id"]))

    # 11c. Seed user_wards mappings (Ward Scoping for Nurses & Ward Managers)
    ward_mappings = [
        ("nurse", 1),         # Cardiac Care Ward
        ("ward_manager", 1),  # Cardiac Care Ward
    ]
    for username, ward_id in ward_mappings:
        u = conn.execute("SELECT user_id FROM users WHERE username = ?", (username,)).fetchone()
        if u:
            exists = conn.execute("SELECT 1 FROM user_wards WHERE user_id = ? AND ward_id = ?", (u["user_id"], ward_id)).fetchone()
            if not exists:
                conn.execute("INSERT INTO user_wards (user_id, ward_id) VALUES (?,?)", (u["user_id"], ward_id))

    # 12. Seed initial rooms/beds if empty
    room_count = conn.execute("SELECT COUNT(*) as c FROM rooms").fetchone()["c"]
    if room_count == 0:
        seed_rooms = [
            ("CCW-Bed-01", "General Ward", "Available", 1500.0, 1),
            ("CCW-Bed-02", "General Ward", "Occupied", 1500.0, 1),
            ("CCW-Bed-03", "Semi-Private", "Available", 2200.0, 1),
            ("OTW-Bed-01", "General Ward", "Available", 1200.0, 2),
            ("OTW-Bed-02", "General Ward", "Cleaning / Sanitizing", 1200.0, 2),
            ("GMW-Bed-01", "General Ward", "Available", 800.0, 3),
            ("GMW-Bed-02", "General Ward", "Available", 800.0, 3),
            ("ICU-Bed-01", "ICU", "Occupied", 5000.0, 6),
            ("ICU-Bed-02", "ICU", "Available", 5000.0, 6),
            ("ER-Bay-01", "Emergency Observation", "Available", 1000.0, 7),
        ]
        conn.executemany(
            "INSERT INTO rooms (room_number, room_type, status, rate_per_day, ward_id) VALUES (?,?,?,?,?)",
            seed_rooms
        )

    # 13. Seed sample patients if empty
    pat_count = conn.execute("SELECT COUNT(*) as c FROM patients").fetchone()["c"]
    if pat_count == 0:
        seed_patients = [
            ("Amitabh Verma", "Male", "1978-05-12", "B+", "+91-98765-11001", "12 Park Street, Delhi", "Penicillin", None, now_str, now_str),
            ("Sunita Rao", "Female", "1985-09-24", "O+", "+91-98765-11002", "45 Green Avenue, Delhi", "None", 2, now_str, now_str),
            ("Vikramaditya Sen", "Male", "1992-11-03", "A+", "+91-98765-11003", "88 MG Road, Delhi", "Sulfa Drugs", None, now_str, now_str),
            ("Rohan Sharma", "Male", "1995-02-18", "AB+", "+91-98765-11004", "102 Ring Road, Delhi", "None", None, now_str, now_str),
        ]
        conn.executemany(
            "INSERT INTO patients (full_name, gender, dob, blood_group, phone, address, allergies, room_id, created_at, updated_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?)",
            seed_patients
        )
        for p_row in conn.execute("SELECT patient_id FROM patients WHERE uhid IS NULL OR uhid = ''").fetchall():
            uhid_val = f"{config.UHID_PREFIX}{int(p_row['patient_id']):05d}"
            conn.execute("UPDATE patients SET uhid = ? WHERE patient_id = ?", (uhid_val, p_row["patient_id"]))

    # 14. Seed sample Clinical Orders & Communication (Doctor <-> Nurse)
    order_count = conn.execute("SELECT COUNT(*) as c FROM clinical_orders").fetchone()["c"]
    if order_count == 0:
        doc_row = conn.execute("SELECT doctor_id FROM doctors LIMIT 1").fetchone()
        pat_row = conn.execute("SELECT patient_id FROM patients LIMIT 1").fetchone()
        d_id = doc_row["doctor_id"] if doc_row else 1
        p_id = pat_row["patient_id"] if pat_row else 1

        seed_orders = [
            (p_id, d_id, "Dr. Rajesh Sharma", "Medication", "Administer IV Paracetamol 1g in 100ml NS immediately", "STAT (Immediate)", "Ordered", 1, "CCW-Bed-02", now_str, None, None, None, None, None),
            (p_id, d_id, "Dr. Rajesh Sharma", "Vital Sign Monitoring", "Record BP, Pulse, SpO2 every 2 hours and alert if Systolic > 160", "Urgent", "Acknowledged", 1, "CCW-Bed-02", now_str, "Sister Sunita Patel", now_str, None, None, "Vitals charting scheduled"),
            (p_id, d_id, "Dr. Rajesh Sharma", "Lab Test", "Draw venous blood sample for Cardiac Troponin-I and CBC", "STAT (Immediate)", "Completed", 1, "CCW-Bed-02", now_str, "Sister Sunita Patel", now_str, "Sister Sunita Patel", now_str, "Sample sent to central lab #TRP-902"),
        ]
        conn.executemany(
            "INSERT INTO clinical_orders (patient_id, doctor_id, doctor_name, order_type, order_text, urgency, status, ward_id, bed_number, ordered_at, acknowledged_by, acknowledged_at, completed_by, completed_at, execution_notes) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            seed_orders
        )

    # 15. Seed sample Doctor-Nurse Messages
    msg_count = conn.execute("SELECT COUNT(*) as c FROM doctor_nurse_messages").fetchone()["c"]
    if msg_count == 0:
        pat_row = conn.execute("SELECT patient_id FROM patients LIMIT 1").fetchone()
        p_id = pat_row["patient_id"] if pat_row else 1
        n_user = conn.execute("SELECT user_id FROM users WHERE username = 'nurse'").fetchone()
        d_user = conn.execute("SELECT user_id FROM users WHERE username = 'doctor'").fetchone()
        n_uid = n_user["user_id"] if n_user else 1
        d_uid = d_user["user_id"] if d_user else 1

        seed_messages = [
            (p_id, n_uid, "Sister Sunita Patel", "Nurse", "Doctor", d_uid, "Cardiology", "Vitals Alert: SpO2 dropping to 92%", "Patient in CCW-Bed-02 feels mild chest tightness, SpO2 92% on room air. Started 2L nasal cannula.", "Urgent", 0, now_str),
            (p_id, d_uid, "Dr. Rajesh Sharma", "Doctor", "Nurse", n_uid, "Cardiology", "Re: SpO2 Alert - Continue Oxygen", "Please maintain O2 at 2L/min, check ECG immediately and notify if chest pain increases.", "Urgent", 1, now_str),
            (p_id, n_uid, "Sister Sunita Patel", "Nurse", "All", None, "Cardiology", "STAT Medication Administered", "IV Paracetamol 1g given at 20:15. Temperature down to 99.1 F.", "Normal", 1, now_str),
        ]
        conn.executemany(
            "INSERT INTO doctor_nurse_messages (patient_id, sender_user_id, sender_name, sender_role, recipient_role, recipient_user_id, department, subject, message_body, urgency, is_read, created_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            seed_messages
        )

    # 16. Seed sample Shift Handover
    handover_count = conn.execute("SELECT COUNT(*) as c FROM shift_handovers").fetchone()["c"]
    if handover_count == 0:
        today_date = datetime.now().strftime("%Y-%m-%d")
        conn.execute(
            "INSERT INTO shift_handovers (ward_id, department, shift_from, shift_to, handover_date, outgoing_nurse_name, incoming_nurse_name, critical_patients, pending_orders, general_notes, status, created_at) "
            "VALUES (1, 'Cardiology', 'Morning', 'Evening', ?, 'Sister Sunita Patel', 'Nurse Rekha Sharma', 'Patient Amitabh Verma in Bed-02: post-angina monitoring, vitals stable', 'Repeat Troponin-I test at 22:00', 'Crash cart verified, O2 cylinder pressure 140 bar', 'Completed', ?)",
            (today_date, now_str)
        )

    # 17. Seed initial NABH & ISO quality audits if empty
    audit_count = conn.execute("SELECT COUNT(*) as c FROM quality_audits").fetchone()["c"]
    if audit_count == 0:
        seed_audits = [
            ("Patient Registration", "NABH-AAC.1", "Patient Identification & Keystroke Input Masking (+91 Phone)", 10, 10, "Compliant", "Dr. Ajay Bora (TQM Lead)", "2026-10-10", "Poka-Yoke input masking enforced across UI"),
            ("Laboratory & Diagnostics", "NABH-COP.6", "Sample Collection Payment Gate & Critical Value Escalation", 9, 10, "Compliant", "Dr. Ajay Bora (TQM Lead)", "2026-10-10", "Automated system enforces SR-LAB-05 billing verification before collection"),
            ("Clinical Consultations", "NABH-COP.4", "Adverse Drug Reaction (ADR) Pre-flight Allergy Contraindication", 10, 10, "Compliant", "Dr. Ajay Bora (TQM Lead)", "2026-10-11", "System blocks contra-indicated prescriptions"),
            ("Inpatient Wards", "NABH-HIC.2", "Bed Availability Tracking & Infection Control Sanitization", 8, 10, "Compliant", "Dr. Ajay Bora (TQM Lead)", "2026-10-11", "Bed status tracking integrated with discharge flow"),
            ("Billing & Accounts", "ISO-9001-8.2", "Itemized Invoicing Accuracy & Automated Arithmetic Calculation", 10, 10, "Compliant", "Dr. Ajay Bora (TQM Lead)", "2026-10-12", "Read-only calculation formula eliminates manual error"),
            ("Emergency & Triage", "NABH-COP.2", "Physiological Vital Boundaries & Severity Priority Triage", 9, 10, "Compliant", "Dr. Ajay Bora (TQM Lead)", "2026-10-12", "Code Red automatic prioritization operational"),
        ]
        conn.executemany(
            "INSERT INTO quality_audits (department, standard_code, criterion, score, max_score, compliance_status, audited_by, audit_date, corrective_action) "
            "VALUES (?,?,?,?,?,?,?,?,?)",
            seed_audits
        )


    # 18. Seed General Store Inventory Items
    item_count = conn.execute("SELECT COUNT(*) as c FROM inventory_items").fetchone()["c"]
    if item_count == 0:
        seed_items = [
            ("INV-SURG-01", "Disposable Sterile Surgical Gloves (Size 7.5)", "Surgical Item", "Pairs", 450, 100, 18.0, "Central Store Rack A", "2026-10-15"),
            ("INV-CONS-02", "IV Cannula 20G (Pink)", "Consumable", "Pieces", 320, 50, 22.0, "Central Store Rack B", "2026-10-18"),
            ("INV-CONS-03", "3-Ply Surgical Face Masks (Box of 50)", "Consumable", "Boxes", 85, 20, 150.0, "Central Store Rack B", "2026-10-12"),
            ("INV-LIN-04", "Standard Hospital Bed Sheet (White Cotton)", "Linen", "Pieces", 160, 40, 350.0, "Linen Room 1st Floor", "2026-10-05"),
            ("INV-SAN-05", "Hospital Grade Disinfectant Surface Cleaner 5L", "Sanitation", "Bottles", 25, 10, 680.0, "Housekeeping Store", "2026-10-20"),
            ("INV-LAB-06", "EDTA K2 Vacuum Blood Collection Tubes 3ml", "Lab Reagent", "Pieces", 800, 200, 8.5, "Lab Store B1", "2026-10-22"),
            ("INV-GAS-07", "Medical Oxygen Cylinder 46.7L (D-Type)", "Medical Gas", "Cylinders", 18, 5, 450.0, "Gas Manifold Room", "2026-10-25"),
        ]
        conn.executemany(
            "INSERT INTO inventory_items (item_code, item_name, category, unit, stock_qty, reorder_level, unit_cost, location, last_restocked) "
            "VALUES (?,?,?,?,?,?,?,?,?)",
            seed_items
        )

    # 19. Seed Blood Donors & Blood Inventory
    donor_count = conn.execute("SELECT COUNT(*) as c FROM blood_donors").fetchone()["c"]
    if donor_count == 0:
        seed_donors = [
            ("Manish Tiwari", "O+", "+91-98765-22001", 28, 72.5, 14.8, "2026-10-14", "Passed", None),
            ("Divya Sundaram", "B+", "+91-98765-22002", 34, 61.0, 13.2, "2026-10-18", "Passed", None),
            ("Rahul Saxena", "A-", "+91-98765-22003", 41, 79.0, 15.1, "2026-10-22", "Passed", None),
        ]
        conn.executemany(
            "INSERT INTO blood_donors (full_name, blood_group, phone, age, weight_kg, hemoglobin, donation_date, screening_status, deferral_reason) "
            "VALUES (?,?,?,?,?,?,?,?,?)",
            seed_donors
        )
        seed_blood_units = [
            (1, "O+", "Packed Red Cells (PRBC)", "BAG-O-8801", "2026-10-14", "2026-11-25", "Refrigerator A (2-6 C)", "Available"),
            (1, "O+", "Fresh Frozen Plasma (FFP)", "BAG-O-8802", "2026-10-14", "2027-10-14", "Deep Freezer -40 C", "Available"),
            (2, "B+", "Platelet Concentrate", "BAG-B-9901", "2026-10-18", "2026-10-23", "Agitator Incubator (22 C)", "Available"),
            (3, "A-", "Packed Red Cells (PRBC)", "BAG-A-7701", "2026-10-22", "2026-12-03", "Refrigerator A (2-6 C)", "Available"),
        ]
        conn.executemany(
            "INSERT INTO blood_inventory (donor_id, blood_group, component_type, bag_number, collection_date, expiry_date, storage_location, status) "
            "VALUES (?,?,?,?,?,?,?,?)",
            seed_blood_units
        )

# 20. Seed Emergency Cases
    er_count = conn.execute("SELECT COUNT(*) as c FROM emergency_cases").fetchone()["c"]
    if er_count == 0:
        doc_row = conn.execute("SELECT doctor_id FROM doctors ORDER BY doctor_id LIMIT 1").fetchone()
        pat_row = conn.execute("SELECT patient_id FROM patients ORDER BY patient_id LIMIT 1").fetchone()
        v_doc_id = doc_row["doctor_id"] if doc_row else None
        v_pat_id = pat_row["patient_id"] if pat_row else None
        seed_er = [
            (v_pat_id, "Amitabh Verma", "Yellow", "Severe acute chest pain radiating to left jaw, sweating", "BP: 165/100, Pulse: 104, SpO2: 92%", "Suspected Acute Coronary Syndrome", v_doc_id, "Ambulance", "2026-10-29 08:30:00", "Transferred to CCW-Bed-02", "Active"),
            (None, "Unknown Male (RTA)", "Red", "Multiple trauma, polytrauma post vehicular accident, head laceration", "BP: 85/50, Pulse: 130, SpO2: 89%", "Severe concussion, compound fracture right femur", v_doc_id, "108 Emergency Ambulance", "2026-10-29 09:15:00", "Trauma Bay 1 Resuscitation", "Active"),
            (v_pat_id, "Vikramaditya Sen", "Green", "Sprained right ankle after slip, mild swelling", "BP: 122/78, Pulse: 72, SpO2: 99%", "Soft tissue sprain, no deformity", v_doc_id, "Walk-in", "2026-10-29 10:00:00", "X-ray ordered, crepe bandage", "Active"),
        ]
        conn.executemany(
            "INSERT INTO emergency_cases (patient_id, patient_name, triage_color, chief_complaint, vitals_summary, trauma_details, attending_doctor_id, arrival_mode, arrival_time, disposition, status) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            seed_er
        )

    # 21. Seed Radiology Orders
    rad_count = conn.execute("SELECT COUNT(*) as c FROM radiology_orders").fetchone()["c"]
    if rad_count == 0:
        doc_row = conn.execute("SELECT doctor_id FROM doctors ORDER BY doctor_id LIMIT 1").fetchone()
        pat_row = conn.execute("SELECT patient_id FROM patients ORDER BY patient_id LIMIT 1").fetchone()
        if doc_row and pat_row:
            v_doc_id = doc_row["doctor_id"]
            v_pat_id = pat_row["patient_id"]
            seed_rad = [
                (v_pat_id, v_doc_id, "X-Ray", "Chest PA View", "Evaluate cardiomegaly and pulmonary congestion", "Urgent", "Verified", v_doc_id, "Bilateral lung fields clear. Mild borderline cardiothoracic ratio prominence (52%). Costophrenic angles normal.", "Borderline cardiomegaly without overt pulmonary edema.", "DICOM-XR-2026-001", "2026-10-29 09:00:00", "2026-10-29 10:15:00"),
                (v_pat_id, v_doc_id, "X-Ray", "Right Ankle AP & Lateral", "Suspected lateral malleolus fracture", "Routine", "Reported", v_doc_id, "No displaced cortical fracture seen. Mild lateral soft tissue swelling.", "Soft tissue sprain right ankle, no radiographic fracture.", "DICOM-XR-2026-002", "2026-10-29 10:10:00", "2026-10-29 11:00:00"),
            ]
            conn.executemany(
                "INSERT INTO radiology_orders (patient_id, doctor_id, modality, body_part, clinical_indication, urgency, status, radiologist_id, findings, impression, dicom_link, ordered_at, reported_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                seed_rad
            )

    # 22. Seed Housekeeping Tasks
    hk_count = conn.execute("SELECT COUNT(*) as c FROM housekeeping_tasks").fetchone()["c"]
    if hk_count == 0:
        r_row = conn.execute("SELECT room_id FROM rooms ORDER BY room_id LIMIT 1").fetchone()
        w_row = conn.execute("SELECT ward_id FROM wards ORDER BY ward_id LIMIT 1").fetchone()
        v_r_id = r_row["room_id"] if r_row else None
        v_w_id = w_row["ward_id"] if w_row else None
        seed_hk = [
            (v_r_id, v_w_id, "Room 101 (General Ward)", "Routine Sanitization", "Routine", "Completed", "Mohan Lal", "Sister Sunita Patel", "2026-10-29 07:00:00", "2026-10-29 07:45:00", "Floors mopped with 1% hypochlorite, dustbins cleared"),
            (v_r_id, v_w_id, "Room 201 (ICU)", "Terminal Clean", "Urgent", "In Progress", "Ramesh Kumar", "Sister Sunita Patel", "2026-10-29 09:30:00", None, "Full terminal sterilization in progress post patient transfer"),
        ]
        conn.executemany(
            "INSERT INTO housekeeping_tasks (room_id, ward_id, area_name, task_type, priority, status, assigned_to, requested_by, requested_at, completed_at, notes) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            seed_hk
        )

    # 23. Seed Biomedical Equipment
    bio_count = conn.execute("SELECT COUNT(*) as c FROM biomedical_equipment").fetchone()["c"]
    if bio_count == 0:
        seed_bio = [
            ("Defibrillator / Multi-parameter Monitor", "Philips HeartStart XL+", "SN-PHIL-DF-901", 10, "ICU Bed 01 Bay", "Operational", "2026-09-15", "2027-03-15", "2027-03-15", "Philips Healthcare Tech Support (+91-1800-419-6789)"),
            ("Mechanical Ventilator (Invasive/NIV)", "Hamilton-C3 High-End", "SN-HAM-VENT-441", 10, "ICU Bed 02 Bay", "Operational", "2026-10-01", "2027-04-01", "2027-04-01", "Hamilton Medical India (+91-98111-23456)"),
            ("12-Lead Digital ECG Machine", "GE Healthcare MAC 2000", "SN-GE-ECG-228", 1, "Cardiology OPD-101", "Operational", "2026-08-20", "2027-02-20", "2027-02-20", "GE Service Hub (+91-1800-102-4363)"),
        ]
        conn.executemany(
            "INSERT INTO biomedical_equipment (equipment_name, model, serial_number, department_id, location, status, last_service_date, next_service_date, calibration_due, vendor_contact) "
            "VALUES (?,?,?,?,?,?,?,?,?,?)",
            seed_bio
        )

    # 24. Seed Diet Orders
    diet_count = conn.execute("SELECT COUNT(*) as c FROM diet_orders").fetchone()["c"]
    if diet_count == 0:
        pat_row = conn.execute("SELECT patient_id FROM patients ORDER BY patient_id LIMIT 1").fetchone()
        adm_row = conn.execute("SELECT admission_id FROM admissions ORDER BY admission_id LIMIT 1").fetchone()
        if pat_row:
            v_pat_id = pat_row["patient_id"]
            v_adm_id = adm_row["admission_id"] if adm_row else None
            seed_diet = [
                (v_pat_id, v_adm_id, "Low Sodium / Cardiac", "Lunch", "Penicillin allergy noted", 1750, "Strict salt restriction < 2g/day. Steamed vegetables and oats roti.", "Prepared", "2026-10-29", 1),
                (v_pat_id, v_adm_id, "Diabetic", "Lunch", "None", 1600, "Low glycemic index, no refined sugar, brown rice and sprouted dal.", "Delivered", "2026-10-29", 1),
            ]
            conn.executemany(
                "INSERT INTO diet_orders (patient_id, admission_id, diet_type, meal_type, allergies, calories_kcal, dietitian_notes, status, delivery_date, dietitian_id) "
                "VALUES (?,?,?,?,?,?,?,?,?,?)",
                seed_diet
            )

    # 25. Seed Ambulance Fleet
    amb_count = conn.execute("SELECT COUNT(*) as c FROM ambulance_trips").fetchone()["c"]
    if amb_count == 0:
        seed_amb = [
            ("DL-1T-4021 (Advanced Life Support)", "Gopal Singh", "Paramedic Manoj Sharma", "Emergency Pickup", "Patient RTA Case", "Ring Road Flyover, Junction 4", "Hospital Emergency Trauma Bay", "Completed", "2026-10-29 08:45:00", "2026-10-29 09:14:00", "Arrived safely, patient handed over to ER resuscitation"),
            ("DL-1T-9912 (Basic Life Support)", "Dharmendra Rai", "Paramedic Anita Roy", "Inter-facility Transfer", "Cardiac Patient Transfer", "District Hospital North", "Hospital Cardiac Care Wing", "En Route", "2026-10-29 10:30:00", None, "En route on Highway 8, vitals monitored"),
        ]
        conn.executemany(
            "INSERT INTO ambulance_trips (vehicle_number, driver_name, paramedic_name, trip_type, patient_name, pickup_location, drop_location, status, dispatch_time, completion_time, notes) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            seed_amb
        )

    # 26. Seed Quality Incidents & CAPA
    inc_count = conn.execute("SELECT COUNT(*) as c FROM quality_incidents").fetchone()["c"]
    if inc_count == 0:
        conn.execute(
            "INSERT INTO quality_incidents (incident_type, department, severity, description, reported_by, reported_at, status) "
            "VALUES ('Medication Error', 'General Medicine', 'Near Miss', 'Doctor flagged near-miss: Look-Alike Sound-Alike (LASA) Ampicillin vs Amoxicillin selected during OPD rush hour, blocked by allergy alert before prescribing.', 'Dr. Neha Gupta', '2026-10-25 14:15:00', 'CAPA Initiated')"
        )
        conn.execute(
            "INSERT INTO capa_actions (incident_id, root_cause, corrective_action, preventive_action, assigned_to, due_date, status, verified_by, completed_at) "
            "VALUES (1, 'Similar drug names selected rapidly without verifying patient allergy history', 'Updated formulary display with Tall-Man lettering (AMOxicillin vs AMPicillin) and allergy class tags', 'Automated allergy & contraindication check enforced during e-prescription', 'Dr. Neha Gupta', '2026-11-05', 'Completed', 'Dr. Ananya Roy (Quality Lead)', '2026-10-28 16:00:00')"
        )


    # 17. Seed Extended Modules Initial Demonstration Data
    # 1. Health Packages
    if conn.execute("SELECT COUNT(*) as c FROM health_packages").fetchone()["c"] == 0:
        pkgs = [
            ("Executive Master Health Checkup", "PKG-EXEC", "Comprehensive screening including ECG, ECHO, USG, Lipid, Liver, Renal, HbA1c", 4999.0, "CBC, LFT, KFT, Lipid Profile, ECG, ECHO, USG Abdomen, Chest X-Ray"),
            ("Comprehensive Cardiac Wellness", "PKG-CARD", "Specialized cardiac profile with TMT, Troponin-I, Lipid Profile & Cardiology consult", 3499.0, "Lipid Profile, ECG, TMT, 2D ECHO, Cardiologist Consultation"),
            ("Senior Citizen Comprehensive Care", "PKG-SNR", "Geriatric profile focusing on bone density, vit D/B12, kidney & vision", 3999.0, "CBC, Vit D3, Vit B12, Dexa Scan, Eye Exam, Renal Function, Physician Consult"),
            ("Women Wellness & Breast Care", "PKG-WMN", "Well-woman package with Pap smear, Mammogram, Thyroid & Pelvic USG", 3299.0, "Pap Smear, Bilateral Mammogram, TSH, Pelvic Ultrasound, Gynecologist Consult")
        ]
        conn.executemany(
            "INSERT INTO health_packages (package_name, code, description, price, tests_included, active, created_at) VALUES (?,?,?,?,?,1,?)",
            [(p[0], p[1], p[2], p[3], p[4], now_str) for p in pkgs]
        )

    # Seed EXAMPLE scheme_package_rules if table exists and is empty
    try:
        if conn.execute("SELECT COUNT(*) AS c FROM scheme_package_rules").fetchone()["c"] == 0:
            hp_rows = conn.execute("SELECT package_id FROM health_packages ORDER BY package_id ASC LIMIT 2").fetchall()
            if hp_rows:
                p1 = hp_rows[0]["package_id"]
                p2 = hp_rows[1]["package_id"] if len(hp_rows) > 1 else p1
                from datetime import date as _d, timedelta as _td
                _t0 = _d.today().isoformat()
                _t1 = (_d.today() + _td(days=365)).isoformat()
                _note = "EXAMPLE RULE: Real terms must come from the scheme or insurer documents."
                conn.execute(
                    "INSERT INTO scheme_package_rules (coverage_type, provider_name, package_id, coverage_mode, coverage_value, annual_limit_count, requires_preauth, valid_from, valid_to, active, note, created_by, created_at) VALUES ('PM-JAY (Ayushman Bharat)', NULL, ?, 'Free', 100.0, 1, 0, ?, ?, 1, ?, 'system_seed', ?)",
                    (p1, _t0, _t1, _note, now_str),
                )
                conn.execute(
                    "INSERT INTO scheme_package_rules (coverage_type, provider_name, package_id, coverage_mode, coverage_value, annual_limit_count, requires_preauth, valid_from, valid_to, active, note, created_by, created_at) VALUES ('Private Insurance', NULL, ?, 'Percent', 30.0, 1, 0, ?, ?, 1, ?, 'system_seed', ?)",
                    (p2, _t0, _t1, _note, now_str),
                )
    except sqlite3.OperationalError:
        pass

    # 2. Medical Records (MRD)
    if conn.execute("SELECT COUNT(*) as c FROM medical_records").fetchone()["c"] == 0:
        mrds = [
            ("UHID-2026-000001", "Rohan Sharma", "I20.9", "Angina pectoris, unspecified", "Shelf-A3-Bay2", "Archived", None, None),
            ("UHID-2026-000002", "Priya Verma", "E11.9", "Type 2 diabetes mellitus without complications", "Shelf-B1-Bay4", "Issued", "Dr. Rajesh Sharma", "2026-10-28"),
            ("UHID-2026-000003", "Ananya Deshmukh", "O80", "Encounter for full-term uncomplicated delivery", "Shelf-C2-Bay1", "Archived", None, None)
        ]
        conn.executemany(
            "INSERT INTO medical_records (uhid, patient_name, icd_code, diagnosis, location_shelf, status, requested_by, issue_date, created_at) VALUES (?,?,?,?,?,?,?,?,?)",
            [(m[0], m[1], m[2], m[3], m[4], m[5], m[6], m[7], now_str) for m in mrds]
        )

    # 3. Mortuary Register
    if conn.execute("SELECT COUNT(*) as c FROM mortuary_register").fetchone()["c"] == 0:
        morts = [
            ("UHID-2026-000009", "Late Harishankar Bose", 78, "Male", "Cardiogenic Shock secondary to Acute MI", "2026-10-27 22:45:00", "Freezer-04", "Amit Bose (Son)", "Aadhaar Card", "2026-10-28 11:30:00", "Released"),
            ("UHID-2026-000010", "Late Kanti Devi", 84, "Female", "Septic Shock / Multi-Organ Failure", "2026-10-29 04:15:00", "Freezer-02", None, None, None, "Admitted")
        ]
        conn.executemany(
            "INSERT INTO mortuary_register (deceased_uhid, patient_name, age, gender, cause_of_death, date_time_of_death, freezer_number, claimant_name, id_proof_type, release_date, status, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            [(m[0], m[1], m[2], m[3], m[4], m[5], m[6], m[7], m[8], m[9], m[10], now_str) for m in morts]
        )

    # 4. CSSD Cycles
    if conn.execute("SELECT COUNT(*) as c FROM cssd_cycles").fetchone()["c"] == 0:
        cssds = [
            ("Major Laparotomy Surgical Set", "SET-LAP-01", "Operation Theatre", "Autoclave-1 (Steam)", "Gravity Steam 134C", 134.0, 30.2, "Passed (Negative)", "Sterile - Released", "Ravi Shankar", "2026-10-29"),
            ("Orthopedic Arthroplasty Tray", "SET-ORTH-04", "Operation Theatre", "Autoclave-2 (Pre-Vac)", "Pre-Vacuum 134C", 134.2, 31.0, "Passed (Negative)", "Sterile - Released", "Ravi Shankar", "2026-10-29"),
            ("Dental Extraction Kit #3", "SET-DENT-03", "Dental", "Autoclave-3 (Benchtop)", "Flash Steam 121C", 121.0, 15.0, "Passed (Negative)", "Sterilizing", "Ravi Shankar", "2026-10-30")
        ]
        conn.executemany(
            "INSERT INTO cssd_cycles (set_name, set_code, department_name, autoclave_id, cycle_type, temp_c, pressure_psi, bio_indicator, status, operator_name, cycle_date, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            [(c[0], c[1], c[2], c[3], c[4], c[5], c[6], c[7], c[8], c[9], c[10], now_str) for c in cssds]
        )

    # 5. Laundry and Linen
    if conn.execute("SELECT COUNT(*) as c FROM laundry_linen").fetchone()["c"] == 0:
        linens = [
            ("ICU - Critical Care", "Bed Sheets (Anti-Microbial)", 45, 12, 40, "In Circulation"),
            ("General Medical Ward", "Patient Gowns", 60, 25, 55, "In Circulation"),
            ("Operation Theatre", "Surgical Drapes & Towels", 80, 18, 75, "In Circulation"),
            ("Pediatrics & NICU", "Baby Wraps & Blankets", 35, 8, 30, "In Circulation")
        ]
        conn.executemany(
            "INSERT INTO laundry_linen (ward_name, linen_type, qty_clean, qty_soiled, qty_dispatched, status, updated_at) VALUES (?,?,?,?,?,?,?)",
            [(l[0], l[1], l[2], l[3], l[4], l[5], now_str) for l in linens]
        )

    # 6. Infection Control Surveillance
    if conn.execute("SELECT COUNT(*) as c FROM infection_control_surveillance").fetchone()["c"] == 0:
        survs = [
            ("UHID-2026-000004", "Vikram Patel", "Catheter-Associated UTI (CAUTI)", "Escherichia coli (ESBL+)", "ICU - Critical Care", "Contact Precaution", "Active Surveillance", "2026-10-26", "Sister Mary Thomas"),
            ("UHID-2026-000005", "Sunil Joshi", "Surgical Site Infection (SSI)", "Staphylococcus aureus (MRSA)", "Ward 3B - Surgery", "Strict Contact Isolation", "Active Surveillance", "2026-10-28", "Sister Mary Thomas")
        ]
        conn.executemany(
            "INSERT INTO infection_control_surveillance (uhid, patient_name, infection_type, organism_isolated, ward_name, isolation_flag, status, onset_date, reported_by, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
            [(s[0], s[1], s[2], s[3], s[4], s[5], s[6], s[7], s[8], now_str) for s in survs]
        )

    # 7. Dialysis Sessions
    if conn.execute("SELECT COUNT(*) as c FROM dialysis_sessions").fetchone()["c"] == 0:
        dialysis = [
            ("UHID-2026-000001", "Rohan Sharma", "HD-Machine-02", "High-Flux Polysulfone 1.8", 68.5, 65.2, 5000, "2026-10-29", "Dr. Priya Nair", "Completed", 1),
            ("UHID-2026-000006", "Ramesh Verma", "HD-Machine-04", "High-Flux Polysulfone 1.6", 72.0, None, 4500, "2026-10-30", "Dr. Priya Nair", "In Progress", None)
        ]
        conn.executemany(
            "INSERT INTO dialysis_sessions (uhid, patient_name, machine_no, dialyzer_type, pre_weight, post_weight, heparin_units, session_date, doctor_name, status, bill_id, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            [(d[0], d[1], d[2], d[3], d[4], d[5], d[6], d[7], d[8], d[9], d[10], now_str) for d in dialysis]
        )

    # 8. Maternity & Nursery
    if conn.execute("SELECT COUNT(*) as c FROM maternity_nursery").fetchone()["c"] == 0:
        mat = [
            ("UHID-2026-000003", "Ananya Deshmukh", "Female", 3.15, "2026-10-28 08:35:00", 8, 9, "Normal Vaginal Delivery", "Dr. Sneha Kulkarni", "Crib-NICU-03", "Delivered")
        ]
        conn.executemany(
            "INSERT INTO maternity_nursery (mother_uhid, mother_name, baby_gender, birth_weight_kg, birth_datetime, apgar_1min, apgar_5min, delivery_type, pediatrician_name, nursery_bed, status, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            [(m[0], m[1], m[2], m[3], m[4], m[5], m[6], m[7], m[8], m[9], m[10], now_str) for m in mat]
        )

    # 9. Physiotherapy Sessions
    if conn.execute("SELECT COUNT(*) as c FROM physiotherapy_sessions").fetchone()["c"] == 0:
        pt = [
            ("UHID-2026-000001", "Rohan Sharma", "Post-Total Knee Arthroplasty (TKA)", "Passive ROM, Quad Strengthening, Gait Training", 4, 10, "Dr. Shalini Menon", "Completed", 1),
            ("UHID-2026-000007", "Kavita Sen", "Cervical Spondylosis with Radiculopathy", "Cervical Traction, Ultrasound Therapy & Postural Correction", 1, 6, "Dr. Shalini Menon", "Scheduled", None)
        ]
        conn.executemany(
            "INSERT INTO physiotherapy_sessions (uhid, patient_name, diagnosis, protocol, session_number, total_sessions, therapist_name, status, bill_id, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
            [(p[0], p[1], p[2], p[3], p[4], p[5], p[6], p[7], p[8], now_str) for p in pt]
        )

    # 10. Vaccination Register
    if conn.execute("SELECT COUNT(*) as c FROM vaccination_register").fetchone()["c"] == 0:
        vacs = [
            ("UHID-2026-000001", "Rohan Sharma", "Hepatitis B (Recombinant)", 2, "VAC-HEP-881", "2027-06-30", "Sister Sunita Patel", "2026-10-25", "2026-11-25", "Administered", 1),
            ("UHID-2026-000003", "Ananya Deshmukh", "BCG & OPV-0", 1, "VAC-BCG-102", "2027-09-15", "Dr. Sneha Kulkarni", "2026-10-28", "2026-12-10", "Administered", None)
        ]
        conn.executemany(
            "INSERT INTO vaccination_register (uhid, patient_name, vaccine_name, dose_number, batch_number, expiry_date, administered_by, administration_date, next_due_date, status, bill_id, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            [(v[0], v[1], v[2], v[3], v[4], v[5], v[6], v[7], v[8], v[9], v[10], now_str) for v in vacs]
        )

    # 11. Referrals Management
    if conn.execute("SELECT COUNT(*) as c FROM referrals").fetchone()["c"] == 0:
        refs = [
            ("UHID-2026-000002", "Priya Verma", "OUTBOUND", "Apex Multi-Specialty Heart Institute", "Dr. Rajesh Sharma", "Cardiothoracic Surgery", "Urgent Coronary Artery Bypass Grafting (CABG) evaluation", "Pending"),
            ("UHID-2026-000008", "Deepak Chopra", "INBOUND", "Community Health Center North", "Dr. R. K. Singhal", "General Medicine", "Uncontrolled Pyrexia of Unknown Origin (PUO) workup", "Accepted")
        ]
        conn.executemany(
            "INSERT INTO referrals (uhid, patient_name, referral_type, partner_hospital, doctor_name, specialty, clinical_reason, status, created_at) VALUES (?,?,?,?,?,?,?,?,?)",
            [(r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[7], now_str) for r in refs]
        )

    # 12. Patient Feedback & Complaints
    if conn.execute("SELECT COUNT(*) as c FROM patient_feedback").fetchone()["c"] == 0:
        fb = [
            ("UHID-2026-000001", "Rohan Sharma", "Cardiology", 5, "Dr. Rajesh Sharma explained the ECG and treatment plan thoroughly. Nursing staff was courteous.", "Care Quality", "Resolved", "Acknowledged in departmental quality review"),
            ("UHID-2026-000002", "Priya Verma", "Billing & Front Desk", 3, "Billing queue was 25 minutes long during afternoon hours.", "Wait Time", "Investigating", "Counter 4 opened during peak hours to distribute load")
        ]
        conn.executemany(
            "INSERT INTO patient_feedback (uhid, patient_name, department, rating, comments, category, status, resolution_notes, created_at) VALUES (?,?,?,?,?,?,?,?,?)",
            [(f[0], f[1], f[2], f[3], f[4], f[5], f[6], f[7], now_str) for f in fb]
        )

    # 13. Telemedicine Appointments
    if conn.execute("SELECT COUNT(*) as c FROM telemedicine_appointments").fetchone()["c"] == 0:
        tele = [
            ("UHID-2026-000001", "Rohan Sharma", 1, "Dr. Rajesh Sharma", "2026-10-31 16:00:00", "https://telemed.apex-hospital.local/room/conf-88219", "Follow-up for post-angina medication titration", "Scheduled"),
            ("UHID-2026-000002", "Priya Verma", 5, "Dr. Amit Mehra", "2026-10-31 17:30:00", "https://telemed.apex-hospital.local/room/conf-88220", "Fasting blood sugar log review", "Scheduled")
        ]
        conn.executemany(
            "INSERT INTO telemedicine_appointments (uhid, patient_name, doctor_id, doctor_name, appointment_datetime, platform_link, chief_complaint, status, created_at) VALUES (?,?,?,?,?,?,?,?,?)",
            [(t[0], t[1], t[2], t[3], t[4], t[5], t[6], t[7], now_str) for t in tele]
        )

    # 14. Security Gate Log
    if conn.execute("SELECT COUNT(*) as c FROM security_gate_log").fetchone()["c"] == 0:
        sec = [
            ("Sunil Mehra (Visitor)", "BADGE-104", "DL-01-AB-1234", "Main Gate 1", "Attendant visit for Inpatient", "UHID-2026-000001", "2026-10-30 18:30:00", None, "Inside"),
            ("Dr. Pooja Chopra (Staff)", "STF-208", "DL-04-XY-9876", "Staff Gate 2", "Physician Duty", None, "2026-10-30 08:45:00", "2026-10-30 17:15:00", "Exited")
        ]
        conn.executemany(
            "INSERT INTO security_gate_log (visitor_name, badge_no, vehicle_no, entry_gate, purpose, patient_uhid, entry_time, exit_time, status, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
            [(s[0], s[1], s[2], s[3], s[4], s[5], s[6], s[7], s[8], now_str) for s in sec]
        )

    # 15. Pharmacy Returns removed from demo seeding (pharmacy dispensing out of scope; table retained for compatibility)

    # 16. Mortality & Morbidity (M&M) Review
    if conn.execute("SELECT COUNT(*) as c FROM morbid_mortality_reviews").fetchone()["c"] == 0:
        mm = [
            ("UHID-2026-000009", "Late Harishankar Bose", "2026-10-27", "Cardiology", "Acute Extensive Anterior Wall MI", "Refractory Ventricular Fibrillation post-PCI", "Advanced 3-vessel disease with 90 min door-to-balloon time compliant with guidelines", "Non-Preventable (Advanced Pathology)", "Dr. Sunita Rao (Medical Supt.)", "Closed")
        ]
        conn.executemany(
            "INSERT INTO morbid_mortality_reviews (uhid, patient_name, death_date, department, primary_diagnosis, complication, root_cause, preventability, committee_chair, status, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            [(m[0], m[1], m[2], m[3], m[4], m[5], m[6], m[7], m[8], m[9], now_str) for m in mm]
        )

    # 17. Facility & Safety Checklist
    if conn.execute("SELECT COUNT(*) as c FROM facility_safety_checklists").fetchone()["c"] == 0:
        safety = [
            ("2026-10-30", "Eng. Vinay Patil", 62.5, 55.0, -0.65, 1, 1, 1, "Compliant", "O2 Bulk tank at 82% capacity; fire alarm annunciator panel fully tested.")
        ]
        conn.executemany(
            "INSERT INTO facility_safety_checklists (inspection_date, inspector_name, o2_manifold_psi, n2o_psi, vacuum_bar, fire_extinguishers_ok, smoke_alarms_ok, emergency_exits_clear, status, remarks, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            [(s[0], s[1], s[2], s[3], s[4], s[5], s[6], s[7], s[8], s[9], now_str) for s in safety]
        )

    seed_master_catalogs(conn)

    # Link demo OPD desk users to opd_desks
    desk_user_map = [("desk_ent", "DESK-ENT"), ("desk_general", "DESK-GEN")]
    for uname, dcode in desk_user_map:
        u = conn.execute("SELECT user_id FROM users WHERE username = ?", (uname,)).fetchone()
        dk = conn.execute("SELECT desk_id FROM opd_desks WHERE desk_code = ?", (dcode,)).fetchone()
        if u and dk:
            conn.execute("INSERT OR IGNORE INTO opd_desk_users (desk_id, user_id) VALUES (?, ?)", (dk["desk_id"], u["user_id"]))

    # In demo mode, auto-seed Apex Central Hospital profile so /setup is skipped
    if config.is_demo_mode():
        prof_exists = conn.execute("SELECT 1 FROM hospital_profile WHERE profile_id = 1").fetchone()
        if not prof_exists:
            conn.execute(
                "INSERT INTO hospital_profile (profile_id, hospital_name, address, phone, registration_no, tagline, logo_data, is_setup_complete, created_at, updated_at) "
                "VALUES (1, 'Apex Central Hospital', 'Sector 18 Health City, New Delhi - 110075', '+91-11-4000-9000', 'REG-DL-HMS-2026-001', 'Clinical Care & Q07 Quality Excellence', '', 1, ?, ?)",
                (now_str, now_str),
            )

    conn.commit()
    conn.close()


def compute_audit_hash(prev_hash, table_name, record_id, db_action, details, user, ts) -> str:
    import hashlib
    payload = f"{prev_hash}|{table_name}|{record_id if record_id is not None else ''}|{db_action}|{details or ''}|{user}|{ts}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def verify_audit_hash_chain(conn=None) -> dict:
    """Verifies the entire append-only SHA-256 hash chain in `audit_log`."""
    own_conn = conn is None
    if own_conn:
        conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT log_id, table_name, record_id, action, details, performed_by, timestamp, prev_hash, row_hash "
            "FROM audit_log ORDER BY log_id ASC"
        ).fetchall()
        expected_prev = "GENESIS"
        for r in rows:
            if (r["prev_hash"] or "") != expected_prev:
                return {
                    "valid": False,
                    "broken_at_log_id": r["log_id"],
                    "reason": "prev_hash mismatch",
                    "total_rows": len(rows),
                }
            expected_hash = compute_audit_hash(
                expected_prev, r["table_name"], r["record_id"], r["action"], r["details"], r["performed_by"], r["timestamp"]
            )
            if (r["row_hash"] or "") != expected_hash:
                return {
                    "valid": False,
                    "broken_at_log_id": r["log_id"],
                    "reason": "row_hash tampered",
                    "total_rows": len(rows),
                }
            expected_prev = expected_hash
        return {"valid": True, "total_rows": len(rows), "head_hash": expected_prev}
    finally:
        if own_conn:
            conn.close()


def log_audit(conn, table_name, record_id, action, details, user="front_desk_user"):
    """Shared helper -- every model module calls this inside the same transaction
    as its INSERT/UPDATE/DELETE and chains cryptographic SHA-256 hashes."""
    db_action = action if action in ('INSERT', 'UPDATE', 'DELETE') else 'INSERT'
    if action not in ('INSERT', 'UPDATE', 'DELETE'):
        details = f"[{action}] {details}"
    ts = datetime.now().isoformat(timespec="seconds")
    try:
        last = conn.execute("SELECT row_hash FROM audit_log ORDER BY log_id DESC LIMIT 1").fetchone()
        prev_hash = (last["row_hash"] or "GENESIS") if last else "GENESIS"
        row_hash = compute_audit_hash(prev_hash, table_name, record_id, db_action, details, user, ts)
        conn.execute(
            "INSERT INTO audit_log (table_name, record_id, action, details, performed_by, timestamp, prev_hash, row_hash) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (table_name, record_id, db_action, details, user, ts, prev_hash, row_hash),
        )
    except sqlite3.OperationalError:
        conn.execute(
            "INSERT INTO audit_log (table_name, record_id, action, details, performed_by, timestamp) "
            "VALUES (?,?,?,?,?,?)",
            (table_name, record_id, db_action, details, user, ts),
        )
    # Dual-persistence to TQM audit evidence CSV
    try:
        from utils.logging_service import log_audit_event
        log_audit_event(
            module=table_name,
            action=action,
            record_id=record_id or "",
            result="SUCCESS",
            description=details,
            user_id=user,
            role="Staff"
        )
    except Exception as e:
        print(f"[AuditSync] CSV write notice: {e}")


def record_room_status_history(conn, room_id: int, from_status, to_status: str, reason: str = "", changed_by: str = "system"):
    """Records a room/bed status transition in room_status_history if the table exists."""
    ts = datetime.now().isoformat(timespec="seconds")
    try:
        conn.execute(
            "INSERT INTO room_status_history (room_id, from_status, to_status, reason, changed_by, changed_at) VALUES (?,?,?,?,?,?)",
            (int(room_id), from_status, to_status, reason or "", changed_by or "system", ts),
        )
    except sqlite3.OperationalError:
        pass


def record_admission_status_history(conn, admission_id: int, from_status, to_status: str, reason: str = "", changed_by: str = "system"):
    """Records an admission status transition in admission_status_history if the table exists."""
    ts = datetime.now().isoformat(timespec="seconds")
    try:
        conn.execute(
            "INSERT INTO admission_status_history (admission_id, from_status, to_status, reason, changed_by, changed_at) VALUES (?,?,?,?,?,?)",
            (int(admission_id), from_status, to_status, reason or "", changed_by or "system", ts),
        )
    except sqlite3.OperationalError:
        pass


def stamp_audit_columns(conn, table_name: str, pk_col: str, pk_val: int, actor: str, is_insert: bool = False):
    """Sets created_by (on insert), updated_by, and updated_at if those columns exist on table_name."""
    ts = datetime.now().isoformat(timespec="seconds")
    who = actor or "system"
    try:
        cols = {r["name"] for r in conn.execute(f"PRAGMA table_info({table_name})").fetchall()}
        sets = []
        params = []
        if is_insert and "created_by" in cols:
            sets.append("created_by = COALESCE(created_by, ?)")
            params.append(who)
        if "updated_by" in cols:
            sets.append("updated_by = ?")
            params.append(who)
        if "updated_at" in cols:
            sets.append("updated_at = ?")
            params.append(ts)
        if sets:
            params.append(pk_val)
            conn.execute(f"UPDATE {table_name} SET {', '.join(sets)} WHERE {pk_col} = ?", tuple(params))
    except sqlite3.OperationalError:
        pass


if __name__ == "__main__":
    init_db()
    print(f"Database initialized at {config.DB_PATH}")


def seed_demo_sample_data():
    """
    Idempotently seeds clearly marked [SYNTHETIC DEMO] clinical transactions
    when transactional tables are empty, supporting `python run.py --web --demo`.
    Never overwrites existing clinical rows.
    """
    from datetime import timedelta
    conn = get_connection()
    now_dt = datetime.now()
    now_str = now_dt.isoformat(timespec="seconds")
    today_str = now_dt.strftime("%Y-%m-%d")

    try:
        # Ensure hospital_profile is populated in demo mode
        prof_exists = conn.execute("SELECT 1 FROM hospital_profile WHERE profile_id = 1").fetchone()
        if not prof_exists:
            conn.execute(
                "INSERT INTO hospital_profile (profile_id, hospital_name, address, phone, registration_no, tagline, logo_data, is_setup_complete, created_at, updated_at) "
                "VALUES (1, 'Apex Central Hospital', 'Sector 18 Health City, New Delhi - 110075', '+91-11-4000-9000', 'REG-DL-HMS-2026-001', 'Clinical Care & Q07 Quality Excellence', '', 1, ?, ?)",
                (now_str, now_str),
            )

        # 1. Patients (only seed if empty)
        pat_count = conn.execute("SELECT COUNT(*) AS c FROM patients").fetchone()["c"]
        if pat_count == 0:
            demo_pats = [
                ("Demo Patient - Aarav Test", "Male", "1988-04-14", "O+", "+91-99000-00001", "[SYNTHETIC DEMO] Ward 1 Lane", "Penicillin", None, now_str, now_str),
                ("Demo Patient - Meera Test", "Female", "1993-08-22", "B+", "+91-99000-00002", "[SYNTHETIC DEMO] Sector 4", "None", None, now_str, now_str),
                ("Demo Patient - Kabir Test", "Male", "1975-12-05", "A+", "+91-99000-00003", "[SYNTHETIC DEMO] Ring Road", "Sulfa Drugs", None, now_str, now_str),
            ]
            for p in demo_pats:
                cur = conn.execute(
                    "INSERT INTO patients (full_name, gender, dob, blood_group, phone, address, allergies, room_id, created_at, updated_at) "
                    "VALUES (?,?,?,?,?,?,?,?,?,?)",
                    p
                )
                nid = cur.lastrowid
                uhid_val = f"{config.UHID_PREFIX}{nid:05d}"
                conn.execute("UPDATE patients SET uhid = ? WHERE patient_id = ?", (uhid_val, nid))

        patients = conn.execute("SELECT patient_id, full_name FROM patients ORDER BY patient_id LIMIT 4").fetchall()
        doctors = conn.execute("SELECT doctor_id, full_name, department FROM doctors ORDER BY doctor_id LIMIT 4").fetchall()
        if not patients or not doctors:
            conn.commit()
            return {"seeded": False, "reason": "No base patients or doctors"}

        p1, p2 = patients[0]["patient_id"], patients[min(1, len(patients) - 1)]["patient_id"]
        p3 = patients[min(2, len(patients) - 1)]["patient_id"]
        d1, d2 = doctors[0]["doctor_id"], doctors[min(1, len(doctors) - 1)]["doctor_id"]

        # 2. Appointments (only seed if empty)
        appt_count = conn.execute("SELECT COUNT(*) AS c FROM appointments").fetchone()["c"]
        if appt_count == 0:
            demo_appts = [
                (p1, d1, today_str, "09:30", "Completed", "[SYNTHETIC DEMO] Routine Cardiology review", now_str),
                (p2, d1, today_str, "10:00", "Checked-in", "[SYNTHETIC DEMO] Follow-up vitals check", now_str),
                (p3, d2, today_str, "10:30", "Scheduled", "[SYNTHETIC DEMO] Initial Ortho consult", now_str),
                (p1, d2, today_str, "11:00", "No-show", "[SYNTHETIC DEMO] Missed morning slot", now_str),
            ]
            for ap in demo_appts:
                try:
                    conn.execute(
                        "INSERT INTO appointments (patient_id, doctor_id, appt_date, appt_time, status, notes, created_at) "
                        "VALUES (?,?,?,?,?,?,?)",
                        ap
                    )
                except sqlite3.IntegrityError:
                    pass

        # 3. Bills (only seed if empty)
        bill_count = conn.execute("SELECT COUNT(*) AS c FROM bills").fetchone()["c"]
        paid_bill_id = None
        unpaid_bill_id = None
        if bill_count == 0:
            cur1 = conn.execute(
                "INSERT INTO bills (patient_id, room_charges, consultation_charges, medicine_charges, total_amount, payment_method, payment_status, created_at) "
                "VALUES (?,?,?,?,?,?,?,?)",
                (p1, 0.0, 800.0, 350.0, 1150.0, "UPI", "Paid", now_str)
            )
            paid_bill_id = cur1.lastrowid
            cur2 = conn.execute(
                "INSERT INTO bills (patient_id, room_charges, consultation_charges, medicine_charges, total_amount, payment_method, payment_status, created_at) "
                "VALUES (?,?,?,?,?,?,?,?)",
                (p2, 1500.0, 600.0, 200.0, 2300.0, "Card", "Pending", now_str)
            )
            unpaid_bill_id = cur2.lastrowid
            tbls_seed = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
            if "payments" in tbls_seed:
                conn.execute(
                    "INSERT INTO payments (bill_id, amount, method, reference, status, paid_at, received_by, created_at) VALUES (?, ?, 'UPI', ?, 'Paid', ?, 'seed', ?)",
                    (paid_bill_id, 1150.0, f"BILL-{paid_bill_id}", now_str, now_str),
                )
            if "bill_items" in tbls_seed:
                for itype, desc, amt in (("Consultation", "Consultation Charges", 800.0), ("Medicine", "Medicine Charges", 350.0)):
                    conn.execute("INSERT INTO bill_items (bill_id, service_id, item_type, description, quantity, unit_price, amount) VALUES (?, NULL, ?, ?, 1, ?, ?)", (paid_bill_id, itype, desc, amt, amt))
                for itype, desc, amt in (("Room", "Room & Bed Charges", 1500.0), ("Consultation", "Consultation Charges", 600.0), ("Medicine", "Medicine Charges", 200.0)):
                    conn.execute("INSERT INTO bill_items (bill_id, service_id, item_type, description, quantity, unit_price, amount) VALUES (?, NULL, ?, ?, 1, ?, ?)", (unpaid_bill_id, itype, desc, amt, amt))
        else:
            b_paid = conn.execute("SELECT bill_id FROM bills WHERE payment_status = 'Paid' LIMIT 1").fetchone()
            b_pend = conn.execute("SELECT bill_id FROM bills WHERE payment_status != 'Paid' LIMIT 1").fetchone()
            paid_bill_id = b_paid["bill_id"] if b_paid else None
            unpaid_bill_id = b_pend["bill_id"] if b_pend else None

        # 3b. Ensure demo portal patient (Rohan Sharma) has one unpaid/pending OPD bill (idempotent)
        rohan_row = conn.execute(
            "SELECT patient_id FROM patients WHERE full_name LIKE 'Rohan Sharma%' ORDER BY patient_id LIMIT 1"
        ).fetchone()
        if rohan_row:
            rohan_pid = rohan_row["patient_id"]
            has_rohan_unpaid = conn.execute(
                "SELECT 1 FROM bills WHERE patient_id = ? AND payment_status != 'Paid' LIMIT 1",
                (rohan_pid,),
            ).fetchone()
            if not has_rohan_unpaid:
                bcols = {r["name"] for r in conn.execute("PRAGMA table_info(bills)").fetchall()}
                cur_r = conn.execute(
                    "INSERT INTO bills (patient_id, room_charges, consultation_charges, medicine_charges, total_amount, payment_method, payment_status, created_at) "
                    "VALUES (?, 0.0, 650.0, 0.0, 650.0, 'UPI', 'Pending', ?)",
                    (rohan_pid, now_str),
                )
                rohan_bid = cur_r.lastrowid
                if "invoice_no" in bcols:
                    conn.execute(
                        "UPDATE bills SET invoice_no = ? WHERE bill_id = ?",
                        (f"INV-2026-{rohan_bid:05d}", rohan_bid),
                    )
                tbls_seed = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
                if "bill_items" in tbls_seed:
                    conn.execute(
                        "INSERT INTO bill_items (bill_id, service_id, item_type, description, quantity, unit_price, amount) "
                        "VALUES (?, NULL, 'Consultation', 'OPD Consultation & Follow-up Fee', 1, 650.0, 650.0)",
                        (rohan_bid,),
                    )

        # 4. OPD Queue entries with realistic timestamps (only seed if empty)
        q_count = conn.execute("SELECT COUNT(*) AS c FROM opd_queue").fetchone()["c"]
        if q_count == 0:
            t_in_1 = (now_dt - timedelta(minutes=35)).isoformat(timespec="seconds")
            t_call_1 = (now_dt - timedelta(minutes=23)).isoformat(timespec="seconds")
            t_end_1 = (now_dt - timedelta(minutes=11)).isoformat(timespec="seconds")

            t_in_2 = (now_dt - timedelta(minutes=18)).isoformat(timespec="seconds")
            t_call_2 = (now_dt - timedelta(minutes=4)).isoformat(timespec="seconds")

            dept_ent = conn.execute("SELECT department_id FROM departments WHERE code = 'ENT' LIMIT 1").fetchone()
            dept_card = conn.execute("SELECT department_id FROM departments WHERE code = 'CARD' LIMIT 1").fetchone()
            did_card = dept_card["department_id"] if dept_card else 1
            did_ent = dept_ent["department_id"] if dept_ent else 1

            queue_rows = [
                (p1, d1, did_card, None, 101, "CARD-001", "Normal", "Completed", t_in_1, t_call_1, t_call_1, t_end_1, t_end_1, today_str),
                (p2, d1, did_card, None, 102, "CARD-002", "Urgent", "In Consultation", t_in_2, t_call_2, t_call_2, None, None, today_str),
                (p3, d2, did_ent, None, 103, "ENT-001", "Normal", "Waiting", now_str, None, None, None, None, today_str),
            ]
            conn.executemany(
                "INSERT INTO opd_queue (patient_id, doctor_id, department_id, appointment_id, token_number, token_display, priority, status, check_in_time, call_time, consult_start_time, consult_end_time, complete_time, queue_date) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                queue_rows
            )

        # 5. Lab Orders with sample_collected_at and verified_at timestamps (only seed if empty)
        lab_count = conn.execute("SELECT COUNT(*) AS c FROM lab_tests").fetchone()["c"]
        if lab_count == 0:
            t_coll = (now_dt - timedelta(minutes=95)).isoformat(timespec="seconds")
            t_ver = (now_dt - timedelta(minutes=15)).isoformat(timespec="seconds")
            lab_rows = [
                (p1, d1, "[SYNTHETIC DEMO] Hemoglobin", "Hematology", 13.8, "g/dL", 12.0, 17.5, 0, "Released", t_coll, "Dr. Pathologist (Demo)", t_ver, paid_bill_id, "[SYNTHETIC DEMO] Routine panel", now_str),
                (p2, d1, "[SYNTHETIC DEMO] Fasting Blood Sugar", "Biochemistry", None, "mg/dL", 70.0, 99.0, 0, "Billing Pending", None, None, None, unpaid_bill_id, "[SYNTHETIC DEMO] Pending payment gate (SR-LAB-05)", now_str),
            ]
            conn.executemany(
                "INSERT INTO lab_tests (patient_id, doctor_id, test_name, category, result_value, unit, ref_min, ref_max, abnormal_flag, status, sample_collected_at, verified_by, verified_at, bill_id, notes, created_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                lab_rows
            )

        # 5b. Demo active Vendor Support session (only in demo seed, time-limited 120m)
        vs_count = conn.execute("SELECT COUNT(*) AS c FROM vendor_support_sessions").fetchone()["c"]
        if vs_count == 0:
            exp_iso = (now_dt + timedelta(minutes=120)).isoformat(timespec="seconds")
            conn.execute(
                "INSERT INTO vendor_support_sessions (granted_by, vendor_username, reason, expires_at, revoked, created_at) "
                "VALUES ('admin', 'vendor_support', '[SYNTHETIC DEMO] Scheduled L3 diagnostics review', ?, 0, ?)",
                (exp_iso, now_str),
            )

        # 5c. Synthetic pool nurses (hidden from demo login cards) + nurse_assignments
        extra_nurses = [
            ("nurse_2", "nurse123", "Nurse", "Nurse Kavita Joshi (Night Pool)", "nurse2@hospital.local"),
            ("nurse_3", "nurse123", "Nurse", "Nurse Ramesh Nair (Day Pool)", "nurse3@hospital.local"),
            ("nurse_4", "nurse123", "Nurse", "Nurse Deepa Menon (Evening Pool)", "nurse4@hospital.local"),
        ]
        nurse_pw = _hash_pw("nurse123")
        for uname, _pw, urole, ufull, uemail in extra_nurses:
            if not conn.execute("SELECT 1 FROM users WHERE username = ?", (uname,)).fetchone():
                conn.execute(
                    "INSERT INTO users (username, password_hash, role, full_name, email, created_at) VALUES (?,?,?,?,?,?)",
                    (uname, nurse_pw, urole, ufull, uemail, now_str),
                )

        nurse_rows = conn.execute(
            "SELECT user_id, username FROM users WHERE username IN ('nurse', 'nurse_2', 'nurse_3', 'nurse_4')"
        ).fetchall()
        nmap = {r["username"]: r["user_id"] for r in nurse_rows}

        def _doc_dept_id(doc_id):
            if not doc_id:
                return None
            row = conn.execute(
                """
                SELECT dp.department_id
                FROM doctors doc
                JOIN departments dp ON LOWER(TRIM(dp.name)) = LOWER(TRIM(doc.department))
                WHERE doc.doctor_id = ?
                LIMIT 1
                """,
                (doc_id,),
            ).fetchone()
            if row:
                return row["department_id"]
            fallback = conn.execute("SELECT department_id FROM departments ORDER BY department_id LIMIT 1").fetchone()
            return fallback["department_id"] if fallback else None

        dept1 = _doc_dept_id(d1)
        dept2 = _doc_dept_id(d2) or dept1
        seed_na = [
            (nmap.get("nurse"), dept1, d1, "Morning"),
            (nmap.get("nurse_2"), dept1, d1, "Night"),
            (nmap.get("nurse_3"), dept2, d2, "Morning"),
            (nmap.get("nurse_4"), dept2, d2, "Evening"),
        ]
        # Ensure nurse_5..nurse_6 exist before assigning 3rd distinct shift nurse per featured doctor
        extra_early_nurses = [
            ("nurse_5", nurse_pw, "Nurse", "Nurse Anjali Verma (Evening Pool)", "nurse5@hospital.local"),
            ("nurse_6", nurse_pw, "Nurse", "Nurse Pooja Singh (Night Pool)", "nurse6@hospital.local"),
        ]
        for uname, upw, urole, ufull, uemail in extra_early_nurses:
            if not conn.execute("SELECT 1 FROM users WHERE username = ?", (uname,)).fetchone():
                conn.execute(
                    "INSERT INTO users (username, password_hash, role, full_name, email, created_at) VALUES (?,?,?,?,?,?)",
                    (uname, upw, urole, ufull, uemail, now_str),
                )
        n5_row = conn.execute("SELECT user_id FROM users WHERE username = 'nurse_5'").fetchone()
        n6_row = conn.execute("SELECT user_id FROM users WHERE username = 'nurse_6'").fetchone()
        if n5_row:
            seed_na.append((n5_row["user_id"], dept1, d1, "Evening"))
        if n6_row:
            seed_na.append((n6_row["user_id"], dept2, d2, "Night"))
        for nid, dep_id, doc_id, sh in seed_na:
            if nid and dep_id and doc_id:
                exists_na = conn.execute(
                    "SELECT 1 FROM nurse_assignments WHERE nurse_user_id = ? AND department_id = ? AND shift = ? AND COALESCE(is_active, 1) = 1 LIMIT 1",
                    (nid, dep_id, sh),
                ).fetchone()
                if not exists_na:
                    conn.execute(
                        "INSERT INTO nurse_assignments (nurse_user_id, department_id, doctor_id, shift, start_date, end_date, is_active, created_by, created_at) "
                        "VALUES (?,?,?,?,?,NULL,1,'system',?)",
                        (nid, dep_id, doc_id, sh, today_str, now_str),
                    )

        # 5d. Demo OT schedules (only seed if empty)
        ot_count = conn.execute("SELECT COUNT(*) AS c FROM ot_schedules").fetchone()["c"]
        if ot_count == 0 and p1 and d1:
            ot_rows = [
                (p1, "[SYNTHETIC DEMO] Coronary Angiography & Stent", d1, "Dr. Ananya Verma", "OT-2 (Cardiac)", f"{today_str}T10:00", f"{today_str}T12:00", 1, 0, "General", "Scheduled", "[SYNTHETIC DEMO] Pre-op checklist verified"),
                (p2 or p1, "[SYNTHETIC DEMO] Diagnostic Laparoscopy", d2 or d1, "Dr. Rohan Kapoor", "OT-1 (General)", f"{today_str}T14:00", f"{today_str}T15:30", 0, 0, "General", "Scheduled", "[SYNTHETIC DEMO] Afternoon surgical slot"),
            ]
            conn.executemany(
                "INSERT INTO ot_schedules (patient_id, procedure_name, surgeon_id, anesthetist_name, ot_room, scheduled_start, scheduled_end, pre_op_checklist_ok, post_op_checklist_ok, anesthesia_type, status, notes) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                ot_rows,
            )

        # 5e. Auto-provision real user accounts + user_departments for all doctors in directory
        doc_pw = _hash_pw("doctor123")
        all_docs = conn.execute("SELECT doctor_id, full_name, department FROM doctors ORDER BY doctor_id").fetchall()
        for doc_row in all_docs:
            ensure_doctor_user_account(
                conn,
                doc_row["doctor_id"],
                doc_row["full_name"],
                doc_row["department"],
                pw_hash=doc_pw,
                username_override="doctor_ortho" if "Preeti Deshmukh" in (doc_row["full_name"] or "") else None,
            )

        # 5f. Expand nurse pool (nurse_5..nurse_12) & assign across departments/shifts + cleaning/mortuary pool
        extra_staff_users = [
            (f"nurse_{i}", nurse_pw, "Nurse", f"Nurse Staff Pool {i} (RN)", f"nurse{i}@hospital.local")
            for i in range(5, 13)
        ] + [
            ("housekeeper_2", _hash_pw("hk123"), "Housekeeping Supervisor", "Raju Verma (OT Cleaning Lead)", "hk2@hospital.local"),
            ("housekeeper_3", _hash_pw("hk123"), "Housekeeping Supervisor", "Meena Devi (Ward Sanitization)", "hk3@hospital.local"),
            ("mortuary_2", _hash_pw("mort123"), "Mortuary Attendant", "Suresh Patil (Night Mortuary)", "mort2@hospital.local"),
        ]
        for uname, upw, urole, ufull, uemail in extra_staff_users:
            if not conn.execute("SELECT 1 FROM users WHERE username = ?", (uname,)).fetchone():
                conn.execute(
                    "INSERT INTO users (username, password_hash, role, full_name, email, created_at) VALUES (?,?,?,?,?,?)",
                    (uname, upw, urole, ufull, uemail, now_str),
                )

        # Ensure multi-department shift coverage for nurses
        pool_nurses = [r["user_id"] for r in conn.execute("SELECT user_id FROM users WHERE role = 'Nurse' ORDER BY user_id").fetchall()]
        active_depts = [r["department_id"] for r in conn.execute("SELECT department_id FROM departments WHERE COALESCE(has_opd, 1) = 1 ORDER BY department_id LIMIT 6").fetchall()]
        if pool_nurses and active_depts:
            shifts = ("Morning", "Evening", "Night")
            idx_n = 0
            for dep_id in active_depts:
                for sh in shifts:
                    nid = pool_nurses[idx_n % len(pool_nurses)]
                    idx_n += 1
                    has_cov = conn.execute(
                        "SELECT 1 FROM nurse_assignments WHERE department_id = ? AND shift = ? AND COALESCE(is_active, 1) = 1 LIMIT 1",
                        (dep_id, sh),
                    ).fetchone()
                    if not has_cov:
                        has_nurse_sh = conn.execute(
                            "SELECT 1 FROM nurse_assignments WHERE nurse_user_id = ? AND shift = ? AND COALESCE(is_active, 1) = 1 LIMIT 1",
                            (nid, sh),
                        ).fetchone()
                        if not has_nurse_sh:
                            conn.execute(
                                "INSERT INTO nurse_assignments (nurse_user_id, department_id, doctor_id, shift, start_date, end_date, is_active, created_by, created_at) "
                                "VALUES (?,?,?,?,?,NULL,1,'system',?)",
                                (nid, dep_id, d1 if dep_id == dept1 else None, sh, today_str, now_str),
                            )

        conn.commit()
        return {"seeded": True}
    finally:
        conn.close()


def ensure_doctor_user_account(conn, doctor_id: int, full_name: str, department: str, raw_pw: str = "doctor123", pw_hash: str = None, username_override: str = None):
    """Ensures a Doctor user account and user_departments mapping exist for the given doctor."""
    base_name = (full_name or "").split("(")[0].strip()
    if not base_name:
        return None
    existing = conn.execute(
        "SELECT user_id FROM users WHERE role IN ('Doctor','Telemedicine Doctor') AND (LOWER(TRIM(full_name)) = LOWER(?) OR LOWER(full_name) LIKE LOWER(?)) LIMIT 1",
        (base_name, f"{base_name} (%"),
    ).fetchone()
    if existing:
        uid = existing["user_id"]
    else:
        slug = "".join(ch for ch in base_name.lower().replace("dr.", "").strip() if ch.isalnum() or ch == " ").strip().replace(" ", "_")
        uname = username_override or f"dr_{slug[:18]}_{doctor_id}"
        if conn.execute("SELECT 1 FROM users WHERE username = ?", (uname,)).fetchone():
            uname = f"dr_{doctor_id}"
        ph = pw_hash or _hash_pw(raw_pw)
        now_iso = datetime.now().isoformat(timespec="seconds")
        cur = conn.execute(
            "INSERT INTO users (username, password_hash, role, full_name, email, created_at) VALUES (?,?,?,?,?,?)",
            (uname, ph, "Doctor", f"{base_name} ({department})", f"{uname}@hospital.local", now_iso),
        )
        uid = cur.lastrowid

    dept_row = conn.execute(
        "SELECT department_id FROM departments WHERE LOWER(TRIM(name)) = LOWER(TRIM(?)) LIMIT 1",
        (department or "",),
    ).fetchone()
    if dept_row:
        if not conn.execute("SELECT 1 FROM user_departments WHERE user_id = ? AND department_id = ?", (uid, dept_row["department_id"])).fetchone():
            conn.execute(
                "INSERT INTO user_departments (user_id, department_id, is_incharge) VALUES (?, ?, 0)",
                (uid, dept_row["department_id"]),
            )
    return uid


def notify_doctor_by_id(conn, doctor_id: int, title: str, message: str, link: str = "#appointments", notif_type: str = "INFO"):
    """Creates an in-app notification for the user account linked to doctor_id."""
    if not doctor_id:
        return
    doc = conn.execute("SELECT full_name FROM doctors WHERE doctor_id = ?", (int(doctor_id),)).fetchone()
    if not doc:
        return
    base_name = (doc["full_name"] or "").split("(")[0].strip()
    u = conn.execute(
        "SELECT user_id, role FROM users WHERE role IN ('Doctor','Telemedicine Doctor') AND (LOWER(TRIM(full_name)) = LOWER(?) OR LOWER(full_name) LIKE LOWER(?)) LIMIT 1",
        (base_name, f"{base_name}%"),
    ).fetchone()
    if not u:
        return
    now_iso = datetime.now().isoformat(timespec="seconds")
    conn.execute(
        "INSERT INTO notifications (user_id, role, title, message, type, is_read, link, created_at) VALUES (?, ?, ?, ?, ?, 0, ?, ?)",
        (u["user_id"], u["role"], title, message, notif_type, link, now_iso),
    )
