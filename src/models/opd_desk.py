"""
opd_desk.py -- Department-Level OPD Desk Token Engine & Scoping Architecture.

Implements real hospital OPD desk workflows:
- Scoped to department(s) via user_departments(user_id, department_id)
- Department-level daily sequential tokens: <DEPT_CODE>-NNN (e.g. ENT-001, EYE-007)
- Duplicate prevention for same appointment per day (unique constraint + transaction)
- Priority handling (Normal, Urgent, Emergency), skip, recall, no-show
- Check-in, call, consult-start, and consult-end timestamp KPI tracking
- Privacy-compliant public display data (strictly NO patient names)
"""
from datetime import datetime
from database.db_manager import get_connection, log_audit
from utils.exception_handler import ValidationError


def _today_str():
    return datetime.now().strftime("%Y-%m-%d")


def _now_str():
    return datetime.now().isoformat(timespec="seconds")


def resolve_department(dept_identifier):
    """Resolves department by code (case-insensitive) or integer ID."""
    conn = get_connection()
    try:
        if isinstance(dept_identifier, int) or (isinstance(dept_identifier, str) and dept_identifier.isdigit()):
            row = conn.execute("SELECT * FROM departments WHERE department_id = ?", (int(dept_identifier),)).fetchone()
        else:
            code = str(dept_identifier).strip().upper()
            # Alias support: EYE -> OPHT, DERMA -> DERM, ORTHO -> ORTH
            aliases = {
                "EYE": "OPHT",
                "DERMA": "DERM",
                "ORTHO": "ORTH"
            }
            target_code = aliases.get(code, code)
            row = conn.execute("SELECT * FROM departments WHERE UPPER(code) = ? OR UPPER(name) LIKE ?", (target_code, f"%{target_code}%")).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def get_user_assigned_departments(user_id: int):
    """
    Returns list of department dicts assigned to the given user via:
    1) user_departments direct assignments
    2) opd_desk_users -> opd_desk_departments explicit desk mappings
    3) If the user is assigned to a General OPD fallback desk (is_general_fallback=1),
       all active OPD departments not exclusively served by a non-fallback desk.
    """
    conn = get_connection()
    try:
        by_id = {}
        rows = conn.execute("""
            SELECT d.department_id, d.name, d.code, d.location
            FROM user_departments ud
            JOIN departments d ON d.department_id = ud.department_id
            WHERE ud.user_id = ?
            ORDER BY d.name
        """, (user_id,)).fetchall()
        for r in rows:
            by_id[r["department_id"]] = dict(r)

        try:
            desk_rows = conn.execute("""
                SELECT d.department_id, d.name, d.code, d.location
                FROM opd_desk_users odu
                JOIN opd_desks od ON od.desk_id = odu.desk_id AND od.is_active = 1
                JOIN opd_desk_departments odd ON odd.desk_id = od.desk_id
                JOIN departments d ON d.department_id = odd.department_id
                WHERE odu.user_id = ?
            """, (user_id,)).fetchall()
            for r in desk_rows:
                by_id[r["department_id"]] = dict(r)

            has_fallback = conn.execute("""
                SELECT 1
                FROM opd_desk_users odu
                JOIN opd_desks od ON od.desk_id = odu.desk_id
                WHERE odu.user_id = ? AND od.is_active = 1 AND od.is_general_fallback = 1
                LIMIT 1
            """, (user_id,)).fetchone()
            if has_fallback:
                fb_rows = conn.execute("""
                    SELECT d.department_id, d.name, d.code, d.location
                    FROM departments d
                    WHERE d.active = 1 AND d.has_opd = 1
                      AND d.department_id NOT IN (
                          SELECT odd.department_id
                          FROM opd_desk_departments odd
                          JOIN opd_desks od ON od.desk_id = odd.desk_id
                          WHERE od.is_active = 1 AND od.is_general_fallback = 0
                      )
                    ORDER BY d.name
                """).fetchall()
                for r in fb_rows:
                    by_id[r["department_id"]] = dict(r)
        except Exception:
            pass

        return sorted(by_id.values(), key=lambda x: x["name"])
    finally:
        conn.close()


def _get_user_primary_departments(user_id: int) -> list:
    """Returns only explicitly assigned primary departments (user_departments + opd_desk_departments, excluding fallback)."""
    if not user_id:
        return []
    conn = get_connection()
    try:
        by_id = {}
        for r in conn.execute("""
            SELECT d.department_id, d.name, d.code, d.location
            FROM user_departments ud
            JOIN departments d ON d.department_id = ud.department_id
            WHERE ud.user_id = ?
        """, (int(user_id),)).fetchall():
            by_id[r["department_id"]] = dict(r)
        try:
            for r in conn.execute("""
                SELECT d.department_id, d.name, d.code, d.location
                FROM opd_desk_users odu
                JOIN opd_desks od ON od.desk_id = odu.desk_id AND od.is_active = 1
                JOIN opd_desk_departments odd ON odd.desk_id = od.desk_id
                JOIN departments d ON d.department_id = odd.department_id
                WHERE odu.user_id = ?
            """, (int(user_id),)).fetchall():
                by_id[r["department_id"]] = dict(r)
        except Exception:
            pass
        return list(by_id.values())
    finally:
        conn.close()


def get_user_department_names(user_id: int) -> set:
    """Returns lowercase primary department names covered by the given user/desk attendant."""
    return {
        (d.get("name") or "").strip().lower()
        for d in _get_user_primary_departments(user_id)
        if d.get("name")
    }


def get_user_department_ids(user_id: int) -> set:
    """Returns primary department_id integers covered by the given user/desk attendant."""
    return {
        int(d["department_id"])
        for d in _get_user_primary_departments(user_id)
        if d.get("department_id") is not None
    }


def get_user_assigned_wards(user_id: int):
    """Returns list of ward dicts assigned to the given user."""
    conn = get_connection()
    try:
        rows = conn.execute("""
            SELECT w.ward_id, w.name, w.ward_type, w.floor_number
            FROM user_wards uw
            JOIN wards w ON w.ward_id = uw.ward_id
            WHERE uw.user_id = ?
            ORDER BY w.name
        """, (user_id,)).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def verify_user_department_access(user_id: int, role: str, department_id: int):
    """
    Enforces department scoping:
    - Admin & Hospital Manager have hospital-wide access.
    - OPD Desk Attendants and Doctors can ONLY access departments mapped in user_departments.
    Returns True if allowed, False otherwise.
    """
    if role in ("System Administrator", "Admin", "Hospital Manager", "Demo Evaluator"):
        return True
    if not user_id:
        return False

    assigned = get_user_assigned_departments(user_id)
    assigned_ids = [d["department_id"] for d in assigned]
    return department_id in assigned_ids


def search_appointment_for_checkin(query_str: str, department_id: int = None):
    """
    Finds scheduled appointments for today matching UHID, patient name, phone, or appointment ID.
    Optionally filters by department_id.
    """
    today = _today_str()
    conn = get_connection()
    try:
        sql = """
            SELECT a.appointment_id, a.appt_date, a.appt_time, a.status as appt_status,
                   p.patient_id, p.full_name as patient_name, p.gender, p.blood_group, p.phone, p.allergies,
                   d.doctor_id, d.full_name as doctor_name, d.department as doctor_dept,
                   dep.department_id, dep.code as dept_code, dep.name as dept_name,
                   q.queue_id, q.token_display, q.status as queue_status
            FROM appointments a
            JOIN patients p ON p.patient_id = a.patient_id
            JOIN doctors d ON d.doctor_id = a.doctor_id
            LEFT JOIN departments dep ON (dep.name = d.department OR dep.code = d.department)
            LEFT JOIN opd_queue q ON (q.appointment_id = a.appointment_id AND q.queue_date = ?)
            WHERE a.appt_date = ?
        """
        params = [today, today]

        q = str(query_str).strip()
        if q:
            sql += " AND (p.phone LIKE ? OR p.full_name LIKE ? OR CAST(a.appointment_id AS TEXT) = ? OR CAST(p.patient_id AS TEXT) = ?)"
            params.extend([f"%{q}%", f"%{q}%", q, q])

        if department_id:
            sql += " AND dep.department_id = ?"
            params.append(department_id)

        sql += " ORDER BY a.appt_time ASC"
        rows = conn.execute(sql, tuple(params)).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def checkin_patient_and_issue_token(
    appointment_id: int,
    priority: str = "Normal",
    performed_by: str = "desk_attendant",
    user_id: int = None,
    user_role: str = "OPD Desk Attendant"
):
    """
    Checks in patient at the department desk and issues sequential department token (<DEPT>-NNN).
    Enforces server-side scoping and prevents duplicate tokens for the same appointment.
    """
    today = _today_str()
    now_ts = _now_str()

    conn = get_connection()
    try:
        # 1. Fetch appointment details
        appt_row = conn.execute("""
            SELECT a.appointment_id, a.patient_id, a.doctor_id, a.appt_date, a.status,
                   p.full_name as patient_name, d.full_name as doctor_name, d.department as doctor_dept,
                   dep.department_id, dep.code as dept_code, dep.name as dept_name
            FROM appointments a
            JOIN patients p ON p.patient_id = a.patient_id
            JOIN doctors d ON d.doctor_id = a.doctor_id
            LEFT JOIN departments dep ON (dep.name = d.department OR dep.code = d.department)
            WHERE a.appointment_id = ?
        """, (appointment_id,)).fetchone()

        if not appt_row:
            raise ValidationError(f"Appointment #{appointment_id} does not exist", field="appointment_id")

        dept_id = appt_row["department_id"]
        dept_code = appt_row["dept_code"] or "OPD"

        # If department was not resolved by name match, try resolving department
        if not dept_id:
            dept_obj = resolve_department(appt_row["doctor_dept"])
            if dept_obj:
                dept_id = dept_obj["department_id"]
                dept_code = dept_obj["code"]

        # 2. Server-Side Scoping Rule Check
        if user_id and user_role == "OPD Desk Attendant":
            if not verify_user_department_access(user_id, user_role, dept_id):
                # Log unauthorized attempt for forensic auditing
                log_audit(
                    conn=conn,
                    table_name="opd_queue",
                    record_id=appointment_id,
                    action="FORBIDDEN_ACCESS",
                    details=f"Desk attendant '{performed_by}' unauthorized for department #{dept_id} ({dept_code})",
                    user=performed_by
                )
                conn.commit()
                raise PermissionError(f"Access Denied: OPD Desk Attendant is not assigned to department {dept_code}")

        # 3. Duplicate Prevention Check (Unique constraint + transaction guard)
        existing = conn.execute(
            "SELECT queue_id, token_display, token_number, status FROM opd_queue WHERE appointment_id = ? AND queue_date = ?",
            (appointment_id, today)
        ).fetchone()

        if existing:
            return {
                "queue_id": existing["queue_id"],
                "token_display": existing["token_display"],
                "token_number": existing["token_number"],
                "status": existing["status"],
                "already_queued": True,
                "message": f"Patient already checked in with Token #{existing['token_display']}"
            }

        # 4. Generate next sequential token number for this department today
        max_row = conn.execute(
            "SELECT MAX(token_number) as max_tok FROM opd_queue WHERE department_id = ? AND queue_date = ?",
            (dept_id, today)
        ).fetchone()
        next_token_num = (max_row["max_tok"] or 0) + 1

        token_display = f"{dept_code}-{next_token_num:03d}"

        # 5. Insert new queue record
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO opd_queue (
                appointment_id, patient_id, doctor_id, department_id,
                token_number, token_display, queue_date, status,
                check_in_time, priority
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 'Waiting', ?, ?)
        """, (
            appointment_id, appt_row["patient_id"], appt_row["doctor_id"], dept_id,
            next_token_num, token_display, today, now_ts, priority
        ))
        new_queue_id = cur.lastrowid

        # Update appointment status to Checked-in
        cur.execute("UPDATE appointments SET status = 'Checked-in' WHERE appointment_id = ?", (appointment_id,))

        log_audit(
            conn=conn,
            table_name="opd_queue",
            record_id=new_queue_id,
            action="INSERT",
            details=f"Issued token {token_display} for patient '{appt_row['patient_name']}' in {dept_code}",
            user=performed_by
        )
        conn.commit()

        prof = conn.execute("SELECT room_number FROM doctor_profiles WHERE doctor_id = ? LIMIT 1", (appt_row["doctor_id"],)).fetchone()
        dept_meta = conn.execute("SELECT name, location FROM departments WHERE department_id = ? LIMIT 1", (dept_id,)).fetchone()
        pat_meta = conn.execute("SELECT uhid FROM patients WHERE patient_id = ? LIMIT 1", (appt_row["patient_id"],)).fetchone()

        return {
            "queue_id": new_queue_id,
            "token_display": token_display,
            "token_number": next_token_num,
            "department_code": dept_code,
            "dept_name": (dept_meta["name"] if dept_meta else appt_row["doctor_dept"]),
            "dept_location": (dept_meta["location"] if dept_meta else "OPD"),
            "opd_room": (prof["room_number"] if prof and prof["room_number"] else None),
            "patient_name": appt_row["patient_name"],
            "uhid": (pat_meta["uhid"] if pat_meta and pat_meta["uhid"] else f"UHID-2026-{int(appt_row['patient_id']):04d}"),
            "doctor_name": appt_row["doctor_name"],
            "check_in_time": now_ts,
            "priority": priority,
            "status": "Waiting",
            "already_queued": False
        }
    finally:
        conn.close()


def get_department_queue(
    department_id: int,
    date_str: str = None,
    user_id: int = None,
    user_role: str = None
):
    """
    Returns the active patient queue for a given department.
    Enforces server-side scoping for OPD Desk Attendants and Doctors.
    """
    if not date_str:
        date_str = _today_str()

    # Scoping check
    if user_id and user_role in ("OPD Desk Attendant", "Doctor"):
        if not verify_user_department_access(user_id, user_role, department_id):
            conn = get_connection()
            try:
                log_audit(
                    conn=conn,
                    table_name="opd_queue",
                    record_id=department_id,
                    action="FORBIDDEN_ACCESS",
                    details=f"Role '{user_role}' (User #{user_id}) attempted unauthorized view on department #{department_id}",
                    user=str(user_id)
                )
                conn.commit()
            finally:
                conn.close()
            raise PermissionError(f"Access Denied: Not authorized for department #{department_id}")

    conn = get_connection()
    try:
        sql = """
            SELECT q.queue_id, q.appointment_id, q.token_number, q.token_display, q.queue_date,
                   q.status, q.check_in_time, q.call_time, q.consult_start_time, q.consult_end_time,
                   q.priority,
                   p.patient_id, p.full_name as patient_name, p.gender, p.blood_group, p.phone, p.allergies,
                   d.doctor_id, d.full_name as doctor_name,
                   dep.department_id, dep.code as dept_code, dep.name as dept_name, dep.location as dept_location,
                   dp.room_number as opd_room
            FROM opd_queue q
            JOIN patients p ON p.patient_id = q.patient_id
            JOIN doctors d ON d.doctor_id = q.doctor_id
            LEFT JOIN departments dep ON dep.department_id = q.department_id
            LEFT JOIN doctor_profiles dp ON dp.doctor_id = d.doctor_id
            WHERE q.queue_date = ? AND q.department_id = ?
            ORDER BY
                CASE
                    WHEN q.status = 'Called' THEN 0
                    WHEN q.status = 'In Consultation' THEN 1
                    WHEN q.status = 'Waiting' AND q.priority = 'Emergency' THEN 2
                    WHEN q.status = 'Waiting' AND q.priority = 'Urgent' THEN 3
                    WHEN q.status = 'Waiting' THEN 4
                    WHEN q.status = 'Skipped' THEN 5
                    WHEN q.status = 'No-Show' THEN 6
                    ELSE 7
                END,
                q.token_number ASC
        """
        rows = conn.execute(sql, (date_str, department_id)).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def call_next_patient(department_id: int, performed_by: str = "attendant", user_id: int = None, user_role: str = None):
    """
    Attendant clicks 'Call Next':
    Finds the highest priority waiting token, sets status to 'Called' with call_time timestamp.
    Directly updates the public display board.
    """
    if user_id and user_role == "OPD Desk Attendant":
        if not verify_user_department_access(user_id, user_role, department_id):
            raise PermissionError(f"Not authorized for department #{department_id}")

    today = _today_str()
    now_ts = _now_str()

    conn = get_connection()
    try:
        # Find next waiting patient (Emergency -> Urgent -> Normal)
        next_tok = conn.execute("""
            SELECT queue_id, token_display, token_number
            FROM opd_queue
            WHERE department_id = ? AND queue_date = ? AND status = 'Waiting'
            ORDER BY
                CASE WHEN priority = 'Emergency' THEN 0 WHEN priority = 'Urgent' THEN 1 ELSE 2 END,
                token_number ASC
            LIMIT 1
        """, (department_id, today)).fetchone()

        if not next_tok:
            return None

        qid = next_tok["queue_id"]
        conn.execute("""
            UPDATE opd_queue
            SET status = 'Called', call_time = ?
            WHERE queue_id = ?
        """, (now_ts, qid))

        log_audit(
            conn=conn,
            table_name="opd_queue",
            record_id=qid,
            action="UPDATE",
            details=f"Called token {next_tok['token_display']} in department #{department_id}",
            user=performed_by
        )
        conn.commit()
        return dict(next_tok)
    finally:
        conn.close()


def update_queue_status(queue_id: int, new_status: str, performed_by: str = "staff"):
    """
    Updates token queue status: 'In Consultation', 'Completed', 'Skipped', 'Recalled', 'No-Show'.
    Captures timestamps for waiting time KPI analysis.
    """
    allowed_statuses = ["Waiting", "Called", "In Consultation", "Completed", "Skipped", "Recalled", "No-Show"]
    if new_status not in allowed_statuses:
        raise ValidationError(f"Invalid status '{new_status}'", field="status")

    now_ts = _now_str()
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM opd_queue WHERE queue_id = ?", (queue_id,)).fetchone()
        if not row:
            raise ValidationError(f"Queue record #{queue_id} not found", field="queue_id")

        if new_status == "In Consultation":
            conn.execute("UPDATE opd_queue SET status = ?, consult_start_time = ? WHERE queue_id = ?", (new_status, now_ts, queue_id))
        elif new_status == "Completed":
            conn.execute("UPDATE opd_queue SET status = ?, consult_end_time = ?, complete_time = ? WHERE queue_id = ?", (new_status, now_ts, now_ts, queue_id))
        elif new_status == "Recalled":
            conn.execute("UPDATE opd_queue SET status = 'Called', call_time = ? WHERE queue_id = ?", (now_ts, queue_id))
        else:
            conn.execute("UPDATE opd_queue SET status = ? WHERE queue_id = ?", (new_status, queue_id))

        log_audit(
            conn=conn,
            table_name="opd_queue",
            record_id=queue_id,
            action="UPDATE",
            details=f"Queue token #{row['token_display']} status changed to '{new_status}'",
            user=performed_by
        )
        conn.commit()
        return True
    finally:
        conn.close()


def get_public_display_data(dept_code: str):
    """
    Returns public digital waiting board data for /display/<dept_code>.
    PRIVACY GUARANTEE: Returns ONLY token displays and doctor names. NO patient names or PII.
    """
    dept = resolve_department(dept_code)
    if not dept:
        return None

    today = _today_str()
    dept_id = dept["department_id"]

    conn = get_connection()
    try:
        # Currently serving (Called or In Consultation)
        now_serving_row = conn.execute("""
            SELECT q.token_display, q.status, d.full_name as doctor_name, dp.room_number
            FROM opd_queue q
            JOIN doctors d ON d.doctor_id = q.doctor_id
            LEFT JOIN doctor_profiles dp ON dp.doctor_id = d.doctor_id
            WHERE q.department_id = ? AND q.queue_date = ? AND q.status IN ('Called', 'In Consultation')
            ORDER BY q.call_time DESC, q.queue_id DESC
            LIMIT 1
        """, (dept_id, today)).fetchone()

        now_serving = dict(now_serving_row) if now_serving_row else None

        # Next 5 tokens waiting in line
        upcoming_rows = conn.execute("""
            SELECT q.token_display, q.priority
            FROM opd_queue q
            WHERE q.department_id = ? AND q.queue_date = ? AND q.status = 'Waiting'
            ORDER BY
                CASE WHEN q.priority = 'Emergency' THEN 0 WHEN q.priority = 'Urgent' THEN 1 ELSE 2 END,
                q.token_number ASC
            LIMIT 5
        """, (dept_id, today)).fetchall()

        upcoming = [dict(r) for r in upcoming_rows]

        return {
            "department_name": dept["name"],
            "department_code": dept["code"],
            "location": dept.get("location", "Main OPD"),
            "now_serving": now_serving,
            "upcoming_tokens": upcoming,
            "timestamp": datetime.now().strftime("%H:%M:%S"),
            "date": datetime.now().strftime("%A, %d %B %Y")
        }
    finally:
        conn.close()

