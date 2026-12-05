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
        performed_by=user
    )
    return jsonify({"message": "Consultation record saved", "encounter_id": enc_id, "specialty": specialty}), 201
