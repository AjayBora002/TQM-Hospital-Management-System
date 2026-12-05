"""
opd_desk_api.py -- REST API Blueprint for Department-Level OPD Token Desks.
Provides endpoints for token counters, queue check-ins, call-next, and public display boards.
"""
from flask import Blueprint, request, jsonify, session
from auth.permissions import require_permission, require_any_permission
from models import opd_desk as desk_model
from utils.exception_handler import ValidationError

opd_desk_bp = Blueprint("opd_desk_api", __name__)


@opd_desk_bp.route("/opd-desk/departments", methods=["GET"])
@require_permission("opd_desk.queue.view")
def get_desk_departments():
    """Returns list of departments assigned to current user, or all for Admin/Manager."""
    user_id = session.get("user_id")
    role = session.get("role")

    if role in ("System Administrator", "Admin", "Hospital Manager", "Demo Evaluator"):
        from database.db_manager import get_connection
        conn = get_connection()
        try:
            rows = conn.execute("SELECT department_id, name, code, location FROM departments WHERE active = 1 AND has_opd = 1 ORDER BY name").fetchall()
            return jsonify([dict(r) for r in rows]), 200
        finally:
            conn.close()

    assigned = desk_model.get_user_assigned_departments(user_id)
    return jsonify(assigned), 200


@opd_desk_bp.route("/opd-desk/search", methods=["GET"])
@require_permission("opd_desk.queue.view")
def search_appointments():
    """Search appointments for today by UHID, patient name, phone, or appointment ID."""
    q = request.args.get("q", "")
    dept_id = request.args.get("department_id")
    dept_id = int(dept_id) if dept_id and dept_id.isdigit() else None

    # Server-side scoping check if dept_id specified
    user_id = session.get("user_id")
    role = session.get("role")
    if dept_id and role == "OPD Desk Attendant":
        if not desk_model.verify_user_department_access(user_id, role, dept_id):
            return jsonify({
                "error": f"Permission denied: Not authorized for department #{dept_id}",
                "status_code": 403
            }), 403

    results = desk_model.search_appointment_for_checkin(q, department_id=dept_id)
    return jsonify(results), 200


@opd_desk_bp.route("/opd-desk/check-in", methods=["POST"])
@require_any_permission("opd_desk.checkin", "opd_desk.token.issue")
def check_in_patient():
    """Checks in patient at department desk and generates sequential token (<DEPT>-NNN)."""
    data = request.get_json() or {}
    appt_id = data.get("appointment_id")
    priority = data.get("priority", "Normal")
    user = session.get("username", "attendant")
    user_id = session.get("user_id")
    user_role = session.get("role", "OPD Desk Attendant")

    if not appt_id:
        return jsonify({"error": "appointment_id is required", "field": "appointment_id"}), 400

    try:
        res = desk_model.checkin_patient_and_issue_token(
            appointment_id=int(appt_id),
            priority=priority,
            performed_by=user,
            user_id=user_id,
            user_role=user_role
        )
        return jsonify(res), 201 if not res.get("already_queued") else 200
    except PermissionError as pe:
        return jsonify({"error": str(pe), "status_code": 403}), 403
    except ValidationError as ve:
        return jsonify({"error": ve.message, "field": ve.field}), 400
    except Exception as ex:
        return jsonify({"error": str(ex)}), 400


@opd_desk_bp.route("/opd-desk/queue", methods=["GET"])
@require_permission("opd_desk.queue.view")
def get_department_queue():
    """Returns patient queue for a department. Enforces server-side scoping."""
    dept_id = request.args.get("department_id")
    if not dept_id or not dept_id.isdigit():
        return jsonify({"error": "department_id is required"}), 400

    dept_id = int(dept_id)
    user_id = session.get("user_id")
    role = session.get("role")
    date_str = request.args.get("date")

    try:
        queue = desk_model.get_department_queue(
            department_id=dept_id,
            date_str=date_str,
            user_id=user_id,
            user_role=role
        )
        return jsonify(queue), 200
    except PermissionError as pe:
        return jsonify({"error": str(pe), "status_code": 403}), 403


@opd_desk_bp.route("/opd-desk/call-next", methods=["POST"])
@require_permission("opd_desk.checkin")
def call_next():
    """Attendant clicks Call Next: updates highest priority waiting patient to Called."""
    data = request.get_json() or {}
    dept_id = data.get("department_id")
    if not dept_id:
        return jsonify({"error": "department_id is required"}), 400

    dept_id = int(dept_id)
    user = session.get("username", "attendant")
    user_id = session.get("user_id")
    role = session.get("role")

    try:
        result = desk_model.call_next_patient(
            department_id=dept_id,
            performed_by=user,
            user_id=user_id,
            user_role=role
        )
        if not result:
            return jsonify({"message": "No patients currently waiting in queue", "called": None}), 200
        return jsonify({"message": f"Token {result['token_display']} called", "called": result}), 200
    except PermissionError as pe:
        return jsonify({"error": str(pe), "status_code": 403}), 403


@opd_desk_bp.route("/opd-desk/<int:queue_id>/status", methods=["PUT", "POST"])
@require_permission("opd_desk.checkin")
def update_status(queue_id):
    """Updates queue status: In Consultation, Completed, Skipped, Recalled, No-Show."""
    data = request.get_json() or {}
    status = data.get("status")
    if not status:
        return jsonify({"error": "status is required"}), 400

    user = session.get("username", "staff")
    try:
        desk_model.update_queue_status(queue_id, status, performed_by=user)
        return jsonify({"message": f"Token status updated to {status}", "status": status}), 200
    except ValidationError as ve:
        return jsonify({"error": ve.message, "field": ve.field}), 400


# Public Display Board JSON Endpoint (Read-only, no authentication required, NO patient names)
@opd_desk_bp.route("/display-data/<dept_code>", methods=["GET"])
def get_display_board_data(dept_code):
    """
    Public live feed for /display/<dept_code>.
    Returns now-serving token, consulting doctor name, and upcoming 5 tokens.
    Guarantees privacy: ZERO patient names.
    """
    data = desk_model.get_public_display_data(dept_code)
    if not data:
        return jsonify({"error": f"Department '{dept_code}' not found"}), 404
    return jsonify(data), 200

