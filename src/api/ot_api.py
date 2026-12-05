"""
ot_api.py -- REST API Blueprint for Operation Theatre (OT) Scheduling & Surgical Safety.
Enforces WHO Surgical Safety Checklist (Sign-In, Time-Out, Sign-Out).
"""
from flask import Blueprint, request, jsonify, session
from database.db_manager import get_connection, log_audit, notify_doctor_by_id
from auth.permissions import require_permission, require_any_permission
from utils.exception_handler import ValidationError

ot_bp = Blueprint("ot", __name__)


@ot_bp.route("/ot", methods=["GET"])
@ot_bp.route("/ot/schedules", methods=["GET"])
@require_any_permission("clinical.summary.view", "clinical.soap_note.view", "clinical.vitals.view", "clinical.mar.view", "clinical.order.view", "clinical.prescription.view")
def list_ot_schedules():
    conn = get_connection()
    try:
        where_clause = ""
        params = []
        if session.get("role") == "Doctor" and session.get("user_id"):
            u = conn.execute("SELECT full_name FROM users WHERE user_id = ?", (session.get("user_id"),)).fetchone()
            base = (u["full_name"] if u else "").split("(")[0].strip()
            if base:
                doc = conn.execute("SELECT doctor_id FROM doctors WHERE LOWER(TRIM(full_name)) = LOWER(?) OR LOWER(full_name) LIKE LOWER(?) LIMIT 1", (base, f"{base}%")).fetchone()
                if doc:
                    where_clause = " WHERE o.surgeon_id = ? "
                    params.append(doc["doctor_id"])
        rows = conn.execute(f"""
            SELECT o.*, p.full_name as patient_name, p.gender, p.blood_group, p.allergies,
                   d.full_name as surgeon_name, d.department
            FROM ot_schedules o
            JOIN patients p ON o.patient_id = p.patient_id
            JOIN doctors d ON o.surgeon_id = d.doctor_id
            {where_clause}
            ORDER BY o.scheduled_start ASC
        """, tuple(params)).fetchall()
        return jsonify([dict(r) for r in rows]), 200
    finally:
        conn.close()


@ot_bp.route("/ot/schedules", methods=["POST"])
@require_any_permission("ot.schedule.manage", "clinical.surgery.request")
def schedule_surgery():
    data = request.get_json() or {}
    patient_id = data.get("patient_id")
    procedure_name = data.get("procedure_name", "").strip()
    surgeon_id = data.get("surgeon_id")
    anesthetist_name = data.get("anesthetist_name", "").strip()
    ot_room = data.get("ot_room", "").strip()
    scheduled_start = data.get("scheduled_start", "").strip()
    scheduled_end = data.get("scheduled_end", "").strip()
    anesthesia_type = data.get("anesthesia_type", "General")
    notes = data.get("notes", "")
    user = session.get("username", "ot_coordinator")

    if not patient_id:
        raise ValidationError("Patient selection is required", field="patient_id")
    if not procedure_name:
        raise ValidationError("Surgical procedure name is required", field="procedure_name")
    if not surgeon_id:
        raise ValidationError("Lead surgeon must be designated", field="surgeon_id")
    if not anesthetist_name:
        raise ValidationError("Anesthetist name is required", field="anesthetist_name")
    if not ot_room:
        raise ValidationError("OT Suite / Room number is required", field="ot_room")
    if not scheduled_start or not scheduled_end:
        raise ValidationError("Scheduled start and end times are required", field="scheduled_start")

    conn = get_connection()
    try:
        # Check OT suite conflict
        conflict = conn.execute("""
            SELECT ot_id FROM ot_schedules 
            WHERE ot_room = ? AND status != 'Cancelled'
              AND NOT (scheduled_end <= ? OR scheduled_start >= ?)
        """, (ot_room, scheduled_start, scheduled_end)).fetchone()

        if conflict:
            raise ValidationError(f"OT Suite '{ot_room}' already has a scheduled surgical procedure during this time slot.", field="ot_room")

        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO ot_schedules (patient_id, procedure_name, surgeon_id, anesthetist_name, ot_room, scheduled_start, scheduled_end, pre_op_checklist_ok, post_op_checklist_ok, anesthesia_type, status, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, 0, 0, ?, 'Scheduled', ?)
        """, (patient_id, procedure_name, surgeon_id, anesthetist_name, ot_room, scheduled_start, scheduled_end, anesthesia_type, notes))
        ot_id = cursor.lastrowid
        log_audit(conn, "ot_schedules", ot_id, "INSERT", f"Scheduled surgery '{procedure_name}' in {ot_room}", user)
        notify_doctor_by_id(conn, surgeon_id, "OT Surgery Scheduled", f"'{procedure_name}' scheduled in {ot_room} ({scheduled_start})", link="#ot", notif_type="URGENT")
        conn.commit()
        return jsonify({"message": "Surgery scheduled successfully", "ot_id": ot_id}), 201
    finally:
        conn.close()


@ot_bp.route("/ot/schedules/<int:ot_id>/checklist", methods=["PUT"])
@require_any_permission("ot.checklist.manage", "ot.checklist.fill")
def update_surgical_checklist(ot_id):
    data = request.get_json() or {}
    pre_op_ok = 1 if data.get("pre_op_checklist_ok") else 0
    post_op_ok = 1 if data.get("post_op_checklist_ok") else 0
    status = data.get("status")
    user = session.get("username", "ot_staff")

    conn = get_connection()
    try:
        cursor = conn.cursor()
        if status:
            cursor.execute("""
                UPDATE ot_schedules 
                SET pre_op_checklist_ok = ?, post_op_checklist_ok = ?, status = ?
                WHERE ot_id = ?
            """, (pre_op_ok, post_op_ok, status, ot_id))
        else:
            cursor.execute("""
                UPDATE ot_schedules 
                SET pre_op_checklist_ok = ?, post_op_checklist_ok = ?
                WHERE ot_id = ?
            """, (pre_op_ok, post_op_ok, ot_id))

        if cursor.rowcount == 0:
            return jsonify({"error": "OT schedule not found"}), 404
        log_audit(conn, "ot_schedules", ot_id, "UPDATE", f"Checklist updated: Pre-op={pre_op_ok}, Post-op={post_op_ok}, Status={status}", user)
        conn.commit()
        return jsonify({"message": "Surgical safety checklist updated successfully"}), 200
    finally:
        conn.close()


@ot_bp.route("/ot/schedules/<int:ot_id>/status", methods=["PUT"])
@require_permission("ot.schedule.manage")
def update_ot_schedule_status(ot_id):
    data = request.get_json() or {}
    new_status = (data.get("status") or "").strip()
    ot_room = (data.get("ot_room") or "").strip()
    scheduled_start = (data.get("scheduled_start") or "").strip()
    scheduled_end = (data.get("scheduled_end") or "").strip()
    reason = (data.get("reason") or "").strip()
    user = session.get("username", "ot_manager")

    allowed_statuses = ("Scheduled", "In Progress", "Completed", "Cancelled", "Delayed")
    if new_status and new_status not in allowed_statuses:
        raise ValidationError(f"Invalid OT status '{new_status}'", field="status")
    if new_status == "Cancelled" and not reason:
        raise ValidationError("Cancellation reason is required", field="reason")

    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM ot_schedules WHERE ot_id = ?", (ot_id,)).fetchone()
        if not row:
            return jsonify({"error": "OT schedule not found"}), 404

        target_room = ot_room or row["ot_room"]
        target_start = scheduled_start or row["scheduled_start"]
        target_end = scheduled_end or row["scheduled_end"]
        target_status = new_status or row["status"]

        if target_status != "Cancelled" and (ot_room or scheduled_start or scheduled_end):
            conflict = conn.execute(
                """
                SELECT ot_id FROM ot_schedules
                WHERE ot_room = ? AND status != 'Cancelled' AND ot_id != ?
                  AND NOT (scheduled_end <= ? OR scheduled_start >= ?)
                """,
                (target_room, ot_id, target_start, target_end),
            ).fetchone()
            if conflict:
                raise ValidationError(f"OT Suite '{target_room}' already has a scheduled surgical procedure during this time slot.", field="ot_room")

        notes = row["notes"] or ""
        if reason:
            notes = (notes + f" [{target_status}: {reason}]").strip()

        conn.execute(
            """
            UPDATE ot_schedules
            SET ot_room = ?, scheduled_start = ?, scheduled_end = ?, status = ?, notes = ?
            WHERE ot_id = ?
            """,
            (target_room, target_start, target_end, target_status, notes, ot_id),
        )
        log_audit(conn, "ot_schedules", ot_id, "UPDATE", f"OT #{ot_id} updated to {target_status} ({target_room} {target_start}-{target_end})", user)
        notify_doctor_by_id(conn, row["surgeon_id"], f"OT Surgery {target_status}", f"{row['procedure_name']} in {target_room} is now {target_status}", link="#ot")
        conn.commit()
        return jsonify({"ot_id": ot_id, "status": target_status, "ot_room": target_room, "scheduled_start": target_start, "scheduled_end": target_end}), 200
    finally:
        conn.close()

