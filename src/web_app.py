"""
web_app.py -- Local Web Application for Hospital Management System (HMS)
BBAT104 Course Project | Quality Goal: Q07 - Improve Data Accuracy

Serves an interactive modern web UI on http://127.0.0.1:5000 with:
- All System Modules (Dashboard, Departments, Doctors, Patients, Appointments, OPD Queue,
  Nursing Station, Doctor-Nurse Comms, Bed Board, Admissions, Prescriptions, Staff,
  Pharmacy, Billing, Audit Log, Defect Checksheet)
- 21 Role-Based Personas with server-side RBAC
- Real-time Doctor <-> Nurse Communication & Clinical Order Execution
"""
import os
import sys
import secrets
import sqlite3
from flask import Flask, render_template, redirect, url_for, session, request as flask_request

# Ensure src directory is in Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import (
    APP_TITLE, APP_VERSION, DEFAULT_INSECURE_SECRET_KEYS,
    GENDERS, BLOOD_GROUPS, DEPARTMENTS, APPT_STATUS,
    ROOM_TYPES, ROOM_STATUS, STAFF_ROLES, SHIFTS, PAYMENT_METHODS,
    PAYMENT_STATUS, MEDICINE_CATEGORIES, DEFECT_CATEGORIES,
    DEFECT_SEVERITY, DEFECT_STATUS, ALLERGIES, STANDARD_APPOINTMENT_SLOTS,
    USER_ROLES, DOSAGE_FREQUENCIES, ADMISSION_STATUS,
    DOCTOR_SPECIALIZATIONS, ORDER_TYPES, ORDER_URGENCIES,
    ORDER_STATUSES, TOKEN_STATUSES, MESSAGE_URGENCIES,
    is_demo_mode, is_production_mode, DEMO_ROLE_GROUPS
)
from database.db_manager import init_db, get_connection
from models import hospital_profile as profile_model
from utils.exception_handler import ValidationError
from utils.logging_service import get_app_logger
from api import register_api

# Locate templates and static directories relative to this file
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TEMPLATE_DIR = os.path.join(BASE_DIR, "templates")
STATIC_DIR = os.path.join(BASE_DIR, "static")

app = Flask(
    __name__,
    template_folder=TEMPLATE_DIR,
    static_folder=STATIC_DIR
)

def validate_production_config():
    """
    Production safety guard (`HMS_ENV=production`):
    Refuses to start if HMS_SECRET_KEY is missing, a known default, or weaker than 16 characters.
    """
    if not is_production_mode():
        return
    env_key = (os.environ.get("HMS_SECRET_KEY") or "").strip()
    if not env_key or env_key.lower() in DEFAULT_INSECURE_SECRET_KEYS or len(env_key) < 16:
        raise RuntimeError(
            "FATAL: Refusing to start in HMS_ENV=production without a strong HMS_SECRET_KEY (>= 16 chars)."
        )


# ── Secret key: environment variable -> persisted file -> generated per-run ──
_secret_key = os.environ.get("HMS_SECRET_KEY")
if not _secret_key:
    _key_file = os.path.join(BASE_DIR, "..", ".secret_key")
    if os.path.exists(_key_file):
        with open(_key_file) as _f:
            _secret_key = _f.read().strip()
    else:
        _secret_key = secrets.token_hex(32)
        try:
            with open(_key_file, "w") as _f:
                _f.write(_secret_key)
        except OSError:
            pass  # read-only filesystem — use ephemeral key
app.secret_key = _secret_key
app_logger = get_app_logger("hms.web")

# ── Secure session cookie settings ──
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = is_production_mode()


# ── CSRF Protection, Dynamic Cookie Hardening, & Setup Gate ──
@app.before_request
def csrf_protect_and_session():
    app.config["SESSION_COOKIE_SECURE"] = is_production_mode()
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(32)

    path = flask_request.path
    # First-run wizard gate when no hospital profile and no admin exist (skipped in demo mode)
    if (
        not path.startswith("/static/")
        and path not in ("/setup", "/api/setup", "/healthz", "/api/healthz")
        and profile_model.needs_setup()
    ):
        if path.startswith("/api/"):
            from flask import jsonify
            return jsonify({"error": "Hospital first-run setup is required at /setup", "setup_required": True}), 503
        return redirect(url_for("setup_wizard_page"))

    if flask_request.path.startswith("/api/"):
        # Deny-by-default check for undeclared /api/* endpoints
        ep = flask_request.endpoint
        if ep and ep not in PUBLIC_API_WHITELIST:
            vf = app.view_functions.get(ep)
            if vf is not None:
                has_decl = (
                    hasattr(vf, "_required_permission")
                    or hasattr(vf, "_required_any_permissions")
                    or hasattr(getattr(vf, "__wrapped__", None), "_required_permission")
                )
                if not has_decl:
                    from flask import jsonify
                    return jsonify({"error": "Access denied: endpoint lacks declared permission (deny by default).", "code": "DENY_BY_DEFAULT"}), 403
        uid = session.get("user_id")
        role = session.get("role")
        uname = session.get("username", "anonymous")
        if uid and role and flask_request.path not in ("/api/auth/logout", "/api/auth/login", "/api/auth/demo-login"):
            from auth.permissions import check_role_runtime_guard
            g_resp = check_role_runtime_guard(uid, uname, role, "api", "view" if flask_request.method == "GET" else "edit")
            if g_resp is not None:
                return g_resp

    if flask_request.path.startswith("/api/") and flask_request.method in ("POST", "PUT", "DELETE", "PATCH"):
        # Login & initial setup establish session before app login
        if flask_request.path in ("/api/auth/login", "/api/auth/logout", "/api/setup"):
            return None

        is_test_runner = (
            "unittest" in sys.modules or
            "pytest" in sys.modules or
            app.config.get("TESTING", False) or
            getattr(app, "testing", False)
        )
        csrf_enforced = (
            app.config.get("CSRF_ENABLED", False) or
            flask_request.headers.get("X-Strict-CSRF") == "1" or
            session.get("strict_csrf") is True or
            not is_test_runner
        )
        if csrf_enforced:
            client_token = flask_request.headers.get("X-CSRF-Token")
            session_token = session.get("csrf_token")
            if not client_token or not session_token or not secrets.compare_digest(client_token, session_token):
                from flask import jsonify
                return jsonify({
                    "error": "CSRF token validation failed. State-changing requests must include a valid X-CSRF-Token header.",
                    "code": "CSRF_FORBIDDEN"
                }), 403

# Initialize database schema and default records
init_db()

PUBLIC_API_WHITELIST = {
    "auth.login", "auth.demo_login", "auth.logout", "auth.get_csrf_token",
    "auth.get_demo_accounts", "auth.get_current_session_info", "auth.current_user",
    "auth.change_password", "opd_desk_api.get_display_board_data",
    "healthz", "api_complete_setup",
}

# Register modular REST API blueprints
register_api(app)

# Startup audit: log warning for any /api/* route missing @require_permission
for _rule in app.url_map.iter_rules():
    if _rule.rule.startswith("/api/") and _rule.endpoint not in PUBLIC_API_WHITELIST:
        _vf = app.view_functions.get(_rule.endpoint)
        if _vf and not (
            hasattr(_vf, "_required_permission")
            or hasattr(_vf, "_required_any_permissions")
            or hasattr(getattr(_vf, "__wrapped__", None), "_required_permission")
        ):
            app.logger.warning("UNDECLARED API ROUTE (deny-by-default): %s [%s]", _rule.rule, _rule.endpoint)

from auth.permissions import validate_role_core_tasks as _validate_core_tasks
_validate_core_tasks(app.logger)


@app.after_request
def apply_security_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault(
        "Content-Security-Policy",
        "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; font-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'self'",
    )
    return response


@app.context_processor
def inject_hospital_context():
    from config import SIMULATED_FEATURES
    return {
        "hospital_profile": profile_model.get_profile(),
        "app_version": APP_VERSION,
        "is_production": is_production_mode(),
        "demo_enabled": is_demo_mode(),
        "simulated_features": SIMULATED_FEATURES,
    }


@app.route("/favicon.ico")
def favicon():
    return ("", 204)


@app.route("/healthz")
@app.route("/api/healthz")
def healthz():
    from flask import jsonify
    conn = get_connection()
    try:
        row = conn.execute("SELECT 1 AS ok").fetchone()
        db_ok = bool(row and row["ok"] == 1)
    except Exception as exc:
        app_logger.error("Healthcheck DB failure: %s", exc)
        return jsonify({"status": "degraded", "version": APP_VERSION, "db": "error"}), 503
    finally:
        conn.close()
    return jsonify({
        "status": "ok" if db_ok else "degraded",
        "version": APP_VERSION,
        "db": "ok" if db_ok else "error",
        "mode": "production" if is_production_mode() else ("demo" if is_demo_mode() else "standard"),
    }), 200


@app.route("/setup", methods=["GET"])
def setup_wizard_page():
    if not profile_model.needs_setup():
        return render_template(
            "error.html",
            code=404,
            title=APP_TITLE,
            category="Not Found",
            heading="Page not found",
            message="Initial hospital setup has already been completed.",
        ), 404
    return render_template(
        "setup.html",
        suggested_departments=profile_model.SUGGESTED_SETUP_DEPARTMENTS,
        csrf_token=session.get("csrf_token", ""),
    )


@app.route("/api/setup", methods=["POST"])
def api_complete_setup():
    from flask import jsonify
    if not profile_model.needs_setup():
        return jsonify({"error": "Setup wizard is disabled because hospital is already initialized."}), 404
    data = flask_request.get_json() or {}
    try:
        result = profile_model.complete_setup(data)
        app_logger.info("First-run setup completed for hospital '%s'", result["profile"]["hospital_name"])
        return jsonify({"message": "Hospital setup completed successfully", **result}), 201
    except ValidationError as err:
        return jsonify({"error": err.message, "field": err.field}), 400


@app.route("/about")
def about_page():
    from config import COVERAGE_MAP
    status_order = ["Deep", "Working", "Prototype", "Simulated", "Not built"]
    grouped = {s: [item for item in COVERAGE_MAP if item["status"] == s] for s in status_order}
    return render_template("about.html", title=APP_TITLE, coverage_groups=grouped, status_order=status_order)


@app.route("/display/<dept_code>")
def display_board(dept_code):
    """Public department digital waiting board, no login required."""
    return render_template("display.html", dept_code=dept_code.upper())


@app.route("/logout", methods=["GET"])
def logout_page():
    session.clear()
    return redirect(url_for("login_page"))


@app.route("/login")
def login_page():
    # If already logged in, go straight to the app
    if session.get("user_id"):
        return redirect(url_for("index"))
    from api.auth import get_demo_cards_from_db
    demo_enabled = is_demo_mode()
    demo_cards = get_demo_cards_from_db() if demo_enabled else []
    grouped_cards = {}
    dept_desk_cards = []
    nurse_cards = []
    if demo_enabled:
        for grp in DEMO_ROLE_GROUPS:
            items = [c for c in demo_cards if c["group"] == grp]
            if items:
                grouped_cards[grp] = items
        conn = get_connection()
        try:
            drows = conn.execute("""
                SELECT u.username, u.full_name, od.desk_code, od.location,
                       COALESCE(GROUP_CONCAT(dep.name, ', '), 'General OPD') AS dept_names
                FROM opd_desks od
                JOIN opd_desk_users odu ON odu.desk_id = od.desk_id
                JOIN users u ON u.user_id = odu.user_id
                LEFT JOIN opd_desk_departments odd ON odd.desk_id = od.desk_id
                LEFT JOIN departments dep ON dep.department_id = odd.department_id
                WHERE od.is_active = 1 AND COALESCE(u.is_active, 1) = 1
                GROUP BY u.user_id, od.desk_id
                ORDER BY od.is_general_fallback DESC, dept_names ASC
            """).fetchall()
            dept_desk_cards = [dict(r) for r in drows]
            nrows = conn.execute("""
                SELECT u.username, u.full_name,
                       COALESCE(NULLIF(GROUP_CONCAT(DISTINCT w.name), ''), NULLIF(GROUP_CONCAT(DISTINCT dep.name), ''), 'Nursing Pool') AS scope_label
                FROM users u
                LEFT JOIN user_wards uw ON uw.user_id = u.user_id
                LEFT JOIN wards w ON w.ward_id = uw.ward_id
                LEFT JOIN nurse_assignments na ON na.nurse_user_id = u.user_id AND COALESCE(na.is_active, 1) = 1
                LEFT JOIN departments dep ON dep.department_id = na.department_id
                WHERE u.role = 'Nurse' AND COALESCE(u.is_active, 1) = 1
                GROUP BY u.user_id
                ORDER BY u.user_id ASC
            """).fetchall()
            nurse_cards = [dict(r) for r in nrows]
        finally:
            conn.close()
    return render_template(
        "login.html",
        title=APP_TITLE,
        demo_enabled=demo_enabled,
        demo_cards=demo_cards,
        demo_grouped_cards=grouped_cards,
        demo_groups=DEMO_ROLE_GROUPS,
        dept_desk_cards=dept_desk_cards,
        nurse_cards=nurse_cards,
        csrf_token=session.get("csrf_token", "")
    )


@app.route("/")
def index():
    # ── Server-side session guard ──
    if not session.get("user_id"):
        next_url = flask_request.url
        return redirect(url_for("login_page") + "?next=" + next_url)
    return render_template(
        "index.html",
        title=APP_TITLE,
        demo_enabled=is_demo_mode(),
        genders=GENDERS,
        blood_groups=BLOOD_GROUPS,
        departments=DEPARTMENTS,
        doctor_specializations=DOCTOR_SPECIALIZATIONS,
        appt_statuses=APPT_STATUS,
        room_types=ROOM_TYPES,
        room_statuses=ROOM_STATUS,
        staff_roles=STAFF_ROLES,
        shifts=SHIFTS,
        payment_methods=PAYMENT_METHODS,
        payment_statuses=PAYMENT_STATUS,
        medicine_categories=MEDICINE_CATEGORIES,
        defect_categories=DEFECT_CATEGORIES,
        defect_severities=DEFECT_SEVERITY,
        defect_statuses=DEFECT_STATUS,
        allergies=ALLERGIES,
        standard_slots=STANDARD_APPOINTMENT_SLOTS,
        user_roles=USER_ROLES,
        dosage_frequencies=DOSAGE_FREQUENCIES,
        admission_statuses=ADMISSION_STATUS,
        order_types=ORDER_TYPES,
        order_urgencies=ORDER_URGENCIES,
        order_statuses=ORDER_STATUSES,
        token_statuses=TOKEN_STATUSES,
        message_urgencies=MESSAGE_URGENCIES
    )


@app.errorhandler(403)
def handle_forbidden(e):
    from flask import jsonify
    if flask_request.path.startswith("/api/"):
        return jsonify({"error": "Access denied for your active role."}), 403
    return render_template(
        "error.html",
        code=403,
        title=APP_TITLE,
        category="Access Restricted",
        heading="You do not have access to this page",
        message="You do not have access to the requested clinical module. Contact your administrator or switch to an authorized role."
    ), 403


@app.errorhandler(404)
def handle_not_found(e):
    from flask import jsonify
    if flask_request.path.startswith("/api/"):
        return jsonify({"error": "Resource not found."}), 404
    return render_template(
        "error.html",
        code=404,
        title=APP_TITLE,
        category="Not Found",
        heading="Page not found",
        message="The link or module you opened does not exist or may have moved. Return to your workspace or switch roles below."
    ), 404


@app.errorhandler(500)
def handle_server_error(e):
    from flask import jsonify
    if flask_request.path.startswith("/api/"):
        return jsonify({"error": "Unexpected internal error. Please try again."}), 500
    return render_template(
        "error.html",
        code=500,
        title=APP_TITLE,
        category="Server Notice",
        heading="Something went wrong",
        message="We could not complete your request safely. Return to your workspace and retry the action, or contact support if this continues."
    ), 500


@app.errorhandler(sqlite3.IntegrityError)
def handle_sqlite_integrity_error(e):
    from flask import jsonify
    msg = str(e)
    if "UNIQUE" in msg.upper():
        return jsonify({"error": "Duplicate record", "message": "Duplicate record: this entry already exists."}), 409
    return jsonify({"error": "Database constraint error", "message": msg}), 400


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
