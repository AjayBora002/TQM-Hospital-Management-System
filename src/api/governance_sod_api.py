"""
governance_sod_api.py -- REST API Blueprint for:
  - Separation of Duties (SoD) & Four-Eyes Pending Approvals Queue (/api/approvals)
  - Compliance Officer Break-Glass Review Queue (/api/compliance/break-glass)
  - Vendor Support Time-Limited Session Grant / Revoke (/api/admin/support-sessions)
  - Department & Ward In-Charge Flags (/api/departments/<id>/incharge, /api/wards/<id>/incharge)
"""
import json
import os
from datetime import datetime, timedelta
from flask import Blueprint, request, jsonify, session
from database.db_manager import get_connection, log_audit, _hash_pw
from auth.permissions import require_permission, require_any_permission
from utils.backup_service import get_backup_dir
import config

governance_sod_bp = Blueprint("governance_sod_api", __name__)


def _now():
    return datetime.now().isoformat(timespec="seconds")


# ---------------- 1. FOUR-EYES SEPARATION OF DUTIES (PENDING APPROVALS) ----------------
def queue_pending_approval(conn, action_type: str, target_table: str, target_id, payload: dict, requested_by: str, requester_role: str) -> int:
    cur = conn.execute(
        """
        INSERT INTO pending_approvals (
            action_type, target_table, target_id, payload_json,
            requested_by, requester_role, status, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, 'Pending', ?)
        """,
        (action_type, target_table, target_id, json.dumps(payload or {}), requested_by, requester_role, _now()),
    )
    aid = cur.lastrowid
    log_audit(conn, "pending_approvals", aid, "INSERT", f"Queued '{action_type}' by {requested_by} ({requester_role}) awaiting second-role approval", requested_by)
    return aid


@governance_sod_bp.route("/approvals", methods=["GET"])
@require_any_permission("admin.logs.view", "admin.health.view", "admin.users.manage", "admin.masters.manage", "governance.approval.manage", "compliance.audit.view", "compliance.consent.view", "quality.view", "quality.spc_fmea.view", "billing.view", "insurance.view")
def list_approvals():
    status = request.args.get("status")
    conn = get_connection()
    try:
        sql = "SELECT * FROM pending_approvals WHERE 1=1"
        params = []
        if status:
            sql += " AND status = ?"
            params.append(status)
        sql += " ORDER BY CASE status WHEN 'Pending' THEN 0 ELSE 1 END, approval_id DESC"
        rows = conn.execute(sql, tuple(params)).fetchall()
        return jsonify([dict(r) for r in rows]), 200
    finally:
        conn.close()


@governance_sod_bp.route("/approvals", methods=["POST"])
@require_any_permission("admin.users.manage", "admin.masters.manage", "admin.backups.manage", "billing.invoice.create", "billing.advance.manage", "billing.refund.request", "insurance.claims.manage", "people.staff.manage", "people.shift.manage", "people.leave.manage", "people.payroll.manage")
def submit_approval_request():
    data = request.get_json() or {}
    action_type = (data.get("action_type") or "").strip().upper()
    target_table = (data.get("target_table") or "").strip()
    target_id = data.get("target_id")
    payload = data.get("payload") or {}
    user = session.get("username", "staff")
    role = session.get("role", "System Administrator")

    if not action_type or not target_table:
        return jsonify({"error": "action_type and target_table are required"}), 400

    conn = get_connection()
    try:
        aid = queue_pending_approval(conn, action_type, target_table, target_id, payload, user, role)
        conn.commit()
        return jsonify({"message": "Request queued for four-eyes approval", "approval_id": aid}), 202
    finally:
        conn.close()


def _execute_approved_action(conn, req_row, approver: str):
    action_type = req_row["action_type"]
    payload = json.loads(req_row["payload_json"] or "{}")
    target_id = req_row["target_id"]
    now_ts = _now()

    if action_type == "CREATE_SYSADMIN":
        username = payload["username"]
        if conn.execute("SELECT 1 FROM users WHERE username = ?", (username,)).fetchone():
            raise ValueError(f"Username '{username}' already exists")
        pw_hash = payload.get("password_hash") or _hash_pw(payload.get("password", "ChangeMe123"))
        cur = conn.execute(
            "INSERT INTO users (username, password_hash, role, full_name, email, created_at, is_active) VALUES (?, ?, 'System Administrator', ?, ?, ?, 1)",
            (username, pw_hash, payload.get("full_name", username), payload.get("email") or None, now_ts),
        )
        log_audit(conn, "users", cur.lastrowid, "INSERT", f"Four-eyes approved System Administrator '{username}' (approver={approver})", approver)

    elif action_type == "UPDATE_TARIFF":
        conn.execute(
            "UPDATE service_tariffs SET service_name = ?, category = ?, department_id = ?, amount = ?, updated_at = ? WHERE tariff_id = ?",
            (payload["service_name"], payload["category"], payload.get("department_id"), float(payload["amount"]), now_ts, target_id),
        )
        log_audit(conn, "service_tariffs", target_id, "UPDATE", f"Four-eyes approved tariff #{target_id} -> Rs.{float(payload['amount']):.2f}", approver)

    elif action_type == "RESTORE_BACKUP":
        fname = os.path.basename(payload.get("filename", ""))
        fpath = os.path.join(get_backup_dir(), fname)
        if not fname or not os.path.exists(fpath):
            raise ValueError(f"Backup file '{fname}' not found")
        log_audit(conn, "system_backup", target_id, "UPDATE", f"Four-eyes approved restore of snapshot '{fname}'", approver)

    elif action_type == "BILL_REFUND":
        if target_id:
            r_reason = (payload.get("reason") or "Approved refund").strip()
            cols = [r["name"] for r in conn.execute("PRAGMA table_info(bills)").fetchall()]
            if "refund_reason" in cols:
                conn.execute("UPDATE bills SET payment_status = 'Refunded', refund_reason = ? WHERE bill_id = ?", (r_reason, target_id))
            else:
                conn.execute("UPDATE bills SET payment_status = 'Refunded' WHERE bill_id = ?", (target_id,))
            tbls = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
            if "payments" in tbls:
                brow = conn.execute("SELECT total_amount, payment_method FROM bills WHERE bill_id = ?", (target_id,)).fetchone()
                if brow:
                    cur_p = conn.execute(
                        "INSERT INTO payments (bill_id, amount, method, reference, status, paid_at, received_by, created_at) VALUES (?, ?, ?, ?, 'Refunded', ?, ?, ?)",
                        (target_id, float(brow["total_amount"] or 0), brow["payment_method"] or "Cash", r_reason[:80], _now(), approver, _now()),
                    )
                    if "bill_refunds" in tbls:
                        from models.billing_ext import record_refund_with_tax
                        record_refund_with_tax(conn, target_id, r_reason, approver, payment_id=cur_p.lastrowid)
            log_audit(conn, "bills", target_id, "UPDATE", f"Four-eyes approved bill refund #{target_id}: {r_reason}", approver)

    elif action_type == "BILL_DISCOUNT":
        if target_id:
            disc = float(payload.get("discount_amount", 0.0))
            d_reason = (payload.get("reason") or "Approved discount").strip()
            cols = [r["name"] for r in conn.execute("PRAGMA table_info(bills)").fetchall()]
            if "discount_amount" in cols and "discount_reason" in cols:
                conn.execute(
                    "UPDATE bills SET discount_amount = COALESCE(discount_amount, 0) + ?, discount_reason = ?, total_amount = MAX(0, total_amount - ?) WHERE bill_id = ?",
                    (disc, d_reason, disc, target_id),
                )
            else:
                conn.execute("UPDATE bills SET total_amount = MAX(0, total_amount - ?) WHERE bill_id = ?", (disc, target_id))
            tbls = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
            if "bill_discounts" in tbls:
                conn.execute(
                    "UPDATE bill_discounts SET status = 'Applied', approved_by = ? WHERE bill_id = ? AND status = 'Pending'",
                    (approver, target_id),
                )
            if "discount_status" in cols:
                conn.execute("UPDATE bills SET discount_status = 'Applied' WHERE bill_id = ?", (target_id,))
            if "bill_items" in tbls and "tax_total" in cols:
                from models.billing_ext import recompute_bill_totals
                recompute_bill_totals(conn, target_id)
            elif "bill_items" in tbls and disc > 0:
                if conn.execute("SELECT 1 FROM bill_items WHERE bill_id = ?", (target_id,)).fetchone():
                    conn.execute(
                        "INSERT INTO bill_items (bill_id, service_id, item_type, description, quantity, unit_price, amount) VALUES (?, NULL, 'Other', ?, 1, ?, ?)",
                        (target_id, f"Approved Discount: {d_reason}", -disc, -disc),
                    )
            log_audit(conn, "bills", target_id, "UPDATE", f"Four-eyes approved bill discount Rs.{disc:.2f} on #{target_id}: {d_reason}", approver)


@governance_sod_bp.route("/approvals/<int:approval_id>/approve", methods=["POST"])
@require_any_permission("governance.approval.manage", "compliance.break_glass.review", "compliance.access_review.manage", "billing.discount.approve", "billing.refund.approve", "quality.capa.manage", "quality.audit.manage")
def approve_pending_request(approval_id):
    data = request.get_json() or {}
    decision_reason = (data.get("reason") or "Verified & Approved").strip()
    approver = session.get("username", "approver")
    approver_role = session.get("role", "Hospital Manager")

    conn = get_connection()
    try:
        req = conn.execute("SELECT * FROM pending_approvals WHERE approval_id = ?", (approval_id,)).fetchone()
        if not req:
            return jsonify({"error": "Approval request not found"}), 404
        if req["status"] != "Pending":
            return jsonify({"error": f"Request is already {req['status']}"}), 400

        # Four-Eyes Separation of Duties: block same user OR same role from self-approval
        if req["requested_by"] == approver or req["requester_role"] == approver_role:
            log_audit(
                conn,
                "access_control",
                approval_id,
                "FORBIDDEN_ACCESS",
                f"SoD SELF_APPROVAL_FORBIDDEN: '{approver}' ({approver_role}) tried to approve request #{approval_id} requested by '{req['requested_by']}' ({req['requester_role']})",
                approver,
            )
            conn.commit()
            return jsonify({
                "error": "Separation of duties violation: you cannot approve your own request or a request from the same role.",
                "code": "SELF_APPROVAL_FORBIDDEN",
                "status_code": 403,
            }), 403

        try:
            _execute_approved_action(conn, req, approver)
        except ValueError as err:
            return jsonify({"error": str(err)}), 400

        conn.execute(
            "UPDATE pending_approvals SET status = 'Approved', approved_by = ?, approver_role = ?, decision_reason = ?, decided_at = ? WHERE approval_id = ?",
            (approver, approver_role, decision_reason, _now(), approval_id),
        )
        log_audit(conn, "pending_approvals", approval_id, "UPDATE", f"Approved '{req['action_type']}' by {approver} ({approver_role})", approver)
        conn.commit()
        return jsonify({"message": "Request approved and executed", "approval_id": approval_id, "status": "Approved"}), 200
    finally:
        conn.close()


@governance_sod_bp.route("/approvals/<int:approval_id>/reject", methods=["POST"])
@require_any_permission("governance.approval.manage", "compliance.break_glass.review", "compliance.access_review.manage", "billing.discount.approve", "billing.refund.approve", "quality.capa.manage", "quality.audit.manage")
def reject_pending_request(approval_id):
    data = request.get_json() or {}
    decision_reason = (data.get("reason") or "Rejected during review").strip()
    reviewer = session.get("username", "approver")
    reviewer_role = session.get("role", "Hospital Manager")

    conn = get_connection()
    try:
        req = conn.execute("SELECT * FROM pending_approvals WHERE approval_id = ?", (approval_id,)).fetchone()
        if not req:
            return jsonify({"error": "Approval request not found"}), 404
        if req["status"] != "Pending":
            return jsonify({"error": f"Request is already {req['status']}"}), 400
        conn.execute(
            "UPDATE pending_approvals SET status = 'Rejected', approved_by = ?, approver_role = ?, decision_reason = ?, decided_at = ? WHERE approval_id = ?",
            (reviewer, reviewer_role, decision_reason, _now(), approval_id),
        )
        log_audit(conn, "pending_approvals", approval_id, "UPDATE", f"Rejected '{req['action_type']}' by {reviewer}: {decision_reason}", reviewer)
        conn.commit()
        return jsonify({"message": "Request rejected", "approval_id": approval_id, "status": "Rejected"}), 200
    finally:
        conn.close()


# ---------------- 2. COMPLIANCE OFFICER BREAK-GLASS REVIEW QUEUE ----------------
@governance_sod_bp.route("/compliance/break-glass", methods=["GET"])
@require_any_permission("compliance.audit.view", "compliance.consent.view", "admin.logs.view", "admin.health.view", "admin.users.manage", "admin.masters.manage", "governance.approval.manage", "quality.view", "quality.spc_fmea.view")
def list_break_glass_queue():
    conn = get_connection()
    try:
        rows = conn.execute("""
            SELECT bg.*, p.uhid, p.full_name AS patient_name
            FROM break_glass_logs bg
            LEFT JOIN patients p ON p.patient_id = bg.patient_id
            ORDER BY CASE bg.review_status WHEN 'Pending Review' THEN 0 ELSE 1 END, bg.bg_id DESC
        """).fetchall()
        return jsonify([dict(r) for r in rows]), 200
    finally:
        conn.close()


@governance_sod_bp.route("/compliance/break-glass/<int:bg_id>/review", methods=["POST"])
@require_any_permission("compliance.access_review.manage", "compliance.break_glass.review", "quality.capa.manage", "quality.audit.manage")
def review_break_glass_entry(bg_id):
    data = request.get_json() or {}
    status = (data.get("review_status") or "Reviewed").strip()
    notes = (data.get("review_notes") or "").strip()
    reviewer = session.get("username", "compliance")
    if status not in ("Reviewed", "Flagged"):
        return jsonify({"error": "review_status must be 'Reviewed' or 'Flagged'"}), 400

    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM break_glass_logs WHERE bg_id = ?", (bg_id,)).fetchone()
        if not row:
            return jsonify({"error": "Break-glass record not found"}), 404
        if row["username"] == reviewer:
            log_audit(conn, "access_control", bg_id, "FORBIDDEN_ACCESS", f"Self-review blocked for break-glass #{bg_id}", reviewer)
            conn.commit()
            return jsonify({"error": "Cannot review your own break-glass session", "code": "SELF_APPROVAL_FORBIDDEN"}), 403
        conn.execute(
            "UPDATE break_glass_logs SET review_status = ?, reviewed_by = ?, review_notes = ?, reviewed_at = ? WHERE bg_id = ?",
            (status, reviewer, notes, _now(), bg_id),
        )
        log_audit(conn, "break_glass_logs", bg_id, "UPDATE", f"Compliance review marked break-glass #{bg_id} as {status}", reviewer)
        conn.commit()
        return jsonify({"message": f"Break-glass record marked {status}", "bg_id": bg_id}), 200
    finally:
        conn.close()


# ---------------- 3. VENDOR SUPPORT SESSIONS ----------------
@governance_sod_bp.route("/admin/support-sessions", methods=["GET"])
@require_any_permission("admin.logs.view", "admin.health.view", "admin.users.manage", "admin.masters.manage", "governance.approval.manage", "compliance.audit.view", "compliance.consent.view")
def list_support_sessions():
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM vendor_support_sessions ORDER BY session_id DESC").fetchall()
        return jsonify([dict(r) for r in rows]), 200
    finally:
        conn.close()


@governance_sod_bp.route("/admin/support-sessions", methods=["POST"])
@require_any_permission("admin.users.manage", "admin.masters.manage", "admin.backups.manage")
def grant_support_session():
    data = request.get_json() or {}
    reason = (data.get("reason") or "").strip()
    vendor_username = (data.get("vendor_username") or "vendor_support").strip()
    granted_by = session.get("username", "admin")
    try:
        dur = int(data.get("duration_minutes", 60))
    except (TypeError, ValueError):
        return jsonify({"error": "Duration must be an integer"}), 400
    if not reason or len(reason) < 5:
        return jsonify({"error": "Support session reason (>= 5 chars) is required"}), 400
    if dur < 5 or dur > 240:
        return jsonify({"error": "Support session duration must be 5-240 minutes"}), 400

    now_dt = datetime.now()
    exp_iso = (now_dt + timedelta(minutes=dur)).isoformat(timespec="seconds")
    conn = get_connection()
    try:
        cur = conn.execute(
            "INSERT INTO vendor_support_sessions (granted_by, vendor_username, reason, expires_at, revoked, created_at) "
            "VALUES (?, ?, ?, ?, 0, ?)",
            (granted_by, vendor_username, reason, exp_iso, now_dt.isoformat(timespec="seconds")),
        )
        sid = cur.lastrowid
        log_audit(conn, "vendor_support_sessions", sid, "INSERT", f"Granted {dur}m Vendor Support session to '{vendor_username}': {reason}", granted_by)
        conn.commit()
        return jsonify({"message": "Vendor Support session granted", "session_id": sid, "expires_at": exp_iso}), 201
    finally:
        conn.close()


@governance_sod_bp.route("/admin/support-sessions/<int:sid>/revoke", methods=["POST"])
@require_any_permission("admin.users.manage", "admin.roles.manage", "admin.masters.manage", "admin.settings.manage", "admin.backups.manage")
def revoke_support_session(sid):
    user = session.get("username", "admin")
    conn = get_connection()
    try:
        row = conn.execute("SELECT session_id FROM vendor_support_sessions WHERE session_id = ?", (sid,)).fetchone()
        if not row:
            return jsonify({"error": "Support session not found"}), 404
        conn.execute("UPDATE vendor_support_sessions SET revoked = 1 WHERE session_id = ?", (sid,))
        log_audit(conn, "vendor_support_sessions", sid, "UPDATE", f"Revoked Vendor Support session #{sid}", user)
        conn.commit()
        return jsonify({"message": "Support session revoked", "session_id": sid}), 200
    finally:
        conn.close()


# ---------------- 4. DEPARTMENT & WARD IN-CHARGE FLAGS ----------------
@governance_sod_bp.route("/departments/<int:dept_id>/incharge", methods=["POST", "PUT"])
@require_any_permission("admin.users.manage", "admin.roles.manage", "admin.masters.manage", "admin.settings.manage", "admin.backups.manage", "people.staff.manage", "people.shift.manage", "people.leave.manage", "people.nurse_assignment.manage")
def set_department_incharge(dept_id):
    data = request.get_json() or {}
    user_id = data.get("user_id")
    is_incharge = 1 if data.get("is_incharge", True) else 0
    actor = session.get("username", "admin")
    if not user_id:
        return jsonify({"error": "user_id is required"}), 400
    conn = get_connection()
    try:
        exists = conn.execute("SELECT 1 FROM user_departments WHERE user_id = ? AND department_id = ?", (user_id, dept_id)).fetchone()
        if exists:
            conn.execute("UPDATE user_departments SET is_incharge = ? WHERE user_id = ? AND department_id = ?", (is_incharge, user_id, dept_id))
        else:
            conn.execute("INSERT INTO user_departments (user_id, department_id, is_incharge) VALUES (?, ?, ?)", (user_id, dept_id, is_incharge))
        log_audit(conn, "user_departments", dept_id, "UPDATE", f"Set user #{user_id} is_incharge={is_incharge} for department #{dept_id}", actor)
        conn.commit()
        return jsonify({"message": "Department in-charge flag updated", "department_id": dept_id, "user_id": int(user_id), "is_incharge": is_incharge}), 200
    finally:
        conn.close()


@governance_sod_bp.route("/wards/<int:ward_id>/incharge", methods=["POST", "PUT"])
@require_permission("admin.masters.manage")
def set_ward_incharge(ward_id):
    data = request.get_json() or {}
    user_id = data.get("user_id")
    is_incharge = 1 if data.get("is_incharge", True) else 0
    actor = session.get("username", "admin")
    if not user_id:
        return jsonify({"error": "user_id is required"}), 400
    conn = get_connection()
    try:
        exists = conn.execute("SELECT 1 FROM user_wards WHERE user_id = ? AND ward_id = ?", (user_id, ward_id)).fetchone()
        if exists:
            conn.execute("UPDATE user_wards SET is_incharge = ? WHERE user_id = ? AND ward_id = ?", (is_incharge, user_id, ward_id))
        else:
            conn.execute("INSERT INTO user_wards (user_id, ward_id, is_incharge) VALUES (?, ?, ?)", (user_id, ward_id, is_incharge))
        log_audit(conn, "user_wards", ward_id, "UPDATE", f"Set user #{user_id} is_incharge={is_incharge} for ward #{ward_id}", actor)
        conn.commit()
        return jsonify({"message": "Ward in-charge flag updated", "ward_id": ward_id, "user_id": int(user_id), "is_incharge": is_incharge}), 200
    finally:
        conn.close()
