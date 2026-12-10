"""
kpi.py -- Service/Model for Clinical & Operational KPIs derived strictly from stored timestamps.
Enforces zero data fabrication and computes:
1. OPD Waiting Time: check_in_time to consult_start_time
2. Doctor Cycle Time: consult_start_time to consult_end_time
3. Lab Turnaround Time (TAT): sample_collected_at to verified_at
4. No-Show Rate: no-show appointments / total appointments
"""
from datetime import datetime
import statistics
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from database.db_manager import get_connection


def _parse_iso(ts_str):
    if not ts_str:
        return None
    try:
        cleaned = ts_str.replace("Z", "").strip()
        if "T" in cleaned:
            return datetime.fromisoformat(cleaned)
        elif " " in cleaned:
            return datetime.strptime(cleaned, "%Y-%m-%d %H:%M:%S")
        else:
            return datetime.fromisoformat(cleaned)
    except Exception:
        return None


def _today_dates_tuple():
    from datetime import date
    today = date.today().isoformat()
    return (today,)


def get_opd_waiting_time_kpi(threshold_minutes: float = 30.0, department_ids=None):
    """
    Computes OPD Waiting Time: duration from patient check_in_time to consult_start_time (or call_time).
    Optionally scoped to a list of department_ids.
    """
    conn = get_connection()
    try:
        if department_ids:
            placeholders = ",".join("?" for _ in department_ids)
            rows = conn.execute(f"""
                SELECT check_in_time, consult_start_time, call_time
                FROM opd_queue
                WHERE check_in_time IS NOT NULL
                  AND (consult_start_time IS NOT NULL OR call_time IS NOT NULL)
                  AND department_id IN ({placeholders})
            """, tuple(department_ids)).fetchall()
        else:
            rows = conn.execute("""
                SELECT check_in_time, consult_start_time, call_time
                FROM opd_queue
                WHERE check_in_time IS NOT NULL AND (consult_start_time IS NOT NULL OR call_time IS NOT NULL)
            """).fetchall()

        diffs = []
        for r in rows:
            t_in = _parse_iso(r["check_in_time"])
            t_start = _parse_iso(r["consult_start_time"]) or _parse_iso(r["call_time"])
            if t_in and t_start:
                mins = (t_start - t_in).total_seconds() / 60.0
                if 0 <= mins <= 1440:  # Valid within 24 hours
                    diffs.append(round(mins, 2))

        count = len(diffs)
        avg_val = round(statistics.mean(diffs), 2) if diffs else 0.0
        med_val = round(statistics.median(diffs), 2) if diffs else 0.0
        breaches = sum(1 for d in diffs if d > threshold_minutes)
        breach_pct = round((breaches / count * 100.0), 2) if count > 0 else 0.0

        return {
            "name": "OPD Waiting Time",
            "unit": "minutes",
            "count": count,
            "average": avg_val,
            "median": med_val,
            "threshold": threshold_minutes,
            "breached_count": breaches,
            "breach_percentage": breach_pct,
            "values": diffs
        }
    finally:
        conn.close()


def get_doctor_cycle_time_kpi(threshold_minutes: float = 15.0, doctor_id: int | None = None):
    """
    Computes Doctor Cycle Time: duration from consult_start_time (or call_time) to consult_end_time (or complete_time).
    Optionally scoped to a single doctor_id.
    """
    conn = get_connection()
    try:
        if doctor_id is not None:
            rows = conn.execute("""
                SELECT consult_start_time, consult_end_time, call_time, complete_time
                FROM opd_queue
                WHERE doctor_id = ?
                  AND (consult_start_time IS NOT NULL OR call_time IS NOT NULL)
                  AND (consult_end_time IS NOT NULL OR complete_time IS NOT NULL)
            """, (doctor_id,)).fetchall()
        else:
            rows = conn.execute("""
                SELECT consult_start_time, consult_end_time, call_time, complete_time
                FROM opd_queue
                WHERE (consult_start_time IS NOT NULL OR call_time IS NOT NULL)
                  AND (consult_end_time IS NOT NULL OR complete_time IS NOT NULL)
            """).fetchall()

        diffs = []
        for r in rows:
            t_start = _parse_iso(r["consult_start_time"]) or _parse_iso(r["call_time"])
            t_end = _parse_iso(r["consult_end_time"]) or _parse_iso(r["complete_time"])
            if t_start and t_end:
                mins = (t_end - t_start).total_seconds() / 60.0
                if 0 <= mins <= 1440:
                    diffs.append(round(mins, 2))

        count = len(diffs)
        avg_val = round(statistics.mean(diffs), 2) if diffs else 0.0
        med_val = round(statistics.median(diffs), 2) if diffs else 0.0
        breaches = sum(1 for d in diffs if d > threshold_minutes)
        breach_pct = round((breaches / count * 100.0), 2) if count > 0 else 0.0

        return {
            "name": "Doctor Cycle Time",
            "unit": "minutes",
            "count": count,
            "average": avg_val,
            "median": med_val,
            "threshold": threshold_minutes,
            "breached_count": breaches,
            "breach_percentage": breach_pct,
            "values": diffs
        }
    finally:
        conn.close()


def get_lab_tat_kpi(threshold_minutes: float = 240.0):
    """
    Computes Laboratory Turnaround Time (TAT): duration from sample_collected_at to verified_at.
    """
    conn = get_connection()
    try:
        rows = conn.execute("""
            SELECT sample_collected_at, verified_at
            FROM lab_tests
            WHERE sample_collected_at IS NOT NULL AND verified_at IS NOT NULL
        """).fetchall()

        diffs = []
        for r in rows:
            t_coll = _parse_iso(r["sample_collected_at"])
            t_ver = _parse_iso(r["verified_at"])
            if t_coll and t_ver:
                mins = (t_ver - t_coll).total_seconds() / 60.0
                if 0 <= mins <= 10080:  # Valid within 7 days
                    diffs.append(round(mins, 2))

        count = len(diffs)
        avg_val = round(statistics.mean(diffs), 2) if diffs else 0.0
        med_val = round(statistics.median(diffs), 2) if diffs else 0.0
        breaches = sum(1 for d in diffs if d > threshold_minutes)
        breach_pct = round((breaches / count * 100.0), 2) if count > 0 else 0.0

        return {
            "name": "Lab Turnaround Time (TAT)",
            "unit": "minutes",
            "count": count,
            "average": avg_val,
            "median": med_val,
            "threshold": threshold_minutes,
            "breached_count": breaches,
            "breach_percentage": breach_pct,
            "values": diffs
        }
    finally:
        conn.close()


def get_noshow_rate_kpi(threshold_pct: float = 10.0):
    """
    Computes Appointment No-Show Rate: no-show appointments / total appointments.
    """
    conn = get_connection()
    try:
        total = conn.execute("SELECT COUNT(*) AS c FROM appointments").fetchone()["c"]
        noshow = conn.execute("SELECT COUNT(*) AS c FROM appointments WHERE status = 'No-show'").fetchone()["c"]
        completed = conn.execute("SELECT COUNT(*) AS c FROM appointments WHERE status = 'Completed'").fetchone()["c"]
        rate = round((noshow / total * 100.0), 2) if total > 0 else 0.0
        breached = rate > threshold_pct

        return {
            "name": "Appointment No-Show Rate",
            "unit": "percent",
            "total_appointments": total,
            "noshow_count": noshow,
            "completed_count": completed,
            "noshow_rate_pct": rate,
            "threshold_pct": threshold_pct,
            "breached": breached
        }
    finally:
        conn.close()


def get_bed_occupancy_kpi(threshold_pct: float = 85.0, ward_ids=None):
    """
    Computes Inpatient Bed Occupancy Rate strictly from stored room records:
    occupied beds / total beds. Optionally scoped to specific ward_ids.
    """
    conn = get_connection()
    try:
        if ward_ids:
            placeholders = ",".join("?" for _ in ward_ids)
            total = conn.execute(f"SELECT COUNT(*) AS c FROM rooms WHERE ward_id IN ({placeholders})", tuple(ward_ids)).fetchone()["c"]
            occupied = conn.execute(f"SELECT COUNT(*) AS c FROM rooms WHERE ward_id IN ({placeholders}) AND status = 'Occupied'", tuple(ward_ids)).fetchone()["c"]
            available = conn.execute(f"SELECT COUNT(*) AS c FROM rooms WHERE ward_id IN ({placeholders}) AND status = 'Available'", tuple(ward_ids)).fetchone()["c"]
            cleaning = conn.execute(f"SELECT COUNT(*) AS c FROM rooms WHERE ward_id IN ({placeholders}) AND status LIKE 'Cleaning%'", tuple(ward_ids)).fetchone()["c"]
        else:
            total = conn.execute("SELECT COUNT(*) AS c FROM rooms").fetchone()["c"]
            occupied = conn.execute("SELECT COUNT(*) AS c FROM rooms WHERE status = 'Occupied'").fetchone()["c"]
            available = conn.execute("SELECT COUNT(*) AS c FROM rooms WHERE status = 'Available'").fetchone()["c"]
            cleaning = conn.execute("SELECT COUNT(*) AS c FROM rooms WHERE status LIKE 'Cleaning%'").fetchone()["c"]

        rate = round((occupied / total * 100.0), 2) if total > 0 else 0.0
        breached = rate > threshold_pct

        return {
            "name": "Bed Occupancy Rate",
            "unit": "percent",
            "total_beds": total,
            "occupied_beds": occupied,
            "available_beds": available,
            "cleaning_beds": cleaning,
            "occupancy_pct": rate,
            "threshold_pct": threshold_pct,
            "breached": breached
        }
    finally:
        conn.close()


def get_billing_turnaround_kpi(threshold_minutes: float = 30.0):
    """
    Computes Billing Turnaround Time: duration from bill created_at to first payment paid_at.
    """
    conn = get_connection()
    try:
        tbls = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        if "payments" not in tbls:
            return {
                "name": "Billing Turnaround Time", "unit": "minutes", "count": 0,
                "average": 0.0, "median": 0.0, "threshold": threshold_minutes,
                "breached_count": 0, "breach_percentage": 0.0, "values": [],
            }
        rows = conn.execute("""
            SELECT b.created_at AS bill_created, MIN(p.paid_at) AS first_paid
            FROM bills b
            JOIN payments p ON p.bill_id = b.bill_id
            WHERE p.status IN ('Paid', 'Partial')
              AND b.created_at IS NOT NULL AND p.paid_at IS NOT NULL
            GROUP BY b.bill_id
        """).fetchall()
        diffs = []
        for r in rows:
            t_bill = _parse_iso(r["bill_created"])
            t_pay = _parse_iso(r["first_paid"])
            if t_bill and t_pay:
                mins = (t_pay - t_bill).total_seconds() / 60.0
                if 0 <= mins <= 10080:
                    diffs.append(round(mins, 2))
        count = len(diffs)
        avg_val = round(statistics.mean(diffs), 2) if diffs else 0.0
        med_val = round(statistics.median(diffs), 2) if diffs else 0.0
        breaches = sum(1 for d in diffs if d > threshold_minutes)
        breach_pct = round((breaches / count * 100.0), 2) if count > 0 else 0.0
        return {
            "name": "Billing Turnaround Time",
            "unit": "minutes",
            "count": count,
            "average": avg_val,
            "median": med_val,
            "threshold": threshold_minutes,
            "breached_count": breaches,
            "breach_percentage": breach_pct,
            "values": diffs,
        }
    finally:
        conn.close()


def get_capa_overdue_rate_kpi(threshold_pct: float = 10.0):
    """
    Computes CAPA Overdue Rate: overdue open CAPA / total open CAPA.
    """
    conn = get_connection()
    try:
        today_str = datetime.now().strftime("%Y-%m-%d")
        open_cnt = conn.execute(
            "SELECT COUNT(*) AS c FROM capa_actions WHERE status IN ('Open', 'In Progress')"
        ).fetchone()["c"]
        overdue_cnt = conn.execute(
            "SELECT COUNT(*) AS c FROM capa_actions WHERE status IN ('Open', 'In Progress') AND substr(due_date, 1, 10) < ?",
            (today_str,),
        ).fetchone()["c"]
        rate = round((overdue_cnt / open_cnt * 100.0), 2) if open_cnt > 0 else 0.0
        return {
            "name": "CAPA Overdue Rate",
            "unit": "percent",
            "open_count": open_cnt,
            "overdue_count": overdue_cnt,
            "overdue_rate_pct": rate,
            "threshold_pct": threshold_pct,
            "breached": rate > threshold_pct,
        }
    finally:
        conn.close()


def get_bed_turnaround_kpi(threshold_minutes: float = 60.0):
    """
    Computes Bed Turnaround Time: duration from bed vacated / discharge (last_vacated_at)
    to bed ready for next patient (bed_ready_at) in minutes.
    """
    conn = get_connection()
    try:
        rcols = {r["name"] for r in conn.execute("PRAGMA table_info(rooms)").fetchall()}
        acols = {r["name"] for r in conn.execute("PRAGMA table_info(admissions)").fetchall()}
        diffs = []
        if "last_vacated_at" in rcols and "bed_ready_at" in rcols:
            for r in conn.execute(
                "SELECT last_vacated_at, bed_ready_at FROM rooms WHERE last_vacated_at IS NOT NULL AND bed_ready_at IS NOT NULL"
            ).fetchall():
                t1 = _parse_iso(r["last_vacated_at"])
                t2 = _parse_iso(r["bed_ready_at"])
                if t1 and t2:
                    mins = (t2 - t1).total_seconds() / 60.0
                    if 0 <= mins <= 10080:
                        diffs.append(round(mins, 2))
        if not diffs and "bed_ready_at" in acols:
            for r in conn.execute(
                "SELECT discharge_date, bed_ready_at FROM admissions WHERE status='Discharged' AND discharge_date IS NOT NULL AND bed_ready_at IS NOT NULL"
            ).fetchall():
                t1 = _parse_iso(r["discharge_date"])
                t2 = _parse_iso(r["bed_ready_at"])
                if t1 and t2:
                    mins = (t2 - t1).total_seconds() / 60.0
                    if 0 <= mins <= 10080:
                        diffs.append(round(mins, 2))

        count = len(diffs)
        avg_val = round(statistics.mean(diffs), 2) if diffs else 0.0
        med_val = round(statistics.median(diffs), 2) if diffs else 0.0
        breaches = sum(1 for d in diffs if d > threshold_minutes)
        breach_pct = round((breaches / count * 100.0), 2) if count > 0 else 0.0
        return {
            "name": "Bed Turnaround Time",
            "unit": "minutes",
            "count": count,
            "average": avg_val,
            "median": med_val,
            "threshold": threshold_minutes,
            "breached_count": breaches,
            "breach_percentage": breach_pct,
            "values": diffs,
        }
    finally:
        conn.close()


def get_equipment_calibration_overdue_kpi(threshold_pct: float = 5.0):
    """
    Computes Overdue Calibration %: active equipment with next_calibration_due < today / active equipment.
    """
    conn = get_connection()
    try:
        tbls = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        if "biomedical_equipment" not in tbls:
            return {"name": "Equipment Calibration Overdue", "unit": "percent", "total": 0, "overdue_count": 0, "overdue_pct": 0.0, "threshold_pct": threshold_pct, "breached": False}
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(biomedical_equipment)").fetchall()}
        today_str = datetime.now().strftime("%Y-%m-%d")
        rows = conn.execute("SELECT * FROM biomedical_equipment WHERE status NOT IN ('Condemned', 'Decommissioned')").fetchall()
        total = len(rows)
        overdue = 0
        for r in rows:
            due = (r["next_calibration_due"] if "next_calibration_due" in cols else None) or r["calibration_due"]
            if due and str(due)[:10] < today_str:
                overdue += 1
        pct = round((overdue / total * 100.0), 2) if total > 0 else 0.0
        return {
            "name": "Equipment Calibration Overdue",
            "unit": "percent",
            "total": total,
            "overdue_count": overdue,
            "overdue_pct": pct,
            "threshold_pct": threshold_pct,
            "breached": pct > threshold_pct,
        }
    finally:
        conn.close()


def get_equipment_downtime_kpi(threshold_hours: float = 24.0):
    """
    Computes Equipment Downtime Hours from facility_tickets linked to equipment_id (reported_at -> resolved_at).
    """
    conn = get_connection()
    try:
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(facility_tickets)").fetchall()}
        if "equipment_id" not in cols:
            return {"name": "Equipment Downtime", "unit": "hours", "ticket_count": 0, "total_downtime_hours": 0.0, "average_hours": 0.0, "threshold_hours": threshold_hours, "breached": False}
        rows = conn.execute(
            "SELECT reported_at, resolved_at FROM facility_tickets WHERE equipment_id IS NOT NULL AND reported_at IS NOT NULL AND resolved_at IS NOT NULL"
        ).fetchall()
        hours = []
        for r in rows:
            t1 = _parse_iso(r["reported_at"])
            t2 = _parse_iso(r["resolved_at"])
            if t1 and t2:
                h = (t2 - t1).total_seconds() / 3600.0
                if 0 <= h <= 8760:
                    hours.append(round(h, 2))
        tot = round(sum(hours), 2)
        avg = round(statistics.mean(hours), 2) if hours else 0.0
        return {
            "name": "Equipment Downtime",
            "unit": "hours",
            "ticket_count": len(hours),
            "total_downtime_hours": tot,
            "average_hours": avg,
            "threshold_hours": threshold_hours,
            "breached": avg > threshold_hours,
        }
    finally:
        conn.close()


def get_supplier_on_time_delivery_kpi(threshold_pct: float = 85.0):
    """Computes Supplier On-Time Delivery % from equipment_purchase_orders and equipment_receipts."""
    conn = get_connection()
    try:
        tbls = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        if "equipment_purchase_orders" not in tbls:
            return {"name": "Supplier On-Time Delivery", "unit": "percent", "total_received": 0, "on_time": 0, "on_time_pct": 100.0, "threshold_pct": threshold_pct, "breached": False}
        rows = conn.execute("""
            SELECT po.po_id, po.expected_delivery_date, MAX(r.received_on) AS last_received
            FROM equipment_purchase_orders po
            JOIN equipment_receipts r ON r.po_id = po.po_id
            WHERE po.status = 'Received'
            GROUP BY po.po_id
        """).fetchall()
        tot = len(rows)
        on_time = sum(1 for r in rows if str(r["last_received"])[:10] <= str(r["expected_delivery_date"])[:10])
        pct = round((on_time / tot * 100.0), 2) if tot > 0 else 100.0
        return {"name": "Supplier On-Time Delivery", "unit": "percent", "total_received": tot, "on_time": on_time, "on_time_pct": pct, "threshold_pct": threshold_pct, "breached": tot > 0 and pct < threshold_pct}
    finally:
        conn.close()


def get_equipment_overdue_returns_kpi():
    """Counts open equipment issues past expected_return_at."""
    conn = get_connection()
    try:
        tbls = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        if "equipment_movements" not in tbls:
            return {"name": "Overdue Equipment Returns", "unit": "count", "overdue_count": 0}
        now_str = datetime.now().isoformat(timespec="seconds")
        cnt = conn.execute(
            "SELECT COUNT(*) AS c FROM equipment_movements WHERE movement_type = 'Issue' AND returned_at IS NULL AND expected_return_at IS NOT NULL AND expected_return_at < ?",
            (now_str,),
        ).fetchone()["c"]
        return {"name": "Overdue Equipment Returns", "unit": "count", "overdue_count": int(cnt)}
    finally:
        conn.close()


def get_equipment_in_use_kpi():
    """Computes Equipment In-Use % = In use / active non-condemned equipment * 100."""
    conn = get_connection()
    try:
        tbls = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        if "biomedical_equipment" not in tbls:
            return {"name": "Equipment In-Use %", "unit": "percent", "total": 0, "in_use": 0, "in_use_pct": 0.0}
        tot = conn.execute("SELECT COUNT(*) AS c FROM biomedical_equipment WHERE status NOT IN ('Condemned', 'Decommissioned')").fetchone()["c"]
        in_use = conn.execute("SELECT COUNT(*) AS c FROM biomedical_equipment WHERE status = 'In use'").fetchone()["c"]
        pct = round((in_use / tot * 100.0), 2) if tot > 0 else 0.0
        return {"name": "Equipment In-Use %", "unit": "percent", "total": tot, "in_use": in_use, "in_use_pct": pct}
    finally:
        conn.close()


def get_claims_kpi():
    """Computes Insurance Claims KPIs: average days from submission to settlement & claim rejection %."""
    conn = get_connection()
    try:
        tbls = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        if "insurance_claims" not in tbls:
            return {"name": "Insurance Claims KPI", "avg_settlement_days": 0.0, "rejection_rate_pct": 0.0, "total_claims": 0}
        rows = conn.execute("SELECT claim_status, submission_date, settled_date FROM insurance_claims").fetchall()
        tot = len(rows)
        rej = sum(1 for r in rows if r["claim_status"] == "Rejected")
        days = []
        for r in rows:
            if r["claim_status"] in ("Settled", "Partially settled") and r["submission_date"] and r["settled_date"]:
                d1 = _parse_iso(str(r["submission_date"])[:10])
                d2 = _parse_iso(str(r["settled_date"])[:10])
                if d1 and d2:
                    dd = (d2 - d1).days
                    if 0 <= dd <= 3650:
                        days.append(dd)
        return {
            "name": "Insurance Claims KPI",
            "avg_settlement_days": round(statistics.mean(days), 2) if days else 0.0,
            "rejection_rate_pct": round((rej / tot * 100.0), 2) if tot > 0 else 0.0,
            "total_claims": tot,
        }
    finally:
        conn.close()


def get_all_kpis(wait_threshold: float = 30.0, cycle_threshold: float = 15.0,
                 lab_tat_threshold: float = 240.0, noshow_threshold: float = 10.0,
                 occupancy_threshold: float = 85.0):
    return {
        "opd_waiting_time": get_opd_waiting_time_kpi(wait_threshold),
        "doctor_cycle_time": get_doctor_cycle_time_kpi(cycle_threshold),
        "lab_tat": get_lab_tat_kpi(lab_tat_threshold),
        "no_show_rate": get_noshow_rate_kpi(noshow_threshold),
        "bed_occupancy": get_bed_occupancy_kpi(occupancy_threshold),
        "bed_turnaround": get_bed_turnaround_kpi(),
        "billing_turnaround": get_billing_turnaround_kpi(),
        "capa_overdue_rate": get_capa_overdue_rate_kpi(),
        "equipment_calibration_overdue": get_equipment_calibration_overdue_kpi(),
        "equipment_downtime": get_equipment_downtime_kpi(),
        "supplier_on_time_delivery": get_supplier_on_time_delivery_kpi(),
        "equipment_overdue_returns": get_equipment_overdue_returns_kpi(),
        "equipment_in_use": get_equipment_in_use_kpi(),
        "insurance_claims_kpi": get_claims_kpi(),
    }


def _resolve_doctor_id(conn, user_id=None, full_name: str = ""):
    if user_id:
        row = conn.execute("SELECT doctor_id FROM doctor_profiles WHERE user_id = ? LIMIT 1", (user_id,)).fetchone()
        if row:
            return row["doctor_id"]
    if full_name:
        base_name = full_name.split("(")[0].strip()
        row = conn.execute("SELECT doctor_id FROM doctors WHERE full_name LIKE ? LIMIT 1", (f"%{base_name}%",)).fetchone()
        if row:
            return row["doctor_id"]
    return None


def _resolve_patient_id(conn, user_id=None):
    if not user_id:
        return None
    u_row = conn.execute("SELECT full_name, email FROM users WHERE user_id = ?", (user_id,)).fetchone()
    if not u_row:
        return None
    first_token = (u_row["full_name"] or "").split()[0] if u_row["full_name"] else ""
    if first_token or u_row["email"]:
        pat = conn.execute(
            "SELECT patient_id FROM patients WHERE full_name LIKE ? OR address LIKE ? LIMIT 1",
            (f"%{first_token}%", f"%{u_row['email'] or ''}%"),
        ).fetchone()
        if pat:
            return pat["patient_id"]
    first = conn.execute("SELECT patient_id FROM patients ORDER BY patient_id LIMIT 1").fetchone()
    return first["patient_id"] if first else None


def _get_user_department_ids(conn, user_id):
    if not user_id:
        return []
    rows = conn.execute(
        """
        SELECT d.department_id, d.name, d.code
        FROM user_departments ud
        JOIN departments d ON d.department_id = ud.department_id
        WHERE ud.user_id = ?
        """,
        (user_id,),
    ).fetchall()
    return [dict(r) for r in rows]


def _get_user_ward_ids(conn, user_id):
    if not user_id:
        return []
    rows = conn.execute(
        """
        SELECT w.ward_id, w.name, w.ward_type
        FROM user_wards uw
        JOIN wards w ON w.ward_id = uw.ward_id
        WHERE uw.user_id = ?
        """,
        (user_id,),
    ).fetchall()
    return [dict(r) for r in rows]


def _build_welcome_links(role: str) -> dict:
    from auth.permissions import get_user_fine_permissions, TAB_REQUIRED_FINE_PERMS
    from config import get_role_landing_tab

    candidate_tabs = [
        ("patients", "Patients & UHID", "front_office"),
        ("appointments", "Appointments", "front_office"),
        ("doctors", "Doctors Directory", "front_office"),
        ("opd-desk", "OPD Token Desk", "opd_desk"),
        ("visitors", "Visitor Passes", "front_office"),
        ("emr", "Clinical EMR", "clinical"),
        ("prescriptions", "Prescriptions", "clinical"),
        ("orders", "Clinical Orders", "clinical"),
        ("care-team", "My Care Team", "clinical"),
        ("triage", "Triage & Vitals", "clinical"),
        ("emergency", "Emergency & Trauma", "clinical"),
        ("ot", "Operation Theatre", "ot"),
        ("safety-checklists", "Safety Checklists", "safety_checklists"),
        ("lab", "Laboratory (LIS)", "diagnostics"),
        ("radiology", "Radiology & PACS", "diagnostics"),
        ("bloodbank", "Blood Bank", "diagnostics"),
        ("bedboard", "Bed Board Matrix", "inpatient"),
        ("nursing", "Nursing & MAR", "inpatient"),
        ("my-assignments", "My Assignments", "inpatient"),
        ("billing", "Invoices & Billing", "finance"),
        ("advances", "Advance Deposits", "finance"),
        ("insurance", "Insurance / TPA", "finance"),
        ("housekeeping", "Housekeeping", "support_services"),
        ("dietetics", "Diet & Nutrition", "support_services"),
        ("ambulance", "Ambulance Fleet", "support_services"),
        ("biomedical", "Biomedical Assets", "support_services"),
        ("facility", "Store & Facility", "support_services"),
        ("cssd", "CSSD Sterilization", "cssd"),
        ("laundry", "Laundry & Linen", "laundry"),
        ("mortuary", "Mortuary Register", "mortuary"),
        ("security-log", "Security Gate Log", "security"),
        ("infection-control", "Infection Control", "infection_control"),
        ("physiotherapy", "Physiotherapy", "physiotherapy"),
        ("dialysis", "Dialysis Unit", "dialysis"),
        ("maternity", "Maternity & Nursery", "maternity"),
        ("telemedicine", "Telemedicine", "telemedicine"),
        ("mrd", "Medical Records (MRD)", "mrd"),
        ("staff", "Staff & Shifts", "people"),
        ("nurse-assignments", "Nurse Assignments", "people"),
        ("audit", "Audit & Compliance", "quality"),
        ("capa", "Incidents & CAPA", "quality"),
        ("users", "User Accounts", "admin"),
        ("portal", "Patient Portal", "patient_portal"),
    ]
    fine_set = set(get_user_fine_permissions(role) or [])
    links = []
    for tab, label, mod in candidate_tabs:
        reqs = TAB_REQUIRED_FINE_PERMS.get(tab, [])
        if reqs and not any(p in fine_set for p in reqs):
            continue
        links.append({"module": mod, "label": label, "tab": tab})
    return {
        "role": role,
        "landing_tab": get_role_landing_tab(role),
        "permitted_modules": links,
    }


def _compute_widget_payload(widget_name: str, role: str, user_id=None, full_name: str = "", thresholds=None, _ctx=None):
    """Computes a single allowed dashboard widget strictly from stored DB rows."""
    t = thresholds or {}
    ctx = _ctx or {}
    conn = ctx["conn"]
    today_str = _today_dates_tuple()[0]

    # Receptionist / Front Office widgets
    if widget_name == "today_appointments":
        cnt = conn.execute("SELECT COUNT(*) AS c FROM appointments WHERE appt_date = ?", (today_str,)).fetchone()["c"]
        rows = conn.execute(
            """
            SELECT a.appointment_id, a.appt_date, a.appt_time, a.status,
                   p.full_name AS patient_name, d.full_name AS doctor_name
            FROM appointments a
            JOIN patients p ON p.patient_id = a.patient_id
            JOIN doctors d ON d.doctor_id = a.doctor_id
            WHERE a.appt_date = ?
            ORDER BY a.appt_time ASC LIMIT 8
            """,
            (today_str,),
        ).fetchall()
        return {"count": cnt, "date": today_str, "items": [dict(r) for r in rows]}

    if widget_name == "checkins_waiting":
        q_cnt = conn.execute("SELECT COUNT(*) AS c FROM opd_queue WHERE status IN ('Waiting','Called')").fetchone()["c"]
        a_cnt = conn.execute("SELECT COUNT(*) AS c FROM appointments WHERE status IN ('Checked-in','Waiting')").fetchone()["c"]
        rows = conn.execute(
            """
            SELECT q.queue_id, q.token_display, q.status, q.priority, q.check_in_time,
                   p.full_name AS patient_name, d.full_name AS doctor_name
            FROM opd_queue q
            JOIN patients p ON p.patient_id = q.patient_id
            JOIN doctors d ON d.doctor_id = q.doctor_id
            WHERE q.status IN ('Waiting','Called')
            ORDER BY q.check_in_time ASC LIMIT 8
            """
        ).fetchall()
        return {"waiting_count": q_cnt, "appointments_checked_in": a_cnt, "items": [dict(r) for r in rows]}

    if widget_name == "registrations_today":
        today_cnt = conn.execute("SELECT COUNT(*) AS c FROM patients WHERE substr(created_at, 1, 10) = ?", (today_str,)).fetchone()["c"]
        total_cnt = conn.execute("SELECT COUNT(*) AS c FROM patients").fetchone()["c"]
        return {"today_count": today_cnt, "total_registered": total_cnt, "date": today_str}

    # OPD Desk Attendant widgets (department scoped)
    if widget_name == "department_queue":
        depts = ctx.get("user_depts")
        if depts is None:
            depts = _get_user_department_ids(conn, user_id)
            ctx["user_depts"] = depts
        dept_ids = [d["department_id"] for d in depts]
        if not dept_ids:
            return {"departments": [], "waiting_count": 0, "in_consultation_count": 0, "completed_count": 0, "items": []}
        ph = ",".join("?" for _ in dept_ids)
        rows = conn.execute(
            f"""
            SELECT q.queue_id, q.token_number, q.token_display, q.status, q.priority, q.check_in_time,
                   p.full_name AS patient_name, d.full_name AS doctor_name
            FROM opd_queue q
            JOIN patients p ON p.patient_id = q.patient_id
            JOIN doctors d ON d.doctor_id = q.doctor_id
            WHERE q.department_id IN ({ph}) AND q.queue_date = ?
            ORDER BY q.token_number ASC LIMIT 15
            """,
            tuple(dept_ids) + (today_str,),
        ).fetchall()
        waiting = conn.execute(f"SELECT COUNT(*) AS c FROM opd_queue WHERE department_id IN ({ph}) AND status IN ('Waiting','Called')", tuple(dept_ids)).fetchone()["c"]
        consult = conn.execute(f"SELECT COUNT(*) AS c FROM opd_queue WHERE department_id IN ({ph}) AND status = 'In Consultation'", tuple(dept_ids)).fetchone()["c"]
        done = conn.execute(f"SELECT COUNT(*) AS c FROM opd_queue WHERE department_id IN ({ph}) AND status = 'Completed'", tuple(dept_ids)).fetchone()["c"]
        return {
            "departments": [d["name"] for d in depts],
            "department_ids": dept_ids,
            "waiting_count": waiting,
            "in_consultation_count": consult,
            "completed_count": done,
            "items": [dict(r) for r in rows],
        }

    if widget_name == "next_token":
        depts = ctx.get("user_depts")
        if depts is None:
            depts = _get_user_department_ids(conn, user_id)
            ctx["user_depts"] = depts
        dept_ids = [d["department_id"] for d in depts]
        if not dept_ids:
            return {"token": None, "departments": []}
        ph = ",".join("?" for _ in dept_ids)
        row = conn.execute(
            f"""
            SELECT q.queue_id, q.token_number, q.token_display, q.priority, q.status, q.check_in_time,
                   p.full_name AS patient_name, d.full_name AS doctor_name
            FROM opd_queue q
            JOIN patients p ON p.patient_id = q.patient_id
            JOIN doctors d ON d.doctor_id = q.doctor_id
            WHERE q.department_id IN ({ph}) AND q.status = 'Waiting'
            ORDER BY CASE q.priority WHEN 'Emergency' THEN 0 WHEN 'Urgent' THEN 1 ELSE 2 END, q.token_number ASC
            LIMIT 1
            """,
            tuple(dept_ids),
        ).fetchone()
        return {"token": dict(row) if row else None, "departments": [d["name"] for d in depts]}

    # Doctor widgets
    if widget_name in ("my_appointments_today", "my_queue", "my_avg_cycle_time", "my_pending_lab_results"):
        if "doctor_id" not in ctx:
            ctx["doctor_id"] = _resolve_doctor_id(conn, user_id=user_id, full_name=full_name)
        doc_id = ctx["doctor_id"]
        if widget_name == "my_appointments_today":
            if doc_id is None:
                return {"doctor_id": None, "count": 0, "items": []}
            cnt = conn.execute("SELECT COUNT(*) AS c FROM appointments WHERE doctor_id = ? AND appt_date = ?", (doc_id, today_str)).fetchone()["c"]
            rows = conn.execute(
                """
                SELECT a.appointment_id, a.appt_date, a.appt_time, a.status, p.full_name AS patient_name
                FROM appointments a
                JOIN patients p ON p.patient_id = a.patient_id
                WHERE a.doctor_id = ? AND a.appt_date = ?
                ORDER BY a.appt_time ASC LIMIT 8
                """,
                (doc_id, today_str),
            ).fetchall()
            return {"doctor_id": doc_id, "count": cnt, "items": [dict(r) for r in rows]}
        if widget_name == "my_queue":
            if doc_id is None:
                return {"doctor_id": None, "waiting_count": 0, "items": []}
            rows = conn.execute(
                """
                SELECT q.queue_id, q.token_display, q.status, q.priority, p.full_name AS patient_name
                FROM opd_queue q
                JOIN patients p ON p.patient_id = q.patient_id
                WHERE q.doctor_id = ? AND q.status IN ('Waiting','Called','In Consultation')
                ORDER BY CASE q.priority WHEN 'Emergency' THEN 0 WHEN 'Urgent' THEN 1 ELSE 2 END, q.token_number ASC
                LIMIT 10
                """,
                (doc_id,),
            ).fetchall()
            return {"doctor_id": doc_id, "waiting_count": len(rows), "items": [dict(r) for r in rows]}
        if widget_name == "my_avg_cycle_time":
            return get_doctor_cycle_time_kpi(float(t.get("cycle_threshold", 15.0)), doctor_id=doc_id)
        if widget_name == "my_pending_lab_results":
            if doc_id is None:
                return {"doctor_id": None, "count": 0, "items": []}
            cnt = conn.execute("SELECT COUNT(*) AS c FROM lab_tests WHERE doctor_id = ? AND status NOT IN ('Released','Completed','Cancelled')", (doc_id,)).fetchone()["c"]
            rows = conn.execute(
                """
                SELECT lt.test_id, lt.test_name, lt.status, lt.abnormal_flag, p.full_name AS patient_name
                FROM lab_tests lt
                JOIN patients p ON p.patient_id = lt.patient_id
                WHERE lt.doctor_id = ? AND lt.status NOT IN ('Released','Completed','Cancelled')
                ORDER BY lt.test_id DESC LIMIT 8
                """,
                (doc_id,),
            ).fetchall()
            return {"doctor_id": doc_id, "count": cnt, "items": [dict(r) for r in rows]}

    # Nurse / Ward Manager widgets
    if widget_name in ("ward_bed_occupancy", "pending_nursing_tasks", "medication_due"):
        if "user_wards" not in ctx:
            ctx["user_wards"] = _get_user_ward_ids(conn, user_id)
        wards = ctx["user_wards"]
        ward_ids = [w["ward_id"] for w in wards]
        if widget_name == "ward_bed_occupancy":
            occ = get_bed_occupancy_kpi(float(t.get("occupancy_threshold", 85.0)), ward_ids=ward_ids or None)
            occ["wards"] = [w["name"] for w in wards]
            return occ
        if widget_name == "pending_nursing_tasks":
            if ward_ids:
                ph = ",".join("?" for _ in ward_ids)
                cnt = conn.execute(f"SELECT COUNT(*) AS c FROM clinical_orders WHERE status IN ('Ordered','Acknowledged','In Progress') AND (ward_id IN ({ph}) OR ward_id IS NULL)", tuple(ward_ids)).fetchone()["c"]
                rows = conn.execute(
                    f"""
                    SELECT co.order_id, co.order_type, co.order_text, co.urgency, co.status, p.full_name AS patient_name
                    FROM clinical_orders co
                    JOIN patients p ON p.patient_id = co.patient_id
                    WHERE co.status IN ('Ordered','Acknowledged','In Progress') AND (co.ward_id IN ({ph}) OR co.ward_id IS NULL)
                    ORDER BY co.order_id DESC LIMIT 8
                    """,
                    tuple(ward_ids),
                ).fetchall()
            else:
                cnt = conn.execute("SELECT COUNT(*) AS c FROM clinical_orders WHERE status IN ('Ordered','Acknowledged','In Progress')").fetchone()["c"]
                rows = conn.execute(
                    """
                    SELECT co.order_id, co.order_type, co.order_text, co.urgency, co.status, p.full_name AS patient_name
                    FROM clinical_orders co
                    JOIN patients p ON p.patient_id = co.patient_id
                    WHERE co.status IN ('Ordered','Acknowledged','In Progress')
                    ORDER BY co.order_id DESC LIMIT 8
                    """
                ).fetchall()
            return {"count": cnt, "items": [dict(r) for r in rows]}
        if widget_name == "medication_due":
            if ward_ids:
                ph = ",".join("?" for _ in ward_ids)
                cnt = conn.execute(
                    f"""
                    SELECT COUNT(*) AS c FROM nursing_mar m
                    JOIN patients p ON p.patient_id = m.patient_id
                    LEFT JOIN rooms r ON r.room_id = p.room_id
                    WHERE m.status = 'Scheduled' AND (r.ward_id IN ({ph}) OR r.ward_id IS NULL)
                    """,
                    tuple(ward_ids),
                ).fetchone()["c"]
                rows = conn.execute(
                    f"""
                    SELECT m.mar_id, m.medicine_name, m.dosage, m.route, m.scheduled_time, p.full_name AS patient_name
                    FROM nursing_mar m
                    JOIN patients p ON p.patient_id = m.patient_id
                    LEFT JOIN rooms r ON r.room_id = p.room_id
                    WHERE m.status = 'Scheduled' AND (r.ward_id IN ({ph}) OR r.ward_id IS NULL)
                    ORDER BY m.scheduled_time ASC LIMIT 8
                    """,
                    tuple(ward_ids),
                ).fetchall()
            else:
                cnt = conn.execute("SELECT COUNT(*) AS c FROM nursing_mar WHERE status = 'Scheduled'").fetchone()["c"]
                rows = conn.execute(
                    """
                    SELECT m.mar_id, m.medicine_name, m.dosage, m.route, m.scheduled_time, p.full_name AS patient_name
                    FROM nursing_mar m
                    JOIN patients p ON p.patient_id = m.patient_id
                    WHERE m.status = 'Scheduled'
                    ORDER BY m.scheduled_time ASC LIMIT 8
                    """
                ).fetchall()
            return {"count": cnt, "items": [dict(r) for r in rows]}

    # Lab Technician widgets
    if widget_name == "pending_samples":
        cnt = conn.execute("SELECT COUNT(*) AS c FROM lab_tests WHERE status IN ('Ordered','Billing Pending','Paid','Sample Pending','Collected','Processing')").fetchone()["c"]
        rows = conn.execute(
            """
            SELECT lt.test_id, lt.test_name, lt.category, lt.status, p.full_name AS patient_name
            FROM lab_tests lt
            JOIN patients p ON p.patient_id = lt.patient_id
            WHERE lt.status IN ('Ordered','Billing Pending','Paid','Sample Pending','Collected','Processing')
            ORDER BY lt.test_id DESC LIMIT 10
            """
        ).fetchall()
        return {"count": cnt, "items": [dict(r) for r in rows]}

    if widget_name == "lab_tat_breaches":
        tat = get_lab_tat_kpi(float(t.get("tat_threshold", 240.0)))
        return {
            "breached_count": tat["breached_count"],
            "breach_percentage": tat["breach_percentage"],
            "total_measured": tat["count"],
            "threshold": tat["threshold"],
        }

    if widget_name == "critical_lab_values":
        cnt = conn.execute("SELECT COUNT(*) AS c FROM lab_tests WHERE abnormal_flag = 1").fetchone()["c"]
        rows = conn.execute(
            """
            SELECT lt.test_id, lt.test_name, lt.result_value, lt.unit, lt.ref_min, lt.ref_max, lt.status,
                   p.full_name AS patient_name
            FROM lab_tests lt
            JOIN patients p ON p.patient_id = lt.patient_id
            WHERE lt.abnormal_flag = 1
            ORDER BY lt.test_id DESC LIMIT 8
            """
        ).fetchall()
        return {"count": cnt, "items": [dict(r) for r in rows]}

    # Cashier widgets
    if widget_name == "unpaid_bills":
        row = conn.execute("SELECT COUNT(*) AS c, COALESCE(SUM(total_amount), 0) AS amt FROM bills WHERE payment_status IN ('Pending','Partially Paid')").fetchone()
        rows = conn.execute(
            """
            SELECT b.bill_id, b.total_amount, b.payment_status, b.created_at, p.full_name AS patient_name
            FROM bills b
            JOIN patients p ON p.patient_id = b.patient_id
            WHERE b.payment_status IN ('Pending','Partially Paid')
            ORDER BY b.bill_id DESC LIMIT 8
            """
        ).fetchall()
        return {"count": row["c"], "pending_amount": round(float(row["amt"]), 2), "items": [dict(r) for r in rows]}

    if widget_name == "today_collections":
        row = conn.execute("SELECT COUNT(*) AS c, COALESCE(SUM(total_amount), 0) AS amt FROM bills WHERE payment_status = 'Paid' AND substr(created_at, 1, 10) = ?", (today_str,)).fetchone()
        all_paid = conn.execute("SELECT COALESCE(SUM(total_amount), 0) AS amt FROM bills WHERE payment_status = 'Paid'").fetchone()["amt"]
        return {"count": row["c"], "collected_today": round(float(row["amt"]), 2), "total_collected_all_time": round(float(all_paid), 2), "date": today_str}

    if widget_name == "pending_insurance_claims":
        row = conn.execute("SELECT COUNT(*) AS c, COALESCE(SUM(claim_amount), 0) AS amt FROM insurance_claims WHERE claim_status IN ('Draft','Submitted','In Review') OR pre_auth_status = 'Pending'").fetchone()
        rows = conn.execute(
            """
            SELECT ic.claim_id, ic.tpa_name, ic.claim_amount, ic.pre_auth_status, ic.claim_status, p.full_name AS patient_name
            FROM insurance_claims ic
            JOIN patients p ON p.patient_id = ic.patient_id
            WHERE ic.claim_status IN ('Draft','Submitted','In Review') OR ic.pre_auth_status = 'Pending'
            ORDER BY ic.claim_id DESC LIMIT 8
            """
        ).fetchall()
        return {"count": row["c"], "pending_amount": round(float(row["amt"]), 2), "items": [dict(r) for r in rows]}

    # Quality Manager / Shared KPI & Admin widgets
    if widget_name == "opd_waiting_time":
        if role == "OPD Desk Attendant":
            depts = ctx.get("user_depts")
            if depts is None:
                depts = _get_user_department_ids(conn, user_id)
                ctx["user_depts"] = depts
            dept_ids = [d["department_id"] for d in depts]
            return get_opd_waiting_time_kpi(float(t.get("wait_threshold", 30.0)), department_ids=dept_ids or [-1])
        return get_opd_waiting_time_kpi(float(t.get("wait_threshold", 30.0)))

    if widget_name == "doctor_cycle_time":
        return get_doctor_cycle_time_kpi(float(t.get("cycle_threshold", 15.0)))

    if widget_name == "lab_tat":
        return get_lab_tat_kpi(float(t.get("tat_threshold", 240.0)))

    if widget_name == "no_show_rate":
        return get_noshow_rate_kpi(float(t.get("noshow_threshold", 10.0)))

    if widget_name == "bed_occupancy":
        return get_bed_occupancy_kpi(float(t.get("occupancy_threshold", 85.0)))

    if widget_name == "billing_turnaround":
        return get_billing_turnaround_kpi(float(t.get("billing_turnaround_threshold", 30.0)))

    if widget_name == "capa_overdue_rate":
        return get_capa_overdue_rate_kpi(float(t.get("capa_overdue_threshold", 10.0)))

    if widget_name == "bed_turnaround":
        return get_bed_turnaround_kpi(float(t.get("bed_turnaround_threshold", 60.0)))

    if widget_name == "dpmo_sigma":
        from utils.sigma_calculator import get_system_process_capability
        return get_system_process_capability()

    if widget_name == "open_capa":
        cnt = conn.execute("SELECT COUNT(*) AS c FROM capa_actions WHERE status IN ('Open','In Progress')").fetchone()["c"]
        inc_cnt = conn.execute("SELECT COUNT(*) AS c FROM quality_incidents WHERE status != 'Closed'").fetchone()["c"]
        rows = conn.execute("SELECT capa_id, incident_id, root_cause, assigned_to, due_date, status FROM capa_actions WHERE status IN ('Open','In Progress') ORDER BY capa_id DESC LIMIT 8").fetchall()
        return {"count": cnt, "open_incidents_count": inc_cnt, "items": [dict(r) for r in rows]}

    if widget_name == "defect_pareto":
        rows = conn.execute("SELECT category, COUNT(*) AS count FROM defect_log GROUP BY category ORDER BY count DESC").fetchall()
        total = sum(r["count"] for r in rows)
        return {"total_defects": total, "categories": [dict(r) for r in rows]}

    # Patient Portal dashboard widgets (row-level isolated)
    if widget_name in ("my_upcoming_appointments", "my_recent_reports", "my_unpaid_bills"):
        if "patient_id" not in ctx:
            ctx["patient_id"] = _resolve_patient_id(conn, user_id)
        pid = ctx["patient_id"]
        if pid is None:
            return {"count": 0, "items": [], "pending_amount": 0.0}
        if widget_name == "my_upcoming_appointments":
            rows = conn.execute(
                """
                SELECT a.appointment_id, a.appt_date, a.appt_time, a.status, d.full_name AS doctor_name, d.department
                FROM appointments a
                JOIN doctors d ON d.doctor_id = a.doctor_id
                WHERE a.patient_id = ? AND a.status NOT IN ('Cancelled','Completed','No-show')
                ORDER BY a.appt_date ASC, a.appt_time ASC LIMIT 8
                """,
                (pid,),
            ).fetchall()
            return {"count": len(rows), "items": [dict(r) for r in rows]}
        if widget_name == "my_recent_reports":
            rows = conn.execute(
                """
                SELECT test_id, test_name, category, result_value, unit, abnormal_flag, status, verified_at
                FROM lab_tests
                WHERE patient_id = ? AND status IN ('Released','Completed')
                ORDER BY test_id DESC LIMIT 8
                """,
                (pid,),
            ).fetchall()
            return {"count": len(rows), "items": [dict(r) for r in rows]}
        if widget_name == "my_unpaid_bills":
            row = conn.execute("SELECT COUNT(*) AS c, COALESCE(SUM(total_amount), 0) AS amt FROM bills WHERE patient_id = ? AND payment_status != 'Paid'", (pid,)).fetchone()
            rows = conn.execute(
                "SELECT bill_id, total_amount, payment_status, created_at FROM bills WHERE patient_id = ? AND payment_status != 'Paid' ORDER BY bill_id DESC LIMIT 8",
                (pid,),
            ).fetchall()
            return {"count": row["c"], "pending_amount": round(float(row["amt"]), 2), "items": [dict(r) for r in rows]}

    # Hospital Manager / Admin global overview widgets
    if widget_name == "total_patients":
        return {"value": conn.execute("SELECT COUNT(*) AS c FROM patients").fetchone()["c"]}
    if widget_name == "total_doctors":
        return {"value": conn.execute("SELECT COUNT(*) AS c FROM doctors").fetchone()["c"]}
    if widget_name == "scheduled_appts":
        return {"value": conn.execute("SELECT COUNT(*) AS c FROM appointments WHERE status='Scheduled'").fetchone()["c"]}
    if widget_name == "available_rooms":
        return {"value": conn.execute("SELECT COUNT(*) AS c FROM rooms WHERE status='Available'").fetchone()["c"]}
    if widget_name == "opd_queue_waiting":
        return {"value": conn.execute("SELECT COUNT(*) AS c FROM opd_queue WHERE status='Waiting'").fetchone()["c"]}
    if widget_name == "total_revenue":
        rev = conn.execute("SELECT SUM(total_amount) AS rev FROM bills WHERE payment_status='Paid'").fetchone()["rev"]
        return {"value": rev if rev else 0.0}
    if widget_name == "appointment_status_breakdown":
        rows = conn.execute("SELECT status, COUNT(*) AS count FROM appointments GROUP BY status ORDER BY count DESC").fetchall()
        return [dict(r) for r in rows]
    if widget_name == "room_status_breakdown":
        rows = conn.execute("SELECT status, COUNT(*) AS count FROM rooms GROUP BY status ORDER BY count DESC").fetchall()
        return [dict(r) for r in rows]
    if widget_name == "recent_audit":
        rows = conn.execute("SELECT * FROM audit_log ORDER BY log_id DESC LIMIT 10").fetchall()
        return [dict(r) for r in rows]

    if widget_name == "welcome_modules":
        return _build_welcome_links(role)

    if widget_name == "licences_expiring":
        from models.admin_ext import get_licence_summary_counts
        counts = get_licence_summary_counts()
        return {
            "total": counts["total"],
            "valid": counts["valid"],
            "expiring": counts["expiring"],
            "expired": counts["expired"],
            "value": counts["expiring_or_expired"],
        }

    if widget_name == "critical_equipment_out":
        from models.admin_ext import get_critical_out_of_service
        items = get_critical_out_of_service()
        return {"count": len(items), "items": items}

    if widget_name == "equipment_lifecycle_alerts":
        from models.equipment_flow import check_equipment_lifecycle_alerts
        res = check_equipment_lifecycle_alerts(create_notifications=False)
        return {
            "delayed_pos": len(res.get("delayed_pos") or []),
            "overdue_returns": len(res.get("overdue_returns") or []),
            "items": res,
        }

    if widget_name == "unverified_coverages":
        cnt = conn.execute("SELECT COUNT(*) AS c FROM patient_coverages WHERE status = 'Unverified'").fetchone()["c"]
        return {
            "count": int(cnt),
            "tasks": [{"label": "Verify coverage cards", "tab": "insurance", "count": int(cnt)}],
        }

    return {}


def get_role_dashboard_data(role: str, user_id=None, full_name: str = "", thresholds=None) -> dict:
    """
    Computes ONLY the widgets allowed for `role` per config.DASHBOARD_WIDGETS.
    Unauthorized widgets are never queried or returned.
    """
    from config import get_dashboard_widgets, get_dashboard_title

    allowed = get_dashboard_widgets(role)
    conn = get_connection()
    ctx = {"conn": conn}
    try:
        widgets = {}
        for w in allowed:
            widgets[w] = _compute_widget_payload(w, role=role, user_id=user_id, full_name=full_name, thresholds=thresholds, _ctx=ctx)
    finally:
        conn.close()

    return {
        "role": role,
        "page_title": get_dashboard_title(role),
        "allowed_widgets": allowed,
        "widgets": widgets,
    }


def get_single_widget_data(role: str, widget_name: str, user_id=None, full_name: str = "", thresholds=None):
    conn = get_connection()
    ctx = {"conn": conn}
    try:
        return _compute_widget_payload(widget_name, role=role, user_id=user_id, full_name=full_name, thresholds=thresholds, _ctx=ctx)
    finally:
        conn.close()
