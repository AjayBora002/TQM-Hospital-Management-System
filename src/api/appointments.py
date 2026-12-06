"""
appointments.py -- Appointment scheduling REST API endpoints with Clinical Poka-Yoke conflict prevention
and server-side RBAC enforcement.
"""
import sqlite3
from flask import Blueprint, request, jsonify, session
import models.appointment as appointment_model
from auth.permissions import require_permission, require_any_permission
from utils.validators import validate_appointment_payload
from utils.exception_handler import ValidationError
from .helpers import rows_to_list

appointments_bp = Blueprint("appointments", __name__)


@appointments_bp.route("/appointments", methods=["GET"])
@require_any_permission("front_office.appointment.view", "patient_portal.self.book")
def get_appointments():
    appts = rows_to_list(appointment_model.list_all())
    role = session.get("role")
    if role == "Patient":
        from api.patient_portal_api import _resolve_current_patient_id
        pid = _resolve_current_patient_id()
        appts = [a for a in appts if a.get("patient_id") == pid]
    elif role == "OPD Desk Attendant":
        from models import opd_desk as desk_model
        from database.db_manager import get_connection
        depts = desk_model.get_user_department_names(session.get("user_id"))
        if not depts:
            return jsonify([])
        conn = get_connection()
        try:
            allowed_ids = {
                r["appointment_id"]
                for r in conn.execute(
                    "SELECT a.appointment_id, d.department FROM appointments a JOIN doctors d ON d.doctor_id = a.doctor_id"
                ).fetchall()
                if (r["department"] or "").strip().lower() in depts
            }
        finally:
            conn.close()
        appts = [a for a in appts if a.get("appointment_id") in allowed_ids]
    return jsonify(appts)


@appointments_bp.route("/appointments", methods=["POST"])
@require_any_permission("front_office.appointment.book", "patient_portal.self.book")
def create_appointment():
    from database.db_manager import get_connection
    data = request.json or {}

    dept_name = (data.get("department") or "").strip()
    dept_id = data.get("department_id")
    raw_doc_id = data.get("doctor_id")

    conn = get_connection()
    try:
        if dept_id and not dept_name:
            drow = conn.execute("SELECT name FROM departments WHERE department_id = ?", (int(dept_id),)).fetchone()
            dept_name = drow["name"] if drow else ""

        if dept_name:
            active_docs = conn.execute(
                "SELECT doctor_id FROM doctors WHERE department = ? AND COALESCE(is_active, 1) = 1",
                (dept_name,),
            ).fetchall()
            if not active_docs:
                return jsonify({
                    "error": "No doctor available",
                    "message": f"No doctor available for department '{dept_name}'.",
                }), 400
            if not raw_doc_id:
                data["doctor_id"] = active_docs[0]["doctor_id"]
                raw_doc_id = data["doctor_id"]

        if not raw_doc_id:
            return jsonify({
                "error": "No doctor available",
                "message": "No doctor available for booking.",
            }), 400

        doc_row = conn.execute(
            "SELECT doctor_id, full_name, department, COALESCE(is_active, 1) AS is_active FROM doctors WHERE doctor_id = ?",
            (int(raw_doc_id),),
        ).fetchone()
        if not doc_row or int(doc_row["is_active"]) != 1:
            return jsonify({
                "error": "No doctor available",
                "message": "No doctor available: selected doctor is inactive or unavailable.",
            }), 400
        if dept_name and doc_row["department"] != dept_name:
            return jsonify({
                "error": "Department mismatch",
                "message": f"Selected doctor belongs to '{doc_row['department']}', not '{dept_name}'.",
            }), 400
    finally:
        conn.close()

    validate_appointment_payload(data)

    patient_id = int(data.get("patient_id"))
    doctor_id = int(data.get("doctor_id"))
    appt_date = data.get("appt_date")
    appt_time = data.get("appt_time")
    status = data.get("status", "Scheduled")

    # Doctor leave check
    if appointment_model.is_doctor_on_leave(doctor_id, appt_date):
        return jsonify({
            "error": "Doctor on leave",
            "message": "Doctor on leave for the selected date.",
        }), 409

    # Poka-Yoke Check 1: Doctor double-booking prevention
    doc_conflict = appointment_model.has_conflict(doctor_id, appt_date, appt_time)
    if doc_conflict:
        return jsonify({
            "error": "Doctor Double-Booking Conflict",
            "message": f"Clinical Poka-Yoke Alert: {doc_conflict['doctor']} is already booked at {appt_time} on {appt_date} (Patient: {doc_conflict['patient']}).",
            "conflict_type": "DOCTOR_OVERLAP"
        }), 409

    # Poka-Yoke Check 2: Patient overlapping appointment prevention
    pat_conflict = appointment_model.has_patient_conflict(patient_id, appt_date, appt_time)
    if pat_conflict:
        return jsonify({
            "error": "Patient Overlap Conflict",
            "message": f"Clinical Poka-Yoke Alert: Patient already has a scheduled appointment with {pat_conflict['doctor']} at {appt_time} on {appt_date}.",
            "conflict_type": "PATIENT_OVERLAP"
        }), 409

    try:
        new_id = appointment_model.add(
            patient_id=patient_id,
            doctor_id=doctor_id,
            appt_date=appt_date,
            appt_time=appt_time,
            status=status,
            changed_by="web_user",
            reason=data.get("notes") or "Web appointment booking"
        )
        try:
            from database.db_manager import get_connection, notify_doctor_by_id
            nc = get_connection()
            try:
                p_row = nc.execute("SELECT full_name FROM patients WHERE patient_id = ?", (patient_id,)).fetchone()
                pname = p_row["full_name"] if p_row else f"Patient #{patient_id}"
                notify_doctor_by_id(nc, doctor_id, "New Appointment Scheduled", f"{pname} scheduled for {appt_date} at {appt_time}", link="#appointments")
                nc.commit()
            finally:
                nc.close()
        except Exception:
            pass
        return jsonify({"appointment_id": new_id, "status": "created"}), 201
    except sqlite3.IntegrityError as e:
        return jsonify({
            "error": "Conflict",
            "message": f"Appointment slot or constraint conflict: {str(e)}",
            "conflict_type": "SLOT_CONFLICT"
        }), 409


@appointments_bp.route("/appointments/<int:appointment_id>", methods=["PUT"])
@require_any_permission("front_office.patient.edit", "front_office.appointment.edit")
def update_appointment(appointment_id):
    data = request.json or {}
    validate_appointment_payload(data)

    patient_id = int(data.get("patient_id"))
    doctor_id = int(data.get("doctor_id"))
    appt_date = data.get("appt_date")
    appt_time = data.get("appt_time")
    status = data.get("status")

    # Poka-Yoke Check: Doctor double-booking prevention excluding current appointment
    if status not in ("Cancelled", "No-show"):
        if appointment_model.is_doctor_on_leave(doctor_id, appt_date):
            return jsonify({
                "error": "Doctor on leave",
                "message": "Doctor on leave for the selected date.",
            }), 409
        doc_conflict = appointment_model.has_conflict(doctor_id, appt_date, appt_time, exclude_id=appointment_id)
        if doc_conflict:
            return jsonify({
                "error": "Doctor Double-Booking Conflict",
                "message": f"Clinical Poka-Yoke Alert: {doc_conflict['doctor']} is already booked at {appt_time} on {appt_date} (Patient: {doc_conflict['patient']}).",
                "conflict_type": "DOCTOR_OVERLAP"
            }), 409

    try:
        appointment_model.update(
            appointment_id=appointment_id,
            patient_id=patient_id,
            doctor_id=doctor_id,
            appt_date=appt_date,
            appt_time=appt_time,
            status=status,
            changed_by="web_user",
            reason=data.get("notes") or "Web appointment update",
            validate_transition=True
        )
        return jsonify({"status": "updated"})
    except sqlite3.IntegrityError as e:
        return jsonify({"error": "Conflict", "message": f"Conflict error: {str(e)}"}), 409


@appointments_bp.route("/appointments/<int:appointment_id>/status", methods=["PUT"])
@require_any_permission("front_office.patient.edit", "front_office.appointment.edit", "opd_desk.checkin")
def update_appointment_status(appointment_id):
    data = request.json or {}
    new_status = data.get("status")
    reason = (data.get("reason") or "").strip()
    if new_status == "Cancelled" and not reason:
        return jsonify({"error": "A cancellation reason is required"}), 400
    if not new_status:
        return jsonify({"error": "Missing 'status' in request body."}), 400
    try:
        appointment_model.update_status(
            appointment_id=appointment_id,
            new_status=new_status,
            changed_by="web_user",
            reason=reason,
            validate_transition=True
        )
        return jsonify({"status": "updated", "new_status": new_status})
    except sqlite3.IntegrityError as e:
        return jsonify({"error": "Conflict", "message": f"Conflict error: {str(e)}"}), 409


@appointments_bp.route("/appointments/<int:appointment_id>/history", methods=["GET"])
@require_any_permission("front_office.patient.view", "front_office.appointment.view")
def get_appointment_history(appointment_id):
    history = appointment_model.get_status_history(appointment_id)
    return jsonify(history)



@appointments_bp.route("/doctors/<int:doctor_id>/slots", methods=["GET"])
@require_any_permission("front_office.patient.view", "front_office.appointment.view")
def get_doctor_slots(doctor_id):
    """Retrieve slot availability for a doctor on a given date to guide conflict-free booking."""
    date_str = request.args.get("date")
    if not date_str:
        return jsonify({"error": "Missing 'date' query parameter (YYYY-MM-DD)."}), 400

    slots = appointment_model.get_doctor_available_slots(doctor_id, date_str)
    booked = appointment_model.get_doctor_booked_slots(doctor_id, date_str)
    return jsonify({
        "doctor_id": doctor_id,
        "date": date_str,
        "slots": slots,
        "booked_slots": booked,
        "total_available": sum(1 for s in slots if s["available"])
    })


@appointments_bp.route("/appointments/check-conflict", methods=["POST"])
@require_any_permission("front_office.patient.view", "front_office.appointment.view")
def check_appointment_conflict():
    """Real-time pre-flight conflict checker before submitting form."""
    data = request.json or {}
    doctor_id = int(data.get("doctor_id", 0))
    patient_id = int(data.get("patient_id", 0))
    appt_date = data.get("appt_date")
    appt_time = data.get("appt_time")
    exclude_id = data.get("exclude_id")

    if not (doctor_id and appt_date and appt_time):
        return jsonify({"has_conflict": False, "message": "Incomplete slot parameters."})

    doc_conflict = appointment_model.has_conflict(doctor_id, appt_date, appt_time, exclude_id)
    if doc_conflict:
        return jsonify({
            "has_conflict": True,
            "type": "DOCTOR_OVERLAP",
            "message": f"Conflict: {doc_conflict['doctor']} is already booked at {appt_time} on {appt_date}."
        })

    if patient_id:
        pat_conflict = appointment_model.has_patient_conflict(patient_id, appt_date, appt_time, exclude_id)
        if pat_conflict:
            return jsonify({
                "has_conflict": True,
                "type": "PATIENT_OVERLAP",
                "message": f"Conflict: Patient already has an appointment with {pat_conflict['doctor']} at {appt_time}."
            })

    return jsonify({"has_conflict": False, "message": "Slot is available."})
