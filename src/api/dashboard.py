"""
dashboard.py -- Dashboard statistics and overview metrics with RBAC.
"""
from flask import Blueprint, jsonify, request
from database.db_manager import get_connection
from auth.permissions import require_permission
import models.kpi as kpi_model
from .helpers import rows_to_list

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/dashboard/stats", methods=["GET"])
@require_permission("dashboard", "view")
def dashboard_stats():
    conn = get_connection()
    try:
        tot_patients = conn.execute("SELECT COUNT(*) AS c FROM patients").fetchone()["c"]
        tot_doctors = conn.execute("SELECT COUNT(*) AS c FROM doctors").fetchone()["c"]
        scheduled_appts = conn.execute("SELECT COUNT(*) AS c FROM appointments WHERE status='Scheduled'").fetchone()["c"]
        avail_rooms = conn.execute("SELECT COUNT(*) AS c FROM rooms WHERE status='Available'").fetchone()["c"]
        opd_waiting = conn.execute("SELECT COUNT(*) AS c FROM opd_queue WHERE status='Waiting'").fetchone()["c"]
        rev_row = conn.execute("SELECT SUM(total_amount) AS rev FROM bills WHERE payment_status='Paid'").fetchone()
        total_rev = rev_row["rev"] if rev_row["rev"] else 0.0
        recent_audit = conn.execute("SELECT * FROM audit_log ORDER BY log_id DESC LIMIT 10").fetchall()
        appt_rows = conn.execute(
            "SELECT status, COUNT(*) AS count FROM appointments GROUP BY status ORDER BY count DESC"
        ).fetchall()
        room_rows = conn.execute(
            "SELECT status, COUNT(*) AS count FROM rooms GROUP BY status ORDER BY count DESC"
        ).fetchall()

        from utils.sigma_calculator import get_system_process_capability
        sigma_metrics = get_system_process_capability()
        kpi_metrics = kpi_model.get_all_kpis()

        return jsonify({
            "total_patients": tot_patients,
            "total_doctors": tot_doctors,
            "scheduled_appts": scheduled_appts,
            "available_rooms": avail_rooms,
            "opd_queue_waiting": opd_waiting,
            "low_stock_meds": 0,
            "total_revenue": total_rev,
            "recent_audit": rows_to_list(recent_audit),
            "appointment_status_breakdown": [dict(r) for r in appt_rows],
            "room_status_breakdown": [dict(r) for r in room_rows],
            "sigma_level": sigma_metrics["current_sigma_level"],
            "dpmo": sigma_metrics["dpmo"],
            "process_yield": sigma_metrics["process_yield_percent"],
            "kpis": kpi_metrics
        }), 200
    finally:
        conn.close()


@dashboard_bp.route("/dashboard/kpis", methods=["GET"])
@require_permission("dashboard", "view")
def get_operational_kpis():
    wait_thresh = float(request.args.get("wait_threshold", 30.0))
    cycle_thresh = float(request.args.get("cycle_threshold", 15.0))
    tat_thresh = float(request.args.get("tat_threshold", 240.0))
    noshow_thresh = float(request.args.get("noshow_threshold", 10.0))
    occ_thresh = float(request.args.get("occupancy_threshold", 85.0))
    kpis = kpi_model.get_all_kpis(wait_thresh, cycle_thresh, tat_thresh, noshow_thresh, occ_thresh)
    return jsonify(kpis), 200


@dashboard_bp.route("/tqm/six-sigma", methods=["GET"])
@require_permission("quality", "view")
def get_six_sigma_capability():
    from utils.sigma_calculator import get_system_process_capability
    return jsonify(get_system_process_capability()), 200
