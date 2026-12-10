"""
wards.py -- REST API Blueprint for Inpatient Wards, Bed Board & Occupancy with RBAC.
"""
from flask import Blueprint, request, jsonify, session
from datetime import datetime
from models import ward_bed as ward_model
from database.db_manager import get_connection, log_audit
from auth.permissions import require_permission, require_any_permission

wards_bp = Blueprint("wards_api", __name__)


@wards_bp.route("/wards", methods=["GET"])
@require_any_permission("inpatient.bed.view", "inpatient.admission.view", "ot.view")
def get_wards():
    wards = ward_model.list_wards()
    return jsonify(wards), 200


@wards_bp.route("/wards/bed-board", methods=["GET"])
@require_any_permission("inpatient.bed.view", "inpatient.admission.view", "ot.view")
def get_bed_board():
    ward_id = request.args.get("ward_id")
    ward_id = int(ward_id) if ward_id else None
    matrix = ward_model.get_ward_bed_matrix(ward_id=ward_id)
    return jsonify(matrix), 200


@wards_bp.route("/wards/beds/<int:room_id>/status", methods=["PUT"])
@require_any_permission("inpatient.bed.transfer", "inpatient.bed.status_update", "clinical.mar.administer", "ot.checklist.manage")
def set_bed_status(room_id):
    data = request.get_json() or {}
    new_status = data.get("status")
    performed_by = session.get("username", "ward_manager")
    ward_model.update_bed_status(room_id, new_status, performed_by=performed_by)
    return jsonify({"message": "Bed status updated successfully"}), 200


@wards_bp.route("/wards/occupancy", methods=["GET"])
@require_any_permission("inpatient.bed.view", "inpatient.admission.view", "ot.view")
def get_occupancy():
    stats = ward_model.get_ward_occupancy_stats()
    return jsonify(stats), 200


@wards_bp.route("/icu", methods=["GET"])
@require_any_permission("inpatient.bed.view", "clinical.summary.view")
def list_icu_logs():
    conn = get_connection()
    try:
        rows = conn.execute("""
            SELECT i.log_id, i.recorded_at AS logged_at, p.full_name AS patient_name,
                   r.room_number, i.ventilator_mode AS vent_mode, i.fio2,
                   i.infusion_rates AS inotropes, i.gcs_score, i.urine_output_ml,
                   i.peep, i.cvp
            FROM icu_monitoring_logs i
            JOIN patients p ON i.patient_id = p.patient_id
            LEFT JOIN rooms r ON i.bed_id = r.room_id
            ORDER BY i.log_id DESC
        """).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d.setdefault("heart_rate", "-")
            d.setdefault("bp_systolic", "-")
            d.setdefault("bp_diastolic", "-")
            d.setdefault("map_bp", "-")
            d.setdefault("spo2", "-")
            out.append(d)
        return jsonify(out), 200
    finally:
        conn.close()


@wards_bp.route("/transfers", methods=["GET"])
@require_any_permission("inpatient.bed.view", "inpatient.admission.view", "ot.view")
def list_bed_transfers():
    conn = get_connection()
    try:
        rows = conn.execute("""
            SELECT bt.transfer_id, bt.admission_id, bt.patient_id,
                   p.full_name AS patient_name,
                   fr.room_number AS from_room,
                   tr.room_number AS to_room,
                   bt.transfer_reason AS reason,
                   bt.requested_by AS authorized_by,
                   bt.transfer_date AS transferred_at,
                   bt.status
            FROM bed_transfers bt
            JOIN patients p ON bt.patient_id = p.patient_id
            JOIN rooms fr ON bt.from_room_id = fr.room_id
            JOIN rooms tr ON bt.to_room_id = tr.room_id
            ORDER BY bt.transfer_id DESC
        """).fetchall()
        return jsonify([dict(r) for r in rows]), 200
    finally:
        conn.close()


@wards_bp.route("/icu", methods=["POST"])
@require_any_permission("clinical.vitals.record", "clinical.consultation.manage")
def create_icu_log():
    data = request.get_json(silent=True) or {}
    patient_id = data.get("patient_id")
    if not patient_id:
        return jsonify({"error": "patient_id is required"}), 400
    now_iso = datetime.now().isoformat(timespec="seconds")
    actor = session.get("username", "icu_staff")
    conn = get_connection()
    try:
        cur = conn.execute(
            """
            INSERT INTO icu_monitoring_logs (patient_id, bed_id, ventilator_mode, fio2, peep, cvp, infusion_rates, gcs_score, urine_output_ml, recorded_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                int(patient_id),
                int(data["bed_id"]) if data.get("bed_id") else None,
                (data.get("ventilator_mode") or "AC/VC").strip(),
                float(data.get("fio2") or 40),
                float(data.get("peep") or 5),
                float(data.get("cvp") or 8),
                (data.get("infusion_rates") or "").strip(),
                int(data.get("gcs_score") or 15),
                float(data.get("urine_output_ml") or 0),
                now_iso,
            ),
        )
        lid = cur.lastrowid
        log_audit(conn, "icu_monitoring_logs", lid, "INSERT", f"ICU log recorded for patient #{patient_id}", actor)
        conn.commit()
        return jsonify({"log_id": lid, "message": "ICU monitoring log recorded"}), 201
    finally:
        conn.close()


@wards_bp.route("/transfers", methods=["POST"])
@require_permission("inpatient.bed.transfer")
def create_bed_transfer():
    data = request.get_json(silent=True) or {}
    patient_id = data.get("patient_id")
    from_room_id = data.get("from_room_id")
    to_room_id = data.get("to_room_id")
    reason = (data.get("transfer_reason") or data.get("reason") or "").strip()
    if not patient_id or not from_room_id or not to_room_id or not reason:
        return jsonify({"error": "patient_id, from_room_id, to_room_id, and transfer_reason are required"}), 400
    now_iso = datetime.now().isoformat(timespec="seconds")
    actor = session.get("username", "ward_mgr")
    conn = get_connection()
    try:
        adm = conn.execute("SELECT admission_id FROM admissions WHERE patient_id = ? AND status = 'Admitted' ORDER BY admission_id DESC LIMIT 1", (int(patient_id),)).fetchone()
        adm_id = adm["admission_id"] if adm else None
        cur = conn.execute(
            """
            INSERT INTO bed_transfers (admission_id, patient_id, from_room_id, to_room_id, transfer_reason, requested_by, transfer_date, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, 'Completed')
            """,
            (adm_id, int(patient_id), int(from_room_id), int(to_room_id), reason, actor, now_iso),
        )
        tid = cur.lastrowid
        from database.db_manager import record_room_status_history
        conn.execute("UPDATE rooms SET status = 'Available' WHERE room_id = ?", (int(from_room_id),))
        conn.execute("UPDATE rooms SET status = 'Occupied' WHERE room_id = ?", (int(to_room_id),))
        record_room_status_history(conn, int(from_room_id), "Occupied", "Available", f"Bed transfer #{tid}: {reason}", actor)
        record_room_status_history(conn, int(to_room_id), "Available", "Occupied", f"Bed transfer #{tid}: {reason}", actor)
        conn.execute("UPDATE patients SET room_id = ? WHERE patient_id = ?", (int(to_room_id), int(patient_id)))
        log_audit(conn, "bed_transfers", tid, "INSERT", f"Transferred patient #{patient_id} from room #{from_room_id} to #{to_room_id}: {reason}", actor)
        conn.commit()
        return jsonify({"transfer_id": tid, "message": "Bed transfer completed"}), 201
    finally:
        conn.close()
