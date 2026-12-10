"""
masters_api.py -- REST API Blueprint for Admin Institutional Masters:
  - Doctor Weekly Schedules (`doctor_schedule`)
  - Service & Tariff Master (`service_tariffs`)
  - Room & Bed Types Master (`room_types`)
  - Lab Test Catalogue (`lab_test_catalog`)
  - OPD Desks & User/Department Mapping (`opd_desks`)
All mutations enforce server-side RBAC, validation, deactivation when referenced, and audit logging.
"""
from datetime import datetime
from flask import Blueprint, request, jsonify, session
from database.db_manager import get_connection, log_audit
from auth.permissions import require_permission, require_any_permission

masters_bp = Blueprint("masters_api", __name__)


def _now():
    return datetime.now().isoformat(timespec="seconds")


# ---------------- 1. DOCTOR WEEKLY SCHEDULES ----------------
@masters_bp.route("/doctors/<int:doctor_id>/schedule", methods=["GET"])
@require_any_permission("people.roster.view", "front_office.patient.view", "front_office.appointment.view", "admin.logs.view", "admin.health.view", "admin.users.manage", "admin.masters.manage", "governance.approval.manage", "clinical.summary.view", "clinical.soap_note.view", "clinical.vitals.view", "clinical.mar.view", "clinical.order.view", "clinical.prescription.view", "opd_desk.queue.view")
def get_doctor_schedule(doctor_id):
    conn = get_connection()
    try:
        doc = conn.execute("SELECT doctor_id, full_name, department, phone FROM doctors WHERE doctor_id = ?", (doctor_id,)).fetchone()
        if not doc:
            return jsonify({"error": f"Doctor #{doctor_id} not found"}), 404
        rows = conn.execute(
            "SELECT schedule_id, doctor_id, weekday, start_time, end_time, slot_minutes "
            "FROM doctor_schedule WHERE doctor_id = ? ORDER BY weekday, start_time",
            (doctor_id,),
        ).fetchall()
        return jsonify({
            "doctor": dict(doc),
            "schedules": [dict(r) for r in rows],
        }), 200
    finally:
        conn.close()


@masters_bp.route("/doctors/<int:doctor_id>/schedule", methods=["PUT"])
@require_any_permission("people.shift.manage", "admin.masters.manage")
def update_doctor_schedule(doctor_id):
    data = request.get_json() or {}
    schedules = data.get("schedules")
    user = session.get("username", "admin")
    if not isinstance(schedules, list) or len(schedules) == 0:
        return jsonify({"error": "At least one weekly schedule slot is required"}), 400

    cleaned = []
    for item in schedules:
        try:
            wd = int(item.get("weekday"))
            slot_min = int(item.get("slot_minutes", 15))
        except (TypeError, ValueError):
            return jsonify({"error": "Weekday and slot minutes must be integers"}), 400
        start_t = (item.get("start_time") or "").strip()
        end_t = (item.get("end_time") or "").strip()
        if wd < 0 or wd > 6:
            return jsonify({"error": "Weekday must be between 0 (Mon) and 6 (Sun)"}), 400
        if len(start_t) != 5 or len(end_t) != 5 or start_t >= end_t:
            return jsonify({"error": f"Invalid shift window '{start_t} - {end_t}' for weekday {wd}"}), 400
        if slot_min < 5 or slot_min > 120:
            return jsonify({"error": "Slot duration must be between 5 and 120 minutes"}), 400
        cleaned.append((doctor_id, wd, start_t, end_t, slot_min, _now()))

    conn = get_connection()
    try:
        doc = conn.execute("SELECT full_name FROM doctors WHERE doctor_id = ?", (doctor_id,)).fetchone()
        if not doc:
            return jsonify({"error": f"Doctor #{doctor_id} not found"}), 404
        conn.execute("DELETE FROM doctor_schedule WHERE doctor_id = ?", (doctor_id,))
        conn.executemany(
            "INSERT INTO doctor_schedule (doctor_id, weekday, start_time, end_time, slot_minutes, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            cleaned,
        )
        log_audit(conn, "doctor_schedule", doctor_id, "UPDATE", f"Updated weekly schedule ({len(cleaned)} days) for {doc['full_name']}", user)
        conn.commit()
        rows = conn.execute("SELECT * FROM doctor_schedule WHERE doctor_id = ? ORDER BY weekday", (doctor_id,)).fetchall()
        return jsonify({"message": "Doctor weekly schedule saved", "schedules": [dict(r) for r in rows]}), 200
    finally:
        conn.close()


# ---------------- 2. SERVICE / TARIFF MASTER ----------------
@masters_bp.route("/tariffs", methods=["GET"])
@require_any_permission("admin.logs.view", "admin.health.view", "admin.users.manage", "admin.masters.manage", "governance.approval.manage", "billing.view", "insurance.view", "front_office.patient.view", "front_office.appointment.view")
def list_tariffs():
    active_only = request.args.get("active_only") == "1"
    conn = get_connection()
    try:
        sql = """
            SELECT t.*, d.name AS department_name
            FROM service_tariffs t
            LEFT JOIN departments d ON t.department_id = d.department_id
        """
        if active_only:
            sql += " WHERE t.is_active = 1"
        sql += " ORDER BY t.category, t.service_name"
        rows = conn.execute(sql).fetchall()
        return jsonify([dict(r) for r in rows]), 200
    finally:
        conn.close()


@masters_bp.route("/tariffs", methods=["POST"])
@require_any_permission("admin.users.manage", "admin.masters.manage", "admin.backups.manage")
def create_tariff():
    data = request.get_json() or {}
    code = (data.get("service_code") or "").strip().upper()
    name = (data.get("service_name") or "").strip()
    cat = (data.get("category") or "Other").strip()
    dept_id = data.get("department_id") or None
    user = session.get("username", "admin")
    try:
        amt = float(data.get("amount", -1))
    except (TypeError, ValueError):
        return jsonify({"error": "Tariff amount must be numeric"}), 400

    valid_cats = ("Consultation", "Procedure", "Lab", "Imaging", "Bed", "Package", "Other")
    if not code or not name:
        return jsonify({"error": "Service code and service name are required"}), 400
    if cat not in valid_cats:
        return jsonify({"error": f"Category must be one of {valid_cats}"}), 400
    if amt < 0:
        return jsonify({"error": "Tariff amount cannot be negative"}), 400

    now_ts = _now()
    hsn = (data.get("hsn_sac_code") or "").strip()
    gst_rate = float(data.get("gst_rate") or 0.0)
    tax_cat = (data.get("tax_category") or ("Taxable" if gst_rate > 0 else "Exempt")).strip()
    if tax_cat not in ("Exempt", "Taxable"):
        tax_cat = "Exempt"
    conn = get_connection()
    try:
        dup = conn.execute("SELECT 1 FROM service_tariffs WHERE UPPER(service_code) = ?", (code,)).fetchone()
        if dup:
            return jsonify({"error": f"Tariff code '{code}' already exists"}), 400
        tcols = {r["name"] for r in conn.execute("PRAGMA table_info(service_tariffs)").fetchall()}
        if "gst_rate" in tcols:
            cur = conn.execute(
                "INSERT INTO service_tariffs (service_code, service_name, category, department_id, amount, hsn_sac_code, gst_rate, tax_category, is_active, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)",
                (code, name, cat, int(dept_id) if dept_id else None, amt, hsn, gst_rate, tax_cat, now_ts, now_ts),
            )
        else:
            cur = conn.execute(
                "INSERT INTO service_tariffs (service_code, service_name, category, department_id, amount, is_active, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, 1, ?, ?)",
                (code, name, cat, int(dept_id) if dept_id else None, amt, now_ts, now_ts),
            )
        tid = cur.lastrowid
        log_audit(conn, "service_tariffs", tid, "INSERT", f"Created tariff [{code}] {name} @ Rs.{amt:.2f}", user)
        conn.commit()
        return jsonify({"message": "Tariff added", "tariff_id": tid}), 201
    finally:
        conn.close()


@masters_bp.route("/tariffs/<int:tariff_id>", methods=["PUT"])
@require_any_permission("admin.users.manage", "admin.roles.manage", "admin.masters.manage", "admin.settings.manage", "admin.backups.manage")
def update_tariff(tariff_id):
    data = request.get_json() or {}
    name = (data.get("service_name") or "").strip()
    cat = (data.get("category") or "Other").strip()
    dept_id = data.get("department_id") or None
    user = session.get("username", "admin")
    try:
        amt = float(data.get("amount", -1))
    except (TypeError, ValueError):
        return jsonify({"error": "Tariff amount must be numeric"}), 400
    if not name or amt < 0:
        return jsonify({"error": "Valid service name and non-negative amount required"}), 400

    conn = get_connection()
    try:
        row = conn.execute("SELECT service_code FROM service_tariffs WHERE tariff_id = ?", (tariff_id,)).fetchone()
        if not row:
            return jsonify({"error": "Tariff not found"}), 404
        from api.governance_sod_api import queue_pending_approval
        aid = queue_pending_approval(
            conn,
            "UPDATE_TARIFF",
            "service_tariffs",
            tariff_id,
            {
                "service_name": name,
                "category": cat,
                "department_id": int(dept_id) if dept_id else None,
                "amount": amt,
            },
            user,
            session.get("role", "System Administrator"),
        )
        conn.commit()
        return jsonify({
            "pending_approval": True,
            "approval_id": aid,
            "message": "Tariff update queued for four-eyes approval",
        }), 202
    finally:
        conn.close()


@masters_bp.route("/tariffs/<int:tariff_id>/toggle-active", methods=["POST"])
@require_any_permission("admin.users.manage", "admin.roles.manage", "admin.masters.manage", "admin.settings.manage", "admin.backups.manage")
def toggle_tariff_active(tariff_id):
    user = session.get("username", "admin")
    conn = get_connection()
    try:
        row = conn.execute("SELECT service_code, is_active FROM service_tariffs WHERE tariff_id = ?", (tariff_id,)).fetchone()
        if not row:
            return jsonify({"error": "Tariff not found"}), 404
        next_state = 0 if int(row["is_active"]) == 1 else 1
        conn.execute("UPDATE service_tariffs SET is_active = ?, updated_at = ? WHERE tariff_id = ?", (next_state, _now(), tariff_id))
        log_audit(conn, "service_tariffs", tariff_id, "UPDATE", f"{'Activated' if next_state else 'Deactivated'} tariff {row['service_code']}", user)
        conn.commit()
        return jsonify({"message": "Tariff status updated", "is_active": next_state}), 200
    finally:
        conn.close()


# ---------------- 3. ROOM & BED TYPES MASTER ----------------
@masters_bp.route("/room-types", methods=["GET"])
@require_any_permission("admin.logs.view", "admin.health.view", "admin.users.manage", "admin.masters.manage", "governance.approval.manage", "inpatient.bed.view", "inpatient.admission.view", "ot.view", "front_office.patient.view", "front_office.appointment.view")
def list_room_types():
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM room_types ORDER BY default_rate, type_name").fetchall()
        return jsonify([dict(r) for r in rows]), 200
    finally:
        conn.close()


@masters_bp.route("/room-types", methods=["POST"])
@require_any_permission("admin.users.manage", "admin.masters.manage", "admin.backups.manage")
def create_room_type():
    data = request.get_json() or {}
    tname = (data.get("type_name") or "").strip()
    desc = (data.get("description") or "").strip()
    user = session.get("username", "admin")
    try:
        rate = float(data.get("default_rate", -1))
    except (TypeError, ValueError):
        return jsonify({"error": "Default rate must be numeric"}), 400
    if not tname or rate < 0:
        return jsonify({"error": "Room type name and non-negative rate required"}), 400

    conn = get_connection()
    try:
        dup = conn.execute("SELECT 1 FROM room_types WHERE LOWER(type_name) = LOWER(?)", (tname,)).fetchone()
        if dup:
            return jsonify({"error": f"Room type '{tname}' already exists"}), 400
        cur = conn.execute(
            "INSERT INTO room_types (type_name, default_rate, description, is_active, created_at) VALUES (?, ?, ?, 1, ?)",
            (tname, rate, desc, _now()),
        )
        tid = cur.lastrowid
        log_audit(conn, "room_types", tid, "INSERT", f"Created room type '{tname}' (Rs.{rate:.2f}/day)", user)
        conn.commit()
        return jsonify({"message": "Room type created", "type_id": tid}), 201
    finally:
        conn.close()


@masters_bp.route("/room-types/<int:type_id>/toggle-active", methods=["POST"])
@require_any_permission("admin.users.manage", "admin.roles.manage", "admin.masters.manage", "admin.settings.manage", "admin.backups.manage")
def toggle_room_type_active(type_id):
    user = session.get("username", "admin")
    conn = get_connection()
    try:
        row = conn.execute("SELECT type_name, is_active FROM room_types WHERE type_id = ?", (type_id,)).fetchone()
        if not row:
            return jsonify({"error": "Room type not found"}), 404
        next_state = 0 if int(row["is_active"]) == 1 else 1
        conn.execute("UPDATE room_types SET is_active = ? WHERE type_id = ?", (next_state, type_id))
        log_audit(conn, "room_types", type_id, "UPDATE", f"{'Activated' if next_state else 'Deactivated'} room type '{row['type_name']}'", user)
        conn.commit()
        return jsonify({"message": "Room type updated", "is_active": next_state}), 200
    finally:
        conn.close()


# ---------------- 4. LAB TEST CATALOGUE MASTER ----------------
@masters_bp.route("/lab-tests/catalog", methods=["GET"])
@require_any_permission("admin.logs.view", "admin.health.view", "admin.users.manage", "admin.masters.manage", "governance.approval.manage", "diagnostics.lab.view", "diagnostics.radiology.view", "diagnostics.bloodbank.view", "clinical.summary.view", "clinical.soap_note.view", "clinical.vitals.view", "clinical.mar.view", "clinical.order.view", "clinical.prescription.view")
def list_lab_catalog():
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM lab_test_catalog ORDER BY category, test_name").fetchall()
        return jsonify([dict(r) for r in rows]), 200
    finally:
        conn.close()


@masters_bp.route("/lab-tests/catalog", methods=["POST"])
@require_any_permission("admin.users.manage", "admin.masters.manage", "admin.backups.manage")
def create_lab_catalog_item():
    data = request.get_json() or {}
    tcode = (data.get("test_code") or "").strip().upper()
    tname = (data.get("test_name") or "").strip()
    cat = (data.get("category") or "Hematology").strip()
    unit = (data.get("unit") or "").strip()
    user = session.get("username", "admin")
    try:
        rmin = float(data.get("ref_min", 0))
        rmax = float(data.get("ref_max", 0))
        price = float(data.get("price", 0))
    except (TypeError, ValueError):
        return jsonify({"error": "Reference bounds and price must be numeric"}), 400

    if not tcode or not tname or not unit:
        return jsonify({"error": "Test code, test name, and unit are required"}), 400
    if rmin > rmax:
        return jsonify({"error": "Reference minimum cannot exceed maximum"}), 400
    if price < 0:
        return jsonify({"error": "Price cannot be negative"}), 400

    conn = get_connection()
    try:
        dup = conn.execute("SELECT 1 FROM lab_test_catalog WHERE UPPER(test_code) = ? OR LOWER(test_name) = LOWER(?)", (tcode, tname)).fetchone()
        if dup:
            return jsonify({"error": f"Lab catalog item '{tname}' or code '{tcode}' already exists"}), 400
        cur = conn.execute(
            "INSERT INTO lab_test_catalog (test_code, test_name, category, unit, ref_min, ref_max, price, is_active, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?)",
            (tcode, tname, cat, unit, rmin, rmax, price, _now()),
        )
        cid = cur.lastrowid
        log_audit(conn, "lab_test_catalog", cid, "INSERT", f"Added lab catalog test [{tcode}] {tname}", user)
        conn.commit()
        return jsonify({"message": "Lab test added to catalog", "catalog_id": cid}), 201
    finally:
        conn.close()


@masters_bp.route("/lab-tests/catalog/<int:catalog_id>/toggle-active", methods=["POST"])
@require_any_permission("admin.users.manage", "admin.roles.manage", "admin.masters.manage", "admin.settings.manage", "admin.backups.manage")
def toggle_lab_catalog_active(catalog_id):
    user = session.get("username", "admin")
    conn = get_connection()
    try:
        row = conn.execute("SELECT test_name, is_active FROM lab_test_catalog WHERE catalog_id = ?", (catalog_id,)).fetchone()
        if not row:
            return jsonify({"error": "Catalog item not found"}), 404
        next_state = 0 if int(row["is_active"]) == 1 else 1
        conn.execute("UPDATE lab_test_catalog SET is_active = ? WHERE catalog_id = ?", (next_state, catalog_id))
        log_audit(conn, "lab_test_catalog", catalog_id, "UPDATE", f"{'Activated' if next_state else 'Deactivated'} lab test '{row['test_name']}'", user)
        conn.commit()
        return jsonify({"message": "Lab test catalog updated", "is_active": next_state}), 200
    finally:
        conn.close()


# ---------------- 5. OPD DESKS & USER/DEPARTMENT ASSIGNMENTS ----------------
@masters_bp.route("/opd-desks", methods=["GET"])
@require_any_permission("admin.logs.view", "admin.health.view", "admin.users.manage", "admin.masters.manage", "governance.approval.manage", "opd_desk.queue.view")
def list_opd_desks():
    conn = get_connection()
    try:
        desks = [dict(r) for r in conn.execute("SELECT * FROM opd_desks ORDER BY is_general_fallback DESC, desk_name").fetchall()]
        for d in desks:
            dept_rows = conn.execute("""
                SELECT dep.department_id, dep.name, dep.code
                FROM opd_desk_departments odd
                JOIN departments dep ON dep.department_id = odd.department_id
                WHERE odd.desk_id = ?
                ORDER BY dep.name
            """, (d["desk_id"],)).fetchall()
            user_rows = conn.execute("""
                SELECT u.user_id, u.username, u.full_name
                FROM opd_desk_users odu
                JOIN users u ON u.user_id = odu.user_id
                WHERE odu.desk_id = ?
                ORDER BY u.username
            """, (d["desk_id"],)).fetchall()
            d["departments"] = [dict(x) for x in dept_rows]
            d["users"] = [dict(x) for x in user_rows]
        return jsonify(desks), 200
    finally:
        conn.close()


@masters_bp.route("/opd-desks", methods=["POST"])
@require_any_permission("admin.users.manage", "admin.masters.manage", "admin.backups.manage")
def create_opd_desk():
    data = request.get_json() or {}
    dcode = (data.get("desk_code") or "").strip().upper()
    dname = (data.get("desk_name") or "").strip()
    loc = (data.get("location") or "Ground Floor - OPD").strip()
    is_fb = 1 if data.get("is_general_fallback") else 0
    dept_ids = data.get("department_ids") or []
    user_ids = data.get("user_ids") or []
    user = session.get("username", "admin")

    if not dcode or not dname:
        return jsonify({"error": "Desk code and desk name are required"}), 400

    conn = get_connection()
    try:
        dup = conn.execute("SELECT 1 FROM opd_desks WHERE UPPER(desk_code) = ? OR LOWER(desk_name) = LOWER(?)", (dcode, dname)).fetchone()
        if dup:
            return jsonify({"error": f"OPD desk '{dname}' or code '{dcode}' already exists"}), 400
        cur = conn.execute(
            "INSERT INTO opd_desks (desk_code, desk_name, location, is_general_fallback, is_active, created_at) VALUES (?, ?, ?, ?, 1, ?)",
            (dcode, dname, loc, is_fb, _now()),
        )
        desk_id = cur.lastrowid
        for did in dept_ids:
            conn.execute("INSERT OR IGNORE INTO opd_desk_departments (desk_id, department_id) VALUES (?, ?)", (desk_id, int(did)))
        for uid in user_ids:
            conn.execute("INSERT OR IGNORE INTO opd_desk_users (desk_id, user_id) VALUES (?, ?)", (desk_id, int(uid)))
        log_audit(conn, "opd_desks", desk_id, "INSERT", f"Created OPD Desk '{dname}' (code={dcode}, fallback={is_fb})", user)
        conn.commit()
        return jsonify({"message": "OPD desk created", "desk_id": desk_id}), 201
    finally:
        conn.close()


@masters_bp.route("/opd-desks/<int:desk_id>", methods=["PUT"])
@require_any_permission("admin.users.manage", "admin.roles.manage", "admin.masters.manage", "admin.settings.manage", "admin.backups.manage")
def update_opd_desk(desk_id):
    data = request.get_json() or {}
    dname = (data.get("desk_name") or "").strip()
    loc = (data.get("location") or "").strip()
    is_fb = 1 if data.get("is_general_fallback") else 0
    dept_ids = data.get("department_ids")
    user_ids = data.get("user_ids")
    user = session.get("username", "admin")

    conn = get_connection()
    try:
        desk = conn.execute("SELECT * FROM opd_desks WHERE desk_id = ?", (desk_id,)).fetchone()
        if not desk:
            return jsonify({"error": "OPD desk not found"}), 404
        conn.execute(
            "UPDATE opd_desks SET desk_name = ?, location = ?, is_general_fallback = ? WHERE desk_id = ?",
            (dname or desk["desk_name"], loc or desk["location"], is_fb, desk_id),
        )
        if isinstance(dept_ids, list):
            conn.execute("DELETE FROM opd_desk_departments WHERE desk_id = ?", (desk_id,))
            for did in dept_ids:
                conn.execute("INSERT OR IGNORE INTO opd_desk_departments (desk_id, department_id) VALUES (?, ?)", (desk_id, int(did)))
        if isinstance(user_ids, list):
            conn.execute("DELETE FROM opd_desk_users WHERE desk_id = ?", (desk_id,))
            for uid in user_ids:
                conn.execute("INSERT OR IGNORE INTO opd_desk_users (desk_id, user_id) VALUES (?, ?)", (desk_id, int(uid)))
        log_audit(conn, "opd_desks", desk_id, "UPDATE", f"Updated OPD desk '{dname or desk['desk_name']}'", user)
        conn.commit()
        return jsonify({"message": "OPD desk updated"}), 200
    finally:
        conn.close()


@masters_bp.route("/opd-desks/<int:desk_id>/toggle-active", methods=["POST"])
@require_any_permission("admin.users.manage", "admin.roles.manage", "admin.masters.manage", "admin.settings.manage", "admin.backups.manage")
def toggle_opd_desk_active(desk_id):
    user = session.get("username", "admin")
    conn = get_connection()
    try:
        row = conn.execute("SELECT desk_name, is_active FROM opd_desks WHERE desk_id = ?", (desk_id,)).fetchone()
        if not row:
            return jsonify({"error": "OPD desk not found"}), 404
        next_state = 0 if int(row["is_active"]) == 1 else 1
        conn.execute("UPDATE opd_desks SET is_active = ? WHERE desk_id = ?", (next_state, desk_id))
        log_audit(conn, "opd_desks", desk_id, "UPDATE", f"{'Activated' if next_state else 'Deactivated'} OPD desk '{row['desk_name']}'", user)
        conn.commit()
        return jsonify({"message": "OPD desk status updated", "is_active": next_state}), 200
    finally:
        conn.close()
