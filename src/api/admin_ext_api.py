"""
admin_ext_api.py -- REST API Blueprint for TQM Quality Goals, Hospital Licences, and Biomedical Equipment Register.
"""
import os
import re
from flask import Blueprint, request, jsonify, session
from auth.permissions import require_permission, require_any_permission, has_permission
from models import admin_ext as ext_model
from utils.exception_handler import ValidationError

admin_ext_bp = Blueprint("admin_ext", __name__)

ALLOWED_LICENCE_EXTS = {".pdf", ".png", ".jpg", ".jpeg"}
MAX_LICENCE_DOC_BYTES = 2 * 1024 * 1024  # 2 MB


# ==============================================================================
# 1. TQM QUALITY GOALS
# ==============================================================================

@admin_ext_bp.route("/quality-goals", methods=["GET"])
@require_any_permission("quality.goal.manage", "quality.goal.view")
def list_quality_goals():
    role = session.get("role", "")
    can_manage = has_permission(role, "quality.goal.manage")
    goals = ext_model.list_quality_goals(summary_only=not can_manage)
    return jsonify({"goals": goals, "summary_only": not can_manage}), 200


@admin_ext_bp.route("/quality-goals/<int:goal_id>", methods=["GET"])
@require_any_permission("quality.goal.manage", "quality.goal.view")
def get_quality_goal(goal_id):
    goal = ext_model.get_quality_goal(goal_id)
    if not goal:
        return jsonify({"error": "Quality goal not found"}), 404
    return jsonify(goal), 200


@admin_ext_bp.route("/quality-goals", methods=["POST"])
@require_permission("quality.goal.manage")
def create_quality_goal():
    data = request.get_json(silent=True) or {}
    actor = session.get("username", "quality_mgr")
    try:
        goal = ext_model.create_quality_goal(data, actor)
        return jsonify(goal), 201
    except ValidationError as e:
        return jsonify({"error": e.message, "field": e.field}), 400


@admin_ext_bp.route("/quality-goals/<int:goal_id>", methods=["PUT"])
@require_permission("quality.goal.manage")
def update_quality_goal(goal_id):
    data = request.get_json(silent=True) or {}
    actor = session.get("username", "quality_mgr")
    try:
        goal = ext_model.update_quality_goal(goal_id, data, actor)
        return jsonify(goal), 200
    except ValidationError as e:
        code = 404 if "not found" in e.message.lower() else 400
        return jsonify({"error": e.message, "field": e.field}), code


# ==============================================================================
# 2. HOSPITAL LICENCES
# ==============================================================================

@admin_ext_bp.route("/licences", methods=["GET"])
@require_any_permission("admin.licence.manage", "admin.licence.view")
def list_licences():
    items = ext_model.list_licences()
    counts = ext_model.get_licence_summary_counts()
    return jsonify({"licences": items, "summary": counts}), 200


@admin_ext_bp.route("/licences/alerts", methods=["GET"])
@require_any_permission("admin.licence.manage", "admin.licence.view")
def list_licence_alerts():
    notify = request.args.get("notify", "1") in ("1", "true", "yes")
    alerts = ext_model.check_licence_alerts(create_notifications=notify)
    return jsonify({"alerts": alerts, "count": len(alerts)}), 200


@admin_ext_bp.route("/licences", methods=["POST"])
@require_permission("admin.licence.manage")
def create_licence():
    data = request.get_json(silent=True) or {}
    actor = session.get("username", "hosp_admin")
    try:
        lic = ext_model.create_licence(data, actor)
        return jsonify(lic), 201
    except ValidationError as e:
        return jsonify({"error": e.message, "field": e.field}), 400


@admin_ext_bp.route("/licences/<int:licence_id>", methods=["PUT"])
@require_permission("admin.licence.manage")
def update_licence(licence_id):
    data = request.get_json(silent=True) or {}
    actor = session.get("username", "hosp_admin")
    try:
        lic = ext_model.update_licence(licence_id, data, actor)
        return jsonify(lic), 200
    except ValidationError as e:
        code = 404 if "not found" in e.message.lower() else 400
        return jsonify({"error": e.message, "field": e.field}), code


@admin_ext_bp.route("/licences/<int:licence_id>/renew", methods=["POST"])
@require_permission("admin.licence.manage")
def renew_licence(licence_id):
    data = request.get_json(silent=True) or {}
    actor = session.get("username", "hosp_admin")
    try:
        lic = ext_model.renew_licence(
            licence_id,
            data.get("valid_until"),
            actor,
            new_licence_no=data.get("licence_no"),
            note=data.get("note"),
        )
        return jsonify(lic), 200
    except ValidationError as e:
        code = 404 if "not found" in e.message.lower() else 400
        return jsonify({"error": e.message, "field": e.field}), code


@admin_ext_bp.route("/licences/<int:licence_id>/document", methods=["POST"])
@require_permission("admin.licence.manage")
def upload_licence_document(licence_id):
    if "file" not in request.files:
        return jsonify({"error": "No file uploaded"}), 400
    f = request.files["file"]
    fname = os.path.basename(f.filename or "")
    ext = os.path.splitext(fname)[1].lower()
    if ext not in ALLOWED_LICENCE_EXTS:
        return jsonify({"error": f"Unsupported file type '{ext}'. Allowed: {sorted(ALLOWED_LICENCE_EXTS)}"}), 400
    content = f.read()
    if len(content) > MAX_LICENCE_DOC_BYTES:
        return jsonify({"error": "File exceeds 2 MB limit"}), 400

    safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", fname)
    base_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "data", "licence_docs")
    os.makedirs(base_dir, exist_ok=True)
    rel_name = f"lic_{licence_id}_{safe_name}"
    with open(os.path.join(base_dir, rel_name), "wb") as out:
        out.write(content)

    actor = session.get("username", "hosp_admin")
    try:
        lic = ext_model.update_licence(licence_id, {"document_ref": rel_name}, actor)
        return jsonify(lic), 200
    except ValidationError as e:
        return jsonify({"error": e.message}), 404


# ==============================================================================
# 3. BIOMEDICAL EQUIPMENT REGISTER
# ==============================================================================

@admin_ext_bp.route("/equipment", methods=["GET"])
@require_any_permission("support.equipment.manage", "support.equipment.view")
def list_equipment():
    dept_id = request.args.get("department_id")
    cat = request.args.get("category")
    status = request.args.get("status")
    due_soon = request.args.get("due_soon") in ("1", "true", "yes")
    items = ext_model.list_equipment(dept_id, cat, status, due_soon)
    return jsonify({"equipment": items, "count": len(items)}), 200


@admin_ext_bp.route("/equipment/alerts", methods=["GET"])
@require_any_permission("support.equipment.manage", "support.equipment.view")
def list_equipment_alerts():
    days = int(request.args.get("days", 30))
    alerts = ext_model.get_equipment_alerts(days=days)
    critical_oos = ext_model.get_critical_out_of_service()
    return jsonify({"alerts": alerts, "critical_out_of_service": critical_oos}), 200


@admin_ext_bp.route("/equipment/<int:equip_id>", methods=["GET"])
@require_any_permission("support.equipment.manage", "support.equipment.view")
def get_equipment(equip_id):
    detail = ext_model.get_equipment_detail(equip_id)
    if not detail:
        return jsonify({"error": "Equipment not found"}), 404
    return jsonify(detail), 200


@admin_ext_bp.route("/equipment", methods=["POST"])
@require_permission("support.equipment.manage")
def create_equipment():
    data = request.get_json(silent=True) or {}
    actor = session.get("username", "biomed_eng")
    try:
        item = ext_model.create_equipment(data, actor)
        return jsonify(item), 201
    except ValidationError as e:
        return jsonify({"error": e.message, "field": e.field}), 400


@admin_ext_bp.route("/equipment/<int:equip_id>", methods=["PUT"])
@require_permission("support.equipment.manage")
def update_equipment(equip_id):
    data = request.get_json(silent=True) or {}
    actor = session.get("username", "biomed_eng")
    try:
        item = ext_model.update_equipment(equip_id, data, actor)
        return jsonify(item), 200
    except ValidationError as e:
        code = 404 if "not found" in e.message.lower() else 400
        return jsonify({"error": e.message, "field": e.field}), code


@admin_ext_bp.route("/equipment/<int:equip_id>/status", methods=["PUT"])
@require_permission("support.equipment.manage")
def change_equipment_status(equip_id):
    data = request.get_json(silent=True) or {}
    actor = session.get("username", "biomed_eng")
    try:
        item = ext_model.change_equipment_status(equip_id, data.get("status"), data.get("reason"), actor)
        return jsonify(item), 200
    except ValidationError as e:
        code = 404 if "not found" in e.message.lower() else 400
        return jsonify({"error": e.message, "field": e.field}), code


@admin_ext_bp.route("/equipment/<int:equip_id>/maintenance", methods=["POST"])
@require_permission("support.equipment.manage")
def log_equipment_maintenance(equip_id):
    data = request.get_json(silent=True) or {}
    actor = session.get("username", "biomed_eng")
    try:
        item = ext_model.log_maintenance_or_calibration(equip_id, data, actor)
        return jsonify(item), 201
    except ValidationError as e:
        code = 404 if "not found" in e.message.lower() else 400
        return jsonify({"error": e.message, "field": e.field}), code


@admin_ext_bp.route("/equipment/<int:equip_id>/calibrate", methods=["POST"])
@require_permission("support.equipment.manage")
def record_equipment_calibration(equip_id):
    data = dict(request.get_json(silent=True) or {})
    data["type"] = "Calibration"
    actor = session.get("username", "biomed_eng")
    try:
        item = ext_model.log_maintenance_or_calibration(equip_id, data, actor)
        return jsonify(item), 201
    except ValidationError as e:
        code = 404 if "not found" in e.message.lower() else 400
        return jsonify({"error": e.message, "field": e.field}), code
