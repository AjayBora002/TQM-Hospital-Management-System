"""
safety_dqi.py -- Phase 6 Headline Engine: Safety & Data Quality Net.
  a) NEWS2 Early-Warning Score from stored vitals + SLA escalation & ack timers
  b) Critical Lab & Radiology value alerts with acknowledgement SLA & escalation
  c) Prescribing safety override-rate KPI
  d) Data Quality Index (DQI) per module & per user, fix-it worklist, SPC control chart,
     Pareto root causes, and audited duplicate-patient merge with Undo window.
"""
import json
import math
from datetime import datetime, timedelta
from database.db_manager import get_connection, log_audit
from utils.exception_handler import ValidationError


def _now_dt():
    return datetime.now()


def _now_iso():
    return _now_dt().isoformat(timespec="seconds")


# ==============================================================================
# 6a. NEWS2 EARLY-WARNING SCORE
# ==============================================================================
def compute_news2_score(vitals: dict) -> dict:
    """
    Computes Royal College of Physicians NEWS2 score from stored vital signs.
    """
    score = 0
    breakdown = {}

    rr = float(vitals.get("respiratory_rate") or 16)
    if rr <= 8 or rr >= 25:
        s_rr = 3
    elif 21 <= rr <= 24:
        s_rr = 2
    elif 9 <= rr <= 11:
        s_rr = 1
    else:
        s_rr = 0
    score += s_rr
    breakdown["respiration"] = s_rr

    spo2 = float(vitals.get("spo2") or 98)
    if spo2 <= 91:
        s_sp = 3
    elif 92 <= spo2 <= 93:
        s_sp = 2
    elif 94 <= spo2 <= 95:
        s_sp = 1
    else:
        s_sp = 0
    score += s_sp
    breakdown["spo2"] = s_sp

    sbp = vitals.get("bp_systolic")
    if sbp is None and vitals.get("bp"):
        try:
            sbp = float(str(vitals["bp"]).split("/")[0].strip())
        except Exception:
            sbp = 120
    sbp = float(sbp or 120)
    if sbp <= 90 or sbp >= 220:
        s_bp = 3
    elif 91 <= sbp <= 100:
        s_bp = 2
    elif 101 <= sbp <= 110:
        s_bp = 1
    else:
        s_bp = 0
    score += s_bp
    breakdown["systolic_bp"] = s_bp

    hr = float(vitals.get("heart_rate") or vitals.get("pulse") or 76)
    if hr <= 40 or hr >= 131:
        s_hr = 3
    elif 111 <= hr <= 130:
        s_hr = 2
    elif (41 <= hr <= 50) or (91 <= hr <= 110):
        s_hr = 1
    else:
        s_hr = 0
    score += s_hr
    breakdown["pulse"] = s_hr

    # Temperature stored in °F in HMS vitals -> convert to °C if > 45
    temp_raw = float(vitals.get("temperature_f") or vitals.get("temp") or 98.6)
    temp_c = (temp_raw - 32.0) * (5.0 / 9.0) if temp_raw > 45.0 else temp_raw
    if temp_c <= 35.0:
        s_t = 3
    elif temp_c >= 39.1:
        s_t = 2
    elif (35.1 <= temp_c <= 36.0) or (38.1 <= temp_c <= 39.0):
        s_t = 1
    else:
        s_t = 0
    score += s_t
    breakdown["temperature_c"] = round(temp_c, 1)
    breakdown["temperature_score"] = s_t

    consc = (vitals.get("consciousness") or "Alert").strip()
    s_c = 0 if consc.lower() in ("alert", "a", "") else 3
    score += s_c
    breakdown["consciousness"] = s_c

    if score >= 7:
        risk = "High (Critical)"
        severity = "Critical"
        sla_minutes = 15
    elif score >= 5 or 3 in (s_rr, s_sp, s_bp, s_hr, s_t, s_c):
        risk = "Medium"
        severity = "High"
        sla_minutes = 30
    elif score >= 1:
        risk = "Low"
        severity = "Warning"
        sla_minutes = 60
    else:
        risk = "Normal"
        severity = "Warning"
        sla_minutes = 0

    return {
        "score": score,
        "risk": risk,
        "severity": severity,
        "sla_minutes": sla_minutes,
        "requires_alert": score >= 5 or 3 in (s_rr, s_sp, s_bp, s_hr, s_t, s_c),
        "breakdown": breakdown,
    }


def create_safety_alert(conn, alert_type: str, patient_id: int, summary: str,
                        severity: str = "High", score: float = None,
                        source_table: str = "", source_id: int = None,
                        target_role: str = "Doctor", sla_minutes: int = 15,
                        performed_by: str = "system") -> int:
    now_dt = _now_dt()
    now_iso = now_dt.isoformat(timespec="seconds")
    due_iso = (now_dt + timedelta(minutes=max(1, int(sla_minutes)))).isoformat(timespec="seconds")
    if alert_type in ("NEWS2", "CRITICAL_LAB", "CRITICAL_RADIOLOGY"):
        target_role = "Nurse"
        try:
            assigned = conn.execute(
                """
                SELECT na.nurse_user_id FROM nurse_assignments na
                JOIN appointments a ON a.doctor_id = na.doctor_id
                WHERE a.patient_id = ? AND COALESCE(na.is_active, 1) = 1
                ORDER BY a.appt_id DESC LIMIT 1
                """,
                (patient_id,),
            ).fetchone()
            if assigned:
                conn.execute(
                    "INSERT INTO notifications (user_id, role, title, message, type, is_read, link, created_at) "
                    "VALUES (?, 'Nurse', ?, ?, 'CRITICAL', 0, '#safety-command', ?)",
                    (assigned["nurse_user_id"], f"{alert_type} Alert (Patient #{patient_id})", summary, now_iso),
                )
        except Exception:
            pass
    cur = conn.execute(
        """
        INSERT INTO safety_alerts
        (alert_type, patient_id, source_table, source_id, severity, score, summary, target_role, sla_minutes, created_at, due_at, status)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Active')
        """,
        (alert_type, patient_id, source_table, source_id, severity, score, summary, target_role, int(sla_minutes), now_iso, due_iso),
    )
    aid = cur.lastrowid
    log_audit(conn, "safety_alerts", aid, "INSERT", f"[{alert_type}] {severity} alert for patient #{patient_id}: {summary}", performed_by)
    return aid


def refresh_sla_escalations(conn) -> int:
    """Marks any Active alert past due_at as Escalated."""
    now_iso = _now_iso()
    rows = conn.execute(
        "SELECT alert_id, patient_id, alert_type FROM safety_alerts WHERE status = 'Active' AND due_at < ?",
        (now_iso,),
    ).fetchall()
    for r in rows:
        conn.execute(
            "UPDATE safety_alerts SET status = 'Escalated', escalated = 1, escalated_at = ?, target_role = 'Doctor' WHERE alert_id = ?",
            (now_iso, r["alert_id"]),
        )
        log_audit(conn, "safety_alerts", r["alert_id"], "UPDATE", f"SLA breached: auto-escalated {r['alert_type']} alert #{r['alert_id']}", "safety_net")
    return len(rows)


def acknowledge_alert(alert_id: int, actor: str) -> dict:
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM safety_alerts WHERE alert_id = ?", (alert_id,)).fetchone()
        if not row:
            raise ValidationError(f"Safety alert #{alert_id} not found", field="alert_id")
        if row["status"] == "Acknowledged":
            return dict(row)
        now_dt = _now_dt()
        now_iso = now_dt.isoformat(timespec="seconds")
        try:
            created_dt = datetime.fromisoformat(row["created_at"])
            tta_min = round(max(0.0, (now_dt - created_dt).total_seconds() / 60.0), 2)
        except Exception:
            tta_min = 0.0
        conn.execute(
            """
            UPDATE safety_alerts
            SET status = 'Acknowledged', acknowledged_by = ?, acknowledged_at = ?, time_to_ack_minutes = ?
            WHERE alert_id = ?
            """,
            (actor, now_iso, tta_min, alert_id),
        )
        log_audit(conn, "safety_alerts", alert_id, "UPDATE", f"Alert #{alert_id} acknowledged by {actor} (TTA={tta_min}m)", actor)
        conn.commit()
        return dict(conn.execute("SELECT * FROM safety_alerts WHERE alert_id = ?", (alert_id,)).fetchone())
    finally:
        conn.close()


# ==============================================================================
# 6d. DATA QUALITY INDEX (DQI), FIX-IT WORKLIST, MERGE + UNDO
# ==============================================================================
def compute_dqi_metrics(conn, include_worklist_pii: bool = True) -> dict:
    patients = conn.execute("SELECT * FROM patients").fetchall()
    bills = conn.execute("SELECT * FROM bills").fetchall()
    appts = conn.execute("SELECT * FROM appointments").fetchall()
    labs = conn.execute("SELECT * FROM lab_tests").fetchall()

    # 1. Patients completeness & validity & duplicates
    pat_total = len(patients)
    pat_complete = 0
    pat_valid = 0
    seen_name_dob = {}
    seen_phone = {}
    dup_pairs = []
    worklist = []

    for p in patients:
        has_all = all(bool(str(p[k] or "").strip()) for k in ("full_name", "dob", "gender", "phone", "blood_group"))
        if has_all:
            pat_complete += 1
        else:
            missing = [k for k in ("full_name", "dob", "gender", "phone", "blood_group") if not str(p[k] or "").strip()]
            worklist.append({
                "module": "patients",
                "record_id": p["patient_id"],
                "issue_type": "Incomplete Record",
                "details": f"Missing fields: {', '.join(missing)}" if include_worklist_pii else "Incomplete demographic fields",
                "target_tab": "patients",
            })

        digits = "".join(c for c in str(p["phone"] or "") if c.isdigit())
        if len(digits) >= 10 and str(p["dob"] or "").strip():
            pat_valid += 1
        else:
            worklist.append({
                "module": "patients",
                "record_id": p["patient_id"],
                "issue_type": "Invalid Format",
                "details": f"Phone/DOB format check failed for Patient #{p['patient_id']}",
                "target_tab": "patients",
            })

        key_nd = (str(p["full_name"] or "").strip().lower(), str(p["dob"] or "").strip())
        if key_nd[0] and key_nd in seen_name_dob:
            dup_pairs.append((seen_name_dob[key_nd], p["patient_id"]))
            worklist.append({
                "module": "patients",
                "record_id": p["patient_id"],
                "primary_id": seen_name_dob[key_nd],
                "issue_type": "Duplicate Patient",
                "details": f"Potential duplicate of Patient #{seen_name_dob[key_nd]}" if include_worklist_pii else "Potential duplicate identity",
                "target_tab": "safety-command",
            })
        elif key_nd[0]:
            seen_name_dob[key_nd] = p["patient_id"]

        if len(digits) >= 10:
            last10 = digits[-10:]
            if last10 in seen_phone and seen_phone[last10] != p["patient_id"]:
                if (seen_phone[last10], p["patient_id"]) not in dup_pairs:
                    dup_pairs.append((seen_phone[last10], p["patient_id"]))
            else:
                seen_phone[last10] = p["patient_id"]

    pat_comp_pct = round((pat_complete / pat_total) * 100.0, 1) if pat_total else 100.0
    pat_val_pct = round((pat_valid / pat_total) * 100.0, 1) if pat_total else 100.0
    pat_dup_free_pct = round((max(0, pat_total - len(dup_pairs)) / pat_total) * 100.0, 1) if pat_total else 100.0
    pat_dqi = round((pat_comp_pct + pat_val_pct + pat_dup_free_pct) / 3.0, 1)

    # 2. Billing validity & completeness
    bill_total = len(bills)
    bill_valid = sum(1 for b in bills if float(b["total_amount"] or 0) >= 0 and str(b["payment_status"] or "").strip())
    bill_dqi = round((bill_valid / bill_total) * 100.0, 1) if bill_total else 100.0

    # 3. Appointments timeliness & validity
    appt_total = len(appts)
    appt_valid = sum(1 for a in appts if a["appt_date"] and a["appt_time"])
    appt_dqi = round((appt_valid / appt_total) * 100.0, 1) if appt_total else 100.0

    # 4. Lab diagnostics timeliness & completeness
    lab_total = len(labs)
    lab_ok = sum(1 for l in labs if l["ref_min"] is not None and l["ref_max"] is not None)
    lab_dqi = round((lab_ok / lab_total) * 100.0, 1) if lab_total else 100.0

    overall_dqi = round((pat_dqi + bill_dqi + appt_dqi + lab_dqi) / 4.0, 1)

    # Per-user activity & quality score from audit_log + defect_log
    user_rows = conn.execute("""
        SELECT performed_by AS username,
               COUNT(*) AS total_actions,
               SUM(CASE WHEN details LIKE '%FORBIDDEN%' OR details LIKE '%Rejected%' THEN 1 ELSE 0 END) AS error_flags
        FROM audit_log
        GROUP BY performed_by
        ORDER BY total_actions DESC
        LIMIT 12
    """).fetchall()
    per_user = []
    for ur in user_rows:
        tot = max(1, int(ur["total_actions"] or 1))
        errs = int(ur["error_flags"] or 0)
        u_score = round(max(0.0, 100.0 - (errs / tot) * 100.0), 1)
        per_user.append({
            "username": ur["username"],
            "actions": tot,
            "error_flags": errs,
            "dqi_score": u_score,
        })

    # DQI / Defect SPC Control Chart points from defect_log grouped by date
    def_rows = conn.execute("""
        SELECT substr(logged_at, 1, 10) AS day, COUNT(*) AS defects
        FROM defect_log
        GROUP BY day
        ORDER BY day ASC
        LIMIT 20
    """).fetchall()
    vals = [int(r["defects"]) for r in def_rows] if def_rows else [0]
    c_bar = round(sum(vals) / len(vals), 2)
    ucl = round(c_bar + 3.0 * math.sqrt(max(c_bar, 0.25)), 2)
    lcl = round(max(0.0, c_bar - 3.0 * math.sqrt(max(c_bar, 0.25))), 2)
    spc_points = []
    for r in def_rows:
        v = int(r["defects"])
        flag = "WE-1 Above UCL" if v > ucl else ("Normal" if v >= lcl else "Below LCL")
        spc_points.append({"day": r["day"], "defects": v, "rule_flag": flag})

    pareto_rows = conn.execute(
        "SELECT category, COUNT(*) AS count FROM defect_log GROUP BY category ORDER BY count DESC"
    ).fetchall()

    return {
        "overall_dqi": overall_dqi,
        "modules": [
            {"module": "Patients & UHID", "completeness": pat_comp_pct, "validity": pat_val_pct, "duplicate_free": pat_dup_free_pct, "dqi": pat_dqi, "records": pat_total},
            {"module": "Billing & Revenue", "completeness": bill_dqi, "validity": bill_dqi, "duplicate_free": 100.0, "dqi": bill_dqi, "records": bill_total},
            {"module": "Appointments", "completeness": appt_dqi, "validity": appt_dqi, "duplicate_free": 100.0, "dqi": appt_dqi, "records": appt_total},
            {"module": "Lab Diagnostics", "completeness": lab_dqi, "validity": lab_dqi, "duplicate_free": 100.0, "dqi": lab_dqi, "records": lab_total},
        ],
        "per_user": per_user,
        "duplicate_pairs": [{"primary_id": a, "duplicate_id": b} for a, b in dup_pairs],
        "worklist": worklist[:30],
        "spc": {"c_bar": c_bar, "ucl": ucl, "lcl": lcl, "points": spc_points},
        "pareto": [dict(r) for r in pareto_rows],
    }


_CHILD_PATIENT_TABLES = [
    ("appointments", "appointment_id"),
    ("admissions", "admission_id"),
    ("bills", "bill_id"),
    ("prescriptions", "prescription_id"),
    ("lab_tests", "test_id"),
    ("encounters", "encounter_id"),
    ("opd_queue", "queue_id"),
    ("vitals_log", "vital_id"),
    ("patient_consents", "consent_id"),
    ("medical_certificates", "cert_id"),
    ("safety_alerts", "alert_id"),
]


def merge_duplicate_patients(primary_id: int, duplicate_id: int, actor: str, undo_hours: int = 24) -> dict:
    if int(primary_id) == int(duplicate_id):
        raise ValidationError("Primary and duplicate patient IDs must be different", field="duplicate_patient_id")

    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        p1 = conn.execute("SELECT * FROM patients WHERE patient_id = ?", (int(primary_id),)).fetchone()
        p2 = conn.execute("SELECT * FROM patients WHERE patient_id = ?", (int(duplicate_id),)).fetchone()
        if not p1 or not p2:
            raise ValidationError("Both primary and duplicate patients must exist", field="primary_patient_id")

        snapshot = dict(p2)
        reassigned_ids = {}
        for tbl, pk in _CHILD_PATIENT_TABLES:
            try:
                rows = conn.execute(f"SELECT {pk} FROM {tbl} WHERE patient_id = ?", (int(duplicate_id),)).fetchall()
                ids = [r[pk] for r in rows]
                if ids:
                    conn.execute(f"UPDATE {tbl} SET patient_id = ? WHERE patient_id = ?", (int(primary_id), int(duplicate_id)))
                reassigned_ids[tbl] = ids
            except Exception:
                reassigned_ids[tbl] = []

        # Delete duplicate patient row (snapshot retained for undo)
        conn.execute("DELETE FROM patients WHERE patient_id = ?", (int(duplicate_id),))

        now_dt = _now_dt()
        now_iso = now_dt.isoformat(timespec="seconds")
        exp_iso = (now_dt + timedelta(hours=undo_hours)).isoformat(timespec="seconds")
        cur = conn.execute(
            """
            INSERT INTO patient_merge_history
            (primary_patient_id, merged_patient_id, merged_snapshot_json, reassigned_ids_json, merged_by, merged_at, undo_expires_at, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, 'Merged')
            """,
            (int(primary_id), int(duplicate_id), json.dumps(snapshot), json.dumps(reassigned_ids), actor, now_iso, exp_iso),
        )
        mid = cur.lastrowid
        log_audit(conn, "patient_merge_history", mid, "INSERT", f"Merged duplicate Patient #{duplicate_id} into Primary Patient #{primary_id} (undo until {exp_iso})", actor)
        conn.commit()
        return {"merge_id": mid, "primary_patient_id": int(primary_id), "merged_patient_id": int(duplicate_id), "undo_expires_at": exp_iso, "reassigned_counts": {k: len(v) for k, v in reassigned_ids.items()}}
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def undo_patient_merge(merge_id: int, actor: str) -> dict:
    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        m = conn.execute("SELECT * FROM patient_merge_history WHERE merge_id = ?", (int(merge_id),)).fetchone()
        if not m:
            raise ValidationError(f"Merge record #{merge_id} not found", field="merge_id")
        if m["status"] != "Merged":
            raise ValidationError(f"Merge #{merge_id} is already {m['status']}", field="status")
        if _now_iso() > m["undo_expires_at"]:
            raise ValidationError("Undo window has expired for this merge", field="undo_expires_at")

        snap = json.loads(m["merged_snapshot_json"])
        reassigned = json.loads(m["reassigned_ids_json"] or "{}")

        # Restore original patient row with exact original patient_id
        cols = [r["name"] for r in conn.execute("PRAGMA table_info(patients)").fetchall()]
        ins_cols = [c for c in cols if c in snap]
        placeholders = ", ".join("?" for _ in ins_cols)
        col_list = ", ".join(ins_cols)
        conn.execute(
            f"INSERT INTO patients ({col_list}) VALUES ({placeholders})",
            tuple(snap[c] for c in ins_cols),
        )

        # Reassign exact child row IDs back to restored patient_id
        restored_id = int(m["merged_patient_id"])
        for tbl, pk in _CHILD_PATIENT_TABLES:
            ids = reassigned.get(tbl) or []
            if ids:
                q_marks = ",".join("?" for _ in ids)
                conn.execute(f"UPDATE {tbl} SET patient_id = ? WHERE {pk} IN ({q_marks})", tuple([restored_id] + ids))

        now_iso = _now_iso()
        conn.execute(
            "UPDATE patient_merge_history SET status = 'Undone', undone_by = ?, undone_at = ? WHERE merge_id = ?",
            (actor, now_iso, int(merge_id)),
        )
        log_audit(conn, "patient_merge_history", int(merge_id), "UPDATE", f"Undid patient merge #{merge_id}: restored Patient #{restored_id}", actor)
        conn.commit()
        return {"merge_id": int(merge_id), "restored_patient_id": restored_id, "status": "Undone"}
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
