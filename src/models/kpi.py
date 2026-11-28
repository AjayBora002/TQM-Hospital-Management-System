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


def get_opd_waiting_time_kpi(threshold_minutes: float = 30.0):
    """
    Computes OPD Waiting Time: duration from patient check_in_time to consult_start_time (or call_time).
    """
    conn = get_connection()
    try:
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


def get_doctor_cycle_time_kpi(threshold_minutes: float = 15.0):
    """
    Computes Doctor Cycle Time: duration from consult_start_time (or call_time) to consult_end_time (or complete_time).
    """
    conn = get_connection()
    try:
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


def get_bed_occupancy_kpi(threshold_pct: float = 85.0):
    """
    Computes Inpatient Bed Occupancy Rate strictly from stored room records:
    occupied beds / total beds.
    """
    conn = get_connection()
    try:
        total = conn.execute("SELECT COUNT(*) AS c FROM rooms").fetchone()["c"]
        occupied = conn.execute("SELECT COUNT(*) AS c FROM rooms WHERE status = 'Occupied'").fetchone()["c"]
        available = conn.execute("SELECT COUNT(*) AS c FROM rooms WHERE status = 'Available'").fetchone()["c"]
        rate = round((occupied / total * 100.0), 2) if total > 0 else 0.0
        breached = rate > threshold_pct

        return {
            "name": "Bed Occupancy Rate",
            "unit": "percent",
            "total_beds": total,
            "occupied_beds": occupied,
            "available_beds": available,
            "occupancy_pct": rate,
            "threshold_pct": threshold_pct,
            "breached": breached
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
        "bed_occupancy": get_bed_occupancy_kpi(occupancy_threshold)
    }
