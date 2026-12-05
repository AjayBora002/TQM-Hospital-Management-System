"""
departments.py -- REST API Blueprint for Hospital Departments & Specialties with RBAC.
"""
from flask import Blueprint, request, jsonify, session
from models import department as dept_model
from auth.permissions import require_permission, require_any_permission

departments_bp = Blueprint("departments_api", __name__)

_DEPT_READ_PERMS = (
    ("front_office", "view"),
    ("admin", "view"),
    ("people", "view"),
    ("opd_desk", "view"),
    ("quality", "view"),
)


@departments_bp.route("/departments", methods=["GET"])
@require_any_permission(*_DEPT_READ_PERMS)
def get_departments():
    active_only = request.args.get("active_only") == "1"
    depts = dept_model.list_departments(active_only=active_only)
    return jsonify(depts), 200


@departments_bp.route("/departments/summary", methods=["GET"])
@require_any_permission(*_DEPT_READ_PERMS)
def get_departments_summary():
    summary = dept_model.get_department_summary()
    return jsonify(summary), 200


@departments_bp.route("/departments", methods=["POST"])
@require_any_permission("admin.users.manage", "admin.masters.manage", "admin.backups.manage")
def create_department():
    data = request.get_json() or {}
    user = session.get("username", "admin")
    new_id = dept_model.add(
        name=data.get("name"),
        code=data.get("code"),
        description=data.get("description", ""),
        head_of_dept=data.get("head_of_dept", ""),
        location=data.get("location", ""),
        phone=data.get("phone", ""),
        dept_type=data.get("type", "Clinical"),
        has_opd=int(data.get("has_opd", 1)),
        has_ipd=int(data.get("has_ipd", 1)),
        active=int(data.get("active", 1)),
        performed_by=user
    )
    return jsonify({"message": "Department created", "department_id": new_id}), 201


@departments_bp.route("/departments/<int:dept_id>", methods=["PUT"])
@require_any_permission("admin.users.manage", "admin.roles.manage", "admin.masters.manage", "admin.settings.manage", "admin.backups.manage")
def update_department(dept_id):
    data = request.get_json() or {}
    user = session.get("username", "admin")
    dept_model.update(
        department_id=dept_id,
        name=data.get("name"),
        code=data.get("code"),
        description=data.get("description", ""),
        head_of_dept=data.get("head_of_dept", ""),
        location=data.get("location", ""),
        phone=data.get("phone", ""),
        dept_type=data.get("type", "Clinical"),
        has_opd=int(data.get("has_opd", 1)),
        has_ipd=int(data.get("has_ipd", 1)),
        active=int(data.get("active", 1)),
        performed_by=user
    )
    return jsonify({"message": "Department updated successfully"}), 200


@departments_bp.route("/departments/<int:dept_id>/toggle-active", methods=["POST"])
@require_any_permission("admin.users.manage", "admin.roles.manage", "admin.masters.manage", "admin.settings.manage", "admin.backups.manage")
def toggle_department_active(dept_id):
    from database.db_manager import get_connection, log_audit
    user = session.get("username", "admin")
    conn = get_connection()
    try:
        row = conn.execute("SELECT name, active FROM departments WHERE department_id = ?", (dept_id,)).fetchone()
        if not row:
            return jsonify({"error": "Department not found"}), 404
        next_state = 0 if int(row["active"]) == 1 else 1
        conn.execute("UPDATE departments SET active = ? WHERE department_id = ?", (next_state, dept_id))
        log_audit(conn, "departments", dept_id, "UPDATE", f"{'Activated' if next_state else 'Deactivated'} department '{row['name']}'", user)
        conn.commit()
        return jsonify({"message": "Department status updated", "active": next_state}), 200
    finally:
        conn.close()


@departments_bp.route("/departments/<int:dept_id>/detail", methods=["GET"])
@require_any_permission(*_DEPT_READ_PERMS)
def get_department_detail(dept_id):
    """
    Returns Department Workspace detail payload filtered by active user role:
      - Head of department, metadata & active count
      - Active doctors with weekly schedules
      - Mapped OPD check-in desk (or active fallback desk)
      - Department wait & no-show KPIs (non-PII aggregates)
      - Today's department queue ONLY for roles with opd_desk/front_office/clinical view (PII masked for System Admin unless break-glass)
    """
    from datetime import datetime
    from database.db_manager import get_connection
    from auth.permissions import has_permission
    from api.patients import _has_active_break_glass, _mask_patient_pii

    role = session.get("role", "")
    username = session.get("username", "")
    today_str = datetime.now().strftime("%Y-%m-%d")

    conn = get_connection()
    try:
        dept = conn.execute("SELECT * FROM departments WHERE department_id = ?", (dept_id,)).fetchone()
        if not dept:
            return jsonify({"error": "Department not found"}), 404
        dept_dict = dict(dept)

        doc_rows = conn.execute("""
            SELECT d.doctor_id, d.full_name, d.phone, COALESCE(d.is_active, 1) AS is_active,
                   COALESCE(dp.specialization, d.department) AS specialization,
                   COALESCE(dp.qualifications, 'MBBS, MD') AS qualifications,
                   COALESCE(dp.consultation_fee, 500.0) AS consultation_fee,
                   COALESCE(dp.room_number, 'OPD') AS room_number
            FROM doctors d
            LEFT JOIN doctor_profiles dp ON dp.doctor_id = d.doctor_id
            WHERE d.department = ? AND COALESCE(d.is_active, 1) = 1
            ORDER BY d.full_name
        """, (dept_dict["name"],)).fetchall()

        doctors = []
        day_names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        for d in doc_rows:
            d_dict = dict(d)
            sched_rows = conn.execute(
                "SELECT weekday, start_time, end_time, slot_minutes FROM doctor_schedule WHERE doctor_id = ? ORDER BY weekday",
                (d_dict["doctor_id"],),
            ).fetchall()
            d_dict["schedules"] = [
                {
                    "weekday": s["weekday"],
                    "day_label": day_names[s["weekday"]] if 0 <= s["weekday"] < 7 else str(s["weekday"]),
                    "start_time": s["start_time"],
                    "end_time": s["end_time"],
                    "slot_minutes": s["slot_minutes"],
                }
                for s in sched_rows
            ]
            doctors.append(d_dict)

        desk = conn.execute("""
            SELECT od.* FROM opd_desks od
            JOIN opd_desk_departments odd ON odd.desk_id = od.desk_id
            WHERE odd.department_id = ? AND od.is_active = 1
            LIMIT 1
        """, (dept_id,)).fetchone()
        if not desk:
            desk = conn.execute(
                "SELECT * FROM opd_desks WHERE is_general_fallback = 1 AND is_active = 1 LIMIT 1"
            ).fetchone()

        # Role-filtered today's queue
        can_see_queue = (
            has_permission(role, "opd_desk", "view")
            or has_permission(role, "clinical", "view")
            or has_permission(role, "front_office", "view")
        )
        queue_items = []
        queue_restricted = not can_see_queue
        if can_see_queue:
            q_rows = conn.execute("""
                SELECT q.queue_id, q.token_display, q.status, q.priority, q.check_in_time, q.call_time,
                       p.patient_id, p.full_name AS patient_name, p.uhid,
                       d.full_name AS doctor_name
                FROM opd_queue q
                JOIN patients p ON p.patient_id = q.patient_id
                LEFT JOIN doctors d ON d.doctor_id = q.doctor_id
                WHERE q.department_id = ? AND q.queue_date = ?
                ORDER BY CASE q.status WHEN 'In Consultation' THEN 0 WHEN 'Called' THEN 1 WHEN 'Waiting' THEN 2 ELSE 3 END, q.queue_id ASC
            """, (dept_id, today_str)).fetchall()
            need_mask = role in ("System Administrator", "Admin") and not _has_active_break_glass(conn, username)
            for qr in q_rows:
                item = dict(qr)
                if need_mask:
                    masked_p = _mask_patient_pii({"patient_id": qr["patient_id"], "full_name": qr["patient_name"]})
                    item["patient_name"] = masked_p["full_name"]
                    item["pii_masked"] = True
                queue_items.append(item)

        # Department-scoped KPIs (Wait time & No-show rate)
        appt_stats = conn.execute("""
            SELECT COUNT(*) AS total_today,
                   SUM(CASE WHEN a.status = 'No-show' THEN 1 ELSE 0 END) AS no_show_cnt
            FROM appointments a
            JOIN doctors d ON d.doctor_id = a.doctor_id
            WHERE d.department = ? AND a.appt_date = ?
        """, (dept_dict["name"], today_str)).fetchone()

        wait_rows = conn.execute("""
            SELECT check_in_time, call_time, status
            FROM opd_queue
            WHERE department_id = ? AND queue_date = ?
        """, (dept_id, today_str)).fetchall()
        waits = []
        waiting_cnt = 0
        for wr in wait_rows:
            if wr["status"] == "Waiting":
                waiting_cnt += 1
            if wr["check_in_time"] and wr["call_time"]:
                try:
                    t1 = datetime.fromisoformat(wr["check_in_time"])
                    t2 = datetime.fromisoformat(wr["call_time"])
                    mins = max(0.0, (t2 - t1).total_seconds() / 60.0)
                    waits.append(mins)
                except Exception:
                    pass

        tot_appts = int(appt_stats["total_today"] or 0) if appt_stats else 0
        ns_cnt = int(appt_stats["no_show_cnt"] or 0) if appt_stats else 0
        kpis = {
            "waiting_count": waiting_cnt,
            "total_today_appointments": tot_appts,
            "wait_avg_minutes": round(sum(waits) / len(waits), 1) if waits else 0.0,
            "no_show_rate_pct": round((ns_cnt / tot_appts) * 100.0, 1) if tot_appts else 0.0,
        }

        return jsonify({
            "department": dept_dict,
            "head_of_dept": dept_dict.get("head_of_dept") or "",
            "doctors": doctors,
            "active_doctor_count": len(doctors),
            "desk": dict(desk) if desk else None,
            "queue": queue_items,
            "queue_restricted": queue_restricted,
            "kpis": kpis,
        }), 200
    finally:
        conn.close()
