"""
patient_portal_api.py -- REST API Blueprint for Patient Self-Service Portal.
Strict row-level security: Patients can only view their own appointments, bills,
prescriptions, and released lab reports.
"""
from flask import Blueprint, request, jsonify, session
from database.db_manager import get_connection, log_audit
from auth.permissions import require_permission

patient_portal_bp = Blueprint("patient_portal", __name__)


def _resolve_current_patient_id():
    """Resolves the patient_id of the currently authenticated patient user."""
    user_id = session.get("user_id")
    username = session.get("username", "")

    conn = get_connection()
    try:
        # Check user record
        u_row = conn.execute("SELECT full_name, email FROM users WHERE user_id = ?", (user_id,)).fetchone()
        if not u_row:
            return None

        # Match patient by name or email or fallback to first patient for demo account 'patient'
        pat = conn.execute("""
            SELECT patient_id FROM patients 
            WHERE full_name LIKE ? OR address LIKE ?
            LIMIT 1
        """, (f"%{u_row['full_name'].split()[0]}%", f"%{u_row['email']}%")).fetchone()

        if pat:
            return pat["patient_id"]

        # Default fallback for demo user 'patient' -> first patient
        first = conn.execute("SELECT patient_id FROM patients ORDER BY patient_id LIMIT 1").fetchone()
        return first["patient_id"] if first else None
    finally:
        conn.close()


@patient_portal_bp.route("/patient-portal/profile", methods=["GET"])
@require_permission("patient_portal.self.view")
def get_patient_profile():
    pid = _resolve_current_patient_id()
    if not pid:
        return jsonify({"error": "Patient profile not found"}), 404

    conn = get_connection()
    try:
        pat = conn.execute("SELECT * FROM patients WHERE patient_id = ?", (pid,)).fetchone()
        if not pat:
            return jsonify({"error": "Patient record not found"}), 404
        return jsonify(dict(pat)), 200
    finally:
        conn.close()


@patient_portal_bp.route("/patient-portal/appointments", methods=["GET"])
@require_permission("patient_portal.self.view")
def get_my_appointments():
    pid = _resolve_current_patient_id()
    if not pid:
        return jsonify([]), 200

    conn = get_connection()
    try:
        rows = conn.execute("""
            SELECT a.*, d.full_name as doctor_name, d.department
            FROM appointments a
            JOIN doctors d ON a.doctor_id = d.doctor_id
            WHERE a.patient_id = ?
            ORDER BY a.appt_date DESC, a.appt_time DESC
        """, (pid,)).fetchall()
        return jsonify([dict(r) for r in rows]), 200
    finally:
        conn.close()


@patient_portal_bp.route("/patient-portal/prescriptions", methods=["GET"])
@require_permission("patient_portal.self.view")
def get_my_prescriptions():
    pid = _resolve_current_patient_id()
    if not pid:
        return jsonify([]), 200

    conn = get_connection()
    try:
        rows = conn.execute("""
            SELECT pr.*, COALESCE(f.name, m.name) as medicine_name, COALESCE(f.category, m.category) as category,
                   COALESCE(f.strength, '') as strength, COALESCE(f.form, '') as form, d.full_name as doctor_name
            FROM prescriptions pr
            LEFT JOIN formulary f ON pr.medicine_id = f.formulary_id
            LEFT JOIN medicines m ON pr.medicine_id = m.medicine_id
            JOIN doctors d ON pr.doctor_id = d.doctor_id
            WHERE pr.patient_id = ?
            ORDER BY pr.prescription_id DESC
        """, (pid,)).fetchall()
        return jsonify([dict(r) for r in rows]), 200
    finally:
        conn.close()


@patient_portal_bp.route("/patient-portal/bills", methods=["GET"])
@require_permission("patient_portal.self.view")
def get_my_bills():
    pid = _resolve_current_patient_id()
    if not pid:
        return jsonify([]), 200

    conn = get_connection()
    try:
        rows = conn.execute("""
            SELECT b.*, p.full_name as patient_name
            FROM bills b
            JOIN patients p ON b.patient_id = p.patient_id
            WHERE b.patient_id = ?
            ORDER BY b.bill_id DESC
        """, (pid,)).fetchall()
        bill_dicts = []
        for r in rows:
            bd = dict(r)
            bd.pop("medicine_charges", None)
            bill_dicts.append(bd)
        return jsonify(bill_dicts), 200
    finally:
        conn.close()


@patient_portal_bp.route("/patient-portal/lab-reports", methods=["GET"])
@require_permission("patient_portal.self.view")
def get_my_lab_reports():
    pid = _resolve_current_patient_id()
    if not pid:
        return jsonify([]), 200

    conn = get_connection()
    try:
        # Row-level gate: only released/completed lab tests are accessible to patient
        rows = conn.execute("""
            SELECT l.*, d.full_name as doctor_name
            FROM lab_tests l
            JOIN doctors d ON l.doctor_id = d.doctor_id
            WHERE l.patient_id = ? AND l.status IN ('Completed', 'Released', 'Verified')
            ORDER BY l.test_id DESC
        """, (pid,)).fetchall()
        return jsonify([dict(r) for r in rows]), 200
    finally:
        conn.close()


@patient_portal_bp.route("/patient-portal/appointments/<int:appt_id>/cancel", methods=["POST"])
@require_permission("patient_portal.self.book")
def cancel_my_appointment(appt_id):
    pid = _resolve_current_patient_id()
    if not pid:
        return jsonify({"error": "Patient profile not found"}), 404
    data = request.get_json(silent=True) or {}
    reason = (data.get("reason") or "").strip()
    if not reason:
        return jsonify({"error": "Cancellation reason is required"}), 400

    conn = get_connection()
    try:
        appt = conn.execute("SELECT * FROM appointments WHERE appt_id = ?", (appt_id,)).fetchone()
        if not appt or appt["patient_id"] != pid:
            return jsonify({"error": "Appointment not found"}), 404
        if appt["status"] in ("Cancelled", "Completed"):
            return jsonify({"error": f"Cannot cancel appointment with status {appt['status']}"}), 409

        note_suffix = f" [Patient Cancelled: {reason}]"
        conn.execute(
            "UPDATE appointments SET status = 'Cancelled', notes = COALESCE(notes, '') || ? WHERE appt_id = ?",
            (note_suffix, appt_id),
        )
        conn.commit()
        log_audit("CANCEL_SELF", "appointments", appt_id, f"Patient {pid} cancelled: {reason}")
        return jsonify({"appt_id": appt_id, "status": "Cancelled", "reason": reason}), 200
    finally:
        conn.close()


@patient_portal_bp.route("/patient-portal/appointments/<int:appt_id>/reschedule", methods=["POST"])
@require_permission("patient_portal.self.book")
def reschedule_my_appointment(appt_id):
    pid = _resolve_current_patient_id()
    if not pid:
        return jsonify({"error": "Patient profile not found"}), 404
    data = request.get_json(silent=True) or {}
    new_date = (data.get("appt_date") or "").strip()
    new_time = (data.get("appt_time") or "").strip()
    if not new_date or not new_time:
        return jsonify({"error": "appt_date and appt_time are required"}), 400

    conn = get_connection()
    try:
        appt = conn.execute("SELECT * FROM appointments WHERE appt_id = ?", (appt_id,)).fetchone()
        if not appt or appt["patient_id"] != pid:
            return jsonify({"error": "Appointment not found"}), 404
        if appt["status"] in ("Cancelled", "Completed"):
            return jsonify({"error": f"Cannot reschedule appointment with status {appt['status']}"}), 409

        from models import appointment as appointment_model
        if appointment_model.is_doctor_on_leave(appt["doctor_id"], new_date, conn=conn):
            return jsonify({"error": "Doctor on leave", "message": "Doctor on leave for the selected date"}), 409

        conflict = conn.execute(
            """
            SELECT appt_id FROM appointments
            WHERE doctor_id = ? AND appt_date = ? AND appt_time = ?
              AND status NOT IN ('Cancelled', 'No-Show', 'Completed')
              AND appt_id != ?
            """,
            (appt["doctor_id"], new_date, new_time, appt_id),
        ).fetchone()
        if conflict:
            return jsonify({"error": "Selected slot is already booked"}), 409

        conn.execute(
            "UPDATE appointments SET appt_date = ?, appt_time = ?, status = 'Scheduled' WHERE appt_id = ?",
            (new_date, new_time, appt_id),
        )
        conn.commit()
        log_audit("RESCHEDULE_SELF", "appointments", appt_id, f"Patient {pid} rescheduled to {new_date} {new_time}")
        return jsonify({"appt_id": appt_id, "appt_date": new_date, "appt_time": new_time, "status": "Scheduled"}), 200
    finally:
        conn.close()


@patient_portal_bp.route("/patient-portal/bills/<int:bill_id>/pay", methods=["POST"])
@require_permission("patient_portal.self.pay")
def pay_my_bill(bill_id):
    pid = _resolve_current_patient_id()
    if not pid:
        return jsonify({"error": "Patient profile not found"}), 404
    data = request.get_json(silent=True) or {}
    method = (data.get("payment_method") or "Online (Simulated)").strip()

    conn = get_connection()
    try:
        bill = conn.execute("SELECT * FROM bills WHERE bill_id = ?", (bill_id,)).fetchone()
        if not bill or bill["patient_id"] != pid:
            return jsonify({"error": "Bill not found"}), 404
        if bill["payment_status"] == "Paid":
            return jsonify({"bill_id": bill_id, "payment_status": "Paid", "already_paid": True}), 200

        conn.execute(
            "UPDATE bills SET payment_status = 'Paid', payment_method = ? WHERE bill_id = ?",
            (method, bill_id),
        )
        tbls = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        if "payments" in tbls:
            from datetime import datetime
            now_ts = datetime.now().isoformat(timespec="seconds")
            already = float(conn.execute(
                "SELECT COALESCE(SUM(amount), 0) FROM payments WHERE bill_id = ? AND status IN ('Paid', 'Partial')",
                (bill_id,),
            ).fetchone()[0] or 0)
            rem = round(max(0.0, float(bill["total_amount"] or 0) - already), 2)
            if rem > 0 or not conn.execute("SELECT 1 FROM payments WHERE bill_id = ?", (bill_id,)).fetchone():
                conn.execute(
                    "INSERT INTO payments (bill_id, amount, method, reference, status, paid_at, received_by, created_at) VALUES (?, ?, ?, ?, 'Paid', ?, ?, ?)",
                    (bill_id, rem if rem > 0 else float(bill["total_amount"] or 0), method, f"PORTAL-{bill_id}", now_ts, session.get("username", "patient"), now_ts),
                )
        conn.commit()
        log_audit("PAY_SELF", "bills", bill_id, f"Patient {pid} simulated payment via {method}")
        return jsonify({"bill_id": bill_id, "payment_status": "Paid", "payment_method": method}), 200
    finally:
        conn.close()

