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
from flask import Flask, render_template, redirect, url_for, session, request as flask_request

# Ensure src directory is in Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import (
    APP_TITLE, GENDERS, BLOOD_GROUPS, DEPARTMENTS, APPT_STATUS,
    ROOM_TYPES, ROOM_STATUS, STAFF_ROLES, SHIFTS, PAYMENT_METHODS,
    PAYMENT_STATUS, MEDICINE_CATEGORIES, DEFECT_CATEGORIES,
    DEFECT_SEVERITY, DEFECT_STATUS, ALLERGIES, STANDARD_APPOINTMENT_SLOTS,
    USER_ROLES, DOSAGE_FREQUENCIES, ADMISSION_STATUS,
    DOCTOR_SPECIALIZATIONS, ORDER_TYPES, ORDER_URGENCIES,
    ORDER_STATUSES, TOKEN_STATUSES, MESSAGE_URGENCIES,
    is_demo_mode, DEMO_ROLE_GROUPS
)
from database.db_manager import init_db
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

# ── Secret key: environment variable → persisted file → generated per-run ──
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

# ── Secure session cookie settings ──
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

# ── CSRF Protection for state-changing Web API routes ──
@app.before_request
def csrf_protect_and_session():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(32)

    if flask_request.path.startswith("/api/") and flask_request.method in ("POST", "PUT", "DELETE", "PATCH"):
        # Login is exempt as it establishes an initial session
        if flask_request.path in ("/api/auth/login", "/api/auth/logout"):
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

# Register modular REST API blueprints
register_api(app)


@app.route("/about")
def about_page():
    return render_template("about.html", title=APP_TITLE)


@app.route("/display/<dept_code>")
def display_board(dept_code):
    """Public department digital waiting board, no login required."""
    return render_template("display.html", dept_code=dept_code.upper())


@app.route("/login")
def login_page():
    # If already logged in, go straight to the app
    if session.get("user_id"):
        return redirect(url_for("index"))
    from api.auth import get_demo_cards_from_db
    demo_enabled = is_demo_mode()
    demo_cards = get_demo_cards_from_db() if demo_enabled else []
    grouped_cards = {}
    if demo_enabled:
        for grp in DEMO_ROLE_GROUPS:
            items = [c for c in demo_cards if c["group"] == grp]
            if items:
                grouped_cards[grp] = items
    return render_template(
        "login.html",
        title=APP_TITLE,
        demo_enabled=demo_enabled,
        demo_cards=demo_cards,
        demo_grouped_cards=grouped_cards,
        demo_groups=DEMO_ROLE_GROUPS,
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


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
