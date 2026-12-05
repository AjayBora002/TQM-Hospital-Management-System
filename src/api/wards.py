"""
wards.py -- REST API Blueprint for Inpatient Wards, Bed Board & Occupancy with RBAC.
"""
from flask import Blueprint, request, jsonify, session
from models import ward_bed as ward_model
from database.db_manager import get_connection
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
