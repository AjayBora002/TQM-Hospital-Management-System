"""
doctors.py -- Doctor directory, profiles, and choices REST API endpoints with RBAC.
"""
from flask import Blueprint, request, jsonify, session
import models.doctor as doctor_model
import models.doctor_profile as doc_profile_model
from auth.permissions import require_permission, require_any_permission, get_user_scope
from .helpers import rows_to_list

doctors_bp = Blueprint("doctors", __name__)

_DOCTOR_READ_PERMS = (
    ("front_office", "view"),
    ("clinical", "view"),
    ("opd_desk", "view"),
    ("telemedicine", "view"),
    ("admin", "view"),
    ("people", "view"),
    ("patient_portal.self.book", None),
    ("clinical.telemedicine.consult", None),
)


@doctors_bp.route("/doctors", methods=["GET"])
@require_any_permission(*_DOCTOR_READ_PERMS)
def get_doctors():
    docs = rows_to_list(doctor_model.list_all())
    if session.get("role") == "Nurse":
        from database.db_manager import get_connection
        conn = get_connection()
        try:
            scope = get_user_scope(conn, session.get("username", ""), "Nurse")
        finally:
            conn.close()
        depts = {d.lower() for d in (scope.get("departments") or set())}
        if not depts:
            return jsonify([])
        docs = [d for d in docs if (d.get("department") or "").strip().lower() in depts]
    elif session.get("role") == "OPD Desk Attendant":
        from models import opd_desk as desk_model
        depts = desk_model.get_user_department_names(session.get("user_id"))
        if not depts:
            return jsonify([])
        docs = [d for d in docs if (d.get("department") or "").strip().lower() in depts]
    return jsonify(docs)


@doctors_bp.route("/doctors/specialized", methods=["GET"])
@require_any_permission(*_DOCTOR_READ_PERMS)
def get_specialized_doctors():
    department = request.args.get("department")
    docs = doc_profile_model.list_specialized_doctors(department=department)
    if session.get("role") == "OPD Desk Attendant":
        from models import opd_desk as desk_model
        depts = desk_model.get_user_department_names(session.get("user_id"))
        docs = [d for d in docs if (d.get("department") or "").strip().lower() in depts]
    return jsonify(docs), 200


@doctors_bp.route("/doctors/choices", methods=["GET"])
@require_any_permission(*_DOCTOR_READ_PERMS)
def get_doctor_choices():
    from database.db_manager import get_connection
    dept = (request.args.get("department") or "").strip()
    q = (request.args.get("q") or "").strip().lower()
    conn = get_connection()
    try:
        sql = """
            SELECT DISTINCT d.doctor_id, d.full_name, d.department
            FROM doctors d
            INNER JOIN (SELECT DISTINCT doctor_id FROM doctor_schedule) ds ON ds.doctor_id = d.doctor_id
            WHERE COALESCE(d.is_active, 1) = 1
        """
        params = []
        if dept:
            sql += " AND d.department = ?"
            params.append(dept)
        if q:
            sql += " AND (LOWER(d.full_name) LIKE ? OR LOWER(d.department) LIKE ?)"
            params.extend([f"%{q}%", f"%{q}%"])
        sql += " ORDER BY d.department, d.full_name"
        rows = conn.execute(sql, tuple(params)).fetchall()
        if session.get("role") == "OPD Desk Attendant":
            from models import opd_desk as desk_model
            depts = desk_model.get_user_department_names(session.get("user_id"))
            rows = [r for r in rows if (r["department"] or "").strip().lower() in depts]
        return jsonify([
            {
                "id": r["doctor_id"],
                "label": f"{r['full_name']} ({r['department']})",
                "full_name": r["full_name"],
                "department": r["department"],
            }
            for r in rows
        ])
    finally:
        conn.close()


@doctors_bp.route("/doctors", methods=["POST"])
@require_any_permission("people.staff.manage", "people.shift.manage", "people.leave.manage", "people.payroll.manage")
def create_doctor():
    data = request.json or {}
    new_id = doctor_model.add(
        full_name=data.get("full_name"),
        department=data.get("department"),
        phone=data.get("phone")
    )
    if data.get("specialization"):
        doc_profile_model.save_profile(
            doctor_id=new_id,
            specialization=data.get("specialization"),
            qualifications=data.get("qualifications", "MBBS, MD"),
            experience_years=int(data.get("experience_years", 5)),
            consultation_fee=float(data.get("consultation_fee", 500.0)),
            room_number=data.get("room_number", "OPD-101"),
            max_daily_patients=int(data.get("max_daily_patients", 30))
        )
    try:
        from database.db_manager import get_connection, ensure_doctor_user_account
        conn = get_connection()
        try:
            ensure_doctor_user_account(conn, new_id, data.get("full_name"), data.get("department"))
            conn.commit()
        finally:
            conn.close()
    except Exception:
        pass
    return jsonify({"doctor_id": new_id, "status": "created"}), 201


@doctors_bp.route("/doctors/<int:doctor_id>", methods=["PUT"])
@require_any_permission("people.staff.manage", "people.shift.manage", "people.leave.manage", "people.nurse_assignment.manage")
def update_doctor(doctor_id):
    data = request.json or {}
    doctor_model.update(
        doctor_id=doctor_id,
        full_name=data.get("full_name"),
        department=data.get("department"),
        phone=data.get("phone")
    )
    if data.get("specialization"):
        doc_profile_model.save_profile(
            doctor_id=doctor_id,
            specialization=data.get("specialization"),
            qualifications=data.get("qualifications", "MBBS, MD"),
            experience_years=int(data.get("experience_years", 5)),
            consultation_fee=float(data.get("consultation_fee", 500.0)),
            room_number=data.get("room_number", "OPD-101"),
            max_daily_patients=int(data.get("max_daily_patients", 30))
        )
    return jsonify({"status": "updated"})


@doctors_bp.route("/doctors/<int:doctor_id>", methods=["DELETE"])
@require_permission("people.staff.manage")
def delete_doctor(doctor_id):
    from flask import session
    from database.db_manager import get_connection, log_audit
    user = session.get("username", "admin")
    conn = get_connection()
    try:
        ref_cnt = (
            conn.execute("SELECT COUNT(*) FROM appointments WHERE doctor_id = ?", (doctor_id,)).fetchone()[0]
            + conn.execute("SELECT COUNT(*) FROM prescriptions WHERE doctor_id = ?", (doctor_id,)).fetchone()[0]
            + conn.execute("SELECT COUNT(*) FROM encounters WHERE doctor_id = ?", (doctor_id,)).fetchone()[0]
        )
        if ref_cnt > 0:
            conn.execute("UPDATE doctors SET is_active = 0 WHERE doctor_id = ?", (doctor_id,))
            log_audit(conn, "doctors", doctor_id, "UPDATE", f"Deactivated referenced doctor #{doctor_id} instead of delete", user)
            conn.commit()
            return jsonify({"status": "deactivated", "deactivated": True, "message": "Doctor has clinical references and was deactivated safely"}), 200
    finally:
        conn.close()
    doctor_model.delete(doctor_id)
    return jsonify({"status": "deleted", "deactivated": False})


@doctors_bp.route("/doctors/<int:doctor_id>/toggle-active", methods=["POST"])
@require_any_permission("people.staff.manage", "people.shift.manage", "people.leave.manage", "people.nurse_assignment.manage")
def toggle_doctor_active(doctor_id):
    from flask import session
    from database.db_manager import get_connection, log_audit
    user = session.get("username", "admin")
    conn = get_connection()
    try:
        row = conn.execute("SELECT full_name, is_active FROM doctors WHERE doctor_id = ?", (doctor_id,)).fetchone()
        if not row:
            return jsonify({"error": "Doctor not found"}), 404
        next_state = 0 if int(row["is_active"] if row["is_active"] is not None else 1) == 1 else 1
        conn.execute("UPDATE doctors SET is_active = ? WHERE doctor_id = ?", (next_state, doctor_id))
        log_audit(conn, "doctors", doctor_id, "UPDATE", f"{'Activated' if next_state else 'Deactivated'} doctor '{row['full_name']}'", user)
        conn.commit()
        return jsonify({"message": "Doctor status updated", "is_active": next_state}), 200
    finally:
        conn.close()
