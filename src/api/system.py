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


@system_bp.route("/system/downtime", methods=["GET"])
@require_any_permission("admin.logs.view", "admin.health.view", "admin.users.manage", "admin.masters.manage", "governance.approval.manage", "admin.backups.manage")
def list_downtime_logs():
    """List IT downtime & contingency recovery events."""
    from database.db_manager import get_connection
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM it_downtime_logs ORDER BY downtime_id DESC").fetchall()
        return jsonify([dict(r) for r in rows]), 200
    finally:
        conn.close()


@system_bp.route("/system/downtime", methods=["POST"])
@require_any_permission("admin.users.manage", "admin.masters.manage", "admin.backups.manage")
def start_downtime_event():
    """Record an IT downtime / contingency protocol activation."""
    from datetime import datetime
    from database.db_manager import get_connection, log_audit
    data = request.get_json() or {}
    title = (data.get("title") or "").strip()
    if not title:
        return jsonify({"error": "Downtime title/reason is required"}), 400
    dtype = (data.get("downtime_type") or "Planned Maintenance").strip()
    paper_ref = (data.get("paper_backup_ref") or "").strip()
    notes = (data.get("notes") or "").strip()
    actor = session.get("username", "admin")
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = get_connection()
    try:
        cur = conn.execute(
            """INSERT INTO it_downtime_logs
               (title, downtime_type, started_at, status, paper_backup_ref, logged_by, notes, created_at)
               VALUES (?, ?, ?, 'Active', ?, ?, ?, ?)""",
            (title, dtype, now_str, paper_ref or None, actor, notes or None, now_str),
        )
        did = cur.lastrowid
        log_audit(conn, "it_downtime_logs", did, "INSERT", f"IT Downtime started: {title} ({dtype})", actor)
        conn.commit()
        return jsonify({"message": "IT downtime event logged", "downtime_id": did, "status": "Active"}), 201
    finally:
        conn.close()


@system_bp.route("/system/downtime/<int:downtime_id>/resolve", methods=["PUT"])
@require_any_permission("admin.users.manage", "admin.masters.manage", "admin.backups.manage")
def resolve_downtime_event(downtime_id):
    """Resolve an IT downtime event and record post-outage back-entry count."""
    from datetime import datetime
    from database.db_manager import get_connection, log_audit
    data = request.get_json() or {}
    back_entries = int(data.get("back_entry_count") or 0)
    notes = (data.get("notes") or "").strip()
    actor = session.get("username", "admin")
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM it_downtime_logs WHERE downtime_id = ?", (downtime_id,)).fetchone()
        if not row:
            return jsonify({"error": f"Downtime event #{downtime_id} not found"}), 404
        conn.execute(
            """UPDATE it_downtime_logs
               SET status = 'Resolved', ended_at = ?, resolved_by = ?, back_entry_count = ?,
                   notes = COALESCE(NULLIF(?, ''), notes)
               WHERE downtime_id = ?""",
            (now_str, actor, back_entries, notes, downtime_id),
        )
        log_audit(conn, "it_downtime_logs", downtime_id, "UPDATE", f"IT Downtime #{downtime_id} resolved (back-entries: {back_entries})", actor)
        conn.commit()
        return jsonify({"message": "IT downtime resolved", "downtime_id": downtime_id, "status": "Resolved", "back_entry_count": back_entries}), 200
    finally:
        conn.close()
