"""
medicines.py -- Drug Formulary reference & admin master REST API endpoints with RBAC.
Pharmacy stock/dispensing/expiry management is out of scope in this version.
"""
from flask import Blueprint, request, jsonify, session
import models.medicine as medicine_model
from auth.permissions import require_permission, require_any_permission
from .helpers import rows_to_list

medicines_bp = Blueprint("medicines", __name__)


@medicines_bp.route("/formulary", methods=["GET"])
@require_any_permission("clinical.prescription.view", "admin.masters.manage")
def get_formulary():
    q = request.args.get("q")
    rows = medicine_model.list_formulary(query=q)
    return jsonify(rows_to_list(rows)), 200


@medicines_bp.route("/formulary", methods=["POST"])
@require_permission("admin.masters.manage")
def create_formulary_item():
    data = request.json or {}
    user = session.get("username", "admin")
    new_id = medicine_model.add_formulary(
        name=data.get("name"),
        form=data.get("form", "Tablet"),
        strength=data.get("strength", ""),
        category=data.get("category", "General"),
        allergy_class=data.get("allergy_class", "None"),
        performed_by=user,
    )
    return jsonify({"formulary_id": new_id, "status": "created"}), 201


@medicines_bp.route("/formulary/<int:formulary_id>", methods=["PUT"])
@require_permission("admin.masters.manage")
def update_formulary_item(formulary_id):
    data = request.json or {}
    user = session.get("username", "admin")
    medicine_model.update_formulary(
        formulary_id=formulary_id,
        name=data.get("name"),
        form=data.get("form", "Tablet"),
        strength=data.get("strength", ""),
        category=data.get("category", "General"),
        allergy_class=data.get("allergy_class", "None"),
        performed_by=user,
    )
    return jsonify({"status": "updated"}), 200


@medicines_bp.route("/formulary/<int:formulary_id>", methods=["DELETE"])
@require_permission("admin.masters.manage")
def delete_formulary_item(formulary_id):
    user = session.get("username", "admin")
    medicine_model.delete_formulary(formulary_id, performed_by=user)
    return jsonify({"status": "deleted"}), 200
