"""
clinical_orders.py -- REST API Blueprint for Doctor Clinical Orders to Nursing Station with RBAC.
"""
from flask import Blueprint, request, jsonify, session
from models import clinical_order as order_model
from auth.permissions import require_permission, require_any_permission, enforce_patient_scope

clinical_orders_bp = Blueprint("clinical_orders_api", __name__)


@clinical_orders_bp.route("/clinical-orders", methods=["GET"])
@require_any_permission("clinical.summary.view", "clinical.soap_note.view", "clinical.vitals.view", "clinical.mar.view", "clinical.order.view", "clinical.prescription.view", "inpatient.bed.view", "inpatient.admission.view", "ot.view")
def get_orders():
    patient_id = request.args.get("patient_id")
    ward_id = request.args.get("ward_id")
    status = request.args.get("status")
    urgency = request.args.get("urgency")

    orders = order_model.list_orders(
        patient_id=int(patient_id) if patient_id else None,
        ward_id=int(ward_id) if ward_id else None,
        status=status,
        urgency=urgency
    )
    if session.get("role") == "Nurse":
        from database.db_manager import get_connection
        conn = get_connection()
        try:
            uname = session.get("username", "")
            orders = [o for o in orders if o.get("patient_id") and enforce_patient_scope(conn, o["patient_id"], "Nurse", uname)]
        finally:
            conn.close()
    return jsonify(orders), 200


@clinical_orders_bp.route("/clinical-orders", methods=["POST"])
@require_permission("clinical.order.create")
def place_order():
    data = request.get_json() or {}
    doctor_name = session.get("full_name", data.get("doctor_name", "Dr. Rajesh Sharma"))
    from auth.permissions import resolve_session_doctor_id, AuthorMismatchError
    from database.db_manager import get_connection
    conn = get_connection()
    try:
        doctor_id = resolve_session_doctor_id(conn, data.get("doctor_id"))
    except AuthorMismatchError as e:
        return jsonify({"error": str(e), "code": "AUTHOR_MISMATCH"}), 403
    finally:
        conn.close()
    patient_id = int(data.get("patient_id"))
    order_type = data.get("order_type")
    order_text = data.get("order_text")
    urgency = data.get("urgency", "Routine")
    ward_id = data.get("ward_id")
    bed_number = data.get("bed_number")

    new_id = order_model.create_order(
        patient_id=patient_id,
        doctor_id=doctor_id,
        doctor_name=doctor_name,
        order_type=order_type,
        order_text=order_text,
        urgency=urgency,
        ward_id=int(ward_id) if ward_id else None,
        bed_number=bed_number,
        performed_by=session.get("username", "doctor")
    )
    return jsonify({"message": "Clinical order placed", "order_id": new_id}), 201


@clinical_orders_bp.route("/clinical-orders/<int:order_id>/acknowledge", methods=["POST"])
@require_permission("clinical.order.acknowledge")
def acknowledge_order(order_id):
    nurse_name = session.get("full_name", "Sister Sunita Patel")
    order_model.acknowledge_order(order_id, nurse_name=nurse_name)
    return jsonify({"message": "Order acknowledged by nursing station"}), 200


@clinical_orders_bp.route("/clinical-orders/<int:order_id>/complete", methods=["POST"])
@require_any_permission("clinical.soap_note.edit_own", "clinical.diagnosis.edit", "clinical.order.acknowledge", "clinical.mar.administer", "clinical.discharge.decide")
def complete_order(order_id):
    data = request.get_json() or {}
    nurse_name = session.get("full_name", "Sister Sunita Patel")
    notes = data.get("execution_notes", "")
    order_model.complete_order(order_id, nurse_name=nurse_name, execution_notes=notes)
    return jsonify({"message": "Clinical order executed and documented"}), 200
