"""
nursing_api.py -- REST API Blueprint for Nursing Station, Inpatient Ward Care, and MAR with RBAC.
"""
from flask import Blueprint, request, jsonify, session
from models import nursing as nursing_model
from database.db_manager import get_connection, log_audit
from auth.permissions import require_permission, require_any_permission, require_any_permission
from datetime import datetime

nursing_bp = Blueprint("nursing_api", __name__)


@nursing_bp.route("/nursing/roster", methods=["GET"])
@require_any_permission("inpatient.bed.view", "inpatient.admission.view", "ot.view")
def get_nursing_roster():
    ward_id = request.args.get("ward_id")
    dept = request.args.get("department")
    roster = nursing_model.list_nurses(
        department=dept,
        ward_id=int(ward_id) if ward_id else None
    )
    return jsonify(roster), 200


@nursing_bp.route("/nursing/inpatients", methods=["GET"])
@require_any_permission("inpatient.bed.view", "inpatient.admission.view", "ot.view")
def get_ward_patients():
    ward_id = request.args.get("ward_id")
    patients = nursing_model.get_ward_inpatients(
        ward_id=int(ward_id) if ward_id else None
    )
    return jsonify(patients), 200


@nursing_bp.route("/nursing/mar", methods=["GET"])
@require_any_permission("inpatient.bed.view", "inpatient.admission.view", "ot.view")
def get_patient_mar():
    patient_id = request.args.get("patient_id")
    conn = get_connection()
    try:
        query = "SELECT * FROM nursing_mar WHERE 1=1"
        params = []
        if patient_id:
            query += " AND patient_id = ?"
            params.append(patient_id)
        query += " ORDER BY mar_id DESC"
        rows = conn.execute(query, params).fetchall()
        return jsonify([dict(r) for r in rows]), 200
    finally:
        conn.close()


def _check_prn_guards(conn, patient_id, medicine_name, min_interval_hours, max_daily_doses, indication):
    """Validate PRN clinical indication, minimum interval, and 24h max-dose cap."""
    if not (indication or "").strip():
        return jsonify({"error": "PRN medication requires a clinical indication (e.g. Pain score, Fever > 101F).", "code": "PRN_INDICATION_REQUIRED"}), 400
    min_hrs = float(min_interval_hours or 4.0)
    max_doses = int(max_daily_doses or 4)
    rows = conn.execute(
        """SELECT administered_time FROM nursing_mar
           WHERE patient_id = ? AND LOWER(medicine_name) = LOWER(?) AND is_prn = 1 AND status = 'Given'
             AND administered_time IS NOT NULL
           ORDER BY administered_time DESC""",
        (patient_id, medicine_name),
    ).fetchall()
    now_dt = datetime.now()
    last_24h = 0
    for r in rows:
        try:
            adm_dt = datetime.strptime(r["administered_time"][:19], "%Y-%m-%d %H:%M:%S")
        except Exception:
            continue
        diff_hrs = (now_dt - adm_dt).total_seconds() / 3600.0
        if diff_hrs < 24.0:
            last_24h += 1
        if diff_hrs < min_hrs:
            return jsonify({
                "error": f"PRN minimum interval ({min_hrs}h) not met for {medicine_name}; last dose was {diff_hrs:.1f}h ago.",
                "code": "PRN_INTERVAL_VIOLATION",
            }), 409
    if last_24h >= max_doses:
        return jsonify({
            "error": f"PRN 24h maximum ({max_doses} doses) reached for {medicine_name}.",
            "code": "PRN_DAILY_MAX_REACHED",
        }), 409
    return None


@nursing_bp.route("/nursing/mar/missing-doses", methods=["GET"])
@require_any_permission("inpatient.bed.view", "inpatient.admission.view", "ot.view", "clinical.mar.administer")
def get_missing_doses():
    """Return overdue scheduled (non-PRN) MAR doses that have not been administered or held."""
    now_dt = datetime.now()
    now_str = now_dt.strftime("%Y-%m-%d %H:%M")
    conn = get_connection()
    try:
        rows = conn.execute(
            """SELECT m.*, p.full_name AS patient_name, p.uhid
               FROM nursing_mar m
               JOIN patients p ON m.patient_id = p.patient_id
               WHERE m.status = 'Scheduled' AND COALESCE(m.is_prn, 0) = 0 AND m.scheduled_time <= ?
               ORDER BY m.scheduled_time ASC""",
            (now_str,),
        ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            try:
                sched_dt = datetime.strptime(d["scheduled_time"][:16], "%Y-%m-%d %H:%M")
                d["overdue_minutes"] = max(0, int((now_dt - sched_dt).total_seconds() // 60))
            except Exception:
                d["overdue_minutes"] = 0
            out.append(d)
        return jsonify(out), 200
    finally:
        conn.close()


@nursing_bp.route("/nursing/mar", methods=["POST"])
@require_permission("clinical.mar.schedule")
def schedule_mar_entry():
    data = request.get_json() or {}
    patient_id = data.get("patient_id")
    medicine_name = data.get("medicine_name")
    dosage = data.get("dosage")
    route = data.get("route", "Oral")
    scheduled_time = data.get("scheduled_time", datetime.now().strftime("%Y-%m-%d %H:%M"))
    notes = data.get("notes", "")
    is_prn = 1 if data.get("is_prn") else 0
    prn_indication = (data.get("prn_indication") or "").strip()
    prn_min_interval_hours = float(data.get("prn_min_interval_hours") or 4.0)
    prn_max_daily_doses = int(data.get("prn_max_daily_doses") or 4)

    conn = get_connection()
    try:
        if is_prn:
            err = _check_prn_guards(conn, patient_id, medicine_name, prn_min_interval_hours, prn_max_daily_doses, prn_indication)
            if err:
                return err
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO nursing_mar (patient_id, medicine_name, dosage, route, scheduled_time, status, notes,
                                     is_prn, prn_indication, prn_min_interval_hours, prn_max_daily_doses)
            VALUES (?, ?, ?, ?, ?, 'Scheduled', ?, ?, ?, ?, ?)
        """, (patient_id, medicine_name, dosage, route, scheduled_time, notes,
              is_prn, prn_indication or None, prn_min_interval_hours, prn_max_daily_doses))
        mar_id = cursor.lastrowid
        conn.commit()
        return jsonify({"message": "MAR dose scheduled", "mar_id": mar_id, "is_prn": bool(is_prn)}), 201
    finally:
        conn.close()


@nursing_bp.route("/nursing/mar/<int:mar_id>/administer", methods=["PUT"])
@require_permission("clinical.mar.administer")
def administer_medication(mar_id):
    data = request.get_json() or {}
    vital_check = data.get("vital_check", "Pulse: 76, BP: 120/80")
    notes = data.get("notes", "Administered as prescribed")
    nurse_name = session.get("full_name", "Sister Sunita Patel")
    if data.get("administered_by") and session.get("user_id") and data.get("administered_by") != nurse_name:
        return jsonify({"error": "Author mismatch: MAR administration must be recorded by the logged-in nurse.", "code": "AUTHOR_MISMATCH"}), 403
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM nursing_mar WHERE mar_id = ?", (mar_id,)).fetchone()
        if not row:
            return jsonify({"error": "MAR entry not found"}), 404
        if row["is_prn"]:
            ind = (data.get("prn_indication") or row["prn_indication"] or "").strip()
            err = _check_prn_guards(
                conn, row["patient_id"], row["medicine_name"],
                row["prn_min_interval_hours"], row["prn_max_daily_doses"], ind,
            )
            if err:
                return err
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE nursing_mar 
            SET status = 'Given', administered_time = ?, administered_by = ?, vital_check = ?, notes = ?
            WHERE mar_id = ?
        """, (now_str, nurse_name, vital_check, notes, mar_id))
        log_audit(conn, "nursing_mar", mar_id, "UPDATE", f"Administered {'PRN ' if row['is_prn'] else ''}medication by {nurse_name}", nurse_name)
        conn.commit()
        return jsonify({"message": "Medication administration recorded in MAR"}), 200
    finally:
        conn.close()


def _can_manage_nurse_assignments(conn) -> bool:
    from auth.permissions import has_permission
    role = session.get("role", "")
    if has_permission(role, "people.nurse_assignment.manage"):
        return True
    uid = session.get("user_id")
    if uid:
        inc = conn.execute("SELECT 1 FROM user_departments WHERE user_id = ? AND is_incharge = 1 LIMIT 1", (uid,)).fetchone()
        if inc:
            return True
    return False


@nursing_bp.route("/nurse-assignments", methods=["GET"])
@require_any_permission("people.nurse_assignment.manage", "people.roster.view")
def list_nurse_assignments():
    dept_id = request.args.get("department_id")
    doc_id = request.args.get("doctor_id")
    shift = request.args.get("shift")
    active_only = request.args.get("active_only", "1") in ("1", "true", "True")
    conn = get_connection()
    try:
        sql = """
            SELECT na.*, u.full_name as nurse_name, u.username as nurse_username,
                   d.name as department_name, doc.full_name as doctor_name
            FROM nurse_assignments na
            JOIN users u ON na.nurse_user_id = u.user_id
            JOIN departments d ON na.department_id = d.department_id
            LEFT JOIN doctors doc ON na.doctor_id = doc.doctor_id
            WHERE 1=1
        """
        params = []
        if active_only:
            sql += " AND COALESCE(na.is_active, 1) = 1"
        if dept_id:
            sql += " AND na.department_id = ?"
            params.append(int(dept_id))
        if doc_id:
            sql += " AND na.doctor_id = ?"
            params.append(int(doc_id))
        if shift:
            sql += " AND na.shift = ?"
            params.append(shift)
        if session.get("role") == "OPD Desk Attendant":
            from models import opd_desk as desk_model
            d_ids = sorted(desk_model.get_user_department_ids(session.get("user_id")))
            if not d_ids:
                return jsonify({"assignments": [], "uncovered_shifts": []}), 200
            ph = ",".join("?" for _ in d_ids)
            sql += f" AND na.department_id IN ({ph})"
            params.extend(d_ids)
        sql += " ORDER BY na.id DESC"
        rows = [dict(r) for r in conn.execute(sql, tuple(params)).fetchall()]

        # Flag uncovered shifts per active clinical department
        depts = conn.execute("SELECT department_id, name FROM departments WHERE COALESCE(has_opd, 1) = 1 ORDER BY name LIMIT 20").fetchall()
        covered = {(r["department_id"], r["shift"]) for r in rows if r.get("is_active", 1)}
        uncovered = []
        for dp in depts:
            for sh in ("Morning", "Evening", "Night"):
                if (dp["department_id"], sh) not in covered:
                    uncovered.append({"department_id": dp["department_id"], "department_name": dp["name"], "shift": sh})
        return jsonify({"assignments": rows, "uncovered_shifts": uncovered}), 200
    finally:
        conn.close()


@nursing_bp.route("/nurse-assignments", methods=["POST"])
@require_permission("people.nurse_assignment.manage")
def create_nurse_assignment():
    data = request.get_json() or {}
    nurse_user_id = data.get("nurse_user_id")
    department_id = data.get("department_id")
    doctor_id = data.get("doctor_id")
    shift = (data.get("shift") or "").strip()
    start_date = (data.get("start_date") or datetime.now().strftime("%Y-%m-%d")).strip()
    end_date = (data.get("end_date") or "").strip() or None
    actor = session.get("username", "admin")

    if not nurse_user_id or not department_id or shift not in ("Morning", "Evening", "Night"):
        return jsonify({"error": "nurse_user_id, department_id, and shift (Morning/Evening/Night) are required"}), 400

    conn = get_connection()
    try:
        if not _can_manage_nurse_assignments(conn):
            return jsonify({"error": "Forbidden"}), 403

        # Rule 1: No overlapping same-shift assignment in two departments
        conflict = conn.execute(
            """
            SELECT id, department_id FROM nurse_assignments
            WHERE nurse_user_id = ? AND shift = ? AND COALESCE(is_active, 1) = 1
              AND department_id != ?
              AND (end_date IS NULL OR end_date >= ?)
            LIMIT 1
            """,
            (int(nurse_user_id), shift, int(department_id), start_date),
        ).fetchone()
        if conflict:
            return jsonify({"error": "Nurse already has an active same-shift assignment in another department"}), 409

        # Rule 2: None during approved leave
        u_row = conn.execute("SELECT full_name FROM users WHERE user_id = ?", (int(nurse_user_id),)).fetchone()
        if u_row:
            leave_hit = conn.execute(
                """
                SELECT sl.leave_id FROM staff_leaves sl
                JOIN staff s ON s.staff_id = sl.staff_id
                WHERE LOWER(TRIM(s.full_name)) = LOWER(TRIM(?))
                  AND sl.status = 'Approved'
                  AND sl.start_date <= ? AND sl.end_date >= ?
                LIMIT 1
                """,
                (u_row["full_name"].split("(")[0].strip(), end_date or start_date, start_date),
            ).fetchone()
            if leave_hit:
                return jsonify({"error": "Cannot assign nurse during approved leave period"}), 409

        now_iso = datetime.now().isoformat(timespec="seconds")
        cur = conn.execute(
            """
            INSERT INTO nurse_assignments (nurse_user_id, department_id, doctor_id, shift, start_date, end_date, is_active, created_by, created_at)
            VALUES (?, ?, ?, ?, ?, ?, 1, ?, ?)
            """,
            (int(nurse_user_id), int(department_id), int(doctor_id) if doctor_id else None, shift, start_date, end_date, actor, now_iso),
        )
        aid = cur.lastrowid
        log_audit(conn, "nurse_assignments", aid, "INSERT", f"Assigned nurse #{nurse_user_id} to dept #{department_id} ({shift})", actor)
        conn.execute(
            "INSERT INTO notifications (user_id, role, title, message, type, is_read, link, created_at) VALUES (?, 'Nurse', ?, ?, 'INFO', 0, '#my-assignments', ?)",
            (int(nurse_user_id), "New Shift Assignment", f"Assigned to department #{department_id} ({shift} shift, from {start_date})", now_iso),
        )
        if doctor_id:
            from database.db_manager import notify_doctor_by_id
            n_label = (u_row["full_name"] if u_row else f"Nurse #{nurse_user_id}")
            notify_doctor_by_id(conn, int(doctor_id), "Nurse Assigned to Care Team", f"{n_label} assigned for {shift} shift (from {start_date})", link="#care-team")
        conn.commit()
        return jsonify({"message": "Nurse assignment created", "id": aid}), 201
    finally:
        conn.close()


@nursing_bp.route("/nurse-assignments/<int:assignment_id>/end", methods=["POST"])
@require_permission("people.nurse_assignment.manage")
def end_nurse_assignment(assignment_id):
    actor = session.get("username", "admin")
    today_str = datetime.now().strftime("%Y-%m-%d")
    conn = get_connection()
    try:
        cur = conn.execute(
            "UPDATE nurse_assignments SET is_active = 0, end_date = COALESCE(end_date, ?) WHERE id = ?",
            (today_str, assignment_id),
        )
        if cur.rowcount == 0:
            return jsonify({"error": "Assignment not found"}), 404
        log_audit(conn, "nurse_assignments", assignment_id, "UPDATE", f"Ended nurse assignment #{assignment_id}", actor)
        conn.commit()
        return jsonify({"message": "Nurse assignment ended", "id": assignment_id}), 200
    finally:
        conn.close()


@nursing_bp.route("/nurse-assignments/mine", methods=["GET"])
@require_permission("clinical.my_assignments.view")
def get_my_nurse_assignments():
    uid = session.get("user_id")
    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT na.*, d.name as department_name, doc.full_name as doctor_name
            FROM nurse_assignments na
            JOIN departments d ON na.department_id = d.department_id
            LEFT JOIN doctors doc ON na.doctor_id = doc.doctor_id
            WHERE na.nurse_user_id = ? AND COALESCE(na.is_active, 1) = 1
            ORDER BY na.shift, na.id DESC
            """,
            (uid,),
        ).fetchall()
        shift_windows = {
            "Morning": ("07:00", "15:00"),
            "Evening": ("15:00", "23:00"),
            "Night": ("23:00", "07:00"),
        }
        out = []
        for r in rows:
            d = dict(r)
            st, et = shift_windows.get(d.get("shift"), ("07:00", "15:00"))
            d["login_time"] = st
            d["logout_time"] = et
            d["shift_window"] = f"{st} – {et}"
            d["schedule_type"] = "8h Rotating Shift"
            out.append(d)
        return jsonify(out), 200
    finally:
        conn.close()


@nursing_bp.route("/care-team/mine", methods=["GET"])
@require_permission("clinical.care_team.view")
def get_my_care_team():
    uid = session.get("user_id")
    today_str = datetime.now().strftime("%Y-%m-%d")
    conn = get_connection()
    try:
        u = conn.execute("SELECT full_name FROM users WHERE user_id = ?", (uid,)).fetchone() if uid else None
        base_name = (u["full_name"] if u else "").split("(")[0].strip()
        doc = conn.execute(
            "SELECT doctor_id FROM doctors WHERE LOWER(TRIM(full_name)) = LOWER(?) OR full_name LIKE ? LIMIT 1",
            (base_name, f"{base_name}%"),
        ).fetchone() if base_name else None
        doc_id = doc["doctor_id"] if doc else None

        rows = conn.execute(
            """
            SELECT na.*, u.full_name as nurse_name, u.username as nurse_username, d.name as department_name
            FROM nurse_assignments na
            JOIN users u ON na.nurse_user_id = u.user_id
            JOIN departments d ON na.department_id = d.department_id
            WHERE COALESCE(na.is_active, 1) = 1
              AND (na.doctor_id = ? OR ? IS NULL)
            ORDER BY na.shift, u.full_name
            """,
            (doc_id, doc_id),
        ).fetchall()

        team = []
        for r in rows:
            item = dict(r)
            n_base = (item.get("nurse_name") or "").split("(")[0].strip()
            on_leave = bool(conn.execute(
                """
                SELECT 1 FROM staff_leaves sl
                JOIN staff s ON s.staff_id = sl.staff_id
                WHERE LOWER(TRIM(s.full_name)) = LOWER(TRIM(?))
                  AND sl.status = 'Approved'
                  AND sl.start_date <= ? AND sl.end_date >= ?
                LIMIT 1
                """,
                (n_base, today_str, today_str),
            ).fetchone())
            item["on_leave_today"] = on_leave
            item["on_duty_today"] = not on_leave
            team.append(item)
        return jsonify(team), 200
    finally:
        conn.close()
