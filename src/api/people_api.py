"""
people_api.py -- REST API Blueprint for Staff Duty Rosters, Shift Scheduling, and Leaves (HR).
"""
from flask import Blueprint, request, jsonify, session
from database.db_manager import get_connection, log_audit
from auth.permissions import require_permission, require_any_permission
from utils.exception_handler import ValidationError
from datetime import datetime

people_bp = Blueprint("people", __name__)


@people_bp.route("/people/shifts", methods=["GET"])
@require_permission("people.roster.view")
def list_staff_shifts():
    conn = get_connection()
    try:
        rows = conn.execute("""
            SELECT sh.*, st.full_name as staff_name, st.role as staff_role, st.phone
            FROM staff_shifts sh
            JOIN staff st ON sh.staff_id = st.staff_id
            ORDER BY sh.shift_date DESC, sh.shift_id DESC
        """).fetchall()
        return jsonify([dict(r) for r in rows]), 200
    finally:
        conn.close()


@people_bp.route("/people/shifts", methods=["POST"])
@require_any_permission("people.staff.manage", "people.shift.manage", "people.leave.manage", "people.payroll.manage")
def assign_shift():
    data = request.get_json() or {}
    staff_id = data.get("staff_id")
    shift_date = data.get("shift_date", "").strip()
    shift_type = data.get("shift_type", "Morning")
    department = data.get("department", "").strip()
    notes = data.get("notes", "")
    user = session.get("username", "hr_mgr")

    if not staff_id:
        raise ValidationError("Staff member is required", field="staff_id")
    if not shift_date:
        raise ValidationError("Shift date is required", field="shift_date")
    if not department:
        raise ValidationError("Department assignment is required", field="department")

    conn = get_connection()
    try:
        # Roster conflict check 1: duplicate shift for same staff on same date & shift_type
        dup_shift = conn.execute(
            "SELECT shift_id FROM staff_shifts WHERE staff_id = ? AND shift_date = ? AND shift_type = ?",
            (staff_id, shift_date, shift_type),
        ).fetchone()
        if dup_shift:
            return jsonify({
                "error": "Roster conflict",
                "message": f"Conflict: Staff #{staff_id} already has a {shift_type} shift scheduled on {shift_date}.",
            }), 409

        # Roster conflict check 2: approved leave overlap covering shift_date
        on_leave = conn.execute(
            "SELECT leave_id, leave_type FROM staff_leaves WHERE staff_id = ? AND status = 'Approved' AND start_date <= ? AND end_date >= ?",
            (staff_id, shift_date, shift_date),
        ).fetchone()
        if on_leave:
            return jsonify({
                "error": "Roster leave conflict",
                "message": f"Conflict: Staff #{staff_id} is on approved {on_leave['leave_type']} on {shift_date}.",
            }), 409

        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO staff_shifts (staff_id, shift_date, shift_type, department, notes)
            VALUES (?, ?, ?, ?, ?)
        """, (staff_id, shift_date, shift_type, department, notes))
        shift_id = cursor.lastrowid
        log_audit(conn, "staff_shifts", shift_id, "INSERT", f"Assigned {shift_type} shift on {shift_date} in {department}", user)
        conn.commit()
        return jsonify({"message": "Staff shift scheduled successfully", "shift_id": shift_id}), 201
    finally:
        conn.close()


@people_bp.route("/people/leaves", methods=["GET"])
@require_permission("people.roster.view")
def list_staff_leaves():
    conn = get_connection()
    try:
        rows = conn.execute("""
            SELECT l.*, st.full_name as staff_name, st.role as staff_role
            FROM staff_leaves l
            JOIN staff st ON l.staff_id = st.staff_id
            ORDER BY l.leave_id DESC
        """).fetchall()
        return jsonify([dict(r) for r in rows]), 200
    finally:
        conn.close()


@people_bp.route("/people/leaves", methods=["POST"])
@require_any_permission("people.staff.manage", "people.shift.manage", "people.leave.manage", "people.payroll.manage")
def apply_leave():
    data = request.get_json() or {}
    staff_id = data.get("staff_id")
    leave_type = data.get("leave_type", "Casual Leave")
    start_date = data.get("start_date", "").strip()
    end_date = data.get("end_date", "").strip()
    reason = data.get("reason", "").strip()
    user = session.get("username", "staff")

    if not staff_id or not start_date or not end_date or not reason:
        raise ValidationError("Staff, dates, and reason are required", field="reason")

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO staff_leaves (staff_id, leave_type, start_date, end_date, reason, status, created_at)
            VALUES (?, ?, ?, ?, ?, 'Pending', ?)
        """, (staff_id, leave_type, start_date, end_date, reason, now_str))
        leave_id = cursor.lastrowid
        log_audit(conn, "staff_leaves", leave_id, "INSERT", f"Applied {leave_type} from {start_date} to {end_date}", user)
        conn.commit()
        return jsonify({"message": "Leave application submitted", "leave_id": leave_id}), 201
    finally:
        conn.close()


@people_bp.route("/people/leaves/<int:leave_id>/decision", methods=["PUT"])
@require_any_permission("people.leave.manage", "governance.approval.manage")
def approve_or_reject_leave(leave_id):
    data = request.get_json() or {}
    status = data.get("status", "Approved")  # 'Approved' or 'Rejected'
    user = session.get("username", "hr_mgr")

    if status not in ("Approved", "Rejected"):
        raise ValidationError("Status must be Approved or Rejected", field="status")

    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("UPDATE staff_leaves SET status = ?, approved_by = ? WHERE leave_id = ?", (status, user, leave_id))
        if cursor.rowcount == 0:
            return jsonify({"error": "Leave request not found"}), 404
        if status == "Approved":
            lrow = conn.execute(
                "SELECT sl.start_date, sl.end_date, st.full_name FROM staff_leaves sl JOIN staff st ON st.staff_id = sl.staff_id WHERE sl.leave_id = ?",
                (leave_id,),
            ).fetchone()
            if lrow:
                doc = conn.execute(
                    "SELECT doctor_id FROM doctors WHERE LOWER(TRIM(full_name)) = LOWER(TRIM(?)) LIMIT 1",
                    (lrow["full_name"],),
                ).fetchone()
                if doc:
                    appts = conn.execute(
                        "SELECT appointment_id, appt_date, appt_time FROM appointments "
                        "WHERE doctor_id = ? AND appt_date BETWEEN ? AND ? AND status NOT IN ('Cancelled', 'No-Show', 'Completed') "
                        "ORDER BY appt_date, appt_time",
                        (doc["doctor_id"], lrow["start_date"], lrow["end_date"]),
                    ).fetchall()
                    if appts:
                        from database.db_manager import notify_doctor_by_id
                        summary = ", ".join(f"#{a['appointment_id']} ({a['appt_date']} {a['appt_time']})" for a in appts[:10])
                        notify_doctor_by_id(
                            conn,
                            doc["doctor_id"],
                            "Approved Leave — Existing Appointments in Range",
                            f"Approved leave {lrow['start_date']}..{lrow['end_date']} overlaps {len(appts)} existing appointment(s): {summary}",
                            link="#appointments",
                        )
        log_audit(conn, "staff_leaves", leave_id, "UPDATE", f"Leave decision: {status} by {user}", user)
        conn.commit()
        return jsonify({"message": f"Leave {status.lower()} successfully"}), 200
    finally:
        conn.close()


@people_bp.route("/people/payroll", methods=["GET"])
@require_permission("people.roster.view")
def list_payroll_runs():
    pay_period = request.args.get("pay_period")
    conn = get_connection()
    try:
        sql = """
            SELECT pr.*, st.full_name AS staff_name, st.role AS staff_role
            FROM payroll_runs pr
            JOIN staff st ON st.staff_id = pr.staff_id
            WHERE 1=1
        """
        params = []
        if pay_period:
            sql += " AND pr.pay_period = ?"
            params.append(pay_period)
        sql += " ORDER BY pr.payroll_id DESC"
        rows = conn.execute(sql, tuple(params)).fetchall()
        return jsonify([dict(r) for r in rows]), 200
    finally:
        conn.close()


@people_bp.route("/people/payroll/run", methods=["POST"])
@require_any_permission("people.staff.manage", "people.shift.manage", "people.leave.manage", "people.payroll.manage")
def generate_payroll_run():
    data = request.get_json() or {}
    pay_period = (data.get("pay_period") or datetime.now().strftime("%Y-%m")).strip()
    user = session.get("username", "hr_admin")
    now_str = datetime.now().isoformat(timespec="seconds")

    conn = get_connection()
    try:
        staff_rows = conn.execute("SELECT staff_id, full_name, role FROM staff").fetchall()
        generated = []
        for st in staff_rows:
            sid = st["staff_id"]
            shifts = conn.execute(
                "SELECT COUNT(*) FROM staff_shifts WHERE staff_id = ? AND substr(shift_date, 1, 7) = ?",
                (sid, pay_period),
            ).fetchone()[0]
            leave_days = conn.execute(
                "SELECT COUNT(*) FROM staff_leaves WHERE staff_id = ? AND status = 'Approved' AND (substr(start_date, 1, 7) = ? OR substr(end_date, 1, 7) = ?)",
                (sid, pay_period, pay_period),
            ).fetchone()[0]
            shift_rate = 1800.0 if "Manager" in (st["role"] or "") else (1500.0 if "Nurse" in (st["role"] or "") else 1200.0)
            worked = max(1, int(shifts))
            base_pay = round(worked * shift_rate, 2)
            deductions = round(int(leave_days) * 400.0, 2)
            net_pay = round(max(0.0, base_pay - deductions), 2)
            cur = conn.execute(
                "INSERT INTO payroll_runs (staff_id, pay_period, shifts_worked, leave_days, base_pay, deductions, net_pay, status, generated_by, generated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, 'Generated', ?, ?)",
                (sid, pay_period, int(shifts), int(leave_days), base_pay, deductions, net_pay, user, now_str),
            )
            pid = cur.lastrowid
            generated.append({"payroll_id": pid, "staff_name": st["full_name"], "net_pay": net_pay})
        log_audit(conn, "payroll_runs", None, "INSERT", f"Generated payroll run for {pay_period} ({len(generated)} staff payslips)", user)
        conn.commit()
        return jsonify({"message": f"Generated {len(generated)} payslips for {pay_period}", "pay_period": pay_period, "payslips": generated}), 201
    finally:
        conn.close()


@people_bp.route("/people/payroll/<int:payroll_id>/payslip", methods=["GET"])
@require_permission("people.roster.view")
def get_payslip(payroll_id):
    from models.hospital_profile import get_profile
    conn = get_connection()
    try:
        row = conn.execute("""
            SELECT pr.*, st.full_name AS staff_name, st.role AS staff_role, st.phone
            FROM payroll_runs pr
            JOIN staff st ON st.staff_id = pr.staff_id
            WHERE pr.payroll_id = ?
        """, (payroll_id,)).fetchone()
        if not row:
            return jsonify({"error": "Payslip not found"}), 404
        r = dict(row)
        prof = get_profile()
        r["hospital_name"] = prof.get("hospital_name", "Apex Central Hospital")
        r["html"] = (
            f"<div style='border:1px solid #D9D5CB; padding:20px; font-family:sans-serif; max-width:520px;'>"
            f"<h3 style='margin:0 0 6px 0; color:#0E4A47;'>{r['hospital_name']} — Salary Payslip</h3>"
            f"<div><strong>Period:</strong> {r['pay_period']} · <strong>Slip #{r['payroll_id']:04d}</strong></div>"
            f"<hr><div><strong>Employee:</strong> {r['staff_name']} ({r['staff_role']})</div>"
            f"<div>Shifts Worked: {r['shifts_worked']} · Approved Leave Records: {r['leave_days']}</div>"
            f"<div>Base Pay: ₹{r['base_pay']:.2f} · Deductions: ₹{r['deductions']:.2f}</div>"
            f"<div style='font-size:16px; font-weight:700; margin-top:8px; color:#0E4A47;'>Net Pay: ₹{r['net_pay']:.2f}</div>"
            f"</div>"
        )
        return jsonify(r), 200
    finally:
        conn.close()

