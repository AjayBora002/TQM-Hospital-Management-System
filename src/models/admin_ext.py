"""
admin_ext.py -- Models for TQM Quality Goals, Hospital Licences, and Biomedical Equipment Register.
All actual KPI values are derived strictly from operational tables/KPI functions (never typed-in).
"""
import json
import os
from datetime import date, datetime, timedelta
from database.db_manager import get_connection, log_audit
from utils.exception_handler import ValidationError


def _now():
    return datetime.now().isoformat(timespec="seconds")


def _today():
    return date.today()


# ==============================================================================
# 1. TQM QUALITY GOALS
# ==============================================================================

def compute_kpi_actuals_map() -> dict:
    """Computes live actuals for all supported quality_goals kpi_key values."""
    from models.kpi import (
        get_opd_waiting_time_kpi,
        get_lab_tat_kpi,
        get_noshow_rate_kpi,
        get_capa_overdue_rate_kpi,
        get_billing_turnaround_kpi,
        get_bed_turnaround_kpi,
        get_bed_occupancy_kpi,
        get_equipment_calibration_overdue_kpi,
        get_equipment_downtime_kpi,
    )
    from models.safety_dqi import compute_dqi_metrics

    opd_w = get_opd_waiting_time_kpi()
    lab_t = get_lab_tat_kpi()
    noshow = get_noshow_rate_kpi()
    capa = get_capa_overdue_rate_kpi()
    bill_tat = get_billing_turnaround_kpi()
    bed_tat = get_bed_turnaround_kpi()
    bed_occ = get_bed_occupancy_kpi()
    eq_cal = get_equipment_calibration_overdue_kpi()
    eq_down = get_equipment_downtime_kpi()

    conn = get_connection()
    try:
        dqi = compute_dqi_metrics(conn, include_worklist_pii=False)
        pat_total = max(1, int(dqi["modules"][0]["records"] or 0)) if dqi.get("modules") else 1
        dup_rate = round((len(dqi.get("duplicate_pairs") or []) / pat_total) * 100.0, 2)
        dqi_score = float(dqi.get("overall_dqi") or 0.0)
    finally:
        conn.close()

    return {
        "data_quality_index": dqi_score,
        "duplicate_patient_rate": dup_rate,
        "opd_waiting_time": float(opd_w.get("average") or 0.0),
        "lab_tat": float(lab_t.get("average") or 0.0),
        "noshow_rate": float(noshow.get("noshow_rate_pct") or 0.0),
        "capa_overdue_rate": float(capa.get("overdue_rate_pct") or 0.0),
        "billing_turnaround": float(bill_tat.get("average") or 0.0),
        "bed_turnaround": float(bed_tat.get("average") or 0.0),
        "bed_occupancy": float(bed_occ.get("occupancy_pct") or 0.0),
        "equipment_calibration_overdue_pct": float(eq_cal.get("overdue_pct") or 0.0),
        "equipment_downtime_hours": float(eq_down.get("total_downtime_hours") or 0.0),
    }


def _evaluate_goal_tracking(actual: float, target: float, direction: str) -> str:
    if direction == "HigherIsBetter":
        if actual >= target:
            return "On track"
        if actual >= target * 0.9:
            return "At risk"
        return "Off track"
    else:
        if actual <= target:
            return "On track"
        if target == 0:
            return "At risk" if actual <= 2.0 else "Off track"
        if actual <= target * 1.2:
            return "At risk"
        return "Off track"


def _hydrate_goal_row(row, actuals: dict) -> dict:
    d = dict(row)
    for jf in ("linked_features", "linked_fmea_ids"):
        try:
            d[jf] = json.loads(d.get(jf) or "[]")
        except Exception:
            d[jf] = []
    actual = float(actuals.get(d["kpi_key"], 0.0))
    d["actual_value"] = round(actual, 2)
    d["tracking_status"] = _evaluate_goal_tracking(actual, float(d["target_value"]), d["direction"])
    return d


def list_quality_goals(summary_only: bool = False) -> list:
    actuals = compute_kpi_actuals_map()
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM quality_goals ORDER BY code ASC").fetchall()
        out = [_hydrate_goal_row(r, actuals) for r in rows]
        if summary_only:
            return [
                {
                    "goal_id": g["goal_id"],
                    "code": g["code"],
                    "title": g["title"],
                    "kpi_key": g["kpi_key"],
                    "target_value": g["target_value"],
                    "actual_value": g["actual_value"],
                    "unit": g["unit"],
                    "tracking_status": g["tracking_status"],
                    "owner_role": g["owner_role"],
                }
                for g in out
            ]
        return out
    finally:
        conn.close()


def get_quality_goal(goal_id: int) -> dict | None:
    actuals = compute_kpi_actuals_map()
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM quality_goals WHERE goal_id = ?", (int(goal_id),)).fetchone()
        return _hydrate_goal_row(row, actuals) if row else None
    finally:
        conn.close()


def create_quality_goal(data: dict, actor: str) -> dict:
    code = (data.get("code") or "").strip().upper()
    title = (data.get("title") or "").strip()
    kpi_key = (data.get("kpi_key") or "").strip()
    owner_role = (data.get("owner_role") or "Quality Manager").strip()
    direction = data.get("direction") or "LowerIsBetter"
    if direction not in ("HigherIsBetter", "LowerIsBetter"):
        raise ValidationError("Invalid direction", field="direction")
    status = data.get("status") or "Active"
    if status not in ("Active", "Achieved", "At risk"):
        raise ValidationError("Invalid status", field="status")
    if not code or not title or not kpi_key:
        raise ValidationError("code, title, and kpi_key are required", field="title")
    try:
        target_value = float(data.get("target_value"))
    except (TypeError, ValueError):
        raise ValidationError("target_value must be numeric", field="target_value")

    now_ts = _now()
    conn = get_connection()
    try:
        cur = conn.execute("""
            INSERT INTO quality_goals
                (code, title, objective, kpi_key, target_value, unit, direction, owner_role, status,
                 start_date, review_date, linked_features, linked_fmea_ids, linked_pdca_cycle, created_at, updated_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """, (
            code, title, (data.get("objective") or "").strip(), kpi_key, target_value,
            (data.get("unit") or "%").strip(), direction, owner_role, status,
            data.get("start_date") or _today().isoformat(),
            data.get("review_date") or (_today() + timedelta(days=90)).isoformat(),
            json.dumps(data.get("linked_features") or []),
            json.dumps(data.get("linked_fmea_ids") or []),
            (data.get("linked_pdca_cycle") or "").strip(),
            now_ts, now_ts,
        ))
        gid = cur.lastrowid
        log_audit(conn, "quality_goals", gid, "INSERT", f"Created quality goal {code}: {title}", actor)
        conn.commit()
        return get_quality_goal(gid)
    finally:
        conn.close()


def update_quality_goal(goal_id: int, data: dict, actor: str) -> dict:
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM quality_goals WHERE goal_id = ?", (int(goal_id),)).fetchone()
        if not row:
            raise ValidationError("Quality goal not found", field="goal_id")
        direction = data.get("direction", row["direction"])
        if direction not in ("HigherIsBetter", "LowerIsBetter"):
            raise ValidationError("Invalid direction", field="direction")
        status = data.get("status", row["status"])
        if status not in ("Active", "Achieved", "At risk"):
            raise ValidationError("Invalid status", field="status")
        target_value = float(data["target_value"]) if "target_value" in data else float(row["target_value"])
        lf = json.dumps(data["linked_features"]) if isinstance(data.get("linked_features"), list) else row["linked_features"]
        lfmea = json.dumps(data["linked_fmea_ids"]) if isinstance(data.get("linked_fmea_ids"), list) else row["linked_fmea_ids"]
        conn.execute("""
            UPDATE quality_goals SET
                title = ?, objective = ?, kpi_key = ?, target_value = ?, unit = ?,
                direction = ?, owner_role = ?, status = ?, start_date = ?, review_date = ?,
                linked_features = ?, linked_fmea_ids = ?, linked_pdca_cycle = ?, updated_at = ?
            WHERE goal_id = ?
        """, (
            (data.get("title") or row["title"]).strip(),
            data.get("objective", row["objective"]),
            (data.get("kpi_key") or row["kpi_key"]).strip(),
            target_value,
            (data.get("unit") or row["unit"]).strip(),
            direction,
            (data.get("owner_role") or row["owner_role"]).strip(),
            status,
            data.get("start_date", row["start_date"]),
            data.get("review_date", row["review_date"]),
            lf, lfmea,
            data.get("linked_pdca_cycle", row["linked_pdca_cycle"]),
            _now(),
            int(goal_id),
        ))
        log_audit(conn, "quality_goals", int(goal_id), "UPDATE", f"Updated quality goal {row['code']}", actor)
        conn.commit()
        return get_quality_goal(goal_id)
    finally:
        conn.close()


# ==============================================================================
# 2. HOSPITAL LICENCES
# ==============================================================================

def _compute_licence_status(valid_until: str, reminder_days: int = 60) -> tuple[str, int]:
    try:
        exp = date.fromisoformat(str(valid_until)[:10])
    except Exception:
        return ("Expired", -999)
    days_left = (exp - _today()).days
    if days_left < 0:
        return ("Expired", days_left)
    if days_left <= int(reminder_days or 60):
        return ("Expiring", days_left)
    return ("Valid", days_left)


def _hydrate_licence(row) -> dict:
    d = dict(row)
    status, days_left = _compute_licence_status(d.get("valid_until"), d.get("reminder_days", 60))
    d["status"] = status
    d["days_remaining"] = days_left
    d["document_url"] = f"/api/licences/{d['licence_id']}/document" if d.get("document_ref") else None
    return d


def list_licences() -> list:
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM hospital_licenses ORDER BY valid_until ASC, licence_id ASC").fetchall()
        return [_hydrate_licence(r) for r in rows]
    finally:
        conn.close()


def create_licence(data: dict, actor: str) -> dict:
    ltype = (data.get("licence_type") or "").strip()
    lno = (data.get("licence_no") or "").strip()
    auth = (data.get("issuing_authority") or "").strip()
    valid_until = (data.get("valid_until") or "").strip()
    if not ltype or not lno or not auth or not valid_until:
        raise ValidationError("licence_type, licence_no, issuing_authority, and valid_until are required", field="valid_until")
    try:
        date.fromisoformat(valid_until[:10])
    except ValueError:
        raise ValidationError("valid_until must be YYYY-MM-DD", field="valid_until")
    rem = int(data.get("reminder_days") or 60)
    now_ts = _now()
    conn = get_connection()
    try:
        cur = conn.execute("""
            INSERT INTO hospital_licenses
                (licence_type, licence_no, issuing_authority, issued_on, valid_until, reminder_days, note, document_ref,
                 holder_name, responsible_user_id, responsible_role, authority_contact,
                 created_by, updated_by, created_at, updated_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """, (
            ltype, lno, auth, data.get("issued_on"), valid_until[:10], rem,
            (data.get("note") or "").strip(), data.get("document_ref"),
            (data.get("holder_name") or "").strip() or None,
            data.get("responsible_user_id"),
            (data.get("responsible_role") or "Hospital Administrator").strip(),
            (data.get("authority_contact") or "").strip() or None,
            actor, actor, now_ts, now_ts,
        ))
        lid = cur.lastrowid
        log_audit(conn, "hospital_licenses", lid, "INSERT", f"Added licence {ltype} ({lno})", actor)
        conn.commit()
        row = conn.execute("SELECT * FROM hospital_licenses WHERE licence_id = ?", (lid,)).fetchone()
        return _hydrate_licence(row)
    finally:
        conn.close()


def update_licence(licence_id: int, data: dict, actor: str) -> dict:
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM hospital_licenses WHERE licence_id = ?", (int(licence_id),)).fetchone()
        if not row:
            raise ValidationError("Licence not found", field="licence_id")
        valid_until = (data.get("valid_until") or row["valid_until"]).strip()
        try:
            date.fromisoformat(valid_until[:10])
        except ValueError:
            raise ValidationError("valid_until must be YYYY-MM-DD", field="valid_until")
        conn.execute("""
            UPDATE hospital_licenses SET
                licence_type = ?, licence_no = ?, issuing_authority = ?, issued_on = ?,
                valid_until = ?, reminder_days = ?, note = ?, document_ref = ?,
                holder_name = ?, responsible_user_id = ?, responsible_role = ?, authority_contact = ?,
                updated_by = ?, updated_at = ?
            WHERE licence_id = ?
        """, (
            (data.get("licence_type") or row["licence_type"]).strip(),
            (data.get("licence_no") or row["licence_no"]).strip(),
            (data.get("issuing_authority") or row["issuing_authority"]).strip(),
            data.get("issued_on", row["issued_on"]),
            valid_until[:10],
            int(data.get("reminder_days", row["reminder_days"] or 60)),
            data.get("note", row["note"]),
            data.get("document_ref", row["document_ref"]),
            data.get("holder_name", row["holder_name"]),
            data.get("responsible_user_id", row["responsible_user_id"]),
            data.get("responsible_role", row["responsible_role"]),
            data.get("authority_contact", row["authority_contact"]),
            actor, _now(), int(licence_id),
        ))
        log_audit(conn, "hospital_licenses", int(licence_id), "UPDATE", f"Updated licence #{licence_id}", actor)
        conn.commit()
        updated = conn.execute("SELECT * FROM hospital_licenses WHERE licence_id = ?", (int(licence_id),)).fetchone()
        return _hydrate_licence(updated)
    finally:
        conn.close()


def renew_licence(licence_id: int, new_valid_until: str, actor: str, new_licence_no: str = None, note: str = None) -> dict:
    if not new_valid_until:
        raise ValidationError("valid_until is required", field="valid_until")
    try:
        date.fromisoformat(new_valid_until[:10])
    except ValueError:
        raise ValidationError("valid_until must be YYYY-MM-DD", field="valid_until")
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM hospital_licenses WHERE licence_id = ?", (int(licence_id),)).fetchone()
        if not row:
            raise ValidationError("Licence not found", field="licence_id")
        conn.execute("""
            UPDATE hospital_licenses SET
                valid_until = ?, licence_no = ?, issued_on = ?, note = COALESCE(?, note),
                updated_by = ?, updated_at = ?
            WHERE licence_id = ?
        """, (
            new_valid_until[:10],
            (new_licence_no or row["licence_no"]).strip(),
            _today().isoformat(),
            note,
            actor, _now(), int(licence_id),
        ))
        log_audit(conn, "hospital_licenses", int(licence_id), "UPDATE", f"Renewed licence {row['licence_type']} until {new_valid_until[:10]}", actor)
        conn.commit()
        updated = conn.execute("SELECT * FROM hospital_licenses WHERE licence_id = ?", (int(licence_id),)).fetchone()
        return _hydrate_licence(updated)
    finally:
        conn.close()


def check_licence_alerts(create_notifications: bool = False) -> list:
    """
    Returns licences at 60/30/7 days or expired, and optionally creates in-app notifications
    for Hospital Administrator and Compliance Officer (deduplicated per day).
    """
    licences = list_licences()
    alerts = []
    for lic in licences:
        days_left = lic["days_remaining"]
        tier = None
        if days_left < 0:
            tier = "Expired"
        elif days_left <= 7:
            tier = "7-day"
        elif days_left <= 30:
            tier = "30-day"
        elif days_left <= 60:
            tier = "60-day"
        if tier:
            alerts.append({
                "licence_id": lic["licence_id"],
                "licence_type": lic["licence_type"],
                "licence_no": lic["licence_no"],
                "valid_until": lic["valid_until"],
                "days_remaining": days_left,
                "status": lic["status"],
                "alert_tier": tier,
            })

    if create_notifications and alerts:
        conn = get_connection()
        try:
            today_str = _today().isoformat()
            now_ts = _now()
            users = conn.execute(
                "SELECT user_id, username, role FROM users WHERE role IN ('Hospital Administrator', 'Compliance Officer') AND COALESCE(is_active, 1) = 1"
            ).fetchall()
            for a in alerts:
                title = f"Licence {a['alert_tier']}: {a['licence_type']}"
                msg = f"{a['licence_type']} ({a['licence_no']}) valid until {a['valid_until']} ({a['days_remaining']} days remaining)."
                for u in users:
                    exists = conn.execute(
                        "SELECT 1 FROM notifications WHERE user_id = ? AND title = ? AND substr(created_at, 1, 10) = ?",
                        (u["user_id"], title, today_str),
                    ).fetchone()
                    if not exists:
                        ntype = "CRITICAL" if a["alert_tier"] in ("Expired", "7-day") else "WARNING"
                        conn.execute(
                            "INSERT INTO notifications (user_id, role, title, message, type, is_read, created_at) VALUES (?,?,?,?,?,0,?)",
                            (u["user_id"], u["role"], title, msg, ntype, now_ts),
                        )
            conn.commit()
        finally:
            conn.close()
    return alerts


def get_licence_summary_counts() -> dict:
    licences = list_licences()
    return {
        "total": len(licences),
        "valid": sum(1 for l in licences if l["status"] == "Valid"),
        "expiring": sum(1 for l in licences if l["status"] == "Expiring"),
        "expired": sum(1 for l in licences if l["status"] == "Expired"),
        "expiring_or_expired": sum(1 for l in licences if l["status"] in ("Expiring", "Expired")),
    }


# ==============================================================================
# 3. BIOMEDICAL EQUIPMENT REGISTER
# ==============================================================================

EQUIPMENT_CATEGORIES = ("Imaging", "Life support", "Lab analyser", "OT", "Monitoring", "Dialysis", "Other")
EQUIPMENT_STATUSES = (
    "In service", "Under maintenance", "Out of service", "Condemned",
    "Operational", "Under Maintenance", "Calibrated", "Breakdown", "Decommissioned",
    "In store", "In use",
)
EQUIPMENT_CRITICALITIES = ("Low", "Medium", "High", "Critical")


def list_equipment(department_id=None, category=None, status=None, due_soon: bool = False) -> list:
    conn = get_connection()
    try:
        q = """
            SELECT b.*, d.name AS department_name
            FROM biomedical_equipment b
            LEFT JOIN departments d ON b.department_id = d.department_id
            WHERE 1=1
        """
        params = []
        if department_id:
            q += " AND b.department_id = ?"
            params.append(int(department_id))
        if category:
            q += " AND b.category = ?"
            params.append(category)
        if status:
            q += " AND b.status = ?"
            params.append(status)
        q += " ORDER BY b.equip_id DESC"
        rows = [dict(r) for r in conn.execute(q, tuple(params)).fetchall()]
        cutoff = (_today() + timedelta(days=30)).isoformat()
        for r in rows:
            cal_due = r.get("next_calibration_due") or r.get("calibration_due")
            r["calibration_due_effective"] = cal_due
            r["calibration_alert"] = bool(cal_due and cal_due <= cutoff)
            r["warranty_alert"] = bool(r.get("warranty_expiry") and r["warranty_expiry"] <= cutoff)
            r["amc_alert"] = bool(r.get("amc_expiry") and r["amc_expiry"] <= cutoff)
        if due_soon:
            rows = [r for r in rows if r["calibration_alert"] or r["warranty_alert"] or r["amc_alert"]]
        return rows
    finally:
        conn.close()


def get_equipment_detail(equip_id: int) -> dict | None:
    conn = get_connection()
    try:
        row = conn.execute("""
            SELECT b.*, d.name AS department_name
            FROM biomedical_equipment b
            LEFT JOIN departments d ON b.department_id = d.department_id
            WHERE b.equip_id = ?
        """, (int(equip_id),)).fetchone()
        if not row:
            return None
        d = dict(row)
        logs = conn.execute(
            "SELECT * FROM equipment_maintenance_log WHERE equipment_id = ? ORDER BY performed_on DESC, log_id DESC",
            (int(equip_id),),
        ).fetchall()
        tickets = conn.execute(
            "SELECT * FROM facility_tickets WHERE equipment_id = ? ORDER BY ticket_id DESC",
            (int(equip_id),),
        ).fetchall()
        d["maintenance_logs"] = [dict(l) for l in logs]
        d["linked_tickets"] = [dict(t) for t in tickets]
        return d
    finally:
        conn.close()


def create_equipment(data: dict, actor: str) -> dict:
    name = (data.get("equipment_name") or "").strip()
    model = (data.get("model") or "Standard").strip()
    serial = (data.get("serial_no") or data.get("serial_number") or "").strip()
    location = (data.get("location") or "").strip()
    category = data.get("category") or "Other"
    criticality = data.get("criticality") or "Medium"
    status = data.get("status") or "In service"
    if not name or not serial or not location:
        raise ValidationError("equipment_name, serial_no, and location are required", field="serial_no")
    if category not in EQUIPMENT_CATEGORIES:
        raise ValidationError(f"Invalid category. Allowed: {EQUIPMENT_CATEGORIES}", field="category")
    if criticality not in EQUIPMENT_CRITICALITIES:
        raise ValidationError(f"Invalid criticality. Allowed: {EQUIPMENT_CRITICALITIES}", field="criticality")
    if status not in EQUIPMENT_STATUSES:
        raise ValidationError(f"Invalid status. Allowed: {EQUIPMENT_STATUSES}", field="status")

    interval = int(data.get("calibration_interval_days") or 365)
    last_cal = data.get("last_calibrated_on") or data.get("last_service_date")
    next_cal = data.get("next_calibration_due") or data.get("calibration_due")
    if not next_cal and last_cal:
        try:
            next_cal = (date.fromisoformat(last_cal[:10]) + timedelta(days=interval)).isoformat()
        except Exception:
            pass

    conn = get_connection()
    try:
        cur = conn.execute("""
            INSERT INTO biomedical_equipment
                (equipment_name, model, serial_number, department_id, location, status,
                 last_service_date, next_service_date, calibration_due, vendor_contact,
                 asset_tag, category, make, serial_no, purchase_date, purchase_cost, vendor,
                 warranty_expiry, amc_vendor, amc_expiry, calibration_interval_days,
                 last_calibrated_on, next_calibration_due, criticality)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """, (
            name, model, serial, data.get("department_id"), location, status,
            last_cal, data.get("next_service_date") or next_cal, next_cal,
            data.get("vendor") or data.get("vendor_contact") or "",
            (data.get("asset_tag") or "").strip() or None,
            category, (data.get("make") or "").strip(), serial,
            data.get("purchase_date"), float(data.get("purchase_cost") or 0),
            (data.get("vendor") or data.get("vendor_contact") or "").strip(),
            data.get("warranty_expiry"), (data.get("amc_vendor") or "").strip(),
            data.get("amc_expiry"), interval, last_cal, next_cal, criticality,
        ))
        eid = cur.lastrowid
        if not (data.get("asset_tag") or "").strip():
            conn.execute("UPDATE biomedical_equipment SET asset_tag = ? WHERE equip_id = ?", (f"AST-{eid:04d}", eid))
        log_audit(conn, "biomedical_equipment", eid, "INSERT", f"Registered equipment {name} (SN: {serial})", actor)
        conn.commit()
        return get_equipment_detail(eid)
    finally:
        conn.close()


def update_equipment(equip_id: int, data: dict, actor: str) -> dict:
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM biomedical_equipment WHERE equip_id = ?", (int(equip_id),)).fetchone()
        if not row:
            raise ValidationError("Equipment not found", field="equip_id")
        category = data.get("category", row["category"])
        if category not in EQUIPMENT_CATEGORIES:
            raise ValidationError("Invalid category", field="category")
        criticality = data.get("criticality", row["criticality"])
        if criticality not in EQUIPMENT_CRITICALITIES:
            raise ValidationError("Invalid criticality", field="criticality")
        serial = (data.get("serial_no") or data.get("serial_number") or row["serial_number"]).strip()
        next_cal = data.get("next_calibration_due", row["next_calibration_due"])
        conn.execute("""
            UPDATE biomedical_equipment SET
                equipment_name = ?, model = ?, serial_number = ?, serial_no = ?, department_id = ?,
                location = ?, asset_tag = ?, category = ?, make = ?, purchase_date = ?, purchase_cost = ?,
                vendor = ?, vendor_contact = ?, warranty_expiry = ?, amc_vendor = ?, amc_expiry = ?,
                calibration_interval_days = ?, last_calibrated_on = ?, next_calibration_due = ?,
                calibration_due = ?, criticality = ?
            WHERE equip_id = ?
        """, (
            (data.get("equipment_name") or row["equipment_name"]).strip(),
            (data.get("model") or row["model"]).strip(),
            serial, serial,
            data.get("department_id", row["department_id"]),
            (data.get("location") or row["location"]).strip(),
            (data.get("asset_tag") or row["asset_tag"]).strip() if data.get("asset_tag") or row["asset_tag"] else None,
            category, data.get("make", row["make"]), data.get("purchase_date", row["purchase_date"]),
            float(data.get("purchase_cost", row["purchase_cost"] or 0)),
            data.get("vendor", row["vendor"]), data.get("vendor", row["vendor_contact"]),
            data.get("warranty_expiry", row["warranty_expiry"]),
            data.get("amc_vendor", row["amc_vendor"]), data.get("amc_expiry", row["amc_expiry"]),
            int(data.get("calibration_interval_days", row["calibration_interval_days"] or 365)),
            data.get("last_calibrated_on", row["last_calibrated_on"]),
            next_cal, next_cal, criticality, int(equip_id),
        ))
        log_audit(conn, "biomedical_equipment", int(equip_id), "UPDATE", f"Updated equipment #{equip_id}", actor)
        conn.commit()
        return get_equipment_detail(equip_id)
    finally:
        conn.close()


def change_equipment_status(equip_id: int, new_status: str, reason: str, actor: str) -> dict:
    if new_status not in EQUIPMENT_STATUSES:
        raise ValidationError(f"Invalid status '{new_status}'", field="status")
    if not (reason or "").strip():
        raise ValidationError("Reason is required for equipment status change", field="reason")
    conn = get_connection()
    try:
        row = conn.execute("SELECT equip_id, status, equipment_name, commissioning_status FROM biomedical_equipment WHERE equip_id = ?", (int(equip_id),)).fetchone()
        if not row:
            raise ValidationError("Equipment not found", field="equip_id")
        if new_status in ("In service", "In use") and row["commissioning_status"] != "Accepted":
            raise ValidationError(f"Equipment must be Accepted/commissioned before becoming '{new_status}'", field="commissioning_status")
        conn.execute("UPDATE biomedical_equipment SET status = ? WHERE equip_id = ?", (new_status, int(equip_id)))
        log_audit(conn, "biomedical_equipment", int(equip_id), "UPDATE",
                  f"Equipment '{row['equipment_name']}' status '{row['status']}' -> '{new_status}': {reason.strip()}", actor)
        conn.commit()
        return get_equipment_detail(equip_id)
    finally:
        conn.close()


def log_maintenance_or_calibration(equip_id: int, data: dict, actor: str) -> dict:
    log_type = data.get("type") or "Preventive"
    if log_type not in ("Preventive", "Breakdown", "Calibration", "Inspection"):
        raise ValidationError("Invalid maintenance log type", field="type")
    performed_on = (data.get("performed_on") or _today().isoformat())[:10]
    performed_by = (data.get("performed_by") or actor).strip()
    notes = (data.get("notes") or "").strip()
    vendor = (data.get("vendor") or "").strip()
    cost = float(data.get("cost") or 0)
    next_due = data.get("next_due")

    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM biomedical_equipment WHERE equip_id = ?", (int(equip_id),)).fetchone()
        if not row:
            raise ValidationError("Equipment not found", field="equip_id")
        if not next_due and log_type == "Calibration":
            interval = int(row["calibration_interval_days"] or 365)
            next_due = (date.fromisoformat(performed_on) + timedelta(days=interval)).isoformat()

        cur = conn.execute("""
            INSERT INTO equipment_maintenance_log
                (equipment_id, type, performed_on, performed_by, vendor, cost, notes, next_due, created_at)
            VALUES (?,?,?,?,?,?,?,?,?)
        """, (int(equip_id), log_type, performed_on, performed_by, vendor, cost, notes, next_due, _now()))
        lid = cur.lastrowid

        if log_type == "Calibration":
            conn.execute("""
                UPDATE biomedical_equipment
                SET last_calibrated_on = ?, last_service_date = ?, next_calibration_due = COALESCE(?, next_calibration_due),
                    calibration_due = COALESCE(?, calibration_due), status = 'In service'
                WHERE equip_id = ?
            """, (performed_on, performed_on, next_due, next_due, int(equip_id)))
        elif log_type == "Preventive":
            conn.execute("""
                UPDATE biomedical_equipment
                SET last_service_date = ?, next_service_date = COALESCE(?, next_service_date)
                WHERE equip_id = ?
            """, (performed_on, next_due, int(equip_id)))

        log_audit(conn, "equipment_maintenance_log", lid, "INSERT",
                  f"{log_type} logged for equipment #{equip_id} ({row['equipment_name']})", actor)
        conn.commit()
        return get_equipment_detail(equip_id)
    finally:
        conn.close()


def get_equipment_alerts(days: int = 30) -> list:
    cutoff = (_today() + timedelta(days=days)).isoformat()
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM biomedical_equipment").fetchall()
        alerts = []
        for r in rows:
            cal_due = r["next_calibration_due"] or r["calibration_due"]
            if cal_due and cal_due <= cutoff:
                alerts.append({
                    "equip_id": r["equip_id"],
                    "asset_tag": r["asset_tag"],
                    "equipment_name": r["equipment_name"],
                    "alert_type": "Calibration Due",
                    "due_date": cal_due,
                    "overdue": cal_due < _today().isoformat(),
                })
            if r["warranty_expiry"] and r["warranty_expiry"] <= cutoff:
                alerts.append({
                    "equip_id": r["equip_id"],
                    "asset_tag": r["asset_tag"],
                    "equipment_name": r["equipment_name"],
                    "alert_type": "Warranty Expiring",
                    "due_date": r["warranty_expiry"],
                    "overdue": r["warranty_expiry"] < _today().isoformat(),
                })
            if r["amc_expiry"] and r["amc_expiry"] <= cutoff:
                alerts.append({
                    "equip_id": r["equip_id"],
                    "asset_tag": r["asset_tag"],
                    "equipment_name": r["equipment_name"],
                    "alert_type": "AMC Expiring",
                    "due_date": r["amc_expiry"],
                    "overdue": r["amc_expiry"] < _today().isoformat(),
                })
        return alerts
    finally:
        conn.close()


def get_critical_out_of_service() -> list:
    conn = get_connection()
    try:
        rows = conn.execute("""
            SELECT b.equip_id, b.asset_tag, b.equipment_name, b.status, b.criticality, b.location, d.name AS department_name
            FROM biomedical_equipment b
            LEFT JOIN departments d ON b.department_id = d.department_id
            WHERE b.criticality = 'Critical' AND b.status IN ('Out of service', 'Breakdown', 'Under maintenance', 'Under Maintenance')
        """).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()
