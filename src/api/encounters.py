"""
encounters.py -- REST API Blueprint for SOAP Notes & Clinical Consultations with RBAC.
"""
from flask import Blueprint, request, jsonify, session
from models import encounter as encounter_model
from auth.permissions import require_permission, require_any_permission

encounters_bp = Blueprint("encounters_api", __name__)


@encounters_bp.route("/encounters/templates", methods=["GET"])
@require_any_permission("clinical.summary.view", "clinical.soap_note.view", "clinical.vitals.view", "clinical.mar.view", "clinical.order.view", "clinical.prescription.view")
def get_specialty_templates():
    return jsonify(encounter_model.SPECIALTY_TEMPLATES), 200


@encounters_bp.route("/encounters/patient/<int:patient_id>", methods=["GET"])
@require_any_permission("clinical.summary.view", "clinical.soap_note.view", "clinical.vitals.view", "clinical.mar.view", "clinical.order.view", "clinical.prescription.view")
def get_patient_encounters(patient_id):
    role = session.get("role", "")
    username = session.get("username", "")
    if role:
        from auth.permissions import enforce_patient_scope
        from database.db_manager import get_connection
        conn = get_connection()
        try:
            if not enforce_patient_scope(conn, patient_id, role, username):
                return jsonify({"error": "Patient not found"}), 404
        finally:
            conn.close()
    history = encounter_model.get_patient_encounters(patient_id)
    return jsonify(history), 200


@encounters_bp.route("/encounters", methods=["POST"])
@require_permission("clinical.soap_note.create")
def post_encounter():
    data = request.get_json() or {}
    pat_id = int(data.get("patient_id"))
    from auth.permissions import resolve_session_doctor_id, AuthorMismatchError
    from database.db_manager import get_connection
    conn = get_connection()
    try:
        doc_id = resolve_session_doctor_id(conn, data.get("doctor_id"))
    except AuthorMismatchError as e:
        return jsonify({"error": str(e), "code": "AUTHOR_MISMATCH"}), 403
    finally:
        conn.close()
    appt_id = data.get("appointment_id")
    chief = data.get("chief_complaint", "")
    history = data.get("history_illness", "")
    exam = data.get("examination", "")
    diag = data.get("diagnosis", "")
    plan = data.get("plan", "")
    notes = data.get("doctor_notes", "")
    follow_up = data.get("follow_up_date")
    specialty = data.get("specialty", "General SOAP")
    specialty_data = data.get("specialty_data", {})
    user = session.get("username", "doctor")

    enc_id = encounter_model.create_encounter(
        patient_id=pat_id,
        doctor_id=doc_id,
        chief_complaint=chief,
        diagnosis=diag,
        appointment_id=int(appt_id) if appt_id else None,
        history_illness=history,
        examination=exam,
        plan=plan,
        doctor_notes=notes,
        follow_up_date=follow_up,
        specialty=specialty,
        specialty_data=specialty_data,
        diagnoses=data.get("diagnoses"),
        performed_by=user
    )
    return jsonify({"message": "Consultation record saved", "encounter_id": enc_id, "specialty": specialty}), 201


@encounters_bp.route("/follow-ups", methods=["GET"])
@require_any_permission("clinical.followup.manage", "front_office.followup.view")
def list_follow_ups():
    from database.db_manager import get_connection
    role = session.get("role", "")
    status_f = request.args.get("status", "").strip()
    dept_f = request.args.get("department", "").strip()
    doc_f = request.args.get("doctor_id")
    conn = get_connection()
    try:
        encounter_model.sync_due_followup_notifications(conn)
        conn.commit()
        sql = """
            SELECT f.*, p.full_name AS patient_name, p.uhid, p.phone AS patient_phone,
                   d.full_name AS doctor_name, d.department
            FROM follow_ups f
            JOIN patients p ON p.patient_id = f.patient_id
            JOIN doctors d ON d.doctor_id = f.doctor_id
            WHERE 1=1
        """
        params = []
        if role in ("Doctor", "Telemedicine Doctor"):
            uname = session.get("username", "")
            uid = session.get("user_id")
            drow = None
            if uid:
                ucols = {r["name"] for r in conn.execute("PRAGMA table_info(doctors)").fetchall()}
                if "user_id" in ucols:
                    drow = conn.execute("SELECT doctor_id FROM doctors WHERE user_id = ? LIMIT 1", (uid,)).fetchone()
            if not drow and uname:
                drow = conn.execute(
                    "SELECT d.doctor_id FROM doctors d JOIN users u ON LOWER(u.full_name)=LOWER(d.full_name) WHERE u.username = ? LIMIT 1",
                    (uname,),
                ).fetchone()
            if drow:
                sql += " AND f.doctor_id = ?"
                params.append(drow["doctor_id"])
            elif doc_f:
                sql += " AND f.doctor_id = ?"
                params.append(int(doc_f))
        else:
            if role == "OPD Desk Attendant":
                from models import opd_desk as desk_model
                depts = sorted(desk_model.get_user_department_names(session.get("user_id")))
                if not depts:
                    return jsonify([]), 200
                ph = ",".join("?" for _ in depts)
                sql += f" AND LOWER(TRIM(d.department)) IN ({ph})"
                params.extend(depts)
            if doc_f:
                sql += " AND f.doctor_id = ?"
                params.append(int(doc_f))
            if dept_f:
                sql += " AND d.department = ?"
                params.append(dept_f)
        if status_f:
            sql += " AND f.status = ?"
            params.append(status_f)
        sql += " ORDER BY f.due_date ASC, f.follow_up_id DESC"
        rows = conn.execute(sql, tuple(params)).fetchall()
        return jsonify([dict(r) for r in rows]), 200
    finally:
        conn.close()


@encounters_bp.route("/follow-ups/<int:follow_up_id>/status", methods=["PUT"])
@require_any_permission("clinical.followup.manage", "front_office.followup.view")
def update_follow_up_status(follow_up_id):
    from database.db_manager import get_connection, log_audit
    data = request.get_json() or {}
    new_status = (data.get("status") or "").strip()
    if new_status not in ("Planned", "Booked", "Completed", "Missed", "Cancelled"):
        return jsonify({"error": "Invalid follow-up status"}), 400
    appt_id = data.get("appointment_id")
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM follow_ups WHERE follow_up_id = ?", (follow_up_id,)).fetchone()
        if not row:
            return jsonify({"error": "Follow-up not found"}), 404
        conn.execute(
            "UPDATE follow_ups SET status = ?, appointment_id = COALESCE(?, appointment_id) WHERE follow_up_id = ?",
            (new_status, int(appt_id) if appt_id else None, follow_up_id),
        )
        log_audit(conn, "follow_ups", follow_up_id, "UPDATE", f"Follow-up #{follow_up_id} status -> {new_status}", session.get("username", "staff"))
        conn.commit()
        return jsonify({"follow_up_id": follow_up_id, "status": new_status}), 200
    finally:
        conn.close()
