"""
system.py -- REST API Blueprint for Hospital Profile Settings, System Administration & Automated Backups.
"""
import os
import sqlite3
from flask import Blueprint, jsonify, request, session
from utils.backup_service import (
    backup_database,
    list_backups,
    get_backup_dir,
    get_backup_settings,
    update_backup_settings,
)
from models import hospital_profile as profile_model
from auth.permissions import require_permission, require_any_permission
from utils.exception_handler import ValidationError

system_bp = Blueprint("system", __name__)


@system_bp.route("/hospital-profile", methods=["GET"])
@require_permission("dashboard.view")
def fetch_hospital_profile():
    """Returns configured hospital profile metadata for UI headers and printables."""
    return jsonify(profile_model.get_profile()), 200


@system_bp.route("/hospital-profile", methods=["PUT"])
@require_any_permission("admin.users.manage", "admin.roles.manage", "admin.masters.manage", "admin.settings.manage", "admin.backups.manage")
def save_hospital_profile():
    data = request.get_json() or {}
    user = session.get("username", "admin")
    try:
        updated = profile_model.update_profile(data, performed_by=user)
        return jsonify({"message": "Hospital profile updated", "profile": updated}), 200
    except ValidationError as err:
        return jsonify({"error": err.message, "field": err.field}), 400


@system_bp.route("/system/backup", methods=["POST"])
@require_any_permission("admin.users.manage", "admin.masters.manage", "admin.backups.manage")
def trigger_backup():
    user = session.get("username", "admin")
    result = backup_database(performed_by=user)
    return jsonify({
        "message": "Database backup completed successfully",
        "backup": result
    }), 200


@system_bp.route("/system/backups", methods=["GET"])
@require_any_permission("admin.logs.view", "admin.health.view", "admin.users.manage", "admin.masters.manage", "governance.approval.manage")
def get_backups():
    backups = list_backups()
    return jsonify(backups), 200


@system_bp.route("/system/backup-settings", methods=["GET"])
@require_any_permission("admin.logs.view", "admin.health.view", "admin.users.manage", "admin.masters.manage", "governance.approval.manage")
def get_backup_policy():
    return jsonify(get_backup_settings()), 200


@system_bp.route("/system/backup-settings", methods=["PUT"])
@require_any_permission("admin.users.manage", "admin.roles.manage", "admin.masters.manage", "admin.settings.manage", "admin.backups.manage")
def save_backup_policy():
    data = request.get_json() or {}
    user = session.get("username", "admin")
    try:
        updated = update_backup_settings(
            auto_enabled=data.get("auto_enabled", 1),
            interval_minutes=data.get("interval_minutes", 360),
            retention_count=data.get("retention_count", 15),
            performed_by=user,
        )
        return jsonify({"message": "Backup retention & schedule updated", "settings": updated}), 200
    except ValidationError as err:
        return jsonify({"error": err.message, "field": err.field}), 400


@system_bp.route("/system/backups/<path:filename>/verify", methods=["POST"])
@require_any_permission("admin.logs.view", "admin.health.view", "admin.users.manage", "admin.masters.manage", "governance.approval.manage")
def verify_backup_file(filename):
    safe_name = os.path.basename(filename)
    if safe_name != filename or not safe_name.startswith("hms_backup_") or not safe_name.endswith(".db"):
        return jsonify({"error": "Invalid backup filename"}), 400
    fpath = os.path.join(get_backup_dir(), safe_name)
    if not os.path.exists(fpath):
        return jsonify({"error": "Backup file not found"}), 404
    conn = sqlite3.connect(fpath)
    try:
        res = conn.execute("PRAGMA integrity_check").fetchone()
        ok = bool(res and str(res[0]).lower() == "ok")
        return jsonify({"filename": safe_name, "integrity_ok": ok, "result": res[0] if res else "unknown"}), 200 if ok else 500
    finally:
        conn.close()


@system_bp.route("/system/restore-request", methods=["POST"])
@require_any_permission("admin.users.manage", "admin.masters.manage", "admin.backups.manage")
def request_backup_restore():
    data = request.get_json() or {}
    filename = os.path.basename((data.get("filename") or "").strip())
    if not filename or not filename.startswith("hms_backup_") or not filename.endswith(".db"):
        return jsonify({"error": "Valid backup filename is required"}), 400
    fpath = os.path.join(get_backup_dir(), filename)
    if not os.path.exists(fpath):
        return jsonify({"error": "Backup file not found"}), 404

    from database.db_manager import get_connection
    from api.governance_sod_api import queue_pending_approval
    conn = get_connection()
    try:
        aid = queue_pending_approval(
            conn,
            "RESTORE_BACKUP",
            "system_backup",
            None,
            {"filename": filename, "reason": (data.get("reason") or "").strip()},
            session.get("username", "admin"),
            session.get("role", "System Administrator"),
        )
        conn.commit()
        return jsonify({
            "pending_approval": True,
            "approval_id": aid,
            "message": f"Backup restore for '{filename}' queued for four-eyes approval",
        }), 202
    finally:
        conn.close()
