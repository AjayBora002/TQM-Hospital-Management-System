"""
encounter.py -- Outpatient Clinical Encounters, SOAP Notes & Specialty Templates.
Supports validated JSON specialty templates:
  Ophthalmology, Dental, Oncology, Psychiatry, Pediatrics, Obstetrics, General SOAP.
"""
import json
from datetime import datetime
from database.db_manager import get_connection, log_audit, stamp_audit_columns
from utils.exception_handler import ValidationError

SPECIALTY_TEMPLATES = {
    "General SOAP": {
        "label": "General SOAP Note",
        "fields": [],
    },
    "Ophthalmology": {
        "label": "Ophthalmology (Visual Acuity & IOP)",
        "fields": [
            {"key": "visual_acuity_od", "label": "Visual Acuity (Right Eye / OD)", "type": "text", "required": True, "placeholder": "e.g. 6/6"},
            {"key": "visual_acuity_os", "label": "Visual Acuity (Left Eye / OS)", "type": "text", "required": True, "placeholder": "e.g. 6/9"},
            {"key": "iop_od", "label": "Intraocular Pressure OD (mmHg)", "type": "number", "min": 5, "max": 60, "required": True, "placeholder": "e.g. 14"},
            {"key": "iop_os", "label": "Intraocular Pressure OS (mmHg)", "type": "number", "min": 5, "max": 60, "required": True, "placeholder": "e.g. 15"},
            {"key": "fundus", "label": "Fundus / Slit-Lamp Findings", "type": "text", "required": False, "placeholder": "Optional"},
        ],
    },
    "Dental": {
        "label": "Dental (Tooth Chart & Procedure)",
        "fields": [
            {"key": "tooth_chart", "label": "Tooth Chart (FDI Notation)", "type": "text", "required": True, "placeholder": "e.g. 16 (UR6), 46 (LR6)"},
            {"key": "procedure", "label": "Dental Procedure", "type": "text", "required": True, "placeholder": "e.g. Composite Restoration"},
            {"key": "gingival_status", "label": "Gingival / Periodontal Status", "type": "text", "required": False, "placeholder": "Optional"},
        ],
    },
    "Oncology": {
        "label": "Oncology (Diagnosis, Stage & Cycle)",
        "fields": [
            {"key": "diagnosis", "label": "Histopathology / Primary Site", "type": "text", "required": True, "placeholder": "e.g. Invasive Ductal Carcinoma"},
            {"key": "stage", "label": "TNM / Clinical Stage", "type": "text", "required": True, "placeholder": "e.g. Stage IIA (T2N0M0)"},
            {"key": "treatment_cycle", "label": "Treatment Cycle", "type": "text", "required": True, "placeholder": "e.g. Cycle 2 of 6"},
            {"key": "regimen", "label": "Chemotherapy / RT Regimen", "type": "text", "required": False, "placeholder": "Optional"},
        ],
    },
    "Psychiatry": {
        "label": "Psychiatry (Mental Status Exam & Risk Screen)",
        "fields": [
            {"key": "mental_status_exam", "label": "Mental Status Exam (MSE)", "type": "text", "required": True, "placeholder": "e.g. Alert, euthymic mood, coherent thought"},
            {"key": "risk_screen", "label": "Self-Harm / Risk Screen", "type": "select", "options": ["Low", "Moderate", "High"], "required": True},
            {"key": "phq9_score", "label": "PHQ-9 Score (0-27)", "type": "number", "min": 0, "max": 27, "required": False, "placeholder": "Optional"},
        ],
    },
    "Pediatrics": {
        "label": "Pediatrics (Growth Percentile & Immunisation)",
        "fields": [
            {"key": "growth_percentile", "label": "Growth Percentile", "type": "text", "required": True, "placeholder": "e.g. 60th percentile (WHO)"},
            {"key": "immunisation_status", "label": "Immunisation Status", "type": "text", "required": True, "placeholder": "e.g. Up to date (UIP)"},
            {"key": "weight_kg", "label": "Weight (kg)", "type": "number", "min": 0.5, "max": 120, "required": False, "placeholder": "Optional"},
        ],
    },
    "Obstetrics": {
        "label": "Obstetrics (LMP, EDD & ANC Visits)",
        "fields": [
            {"key": "lmp", "label": "Last Menstrual Period (LMP)", "type": "date", "required": True},
            {"key": "edd", "label": "Expected Date of Delivery (EDD)", "type": "date", "required": True},
            {"key": "anc_visits", "label": "ANC Visits Completed", "type": "number", "min": 0, "max": 30, "required": True, "placeholder": "e.g. 4"},
            {"key": "gestational_age_weeks", "label": "Gestational Age (Weeks)", "type": "number", "min": 1, "max": 45, "required": False, "placeholder": "Optional"},
        ],
    },
}


def validate_specialty_payload(specialty: str, specialty_data) -> tuple[str, dict]:
    spec = (specialty or "General SOAP").strip() or "General SOAP"
    if spec not in SPECIALTY_TEMPLATES:
        raise ValidationError(
            f"Unsupported specialty template '{spec}'. Must be one of {list(SPECIALTY_TEMPLATES.keys())}",
            field="specialty",
        )
    if specialty_data is None:
        raw = {}
    elif isinstance(specialty_data, str):
        try:
            raw = json.loads(specialty_data)
        except Exception:
            raise ValidationError("specialty_data must be valid JSON", field="specialty_data")
    elif isinstance(specialty_data, dict):
        raw = dict(specialty_data)
    else:
        raise ValidationError("specialty_data must be a JSON object", field="specialty_data")

    schema = SPECIALTY_TEMPLATES[spec]["fields"]
    cleaned = {}
    for field_def in schema:
        key = field_def["key"]
        val = raw.get(key)
        is_req = field_def.get("required", False)
        if val is None or (isinstance(val, str) and not val.strip()):
            if is_req:
                raise ValidationError(f"{field_def['label']} is required for {spec} consultation", field=key)
            continue

        ftype = field_def.get("type", "text")
        if ftype == "number":
            try:
                num = float(val)
            except (TypeError, ValueError):
                raise ValidationError(f"{field_def['label']} must be numeric", field=key)
            if "min" in field_def and num < field_def["min"]:
                raise ValidationError(f"{field_def['label']} must be >= {field_def['min']}", field=key)
            if "max" in field_def and num > field_def["max"]:
                raise ValidationError(f"{field_def['label']} must be <= {field_def['max']}", field=key)
            cleaned[key] = int(num) if float(num).is_integer() and key in ("anc_visits", "phq9_score", "gestational_age_weeks") else round(num, 2)
        elif ftype == "date":
            s_val = str(val).strip()
            try:
                datetime.strptime(s_val, "%Y-%m-%d")
            except ValueError:
                raise ValidationError(f"{field_def['label']} must be a valid YYYY-MM-DD date", field=key)
            cleaned[key] = s_val
        elif ftype == "select":
            s_val = str(val).strip()
            opts = field_def.get("options", [])
            if opts and s_val not in opts:
                raise ValidationError(f"{field_def['label']} must be one of {opts}", field=key)
            cleaned[key] = s_val
        else:
            cleaned[key] = str(val).strip()

    for k, v in raw.items():
        if k not in cleaned and v not in (None, ""):
            cleaned[k] = v
    return spec, cleaned


def create_encounter(patient_id: int, doctor_id: int, chief_complaint: str, diagnosis: str,
                     appointment_id: int = None, history_illness: str = "", examination: str = "",
                     plan: str = "", doctor_notes: str = "", follow_up_date: str = None,
                     specialty: str = "General SOAP", specialty_data=None,
                     diagnoses=None, performed_by: str = "doctor"):
    """
    Records a clinical encounter / consultation note with validated specialty JSON,
    plus normalized encounter_diagnoses and follow_ups rows in the same transaction.
    """
    if not chief_complaint or not chief_complaint.strip():
        raise ValidationError("Chief complaint cannot be empty", field="chief_complaint")

    norm_diags = []
    if isinstance(diagnoses, list):
        for idx, d in enumerate(diagnoses):
            if isinstance(d, str) and d.strip():
                norm_diags.append({"diagnosis_text": d.strip(), "icd10_code": None, "is_primary": 1 if idx == 0 else 0})
            elif isinstance(d, dict) and str(d.get("diagnosis_text") or "").strip():
                norm_diags.append({
                    "diagnosis_text": str(d["diagnosis_text"]).strip(),
                    "icd10_code": (str(d.get("icd10_code") or "").strip() or None),
                    "is_primary": 1 if d.get("is_primary", idx == 0) else 0,
                })

    joined_diag = (diagnosis or "").strip()
    if norm_diags:
        if not joined_diag:
            joined_diag = "; ".join(d["diagnosis_text"] for d in norm_diags)
        elif all(d["diagnosis_text"].lower() != joined_diag.lower() for d in norm_diags):
            norm_diags.insert(0, {"diagnosis_text": joined_diag, "icd10_code": None, "is_primary": 1})
            for d in norm_diags[1:]:
                d["is_primary"] = 0
            joined_diag = "; ".join(d["diagnosis_text"] for d in norm_diags)
    elif joined_diag:
        norm_diags = [{"diagnosis_text": joined_diag, "icd10_code": None, "is_primary": 1}]

    if not joined_diag:
        raise ValidationError("Diagnosis cannot be empty", field="diagnosis")

    clean_spec, clean_spec_data = validate_specialty_payload(specialty, specialty_data)
    today_str = datetime.now().strftime("%Y-%m-%d")
    now_str = datetime.now().isoformat(timespec="seconds")

    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        cursor = conn.cursor()
        cols = [r["name"] for r in conn.execute("PRAGMA table_info(encounters)").fetchall()]
        if "specialty" in cols and "specialty_data" in cols:
            cursor.execute("""
                INSERT INTO encounters 
                (patient_id, doctor_id, appointment_id, encounter_date, chief_complaint, history_illness, examination, diagnosis, plan, doctor_notes, follow_up_date, specialty, specialty_data, created_at)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """, (patient_id, doctor_id, appointment_id, today_str,
                  chief_complaint.strip(), history_illness.strip(),
                  examination.strip(), joined_diag, plan.strip(),
                  doctor_notes.strip(), follow_up_date, clean_spec, json.dumps(clean_spec_data), now_str))
        else:
            cursor.execute("""
                INSERT INTO encounters 
                (patient_id, doctor_id, appointment_id, encounter_date, chief_complaint, history_illness, examination, diagnosis, plan, doctor_notes, follow_up_date, created_at)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
            """, (patient_id, doctor_id, appointment_id, today_str,
                  chief_complaint.strip(), history_illness.strip(),
                  examination.strip(), joined_diag, plan.strip(),
                  doctor_notes.strip(), follow_up_date, now_str))

        new_id = cursor.lastrowid
        tbls = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        if "encounter_diagnoses" in tbls:
            for d in norm_diags:
                conn.execute(
                    "INSERT INTO encounter_diagnoses (encounter_id, diagnosis_text, icd10_code, is_primary, created_by, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                    (new_id, d["diagnosis_text"], d["icd10_code"], d["is_primary"], performed_by, now_str),
                )
        if "follow_ups" in tbls and follow_up_date and str(follow_up_date).strip():
            reason = (plan or joined_diag or "Scheduled follow-up").strip()
            conn.execute(
                "INSERT INTO follow_ups (encounter_id, patient_id, doctor_id, due_date, reason, status, appointment_id, created_at) VALUES (?, ?, ?, ?, ?, 'Planned', NULL, ?)",
                (new_id, patient_id, doctor_id, str(follow_up_date).strip(), reason, now_str),
            )
            sync_due_followup_notifications(conn)
        log_audit(conn, "encounters", new_id, "INSERT", f"Clinical consultation ({clean_spec}) recorded for patient #{patient_id}: {joined_diag}", performed_by)
        stamp_audit_columns(conn, "encounters", "encounter_id", new_id, performed_by, is_insert=True)
        conn.commit()
        return new_id
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def sync_due_followup_notifications(conn=None):
    """
    Auto-generates an in-app notification for Planned follow_ups due within 24-48 hours,
    idempotently deduplicated by [FU-<id>] in the message.
    """
    own_conn = conn is None
    if own_conn:
        conn = get_connection()
    try:
        tbls = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        if "follow_ups" not in tbls or "notifications" not in tbls:
            return 0
        from database.db_manager import notify_doctor_by_id
        rows = conn.execute("""
            SELECT f.follow_up_id, f.doctor_id, f.due_date, f.reason, p.full_name AS patient_name
            FROM follow_ups f
            JOIN patients p ON p.patient_id = f.patient_id
            WHERE f.status = 'Planned'
              AND substr(f.due_date, 1, 10) BETWEEN date('now') AND date('now', '+2 days')
        """).fetchall()
        created = 0
        for f in rows:
            tag = f"[FU-{f['follow_up_id']}]"
            exists = conn.execute(
                "SELECT 1 FROM notifications WHERE title LIKE 'Follow-up Due%' AND message LIKE ? LIMIT 1",
                (f"%{tag}%",),
            ).fetchone()
            if not exists:
                notify_doctor_by_id(
                    conn,
                    f["doctor_id"],
                    "Follow-up Due Reminder",
                    f"{tag} {f['patient_name']} due on {f['due_date']} ({f['reason'] or 'Follow-up'})",
                    link="#dashboard",
                )
                created += 1
        if own_conn and created:
            conn.commit()
        return created
    except Exception:
        return 0
    finally:
        if own_conn:
            conn.close()


def get_patient_encounters(patient_id: int):
    """
    Returns clinical encounter history for a specific patient, parsing specialty JSON.
    """
    conn = get_connection()
    try:
        rows = conn.execute("""
            SELECT e.*, d.full_name AS doctor_name, d.department
            FROM encounters e
            JOIN doctors d ON d.doctor_id = e.doctor_id
            WHERE e.patient_id = ?
            ORDER BY e.encounter_id DESC
        """, (patient_id,)).fetchall()
        tbls = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        diag_map = {}
        if "encounter_diagnoses" in tbls:
            for dr in conn.execute(
                "SELECT ed.* FROM encounter_diagnoses ed JOIN encounters e ON e.encounter_id = ed.encounter_id WHERE e.patient_id = ? ORDER BY ed.is_primary DESC, ed.diagnosis_id ASC",
                (patient_id,),
            ).fetchall():
                diag_map.setdefault(dr["encounter_id"], []).append(dict(dr))
        fu_map = {}
        if "follow_ups" in tbls:
            for fr in conn.execute("SELECT * FROM follow_ups WHERE patient_id = ? ORDER BY follow_up_id DESC", (patient_id,)).fetchall():
                fu_map.setdefault(fr["encounter_id"], dict(fr))

        out = []
        for r in rows:
            item = dict(r)
            item["specialty"] = item.get("specialty") or "General SOAP"
            try:
                item["specialty_data"] = json.loads(item.get("specialty_data") or "{}")
            except Exception:
                item["specialty_data"] = {}
            item["diagnoses"] = diag_map.get(item["encounter_id"], [])
            item["follow_up"] = fu_map.get(item["encounter_id"])
            out.append(item)
        return out
    finally:
        conn.close()

