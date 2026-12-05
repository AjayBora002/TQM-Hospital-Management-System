"""
safety_dqi_api.py -- REST API Blueprint for Phase 6 Safety Net & Data Quality Index (DQI) Command Centre.
"""
from flask import Blueprint, request, jsonify, session
from database.db_manager import get_connection
from auth.permissions import require_any_permission
from models import safety_dqi as safety_model
from utils.exception_handler import ValidationError
from utils.masking import mask_abha, mask_pincode, mask_date, mask_amount

safety_dqi_bp = Blueprint("safety_dqi", __name__)


@safety_dqi_bp.route("/safety/command-centre", methods=["GET"])
@require_any_permission("quality.view", "quality.spc_fmea.view", "reports.operational.view", "reports.financial.view", "reports.l1_owner.view", "admin.logs.view", "admin.health.view", "admin.users.manage", "admin.masters.manage", "governance.approval.manage")
def get_safety_command_centre():
    role = session.get("role", "")
    is_owner = role == "Hospital Owner"

    conn = get_connection()
    try:
        newly_escalated = safety_model.refresh_sla_escalations(conn)

        rows = conn.execute(
            """
            SELECT s.*, p.full_name as patient_name, p.uhid
            FROM safety_alerts s
            LEFT JOIN patients p ON s.patient_id = p.patient_id
            ORDER BY
                CASE s.status WHEN 'Escalated' THEN 0 WHEN 'Active' THEN 1 ELSE 2 END,
                s.alert_id DESC
            LIMIT 100
            """
        ).fetchall()

        alerts = []
        for r in rows:
            item = dict(r)
            if is_owner:
                item["patient_id"] = None
                item["patient_name"] = "Redacted (L1)"
                item["uhid"] = "REDACTED"
                item["summary"] = f"{item.get('alert_type', 'Alert')} ({item.get('severity', 'High')})"
            alerts.append(item)

        stats_row = conn.execute(
            """
            SELECT
                SUM(CASE WHEN status = 'Active' THEN 1 ELSE 0 END) as active_count,
                SUM(CASE WHEN status = 'Escalated' THEN 1 ELSE 0 END) as escalated_count,
                SUM(CASE WHEN status = 'Acknowledged' THEN 1 ELSE 0 END) as acked_count,
                SUM(CASE WHEN escalated_at IS NOT NULL THEN 1 ELSE 0 END) as sla_breached_count,
                ROUND(AVG(CASE WHEN time_to_ack_minutes IS NOT NULL THEN time_to_ack_minutes END), 1) as avg_ack_minutes
            FROM safety_alerts
            """
        ).fetchone()

        rx_row = conn.execute(
            """
            SELECT
                COUNT(*) as total_rx,
                SUM(CASE WHEN override_reason IS NOT NULL AND TRIM(override_reason) != '' THEN 1 ELSE 0 END) as overridden_rx
            FROM prescriptions
            """
        ).fetchone()
        total_rx = int(rx_row["total_rx"] or 0)
        overridden_rx = int(rx_row["overridden_rx"] or 0)
        override_rate = round((overridden_rx / total_rx) * 100.0, 2) if total_rx > 0 else 0.0

        dqi = safety_model.compute_dqi_metrics(conn, include_worklist_pii=not is_owner)
        conn.commit()
    finally:
        conn.close()

    return jsonify({
        "newly_escalated": newly_escalated,
        "alerts": alerts,
        "sla_stats": {
            "active_count": int(stats_row["active_count"] or 0),
            "escalated_count": int(stats_row["escalated_count"] or 0),
            "acked_count": int(stats_row["acked_count"] or 0),
            "sla_breached_count": int(stats_row["sla_breached_count"] or 0),
            "avg_ack_minutes": stats_row["avg_ack_minutes"] if stats_row["avg_ack_minutes"] is not None else 0.0,
        },
        "prescribing_kpi": {
            "total_rx": total_rx,
            "overridden_rx": overridden_rx,
            "override_rate_pct": override_rate,
        },
        "dqi": dqi,
        "l1_redacted": is_owner,
    }), 200


@safety_dqi_bp.route("/safety/news2/evaluate", methods=["POST"])
@require_any_permission("clinical.soap_note.create", "clinical.prescription.create", "clinical.order.create", "clinical.vitals.record", "clinical.nursing_note.create", "clinical.handover.manage", "inpatient.bed.allocate", "inpatient.admission.order", "clinical.mar.schedule", "ot.schedule.manage", "quality.incident.manage", "quality.capa.manage", "quality.audit.manage", "quality.feedback.manage", "quality.safety_net.manage")
def evaluate_news2():
    data = request.get_json() or {}
    res = safety_model.compute_news2_score(data)
    patient_id = data.get("patient_id")
    alert_id = None
    if patient_id and res["requires_alert"]:
        bd = ", ".join(f"{k}={v}" for k, v in (res.get("breakdown") or {}).items() if v)
        conn = get_connection()
        try:
            alert_id = safety_model.create_safety_alert(
                conn,
                alert_type="NEWS2",
                patient_id=int(patient_id),
                summary=f"NEWS2={res['score']} ({res['risk']} Risk): {bd}",
                severity=res["severity"],
                score=res["score"],
                source_table="vitals_log",
                source_id=data.get("vital_id"),
                target_role="Doctor",
                sla_minutes=res["sla_minutes"],
                performed_by=session.get("username", "nurse"),
            )
            conn.commit()
        finally:
            conn.close()
    res["alert_id"] = alert_id
    return jsonify(res), 200


@safety_dqi_bp.route("/safety/critical-alert", methods=["POST"])
@require_any_permission("clinical.soap_note.create", "clinical.prescription.create", "clinical.order.create", "clinical.vitals.record", "clinical.nursing_note.create", "clinical.handover.manage", "diagnostics.result.enter", "diagnostics.result.verify", "diagnostics.result.release", "diagnostics.radiology.report", "diagnostics.bloodbank.manage", "quality.incident.manage", "quality.capa.manage", "quality.audit.manage", "quality.feedback.manage", "quality.safety_net.manage")
def create_critical_alert_endpoint():
    data = request.get_json() or {}
    patient_id = data.get("patient_id")
    summary = (data.get("summary") or "").strip()
    if not patient_id or not summary:
        raise ValidationError("patient_id and summary are required")
    conn = get_connection()
    try:
        alert_id = safety_model.create_safety_alert(
            conn,
            alert_type=data.get("alert_type", "CRITICAL_LAB"),
            patient_id=int(patient_id),
            summary=summary,
            severity=data.get("severity", "Critical"),
            score=data.get("score"),
            source_table=data.get("source_table", "manual"),
            source_id=data.get("source_id"),
            target_role=data.get("target_role", "Doctor"),
            sla_minutes=int(data.get("sla_minutes", 15)),
            performed_by=session.get("username", "clinician"),
        )
        conn.commit()
        return jsonify({"message": "Critical alert created", "alert_id": alert_id}), 201
    finally:
        conn.close()


@safety_dqi_bp.route("/safety/alerts/<int:alert_id>/acknowledge", methods=["POST"])
@require_any_permission("clinical.soap_note.edit_own", "clinical.diagnosis.edit", "clinical.order.acknowledge", "clinical.mar.administer", "clinical.discharge.decide", "inpatient.bed.transfer", "inpatient.bed.status_update", "ot.checklist.manage", "quality.capa.manage", "quality.audit.manage", "quality.safety_net.manage")
def ack_safety_alert(alert_id):
    actor = session.get("username", "clinician")
    res = safety_model.acknowledge_alert(alert_id, actor=actor)
    return jsonify(res), 200


@safety_dqi_bp.route("/dqi/metrics", methods=["GET"])
@require_any_permission("quality.view", "quality.spc_fmea.view", "reports.operational.view", "reports.financial.view", "reports.l1_owner.view", "admin.logs.view", "admin.health.view", "admin.users.manage", "admin.masters.manage", "governance.approval.manage")
def get_dqi_metrics():
    is_owner = session.get("role") == "Hospital Owner"
    conn = get_connection()
    try:
        return jsonify(safety_model.compute_dqi_metrics(conn, include_worklist_pii=not is_owner)), 200
    finally:
        conn.close()


@safety_dqi_bp.route("/dqi/merges", methods=["GET"])
@require_any_permission("quality.view", "quality.spc_fmea.view", "admin.logs.view", "admin.health.view", "admin.users.manage", "admin.masters.manage", "governance.approval.manage", "reports.operational.view", "reports.financial.view", "reports.l1_owner.view")
def list_patient_merges():
    is_owner = session.get("role") == "Hospital Owner"
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM patient_merge_history ORDER BY merge_id DESC LIMIT 50"
        ).fetchall()
        out = []
        for r in rows:
            item = dict(r)
            if is_owner:
                item["primary_patient_id"] = None
                item["duplicate_patient_id"] = None
                item["snapshot_json"] = "{}"
            out.append(item)
        return jsonify(out), 200
    finally:
        conn.close()


@safety_dqi_bp.route("/dqi/merge-patients", methods=["POST"])
@require_any_permission("quality.capa.manage", "quality.audit.manage", "quality.safety_net.manage", "admin.users.manage", "admin.roles.manage", "admin.masters.manage", "admin.settings.manage", "admin.backups.manage")
def merge_patients_endpoint():
    data = request.get_json() or {}
    try:
        primary_id = int(data.get("primary_id"))
        duplicate_id = int(data.get("duplicate_id"))
    except (TypeError, ValueError):
        raise ValidationError("Valid primary_id and duplicate_id are required")
    actor = session.get("username", "admin")
    res = safety_model.merge_duplicate_patients(primary_id, duplicate_id, actor=actor)
    return jsonify(res), 200


@safety_dqi_bp.route("/dqi/merge-patients/<int:merge_id>/undo", methods=["POST"])
@require_any_permission("quality.capa.manage", "quality.audit.manage", "quality.safety_net.manage", "admin.users.manage", "admin.roles.manage", "admin.masters.manage", "admin.settings.manage", "admin.backups.manage")
def undo_merge_endpoint(merge_id):
    actor = session.get("username", "admin")
    res = safety_model.undo_patient_merge(merge_id, actor=actor)
    return jsonify(res), 200


@safety_dqi_bp.route("/safety/mask-preview", methods=["GET"])
@require_any_permission("quality.view", "quality.spc_fmea.view", "admin.logs.view", "admin.health.view", "admin.users.manage", "admin.masters.manage", "governance.approval.manage", "reports.operational.view", "reports.financial.view", "reports.l1_owner.view")
def mask_preview():
    return jsonify({
        "abha": mask_abha(request.args.get("abha", "12-3456-7890-1234")),
        "pincode": mask_pincode(request.args.get("pincode", "110001")),
        "date": mask_date(request.args.get("date", "2026-04-15")),
        "amount": mask_amount(request.args.get("amount", "12500")),
    }), 200
