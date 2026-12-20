"""
admissions.py -- REST API Blueprint for Inpatient Admission, Bed Allocation, and Discharge.
"""
from flask import Blueprint, request, jsonify, session, Response
from models import admission as admission_model
from auth.permissions import require_permission, require_any_permission
from utils.exception_handler import ValidationError, ConflictError

admissions_bp = Blueprint("admissions", __name__)


@admissions_bp.route("/admissions", methods=["GET"])
@require_any_permission("inpatient.bed.view", "inpatient.admission.view", "ot.view")
def list_admissions():
    active_only = request.args.get("active_only") in ["1", "true", "True"]
    admissions = admission_model.list_admissions(active_only=active_only)
    return jsonify(admissions), 200


@admissions_bp.route("/admissions", methods=["POST"])
@require_permission("inpatient.admission.create")
def admit_patient():
    data = request.get_json() or {}
    user = session.get("username", "front_desk_user")
    try:
        adm_id = admission_model.admit_patient(
            patient_id=int(data.get("patient_id")),
            room_id=int(data.get("room_id")),
            admission_date=data.get("admission_date"),
            diagnosis=data.get("diagnosis", ""),
            performed_by=user
        )
        return jsonify({"message": "Patient admitted successfully", "admission_id": adm_id}), 201
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid patient or room identifier"}), 400
    except ConflictError as e:
        return jsonify({"error": e.message, "field": e.field}), 409
    except ValidationError as e:
        return jsonify({"error": e.message, "field": e.field}), 400


@admissions_bp.route("/admissions/<int:admission_id>/discharge", methods=["POST"])
@require_permission("inpatient.admission.discharge")
def discharge_patient(admission_id):
    data = request.get_json() or {}
    user = session.get("username", "front_desk_user")
    try:
        res = admission_model.discharge_admission(
            admission_id=admission_id,
            discharge_date=data.get("discharge_date"),
            discharge_notes=data.get("discharge_notes", ""),
            room_status_after=data.get("room_status_after", "Available"),
            performed_by=user
        )
        return jsonify({"message": "Patient discharged successfully", "details": res}), 200
    except ValidationError as e:
        return jsonify({"error": e.message, "field": e.field}), 400


@admissions_bp.route("/admissions/patient/<int:patient_id>", methods=["GET"])
@require_any_permission("inpatient.bed.view", "inpatient.admission.view", "ot.view")
def get_patient_admissions(patient_id):
    stays = admission_model.get_patient_admissions(patient_id)
    active = admission_model.get_active_admission(patient_id)
    return jsonify({"stays": stays, "active_stay": active}), 200


@admissions_bp.route("/admissions/<int:admission_id>/discharge-summary", methods=["GET"])
@require_any_permission("inpatient.bed.view", "inpatient.admission.view", "ot.view")
def get_discharge_summary(admission_id):
    from utils.report_generator import generate_discharge_summary_html
    try:
        html = generate_discharge_summary_html(admission_id)
        return Response(html, mimetype="text/html")
    except Exception as e:
        return jsonify({"error": str(e)}), 404


@admissions_bp.route("/admissions/<int:admission_id>/approve-discharge-summary", methods=["POST"])
@require_any_permission("clinical.soap_note.edit", "clinical.soap_note.create")
def approve_discharge_summary(admission_id):
    """Doctor sign-off on an IPD discharge summary."""
    from datetime import datetime
    from database.db_manager import get_connection, log_audit
    data = request.get_json() or {}
    notes = (data.get("notes") or "").strip()
    doctor_name = session.get("full_name") or session.get("username") or "Doctor"
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = get_connection()
    try:
        row = conn.execute("SELECT admission_id FROM admissions WHERE admission_id = ?", (admission_id,)).fetchone()
        if not row:
            return jsonify({"error": f"Admission #{admission_id} not found"}), 404
        conn.execute(
            """UPDATE admissions
               SET discharge_summary_approved = 1,
                   discharge_summary_approved_by = ?,
                   discharge_summary_approved_at = ?,
                   discharge_summary_notes = COALESCE(NULLIF(?, ''), discharge_summary_notes)
               WHERE admission_id = ?""",
            (doctor_name, now_str, notes, admission_id),
        )
        log_audit(conn, "admissions", admission_id, "UPDATE", f"Discharge summary approved by {doctor_name}", doctor_name)
        conn.commit()
        return jsonify({
            "message": "Discharge summary approved",
            "admission_id": admission_id,
            "approved_by": doctor_name,
            "approved_at": now_str,
        }), 200
    finally:
        conn.close()
