"""
auth.py -- REST API Blueprint for Authentication, Password Management, and RBAC Me Endpoint.
"""
import time
import secrets
from flask import Blueprint, request, jsonify, session
from models import user as user_model
from auth.permissions import (
    ALL_ROLES, ROLE_PERMISSIONS, get_user_permissions, get_user_fine_permissions,
    require_permission, require_any_permission, SESSION_IDLE_TIMEOUT_SECONDS
)
from utils.exception_handler import ValidationError
from database.db_manager import get_connection, log_audit, SEEDED_DEMO_USERS
from config import (
    is_demo_mode, ROLE_LANDING, ROLE_UI_METADATA, DEMO_ROLE_GROUPS,
    get_role_landing_tab, get_role_landing_route
)

auth_bp = Blueprint("auth", __name__)

SEEDED_DEMO_USERNAMES = {u[0] for u in SEEDED_DEMO_USERS}


def _describe_role_capabilities(role: str, dept_names=None) -> str:
    """Derive a concise 1-line capability summary from ROLE_UI_METADATA or permissions.py."""
    if role == "OPD Desk Attendant" and dept_names:
        dept_str = ", ".join(dept_names)
        return f"Check-in {dept_str} patients, issue tokens, and advance live queue."
    meta = ROLE_UI_METADATA.get(role)
    if meta and meta.get("description"):
        return meta["description"]
    mods = list(ROLE_PERMISSIONS.get(role, {}).keys())[:4]
    if mods:
        return f"Access {', '.join(m.replace('_', ' ') for m in mods)} workflows."
    return "Access authorized hospital workspace."


def _build_demo_personas():
    """Build DEMO_PERSONAS dynamically from db_manager.SEEDED_DEMO_USERS and permissions.py."""
    personas = []
    for username, raw_pw, role, full_name, email in SEEDED_DEMO_USERS:
        if role not in ALL_ROLES:
            continue
        meta = ROLE_UI_METADATA.get(role, {})
        personas.append({
            "username": username,
            "role": role,
            "name": full_name,
            "password": raw_pw,
            "domain": meta.get("group", "Administration"),
            "icon": meta.get("icon", "user"),
            "description": _describe_role_capabilities(role),
            "landing_tab": get_role_landing_tab(role),
            "landing_route": get_role_landing_route(role),
        })
    return personas


# Dynamically derived from db_manager.SEEDED_DEMO_USERS + permissions.ALL_ROLES (never drifts)
DEMO_PERSONAS = _build_demo_personas()


def get_demo_cards_from_db():
    """
    Query active seeded demo users directly from SQLite and join department scopes,
    enriched with role permissions & UI metadata from config + permissions.py.
    Returns card dicts WITHOUT passwords. Users created later by an admin are excluded.
    """
    if not SEEDED_DEMO_USERNAMES:
        return []
    conn = get_connection()
    try:
        placeholders = ",".join("?" for _ in SEEDED_DEMO_USERNAMES)
        rows = conn.execute(
            f"SELECT user_id, username, role, full_name, email FROM users WHERE username IN ({placeholders})",
            tuple(SEEDED_DEMO_USERNAMES),
        ).fetchall()

        dept_rows = conn.execute("""
            SELECT ud.user_id, d.name AS dept_name, d.code AS dept_code
            FROM user_departments ud
            JOIN departments d ON d.department_id = ud.department_id
        """).fetchall()
        user_depts = {}
        for dr in dept_rows:
            user_depts.setdefault(dr["user_id"], []).append(
                {"name": dr["dept_name"], "code": dr["dept_code"]}
            )

        row_by_username = {r["username"]: r for r in rows}
        cards = []
        # Preserve canonical seed order from SEEDED_DEMO_USERS
        for username, _pw, seed_role, _seed_name, _email in SEEDED_DEMO_USERS:
            if username in ("nurse_2", "nurse_3", "nurse_4"):
                continue
            r = row_by_username.get(username)
            if not r:
                continue
            role = r["role"]
            if role not in ROLE_PERMISSIONS:
                continue
            meta = ROLE_UI_METADATA.get(role, {})
            depts = user_depts.get(r["user_id"], [])
            dept_names = [d["name"] for d in depts]
            cards.append({
                "username": r["username"],
                "role": role,
                "full_name": r["full_name"],
                "group": meta.get("group", "Administration"),
                "icon": meta.get("icon", "user"),
                "description": _describe_role_capabilities(role, dept_names=dept_names),
                "departments": depts,
                "landing_tab": get_role_landing_tab(role),
                "landing_route": get_role_landing_route(role),
            })
            if username == "doctor" and "doctor_ortho" in row_by_username:
                r2 = row_by_username["doctor_ortho"]
                depts2 = user_depts.get(r2["user_id"], [])
                cards.append({
                    "username": r2["username"],
                    "role": r2["role"],
                    "full_name": r2["full_name"],
                    "group": meta.get("group", "Clinical"),
                    "icon": meta.get("icon", "user"),
                    "description": _describe_role_capabilities(r2["role"], dept_names=[d["name"] for d in depts2]),
                    "departments": depts2,
                    "landing_tab": get_role_landing_tab(r2["role"]),
                    "landing_route": get_role_landing_route(r2["role"]),
                })
        return cards
    finally:
        conn.close()


def _establish_user_session(user: dict, audit_action: str = "UPDATE", audit_details: str = None, message: str = "Login successful"):
    """Establishes an authenticated Flask session with rotated CSRF token and audit log."""
    session.clear()
    session["user_id"] = user["user_id"]
    session["username"] = user["username"]
    session["role"] = user["role"]
    session["full_name"] = user["full_name"]
    session["last_activity"] = time.time()
    session["csrf_token"] = secrets.token_hex(32)

    details = audit_details or f"User '{user['username']}' logged in successfully (Role: {user['role']})"
    try:
        conn = get_connection()
        try:
            log_audit(
                conn=conn,
                table_name="users",
                record_id=user["user_id"],
                action=audit_action,
                details=details,
                user=user["username"]
            )
            conn.commit()
        finally:
            conn.close()
    except Exception as e:
        print(f"[Login Audit Log Error] {e}")

    permissions = get_user_permissions(user["role"])
    fine_permissions = get_user_fine_permissions(user["role"])
    landing_tab = get_role_landing_tab(user["role"])
    landing_route = get_role_landing_route(user["role"])

    return {
        "success": True,
        "message": message,
        "user": user,
        "permissions": permissions,
        "fine_permissions": fine_permissions,
        "csrf_token": session["csrf_token"],
        "timeout_seconds": SESSION_IDLE_TIMEOUT_SECONDS,
        "landing_tab": landing_tab,
        "landing_route": landing_route,
    }


@auth_bp.route("/auth/login", methods=["POST"])
def login():
    data = request.get_json() or {}
    username = data.get("username", "").strip()
    password = data.get("password", "")

    if not username or not password:
        return jsonify({"error": "Username and password are required"}), 400

    try:
        user = user_model.authenticate(username, password)
    except ValidationError as err:
        return jsonify({"error": err.message, "field": err.field}), 400

    if not user:
        return jsonify({"error": "Invalid username or password"}), 401

    if user.get("role") == "Demo Evaluator" and not is_demo_mode():
        return jsonify({"error": "Demo Evaluator is disabled when Demo Mode is off"}), 403

    payload = _establish_user_session(
        user,
        audit_action="UPDATE",
        audit_details=f"User '{user['username']}' logged in successfully (Role: {user['role']})",
        message="Login successful",
    )
    return jsonify(payload), 200


@auth_bp.route("/auth/demo-login", methods=["POST"])
def demo_login():
    """One-click Demo Access login gated by HMS_DEMO_MODE and restricted to seeded demo users."""
    if not is_demo_mode():
        return jsonify({"error": "Demo mode is disabled"}), 404

    data = request.get_json() or {}
    username = data.get("username", "").strip()
    if not username:
        return jsonify({"error": "Username is required"}), 400

    if username not in SEEDED_DEMO_USERNAMES:
        conn_chk = get_connection()
        try:
            is_seeded_desk = conn_chk.execute(
                """
                SELECT 1 FROM users u
                JOIN opd_desk_users odu ON odu.user_id = u.user_id
                WHERE u.username = ? AND u.role = 'OPD Desk Attendant'
                  AND u.email LIKE 'desk.%@hospital.local' AND COALESCE(u.is_active, 1) = 1
                LIMIT 1
                """,
                (username,),
            ).fetchone()
            is_seeded_nurse = conn_chk.execute(
                """
                SELECT 1 FROM users u
                WHERE u.username = ? AND u.role = 'Nurse'
                  AND u.email LIKE 'nurse%@hospital.local' AND COALESCE(u.is_active, 1) = 1
                LIMIT 1
                """,
                (username,),
            ).fetchone()
        finally:
            conn_chk.close()
        if not is_seeded_desk and not is_seeded_nurse:
            return jsonify({"error": "Demo login is only allowed for seeded demo accounts"}), 403

    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT user_id, username, role, full_name, email FROM users WHERE username = ?",
            (username,)
        ).fetchone()
    finally:
        conn.close()

    if not row:
        return jsonify({"error": "Seeded demo user not found"}), 404

    user = dict(row)
    payload = _establish_user_session(
        user,
        audit_action="DEMO LOGIN",
        audit_details=f"DEMO LOGIN for '{user['username']}' (Role: {user['role']})",
        message=f"Signed in as {user['full_name']}",
    )
    return jsonify(payload), 200


@auth_bp.route("/auth/logout", methods=["POST"])
def logout():
    username = session.get("username", "anonymous")
    user_id = session.get("user_id")

    if user_id:
        try:
            conn = get_connection()
            try:
                log_audit(
                    conn=conn,
                    table_name="users",
                    record_id=user_id,
                    action="UPDATE",
                    details=f"User '{username}' logged out",
                    user=username
                )
                conn.commit()
            finally:
                conn.close()
        except Exception:
            pass

    session.clear()
    return jsonify({"message": "Logged out successfully"}), 200


@auth_bp.route("/auth/me", methods=["GET"])
def get_current_session_info():
    """
    Returns the currently authenticated user and complete permissions dictionary.
    Checks 15-minute idle timeout.
    """
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({
            "authenticated": False,
            "user": None,
            "permissions": {}
        }), 200

    now = time.time()
    last_act = session.get("last_activity")
    if last_act and (now - last_act > SESSION_IDLE_TIMEOUT_SECONDS):
        session.clear()
        return jsonify({
            "authenticated": False,
            "timed_out": True,
            "message": "Session timed out due to 15 minutes of inactivity",
            "user": None,
            "permissions": {}
        }), 200

    # Refresh last activity
    session["last_activity"] = now

    user = user_model.get_by_id(user_id)
    if not user:
        session.clear()
        return jsonify({
            "authenticated": False,
            "user": None,
            "permissions": {}
        }), 200

    role = user["role"]
    permissions = get_user_permissions(role)

    # Scoped departments & wards
    assigned_departments = []
    assigned_wards = []
    try:
        conn = get_connection()
        try:
            d_rows = conn.execute("""
                SELECT d.department_id, d.name, d.code
                FROM user_departments ud
                JOIN departments d ON d.department_id = ud.department_id
                WHERE ud.user_id = ?
            """, (user_id,)).fetchall()
            assigned_departments = [dict(r) for r in d_rows]

            w_rows = conn.execute("""
                SELECT w.ward_id, w.name, w.ward_type
                FROM user_wards uw
                JOIN wards w ON w.ward_id = uw.ward_id
                WHERE uw.user_id = ?
            """, (user_id,)).fetchall()
            assigned_wards = [dict(r) for r in w_rows]
        finally:
            conn.close()
    except Exception:
        pass

    return jsonify({
        "authenticated": True,
        "user": user,
        "role": role,
        "permissions": permissions,
        "fine_permissions": get_user_fine_permissions(role),
        "assigned_departments": assigned_departments,
        "assigned_wards": assigned_wards,
        "idle_timeout_seconds": SESSION_IDLE_TIMEOUT_SECONDS,
        "expires_in_seconds": int(SESSION_IDLE_TIMEOUT_SECONDS - (time.time() - now))
    }), 200


@auth_bp.route("/auth/current", methods=["GET"])
def current_user():
    """
    Returns user details if authenticated.
    No silent Admin fallback!
    """
    user_id = session.get("user_id")
    if user_id:
        user = user_model.get_by_id(user_id)
        if user:
            user_dict = dict(user)
            try:
                conn = get_connection()
                try:
                    d_rows = conn.execute("""
                        SELECT d.department_id, d.name, d.code
                        FROM user_departments ud
                        JOIN departments d ON d.department_id = ud.department_id
                        WHERE ud.user_id = ?
                    """, (user_id,)).fetchall()
                    user_dict["assigned_departments"] = [dict(r) for r in d_rows]

                    w_rows = conn.execute("""
                        SELECT w.ward_id, w.name, w.ward_type
                        FROM user_wards uw
                        JOIN wards w ON w.ward_id = uw.ward_id
                        WHERE uw.user_id = ?
                    """, (user_id,)).fetchall()
                    user_dict["assigned_wards"] = [dict(r) for r in w_rows]
                finally:
                    conn.close()
            except Exception:
                pass
            return jsonify({"user": user_dict, "authenticated": True}), 200

    return jsonify({"user": None, "authenticated": False}), 200


@auth_bp.route("/auth/change-password", methods=["POST"])
def change_password():
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"error": "Authentication required", "status_code": 401}), 401

    data = request.get_json() or {}
    curr_pw = data.get("current_password", "")
    new_pw = data.get("new_password", "")

    try:
        user_model.change_password(user_id, curr_pw, new_pw)
        return jsonify({"message": "Password changed successfully"}), 200
    except ValidationError as err:
        return jsonify({"error": err.message, "field": err.field}), 400


@auth_bp.route("/auth/admin-reset-password", methods=["POST"])
@require_any_permission("admin.users.manage", "admin.roles.manage", "admin.masters.manage", "admin.settings.manage", "admin.backups.manage")
def admin_reset_password():
    data = request.get_json() or {}
    target_username = data.get("username", "")
    new_pw = data.get("new_password", "")
    performed_by = session.get("username", "admin")

    try:
        temp_pw = user_model.admin_reset_password(target_username, new_pw, performed_by)
        return jsonify({
            "message": f"Temporary password generated for '{target_username}'. User must change it on next login.",
            "temporary_password": temp_pw,
            "must_change_password": True,
        }), 200
    except ValidationError as err:
        return jsonify({"error": err.message, "field": err.field}), 400


@auth_bp.route("/auth/csrf-token", methods=["GET"])
def get_csrf_token():
    """Returns the active CSRF token for the current session."""
    import secrets
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(32)
    return jsonify({"csrf_token": session["csrf_token"]}), 200


@auth_bp.route("/auth/demo-accounts", methods=["GET"])
def get_demo_accounts():
    """Returns seeded demo role cards when HMS_DEMO_MODE is enabled (404 when off)."""
    if not is_demo_mode():
        return jsonify({"error": "Demo mode is disabled"}), 404

    return jsonify({
        "enabled": True,
        "groups": DEMO_ROLE_GROUPS,
        "accounts": get_demo_cards_from_db(),
    }), 200


@auth_bp.route("/auth/users", methods=["GET"])
@require_any_permission("admin.logs.view", "admin.health.view", "admin.users.manage", "admin.masters.manage", "governance.approval.manage")
def list_users():
    users = user_model.list_users()
    return jsonify(users), 200


@auth_bp.route("/auth/users", methods=["POST"])
@require_any_permission("admin.users.manage", "admin.masters.manage", "admin.backups.manage")
def create_new_user():
    data = request.get_json() or {}
    username = data.get("username", "").strip()
    password = data.get("password", "")
    role = (data.get("role") or "").strip()
    full_name = data.get("full_name", "").strip()
    email = data.get("email", "").strip()
    performed_by = session.get("username", "admin")

    if role in ("System Administrator", "Admin"):
        if len(username) < 3:
            return jsonify({"error": "Username must be at least 3 characters", "field": "username"}), 400
        if len(password) < 6:
            return jsonify({"error": "Password must be at least 6 characters", "field": "password"}), 400
        if not full_name:
            return jsonify({"error": "Full name is required", "field": "full_name"}), 400
        from database.db_manager import get_connection, _hash_pw
        from api.governance_sod_api import queue_pending_approval
        conn = get_connection()
        try:
            if conn.execute("SELECT 1 FROM users WHERE username = ?", (username,)).fetchone():
                return jsonify({"error": f"Username '{username}' already exists", "field": "username"}), 400
            aid = queue_pending_approval(
                conn,
                "CREATE_SYSADMIN",
                "users",
                None,
                {
                    "username": username,
                    "password_hash": _hash_pw(password),
                    "full_name": full_name,
                    "email": email,
                },
                performed_by,
                session.get("role", "System Administrator"),
            )
            conn.commit()
            return jsonify({
                "pending_approval": True,
                "approval_id": aid,
                "message": "System Administrator creation queued for four-eyes approval",
            }), 202
        finally:
            conn.close()

    try:
        user_id = user_model.create_user(username, password, role, full_name, email, performed_by)
        return jsonify({"message": f"User '{username}' created successfully", "user_id": user_id}), 201
    except ValidationError as err:
        return jsonify({"error": err.message, "field": err.field}), 400


@auth_bp.route("/auth/users/<int:target_user_id>", methods=["PUT"])
@require_any_permission("admin.users.manage", "admin.roles.manage", "admin.masters.manage", "admin.settings.manage", "admin.backups.manage")
def update_user_account(target_user_id):
    data = request.get_json() or {}
    role = (data.get("role") or "").strip()
    full_name = (data.get("full_name") or "").strip()
    email = (data.get("email") or "").strip()
    performed_by = session.get("username", "admin")
    if role and role not in ALL_ROLES:
        return jsonify({"error": f"Invalid role '{role}'"}), 400
    conn = get_connection()
    try:
        row = conn.execute("SELECT username, role, full_name, email FROM users WHERE user_id = ?", (target_user_id,)).fetchone()
        if not row:
            return jsonify({"error": "User not found"}), 404
        conn.execute(
            "UPDATE users SET role = ?, full_name = ?, email = ? WHERE user_id = ?",
            (role or row["role"], full_name or row["full_name"], email if email else row["email"], target_user_id),
        )
        log_audit(conn, "users", target_user_id, "UPDATE", f"Updated user '{row['username']}' (role={role or row['role']})", performed_by)
        conn.commit()
        return jsonify({"message": "User updated"}), 200
    finally:
        conn.close()


@auth_bp.route("/auth/users/<int:target_user_id>/toggle-active", methods=["POST"])
@require_any_permission("admin.users.manage", "admin.roles.manage", "admin.masters.manage", "admin.settings.manage", "admin.backups.manage")
def toggle_user_active(target_user_id):
    performed_by = session.get("username", "admin")
    if session.get("user_id") == target_user_id:
        return jsonify({"error": "Cannot deactivate your own active administrator account"}), 400
    conn = get_connection()
    try:
        row = conn.execute("SELECT username, is_active FROM users WHERE user_id = ?", (target_user_id,)).fetchone()
        if not row:
            return jsonify({"error": "User not found"}), 404
        cur_state = int(row["is_active"] if row["is_active"] is not None else 1)
        next_state = 0 if cur_state == 1 else 1
        conn.execute("UPDATE users SET is_active = ? WHERE user_id = ?", (next_state, target_user_id))
        log_audit(conn, "users", target_user_id, "UPDATE", f"{'Activated' if next_state else 'Deactivated'} user '{row['username']}'", performed_by)
        conn.commit()
        return jsonify({"message": "User status updated", "is_active": next_state}), 200
    finally:
        conn.close()
