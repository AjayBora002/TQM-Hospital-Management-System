"""
audit.py -- Audit log and defect checksheet REST API endpoints with RBAC.
"""
from flask import Blueprint, request, jsonify
import models.audit as audit_model
from database.db_manager import verify_audit_hash_chain
from auth.permissions import require_permission, require_any_permission
from .helpers import rows_to_list

audit_bp = Blueprint("audit", __name__)


@audit_bp.route("/audit", methods=["GET"])
@require_any_permission("admin.logs.view", "admin.health.view", "admin.users.manage", "admin.masters.manage", "governance.approval.manage", "quality.view", "quality.spc_fmea.view", "compliance.audit.view", "compliance.consent.view")
def get_audit():
    rows = audit_model.list_audit(
        limit=int(request.args.get("limit", 250)),
        table_name=request.args.get("table_name"),
        action=request.args.get("action"),
        performed_by=request.args.get("performed_by"),
        date_prefix=request.args.get("date"),
    )
    return jsonify(rows_to_list(rows))


@audit_bp.route("/audit/verify", methods=["GET"])
@require_any_permission("admin.logs.view", "admin.health.view", "admin.users.manage", "admin.masters.manage", "governance.approval.manage", "quality.view", "quality.spc_fmea.view", "compliance.audit.view", "compliance.consent.view")
def verify_audit():
    res = verify_audit_hash_chain()
    return jsonify(res), 200 if res.get("valid") else 500


@audit_bp.route("/defects", methods=["GET"])
@require_any_permission("quality.view", "quality.spc_fmea.view")
def get_defects():
    return jsonify(rows_to_list(audit_model.list_defects()))


@audit_bp.route("/defects", methods=["POST"])
@require_any_permission("quality.incident.manage", "quality.capa.manage", "quality.audit.manage", "quality.feedback.manage", "quality.safety_net.manage")
def create_defect():
    data = request.json or {}
    audit_model.add_defect(
        category=data.get("category"),
        description=data.get("description"),
        severity=data.get("severity")
    )
    return jsonify({"status": "created"}), 201
