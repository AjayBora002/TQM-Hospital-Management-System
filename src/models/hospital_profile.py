"""
hospital_profile.py -- Institutional Profile, First-Run Setup Wizard, and Branding Settings.
Single source of truth for hospital name, address, phone, registration number, and setup gate.
"""
import re
from datetime import datetime
import config
from database.db_manager import get_connection, log_audit, _hash_pw
from database.migrations import apply_migrations, seed_master_catalogs
from utils.exception_handler import ValidationError


def _now():
    return datetime.now().isoformat(timespec="seconds")


SUGGESTED_SETUP_DEPARTMENTS = [
    ("General Medicine", "MED", "Outpatient & General Internal Medicine", "Clinical", 1, 1),
    ("Cardiology", "CARD", "Heart Care, ECG, ECHO & Cardiac Clinics", "Clinical", 1, 1),
    ("Orthopedics", "ORTH", "Bone, Joint & Trauma Surgery", "Clinical", 1, 1),
    ("Pediatrics", "PED", "Child Health & Neonatal Care", "Clinical", 1, 1),
    ("ENT", "ENT", "Ear, Nose & Throat Clinic", "Clinical", 1, 1),
    ("Dermatology", "DERM", "Skin, Hair & Clinical Dermatology", "Clinical", 1, 1),
    ("Gynecology & Obstetrics", "OBG", "Women Health & Maternity Care", "Clinical", 1, 1),
    ("Emergency & Trauma", "EMER", "24x7 Casualty & Trauma Triage", "Clinical", 1, 1),
    ("Laboratory & Diagnostics", "LAB", "Hematology, Biochemistry & Microbiology", "Diagnostic", 0, 0),
    ("Radiology & Imaging", "RAD", "X-Ray, Ultrasound, CT & MRI", "Diagnostic", 0, 0),
    ("Front Desk & Reception", "FDO", "Registration & Patient Assistance", "Administrative", 0, 0),
    ("Billing & Cashier", "BILL", "Outpatient & Inpatient Billing", "Administrative", 0, 0),
]


def get_profile() -> dict:
    """Returns hospital_profile singleton dict with safe fallback metadata when unconfigured."""
    conn = get_connection()
    try:
        try:
            row = conn.execute("SELECT * FROM hospital_profile WHERE profile_id = 1").fetchone()
        except Exception:
            row = None
        if row:
            return dict(row)
        default_name = "Apex Central Hospital" if config.is_demo_mode() else "Hospital Management System"
        return {
            "profile_id": 1,
            "hospital_name": default_name,
            "address": "",
            "phone": "",
            "registration_no": "",
            "tagline": "Clinical Care & Quality Management",
            "logo_data": "",
            "is_setup_complete": 0,
            "created_at": "",
            "updated_at": "",
        }
    finally:
        conn.close()


def needs_setup() -> bool:
    """
    Returns True ONLY when:
      - Not in Demo Mode (`HMS_DEMO_MODE=1`)
      - No completed `hospital_profile` row exists AND no Admin/System Administrator user exists.
    Once setup finishes (or demo/admin seed exists), /setup returns 404.
    """
    if config.is_demo_mode():
        return False

    conn = get_connection()
    try:
        try:
            prof = conn.execute(
                "SELECT is_setup_complete FROM hospital_profile WHERE profile_id = 1"
            ).fetchone()
            if prof and int(prof["is_setup_complete"]) == 1:
                return False
        except Exception:
            pass

        try:
            admin_cnt = conn.execute(
                "SELECT COUNT(*) AS c FROM users WHERE role IN ('Admin', 'System Administrator')"
            ).fetchone()["c"]
            if admin_cnt > 0:
                return False
        except Exception:
            pass

        return True
    finally:
        conn.close()


def validate_strong_password(password: str, confirm_password: str = None):
    if not password or len(password) < 8:
        raise ValidationError("Administrator password must be at least 8 characters long", field="password")
    if not re.search(r"[A-Z]", password):
        raise ValidationError("Password must include at least one uppercase letter", field="password")
    if not re.search(r"[a-z]", password):
        raise ValidationError("Password must include at least one lowercase letter", field="password")
    if not re.search(r"\d", password):
        raise ValidationError("Password must include at least one numeric digit", field="password")
    if confirm_password is not None and password != confirm_password:
        raise ValidationError("Password confirmation does not match", field="confirm_password")


def complete_setup(payload: dict) -> dict:
    """
    Atomically completes the 4-step first-run installation wizard:
      1) Hospital profile
      2) Selected active departments
      3) First System Administrator (`Admin`) user with strong password
      4) Master catalog defaults & audit log
    """
    if not needs_setup():
        raise ValidationError("Initial hospital setup is already completed", field="setup")

    hospital_name = (payload.get("hospital_name") or "").strip()
    address = (payload.get("address") or "").strip()
    phone = (payload.get("phone") or "").strip()
    registration_no = (payload.get("registration_no") or "").strip()
    tagline = (payload.get("tagline") or "Clinical Care & Data Quality").strip()
    logo_data = (payload.get("logo_data") or "").strip()

    if len(hospital_name) < 3:
        raise ValidationError("Hospital name is required (at least 3 characters)", field="hospital_name")
    if len(address) < 5:
        raise ValidationError("Hospital address is required", field="address")
    digits = re.sub(r"\D", "", phone)
    if len(digits) < 7 or len(digits) > 15:
        raise ValidationError("Valid facility phone number (7-15 digits) is required", field="phone")
    if len(registration_no) < 3:
        raise ValidationError("Hospital registration number is required", field="registration_no")

    selected_depts = payload.get("departments") or []
    if not isinstance(selected_depts, list) or len(selected_depts) == 0:
        raise ValidationError("Select at least one active department", field="departments")

    admin_username = (payload.get("admin_username") or "").strip()
    admin_full_name = (payload.get("admin_full_name") or "").strip()
    admin_email = (payload.get("admin_email") or "").strip()
    admin_password = payload.get("admin_password") or ""
    admin_confirm = payload.get("admin_confirm_password") or ""

    if not re.match(r"^[a-zA-Z0-9_.-]{3,32}$", admin_username):
        raise ValidationError("Admin username must be 3-32 alphanumeric characters", field="admin_username")
    if len(admin_full_name) < 2:
        raise ValidationError("Administrator full name is required", field="admin_full_name")
    validate_strong_password(admin_password, admin_confirm)

    now_ts = _now()
    conn = get_connection()
    try:
        apply_migrations(conn)
        conn.execute("""
            INSERT OR REPLACE INTO hospital_profile (
                profile_id, hospital_name, address, phone, registration_no,
                tagline, logo_data, is_setup_complete, created_at, updated_at
            ) VALUES (1, ?, ?, ?, ?, ?, ?, 1, ?, ?)
        """, (hospital_name, address, phone, registration_no, tagline, logo_data, now_ts, now_ts))

        suggested_map = {s[0].lower(): s for s in SUGGESTED_SETUP_DEPARTMENTS}
        for idx, item in enumerate(selected_depts, start=1):
            if isinstance(item, dict):
                d_name = (item.get("name") or "").strip()
                d_code = (item.get("code") or "").strip().upper()
                d_type = item.get("type") or "Clinical"
                has_opd = int(item.get("has_opd", 1 if d_type == "Clinical" else 0))
                has_ipd = int(item.get("has_ipd", 1 if d_type == "Clinical" else 0))
            else:
                d_name = str(item).strip()
                meta = suggested_map.get(d_name.lower())
                d_code = meta[1] if meta else re.sub(r"[^A-Z0-9]", "", d_name.upper())[:6] or f"DEP{idx}"
                d_type = meta[3] if meta else "Clinical"
                has_opd = meta[4] if meta else 1
                has_ipd = meta[5] if meta else 0

            if not d_name:
                continue
            exists = conn.execute("SELECT department_id FROM departments WHERE LOWER(name) = LOWER(?) OR UPPER(code) = UPPER(?)", (d_name, d_code)).fetchone()
            if not exists:
                conn.execute(
                    "INSERT INTO departments (name, code, description, head_of_dept, location, phone, type, has_opd, has_ipd, active, created_at) "
                    "VALUES (?, ?, ?, '', 'Main Block', ?, ?, ?, ?, 1, ?)",
                    (d_name, d_code, f"{d_name} Department", phone, d_type, has_opd, has_ipd, now_ts),
                )

        pw_hash = _hash_pw(admin_password)
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO users (username, password_hash, role, full_name, email, created_at, is_active) VALUES (?, ?, 'System Administrator', ?, ?, ?, 1)",
            (admin_username, pw_hash, admin_full_name, admin_email or None, now_ts),
        )
        admin_user_id = cur.lastrowid

        seed_master_catalogs(conn)

        log_audit(
            conn,
            "hospital_profile",
            1,
            "INSERT",
            f"Completed first-run setup for '{hospital_name}' (Reg: {registration_no}) with Admin '{admin_username}'",
            admin_username,
        )
        conn.commit()
        return {
            "profile": get_profile(),
            "admin_user_id": admin_user_id,
            "admin_username": admin_username,
            "departments_count": len(selected_depts),
        }
    finally:
        conn.close()


def update_profile(payload: dict, performed_by: str = "admin") -> dict:
    hospital_name = (payload.get("hospital_name") or "").strip()
    address = (payload.get("address") or "").strip()
    phone = (payload.get("phone") or "").strip()
    registration_no = (payload.get("registration_no") or "").strip()
    tagline = (payload.get("tagline") or "").strip()
    logo_data = (payload.get("logo_data") or "").strip()

    if len(hospital_name) < 3:
        raise ValidationError("Hospital name must be at least 3 characters", field="hospital_name")
    if phone:
        digits = re.sub(r"\D", "", phone)
        if len(digits) < 7 or len(digits) > 15:
            raise ValidationError("Hospital phone must contain 7-15 digits", field="phone")

    now_ts = _now()
    conn = get_connection()
    try:
        existing = conn.execute("SELECT created_at FROM hospital_profile WHERE profile_id = 1").fetchone()
        created_at = existing["created_at"] if existing else now_ts
        conn.execute("""
            INSERT OR REPLACE INTO hospital_profile (
                profile_id, hospital_name, address, phone, registration_no,
                tagline, logo_data, is_setup_complete, created_at, updated_at
            ) VALUES (1, ?, ?, ?, ?, ?, ?, 1, ?, ?)
        """, (hospital_name, address, phone, registration_no, tagline, logo_data, created_at, now_ts))
        log_audit(conn, "hospital_profile", 1, "UPDATE", f"Updated hospital profile '{hospital_name}'", performed_by)
        conn.commit()
        return get_profile()
    finally:
        conn.close()
