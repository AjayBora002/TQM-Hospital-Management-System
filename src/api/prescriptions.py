"""
prescriptions.py -- REST API Blueprint for Prescriptions, Safety Verification, and Pharmacy Dispensing.
"""
from flask import Blueprint, request, jsonify, session
from models import prescription as prescription_model
from auth.permissions import require_permission
from utils.exception_handler import ValidationError

prescriptions_bp = Blueprint("prescriptions", __name__)


@prescriptions_bp.route("/prescriptions", methods=["GET"])
@require_permission("clinical", "view")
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
@require_permission("clinical", "view")
def print_prescription(prescription_id):
    """Returns printable prescription details for outside pharmacy fulfillment."""
    rx_list = prescription_model.list_prescriptions()
    rx = next((r for r in rx_list if r["prescription_id"] == prescription_id), None)
    if not rx:
        return jsonify({"error": f"Prescription #{prescription_id} not found"}), 404
    return jsonify({
        "prescription": rx,
        "hospital_name": "Apex Multi-Specialty Hospital",
        "notice": "Prescription valid for fulfillment at licensed external retail pharmacies.",
        "printable": True
    }), 200


@prescriptions_bp.route("/prescriptions", methods=["POST"])
@require_permission("clinical", "create")
def create_prescription():
    data = request.get_json() or {}
    user = session.get("username", "doctor_user")
    try:
        rx_id = prescription_model.create_prescription(
            patient_id=int(data.get("patient_id")),
            doctor_id=int(data.get("doctor_id")),
            medicine_id=int(data.get("medicine_id")),
            dosage=data.get("dosage", ""),
            frequency=data.get("frequency", ""),
            duration_days=int(data.get("duration_days", 5)),
            instructions=data.get("instructions", ""),
            appointment_id=data.get("appointment_id"),
            prescribed_date=data.get("prescribed_date"),
            performed_by=user
        )
        return jsonify({"message": "Prescription created successfully", "prescription_id": rx_id}), 201
    except (TypeError, ValueError) as e:
        return jsonify({"error": f"Invalid input parameter: {e}"}), 400
    except ValidationError as e:
        return jsonify({"error": e.message, "field": e.field}), 400


@prescriptions_bp.route("/prescriptions/<int:prescription_id>/dispense", methods=["POST"])
@require_permission("clinical", "edit")
def dispense_prescription(prescription_id):
    user = session.get("username", "clinical_user")
    try:
        prescription_model.dispense_prescription(prescription_id, performed_by=user)
        return jsonify({"message": f"Prescription #{prescription_id} marked as completed for outside fulfillment"}), 200
    except ValidationError as e:
        return jsonify({"error": e.message, "field": e.field}), 400
