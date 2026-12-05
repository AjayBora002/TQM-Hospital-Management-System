"""
prescriptions.py -- REST API Blueprint for Prescriptions, Safety Verification, and Pharmacy Dispensing.
"""
from flask import Blueprint, request, jsonify, session
from models import prescription as prescription_model
from auth.permissions import require_permission, require_any_permission
from utils.exception_handler import ValidationError

prescriptions_bp = Blueprint("prescriptions", __name__)


@prescriptions_bp.route("/prescriptions", methods=["GET"])
@require_permission("clinical.prescription.view")
def list_prescriptions():
    patient_id = request.args.get("patient_id")
    active_only = request.args.get("active_only") in ["1", "true", "True"]
    try:
        pid = int(patient_id) if patient_id else None
    except ValueError:
        pid = None

    rx_list = prescription_model.list_prescriptions(patient_id=pid, active_only=active_only)
    return jsonify(rx_list), 200


@prescriptions_bp.route("/prescriptions/<int:prescription_id>/print", methods=["GET"])
@require_any_permission("clinical.summary.view", "clinical.soap_note.view", "clinical.vitals.view", "clinical.mar.view", "clinical.order.view", "clinical.prescription.view")
def print_prescription(prescription_id):
    """Returns printable prescription details for external fulfillment."""
    rx_list = prescription_model.list_prescriptions()
    rx = next((r for r in rx_list if r["prescription_id"] == prescription_id), None)
    if not rx:
        return jsonify({"error": f"Prescription #{prescription_id} not found"}), 404
    from models.hospital_profile import get_profile
    prof = get_profile()
    return jsonify({
        "prescription": rx,
        "hospital_name": prof.get("hospital_name") or "Hospital Management System",
        "hospital_address": prof.get("address") or "",
        "hospital_phone": prof.get("phone") or "",
        "hospital_registration_no": prof.get("registration_no") or "",
        "notice": "Medicines to be purchased from the pharmacy of the patient's choice",
        "printable": True
    }), 200


@prescriptions_bp.route("/prescriptions", methods=["POST"])
@require_permission("clinical.prescription.create")
def create_prescription():
    data = request.get_json() or {}
    user = session.get("username", "doctor_user")
    from auth.permissions import resolve_session_doctor_id, AuthorMismatchError
    from database.db_manager import get_connection
    conn = get_connection()
    try:
        resolved_doc_id = resolve_session_doctor_id(conn, data.get("doctor_id"))
    except AuthorMismatchError as e:
        return jsonify({"error": str(e), "code": "AUTHOR_MISMATCH"}), 403
    finally:
        conn.close()
    try:
        rx_id = prescription_model.create_prescription(
            patient_id=int(data.get("patient_id")),
            doctor_id=resolved_doc_id,
            medicine_id=int(data.get("medicine_id")),
            dosage=data.get("dosage", ""),
            frequency=data.get("frequency", ""),
            duration_days=int(data.get("duration_days", 5)),
            instructions=data.get("instructions", ""),
            appointment_id=data.get("appointment_id"),
            prescribed_date=data.get("prescribed_date"),
            performed_by=user,
            override_reason=data.get("override_reason", "")
        )
        return jsonify({"message": "Prescription created successfully", "prescription_id": rx_id}), 201
    except prescription_model.PrescribingSafetyConflict as e:
        return jsonify({
            "error": str(e),
            "requires_override": True,
            "alerts": e.alerts,
        }), 409
    except (TypeError, ValueError) as e:
        return jsonify({"error": f"Invalid input parameter: {e}"}), 400
    except ValidationError as e:
        return jsonify({"error": e.message, "field": e.field}), 400
