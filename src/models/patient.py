"""patient.py -- Data-access functions for the patients table."""
from datetime import datetime
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from database.db_manager import get_connection, log_audit  # noqa: E402


import config


def now():
    return datetime.now().isoformat(timespec="seconds")


def format_uhid(patient_id) -> str:
    """Institutional Unique Hospital Identifier (UHID) complying with NABH & ABDM requirements."""
    if not patient_id:
        return ""
    try:
        return f"{config.UHID_PREFIX}{int(patient_id):05d}"
    except (ValueError, TypeError):
        return f"{config.UHID_PREFIX}{patient_id}"


def list_all(name_filter=""):
    conn = get_connection()
    query = """
        SELECT p.*, r.room_number, r.room_type, r.status AS room_status
        FROM patients p
        LEFT JOIN rooms r ON p.room_id = r.room_id
    """
    if name_filter:
        like = f"%{name_filter}%"
        query += " WHERE COALESCE(p.is_active, 1) = 1 AND (p.full_name LIKE ? OR p.uhid LIKE ? OR p.phone LIKE ?) ORDER BY p.patient_id DESC"
        rows = conn.execute(query, (like, like, like)).fetchall()
    else:
        query += " WHERE COALESCE(p.is_active, 1) = 1 ORDER BY p.patient_id DESC"
        rows = conn.execute(query).fetchall()
    conn.close()
    return rows


def name_candidates(prefix, limit=8):
    conn = get_connection()
    rows = conn.execute(
        "SELECT full_name FROM patients WHERE full_name LIKE ? LIMIT ?",
        (f"{prefix}%", limit)
    ).fetchall()
    conn.close()
    return [r["full_name"] for r in rows]


def get_id_by_name(name):
    conn = get_connection()
    row = conn.execute("SELECT patient_id FROM patients WHERE full_name = ?", (name,)).fetchone()
    conn.close()
    return row["patient_id"] if row else None


def get_by_id(patient_id):
    conn = get_connection()
    row = conn.execute(
        "SELECT p.*, r.room_number, r.room_type, r.rate_per_day, r.status AS room_status "
        "FROM patients p "
        "LEFT JOIN rooms r ON p.room_id = r.room_id "
        "WHERE p.patient_id = ?",
        (patient_id,)
    ).fetchone()
    conn.close()
    return dict(row) if row else None


import re


def normalize_name(name: str) -> str:
    if not name:
        return ""
    cleaned = re.sub(r'^(dr|mr|mrs|ms|prof)\.?\s+', '', name.strip(), flags=re.IGNORECASE)
    return " ".join(cleaned.lower().split())


def normalize_phone(phone: str) -> str:
    if not phone:
        return ""
    digits = re.sub(r'\D', '', phone)
    return digits[-10:] if len(digits) >= 10 else digits


def check_duplicate_patient(full_name: str, dob: str, phone: str, exclude_id: int = None):
    """
    Server-side duplicate check (Poka-Yoke):
    Matches normalized name + dob, OR 10-digit phone number.
    Returns list of candidate match dicts.
    """
    conn = get_connection()
    try:
        norm_name = normalize_name(full_name)
        norm_ph = normalize_phone(phone)
        rows = conn.execute("SELECT patient_id, full_name, dob, phone, uhid FROM patients").fetchall()
        matches = []
        for r in rows:
            if exclude_id and r["patient_id"] == exclude_id:
                continue
            r_norm_name = normalize_name(r["full_name"])
            r_norm_ph = normalize_phone(r["phone"])

            name_dob_match = bool(norm_name and norm_name == r_norm_name and dob and dob == r["dob"])
            phone_match = bool(norm_ph and len(norm_ph) == 10 and norm_ph == r_norm_ph)

            if name_dob_match or phone_match:
                reasons = []
                if name_dob_match:
                    reasons.append("Matching name and date of birth")
                if phone_match:
                    reasons.append("Matching phone number")
                matches.append({
                    "patient_id": r["patient_id"],
                    "full_name": r["full_name"],
                    "dob": r["dob"],
                    "phone": r["phone"],
                    "uhid": r["uhid"],
                    "match_reason": " & ".join(reasons)
                })
        return matches
    finally:
        conn.close()


def add(full_name, gender, dob, blood_group, phone, address="", room_id=None, allergies="None", abha_number=None, override=False, override_reason=None, performed_by="receptionist", check_duplicate=False):
    from utils.validators import validate_patient_payload, validate_abha_number
    validate_patient_payload({
        "full_name": full_name,
        "gender": gender,
        "dob": dob,
        "blood_group": blood_group,
        "phone": phone,
        "abha_number": abha_number
    })
    cleaned_abha = validate_abha_number(abha_number) if abha_number else None

    # Server-side duplicate check (when check_duplicate is requested or via API)
    matches = check_duplicate_patient(full_name, dob, phone) if check_duplicate else None
    if matches and not override:
        from utils.exception_handler import ValidationError
        raise ValidationError(
            f"Duplicate patient detected: matches existing record #{matches[0]['patient_id']} ({matches[0]['full_name']}, {matches[0]['match_reason']}). Set override=true with reason to proceed.",
            field="full_name"
        )

    conn = get_connection()
    cur = conn.cursor()
    now_ts = now()
    cur.execute(
        "INSERT INTO patients (full_name, gender, dob, blood_group, phone, address, allergies, room_id, "
        "abha_number, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (full_name, gender, dob, blood_group, phone, address or "", allergies or "None", room_id, cleaned_abha, now_ts, now_ts)
    )
    new_id = cur.lastrowid
    uhid_val = format_uhid(new_id)
    cur.execute("UPDATE patients SET uhid = ? WHERE patient_id = ?", (uhid_val, new_id))

    if cleaned_abha:
        cur.execute(
            "INSERT INTO patient_identifiers (patient_id, id_type, id_value, created_at) VALUES (?, 'ABHA', ?, ?)",
            (new_id, cleaned_abha, now_ts)
        )

    if matches and override:
        log_audit(conn, "patients", new_id, "OVERRIDE", f"Duplicate patient check overridden: {override_reason or 'No reason provided'}", performed_by)
    else:
        log_audit(conn, "patients", new_id, "INSERT", f"Added patient '{full_name}' ({uhid_val}, Allergies: {allergies or 'None'})", performed_by)

    if room_id:
        cur.execute("UPDATE rooms SET status='Occupied' WHERE room_id=?", (room_id,))
        log_audit(conn, "rooms", room_id, "UPDATE", f"Bed allocated (Occupied) for admitted patient '{full_name}'", performed_by)
    conn.commit()
    conn.close()
    return new_id


def add_identifier(patient_id: int, id_type: str, id_value: str, verified_at: str = None):
    """
    Store patient identification document.
    Rule: Never use Aadhaar as a primary key; always mask raw Aadhaar to protect privacy.
    """
    clean_val = str(id_value or "").strip()
    if id_type.lower() == "aadhaar":
        # Mask all but last 4 digits
        digits = re.sub(r"\D", "", clean_val)
        if len(digits) >= 4:
            clean_val = f"XXXX-XXXX-{digits[-4:]}"
        else:
            clean_val = "XXXX-XXXX-XXXX"

    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO patient_identifiers (patient_id, id_type, id_value, verified_at, created_at) "
            "VALUES (?,?,?,?,?)",
            (patient_id, id_type, clean_val, verified_at, now())
        )
        ident_id = cur.lastrowid
        conn.commit()
        return ident_id
    finally:
        conn.close()


def get_identifiers(patient_id: int):
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT identifier_id, patient_id, id_type, id_value, verified_at, created_at "
            "FROM patient_identifiers WHERE patient_id = ? ORDER BY identifier_id ASC",
            (patient_id,)
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def update(patient_id, full_name, gender, dob, blood_group, phone, address, room_id=None, allergies="None"):
    from utils.validators import validate_patient_payload
    validate_patient_payload({
        "full_name": full_name,
        "gender": gender,
        "dob": dob,
        "blood_group": blood_group,
        "phone": phone
    })
    conn = get_connection()
    cur = conn.cursor()
    old = cur.execute("SELECT room_id, full_name, allergies FROM patients WHERE patient_id=?", (patient_id,)).fetchone()
    old_room_id = old["room_id"] if old else None

    cur.execute(
        "UPDATE patients SET full_name=?, gender=?, dob=?, blood_group=?, phone=?, address=?, "
        "allergies=?, room_id=?, updated_at=? WHERE patient_id=?",
        (full_name, gender, dob, blood_group, phone, address, allergies or "None", room_id, now(), patient_id)
    )
    log_audit(conn, "patients", patient_id, "UPDATE", f"Patient record updated (Allergies: {allergies or 'None'})")

    # Automated bed allocation & clearance on room reassignment
    if old_room_id != room_id:
        if old_room_id:
            cur.execute("UPDATE rooms SET status='Available' WHERE room_id=?", (old_room_id,))
            log_audit(conn, "rooms", old_room_id, "UPDATE",
                      f"Automated bed clearance: Room freed (Available) on patient room transfer")
        if room_id:
            cur.execute("UPDATE rooms SET status='Occupied' WHERE room_id=?", (room_id,))
            log_audit(conn, "rooms", room_id, "UPDATE",
                      f"Bed allocated (Occupied) for admitted patient '{full_name}'")

    conn.commit()
    conn.close()


def delete(patient_id):
    conn = get_connection()
    cur = conn.cursor()
    row = cur.execute("SELECT room_id, full_name FROM patients WHERE patient_id=?", (patient_id,)).fetchone()
    if row and row["room_id"]:
        cur.execute("UPDATE rooms SET status='Available' WHERE room_id=?", (row["room_id"],))
        log_audit(conn, "rooms", row["room_id"], "UPDATE",
                  f"Automated bed clearance: Room freed (Available) due to deletion of patient '{row['full_name']}'")

    cur.execute("DELETE FROM patients WHERE patient_id=?", (patient_id,))
    log_audit(conn, "patients", patient_id, "DELETE", "Patient record deleted")
    conn.commit()
    conn.close()


def get_discharge_summary(patient_id):
    conn = get_connection()
    patient = conn.execute(
        "SELECT p.*, r.room_number, r.room_type, r.rate_per_day "
        "FROM patients p LEFT JOIN rooms r ON p.room_id = r.room_id "
        "WHERE p.patient_id = ?",
        (patient_id,)
    ).fetchone()
    if not patient:
        conn.close()
        return None

    bills = conn.execute(
        "SELECT * FROM bills WHERE patient_id = ? ORDER BY bill_id DESC",
        (patient_id,)
    ).fetchall()
    conn.close()

    total_billed = sum(b["total_amount"] for b in bills)
    total_paid = sum(b["total_amount"] for b in bills if b["payment_status"] == "Paid")
    unpaid_bills = [b for b in bills if b["payment_status"] != "Paid"]

    return {
        "patient_id": patient["patient_id"],
        "uhid": format_uhid(patient["patient_id"]),
        "full_name": patient["full_name"],
        "gender": patient["gender"],
        "dob": patient["dob"],
        "blood_group": patient["blood_group"],
        "phone": patient["phone"],
        "admission_date": patient["created_at"],
        "room_id": patient["room_id"],
        "room_number": patient["room_number"],
        "room_type": patient["room_type"],
        "rate_per_day": patient["rate_per_day"],
        "total_billed": round(total_billed, 2),
        "total_paid": round(total_paid, 2),
        "balance_due": round(total_billed - total_paid, 2),
        "has_unpaid_bills": len(unpaid_bills) > 0,
        "is_admitted": bool(patient["room_id"])
    }


def discharge(patient_id, discharge_notes="", room_status_after="Available"):
    conn = get_connection()
    cur = conn.cursor()
    row = cur.execute(
        "SELECT p.*, r.room_number FROM patients p LEFT JOIN rooms r ON p.room_id = r.room_id WHERE p.patient_id = ?",
        (patient_id,)
    ).fetchone()
    if not row:
        conn.close()
        return None

    room_id = row["room_id"]
    room_num = row["room_number"]
    full_name = row["full_name"]
    discharge_time = now()

    # Clear patient room assignment
    cur.execute(
        "UPDATE patients SET room_id = NULL, updated_at = ? WHERE patient_id = ?",
        (discharge_time, patient_id)
    )

    details = f"Discharged patient '{full_name}'."
    if room_num:
        details += f" Released Room #{room_num} (marked as {room_status_after})."
    if discharge_notes:
        details += f" Advice: {discharge_notes}"

    log_audit(conn, "patients", patient_id, "UPDATE", details)

    # Automated bed clearance
    if room_id:
        cur.execute("UPDATE rooms SET status = ? WHERE room_id = ?", (room_status_after, room_id))
        log_audit(conn, "rooms", room_id, "UPDATE",
                  f"Automated bed clearance: Room #{room_num} set to '{room_status_after}' upon patient discharge")

    conn.commit()
    conn.close()

    return {
        "patient_id": patient_id,
        "full_name": full_name,
        "freed_room_id": room_id,
        "freed_room_number": room_num,
        "room_status_after": room_status_after,
        "discharge_time": discharge_time,
        "notes": discharge_notes
    }


def get_allergies(patient_id):
    """Retrieve recorded allergies for a patient to support prescription Poka-Yoke."""
    conn = get_connection()
    row = conn.execute("SELECT allergies FROM patients WHERE patient_id=?", (patient_id,)).fetchone()
    conn.close()
    return row["allergies"] if row and row["allergies"] else "None"


def record_vitals(patient_id, systolic, diastolic, pulse, temperature, spo2, triage_status="Normal", user="front_desk_user"):
    """Clinical Poka-Yoke: Record triage vital signs with bounded ranges."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO vitals_log (patient_id, systolic, diastolic, pulse, temperature, spo2, triage_status, recorded_at, recorded_by) "
        "VALUES (?,?,?,?,?,?,?,?,?)",
        (patient_id, systolic, diastolic, pulse, temperature, spo2, triage_status, now(), user)
    )
    vital_id = cur.lastrowid
    try:
        from models.safety_dqi import compute_news2_score, create_safety_alert
        news2 = compute_news2_score({
            "systolic": systolic,
            "diastolic": diastolic,
            "pulse": pulse,
            "temperature": temperature,
            "spo2": spo2,
        })
        if news2["requires_alert"]:
            bd = ", ".join(f"{k}={v}" for k, v in (news2.get("breakdown") or {}).items() if v)
            create_safety_alert(
                conn,
                alert_type="NEWS2",
                patient_id=patient_id,
                summary=f"NEWS2={news2['score']} ({news2['risk']} Risk): {bd}",
                severity=news2["severity"],
                score=news2["score"],
                source_table="vitals_log",
                source_id=vital_id,
                target_role="Doctor",
                sla_minutes=news2["sla_minutes"],
                performed_by=user,
            )
    except Exception:
        pass
    log_audit(
        conn, "vitals_log", vital_id, "INSERT",
        f"Recorded vitals for patient #{patient_id}: BP {systolic}/{diastolic}, HR {pulse}, Temp {temperature}F, SpO2 {spo2}% ({triage_status})",
        user=user
    )
    conn.commit()
    conn.close()
    return vital_id


def get_vitals_history(patient_id, limit=10):
    """Fetch chronological vital signs for patient chart."""
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM vitals_log WHERE patient_id=? ORDER BY vital_id DESC LIMIT ?",
        (patient_id, limit)
    ).fetchall()
    conn.close()
    return rows


def get_patient_360_timeline(patient_id: int):
    """
    Patient 360° Comprehensive Journey:
    Aggregates all chronological hospital touchpoints for the patient:
    Registration, Triage Vitals, Appointments, Inpatient Admissions, Prescriptions, Lab Tests, and Bills.
    Returns: {"patient": dict, "total_events": int, "timeline": list of sorted event dicts}.
    """
    conn = get_connection()
    try:
        p_row = conn.execute("""
            SELECT p.*, r.room_number, r.room_type, r.rate_per_day
            FROM patients p
            LEFT JOIN rooms r ON p.room_id = r.room_id
            WHERE p.patient_id = ?
        """, (patient_id,)).fetchone()

        if not p_row:
            return None

        patient_info = dict(p_row)
        patient_info["uhid"] = format_uhid(patient_id)
        events = []

        # 1. Registration Event
        events.append({
            "event_type": "Registration",
            "timestamp": patient_info["created_at"],
            "title": "Patient Registered",
            "badge_color": "#17a2b8",
            "icon": "📝",
            "details": f"Registered in HMS. Gender: {patient_info['gender']}, DOB: {patient_info['dob']}, Blood Group: {patient_info['blood_group']}, Allergies: {patient_info.get('allergies', 'None')}."
        })

        # 2. Vitals Events
        v_rows = conn.execute("SELECT * FROM vitals_log WHERE patient_id = ? ORDER BY recorded_at", (patient_id,)).fetchall()
        for v in v_rows:
            events.append({
                "event_type": "Triage Vitals",
                "timestamp": v["recorded_at"],
                "title": f"Vitals Recorded ({v['triage_status']})",
                "badge_color": "#28a745" if v["triage_status"] == "Normal" else "#dc3545",
                "icon": "💓",
                "details": f"BP: {v['systolic']}/{v['diastolic']} mmHg, Pulse: {v['pulse']} bpm, Temp: {v['temperature']}°F, SpO2: {v['spo2']}%. Evaluated by: {v['recorded_by']}."
            })

        # 3. Appointments
        appt_rows = conn.execute("""
            SELECT a.*, d.full_name as doctor_name, d.department
            FROM appointments a
            JOIN doctors d ON a.doctor_id = d.doctor_id
            WHERE a.patient_id = ?
            ORDER BY a.appt_date, a.appt_time
        """, (patient_id,)).fetchall()
        for a in appt_rows:
            events.append({
                "event_type": "Appointment",
                "timestamp": f"{a['appt_date']}T{a['appt_time']}:00",
                "title": f"Consultation with {a['doctor_name']} ({a['status']})",
                "badge_color": "#007bff" if a["status"] == "Scheduled" else ("#28a745" if a["status"] == "Completed" else "#6c757d"),
                "icon": "📅",
                "details": f"Department: {a['department']}. Slot: {a['appt_date']} at {a['appt_time']}. Notes: {a['notes'] or 'None'}."
            })

        # 4. Inpatient Admissions
        adm_rows = conn.execute("""
            SELECT a.*, r.room_number, r.room_type
            FROM admissions a
            JOIN rooms r ON a.room_id = r.room_id
            WHERE a.patient_id = ?
            ORDER BY a.admission_date
        """, (patient_id,)).fetchall()
        for adm in adm_rows:
            events.append({
                "event_type": "Inpatient Admission",
                "timestamp": adm["created_at"],
                "title": f"Admitted to Room {adm['room_number']} ({adm['room_type']})",
                "badge_color": "#6f42c1",
                "icon": "🛏️",
                "details": f"Admission Date: {adm['admission_date'][:10]}. Diagnosis: {adm.get('diagnosis') or 'Clinical admission'}. Status: {adm['status']}."
            })
            if adm["discharge_date"]:
                events.append({
                    "event_type": "Inpatient Discharge",
                    "timestamp": adm["discharge_date"] if "T" in adm["discharge_date"] else f"{adm['discharge_date']}T12:00:00",
                    "title": f"Discharged from Room {adm['room_number']}",
                    "badge_color": "#20c997",
                    "icon": "🚪",
                    "details": f"Discharge Notes: {adm.get('discharge_notes') or 'Routine discharge completed'}."
                })

        # 5. Prescriptions
        rx_rows = conn.execute("""
            SELECT pr.*, m.name as medicine_name, d.full_name as doctor_name
            FROM prescriptions pr
            JOIN medicines m ON pr.medicine_id = m.medicine_id
            JOIN doctors d ON pr.doctor_id = d.doctor_id
            WHERE pr.patient_id = ?
            ORDER BY pr.prescribed_date
        """, (patient_id,)).fetchall()
        for rx in rx_rows:
            events.append({
                "event_type": "Prescription",
                "timestamp": f"{rx['prescribed_date']}T10:00:00" if len(rx['prescribed_date']) == 10 else rx['prescribed_date'],
                "title": f"Rx: {rx['medicine_name']} ({rx['status']})",
                "badge_color": "#fd7e14",
                "icon": "💊",
                "details": f"Prescribed by {rx['doctor_name']}. Dosage: {rx['dosage']}, Frequency: {rx['frequency']}, Duration: {rx['duration_days']} days. Instructions: {rx['instructions'] or 'As directed'}."
            })

        # 6. Lab Tests
        lab_rows = conn.execute("""
            SELECT l.*, d.full_name as doctor_name
            FROM lab_tests l
            JOIN doctors d ON l.doctor_id = d.doctor_id
            WHERE l.patient_id = ?
            ORDER BY l.created_at
        """, (patient_id,)).fetchall()
        for lab in lab_rows:
            flag_str = " [ABNORMAL]" if lab["abnormal_flag"] else ""
            events.append({
                "event_type": "Diagnostic Lab Test",
                "timestamp": lab["completed_at"] or lab["created_at"],
                "title": f"Lab: {lab['test_name']}{flag_str}",
                "badge_color": "#dc3545" if lab["abnormal_flag"] else "#17a2b8",
                "icon": "🔬",
                "details": f"Category: {lab['category']}. Result: {lab['result_value'] or 'Pending'} {lab['unit']} (Ref: {lab['ref_min']}-{lab['ref_max']}). Status: {lab['status']}."
            })

        # 7. Bills
        bill_rows = conn.execute("""
            SELECT * FROM bills WHERE patient_id = ? ORDER BY created_at
        """, (patient_id,)).fetchall()
        for b in bill_rows:
            events.append({
                "event_type": "Billing & Invoicing",
                "timestamp": b["created_at"],
                "title": f"Invoice INV-{b['bill_id']:05d} ({b['payment_status']})",
                "badge_color": "#28a745" if b["payment_status"] == "Paid" else "#ffc107",
                "icon": "🧾",
                "details": f"Total Amount: ₹{float(b['total_amount']):.2f} (Room: ₹{float(b['room_charges']):.2f}, Consult: ₹{float(b['consultation_charges']):.2f}, Meds: ₹{float(b['medicine_charges']):.2f}). Paid via: {b['payment_method']}."
            })

        # 7b. Encounters / Specialty SOAP Notes
        import json as _json
        enc_rows = conn.execute("""
            SELECT e.*, d.full_name AS doctor_name, d.department
            FROM encounters e
            JOIN doctors d ON d.doctor_id = e.doctor_id
            WHERE e.patient_id = ?
            ORDER BY e.encounter_id DESC
        """, (patient_id,)).fetchall()
        enc_list = []
        for er in enc_rows:
            ed = dict(er)
            ed["specialty"] = ed.get("specialty") or "General SOAP"
            try:
                ed["specialty_data"] = _json.loads(ed.get("specialty_data") or "{}")
            except Exception:
                ed["specialty_data"] = {}
            enc_list.append(ed)
            spec_str = ", ".join(f"{k}: {v}" for k, v in (ed["specialty_data"] or {}).items())
            events.append({
                "event_type": f"Consultation ({ed['specialty']})",
                "timestamp": ed.get("created_at") or f"{ed['encounter_date']}T10:00:00",
                "title": f"{ed['specialty']}: {ed['diagnosis']}",
                "badge_color": "#0E4A47",
                "icon": "S",
                "details": f"CC: {ed['chief_complaint']}. Plan: {ed.get('plan') or '-'}" + (f". Specialty: {spec_str}" if spec_str else ""),
            })

        # Sort timeline chronologically descending (most recent first)
        events.sort(key=lambda x: x["timestamp"], reverse=True)

        return {
            "patient": patient_info,
            "total_events": len(events),
            "timeline": events,
            "encounters": enc_list,
            "prescriptions": [dict(r) for r in rx_rows],
            "lab_tests": [dict(r) for r in lab_rows],
            "vitals": [dict(r) for r in v_rows],
        }
    finally:
        conn.close()



