"""
patients.py -- Patient management REST API endpoints with server-side RBAC and row-level checks.
"""
from flask import Blueprint, request, jsonify, session
from database.db_manager import get_connection, log_audit
import models.patient as patient_model
from auth.permissions import require_permission, require_any_permission
from utils.exception_handler import ValidationError
from .helpers import rows_to_list

patients_bp = Blueprint("patients", __name__)


def _has_active_break_glass(conn, username: str, patient_id=None) -> bool:
    from datetime import datetime
    now_iso = datetime.now().isoformat(timespec="seconds")
    row = conn.execute(
        "SELECT 1 FROM break_glass_logs WHERE username = ? AND (patient_id IS NULL OR patient_id = ?) AND expires_at > ? LIMIT 1",
        (username, patient_id, now_iso),
    ).fetchone()
    return bool(row)


def _mask_patient_pii(p: dict) -> dict:
    name = str(p.get("full_name") or "Patient")
    masked_name = " ".join(w[0] + "*" * max(2, len(w) - 1) for w in name.split() if w)
    phone = str(p.get("phone") or "")
    abha = str(p.get("abha_number") or "")
    out = dict(p)
    out["full_name"] = masked_name or "Masked Patient"
    out["phone"] = f"******{phone[-4:]}" if len(phone) >= 4 else "******"
    out["address"] = "[Masked — Break-Glass Required]"
    if abha:
        out["abha_number"] = f"XXXX-XXXX-{abha[-4:]}"
    out["allergies"] = "[Masked — Break-Glass Required]"
    out["pii_masked"] = True
    return out


@patients_bp.route("/patients", methods=["GET"])
@require_any_permission("front_office.patient.view", "front_office.appointment.view")
def get_patients():
    q = request.args.get("q", "").strip()
    patients_list = rows_to_list(patient_model.list_all(q))
    user_role = session.get("role", "")
    username = session.get("username", "")
    # Field-level privacy: Non-clinical roles receive demographic data only (no clinical SOAP notes)
    if user_role in ("Receptionist", "Cashier"):
        for p in patients_list:
            p.pop("clinical_notes", None)
            p.pop("soap_subjective", None)
            p.pop("soap_objective", None)
            p.pop("soap_assessment", None)
            p.pop("soap_plan", None)
    elif user_role == "Insurance/TPA Desk":
        from auth.permissions import enforce_patient_scope
        conn = get_connection()
        try:
            scoped = []
            for p in patients_list:
                pid = p.get("patient_id")
                if not enforce_patient_scope(conn, pid, user_role, username):
                    continue
                cov_r = conn.execute(
                    "SELECT status FROM patient_coverages WHERE patient_id = ? ORDER BY coverage_id DESC LIMIT 1",
                    (pid,),
                ).fetchone()
                scoped.append({
                    "patient_id": pid,
                    "full_name": p.get("full_name"),
                    "uhid": p.get("uhid"),
                    "phone": p.get("phone"),
                    "dob": p.get("dob"),
                    "gender": p.get("gender"),
                    "coverage_status": cov_r["status"] if cov_r else "None",
                })
            patients_list = scoped
        finally:
            conn.close()
    elif user_role in ("Doctor", "Telemedicine Doctor", "Nurse"):
        from auth.permissions import enforce_patient_scope
        conn = get_connection()
        try:
            patients_list = [
                p for p in patients_list
                if enforce_patient_scope(conn, p.get("patient_id"), user_role, username)
            ]
        finally:
            conn.close()
    elif user_role in ("System Administrator", "Admin"):
        conn = get_connection()
        try:
            masked_rows = []
            for p in patients_list:
                if _has_active_break_glass(conn, username, p.get("patient_id")):
                    masked_rows.append(p)
                else:
                    masked_rows.append(_mask_patient_pii(p))
            patients_list = masked_rows
        finally:
            conn.close()
    return jsonify(patients_list)


@patients_bp.route("/patients/autocomplete", methods=["GET"])
@require_any_permission("front_office.patient.view", "front_office.appointment.view")
def autocomplete_patients():
    from auth.permissions import enforce_patient_scope
    prefix = request.args.get("prefix", "").strip()
    user_role = session.get("role", "")
    username = session.get("username", "")
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT patient_id, full_name, phone FROM patients WHERE COALESCE(is_active, 1) = 1 AND full_name LIKE ? LIMIT 40",
            (f"{prefix}%",)
        ).fetchall()
        results = []
        for r in rows:
            if not enforce_patient_scope(conn, r["patient_id"], user_role, username):
                continue
            results.append({"id": r["patient_id"], "label": f"{r['full_name']} ({r['phone']})"})
            if len(results) >= 8:
                break
        return jsonify(results)
    finally:
        conn.close()


@patients_bp.route("/patients", methods=["POST"])
@require_permission("front_office.patient.register")
def create_patient():
    data = request.json or {}
    name = data.get("full_name", "").strip()
    if not name:
        return jsonify({"error": "Full name is required"}), 400
    
    room_id = data.get("room_id")
    if room_id:
        room_id = int(room_id)

    override = data.get("override", False)
    if isinstance(override, str):
        override = override.lower() in ("true", "1", "yes")
    override_reason = data.get("override_reason") or data.get("reason")

    dob = data.get("dob", "")
    phone = data.get("phone", "")

    # Server-side duplicate check
    matches = patient_model.check_duplicate_patient(name, dob, phone)
    if matches and not override:
        return jsonify({
            "error": "Duplicate Patient Conflict",
            "message": "Potential duplicate patient records found with matching demographic or contact details.",
            "candidates": matches
        }), 409

    if matches and override and not override_reason:
        return jsonify({
            "error": "Missing Override Reason",
            "message": "An override reason must be provided to create a duplicate patient record."
        }), 400

    new_id = patient_model.add(
        full_name=name,
        gender=data.get("gender", "Other"),
        dob=dob,
        blood_group=data.get("blood_group", "O+"),
        phone=phone,
        address=data.get("address", ""),
        room_id=room_id,
        allergies=data.get("allergies", "None"),
        abha_number=data.get("abha_number"),
        override=override,
        override_reason=override_reason,
        performed_by=session.get("username", "receptionist")
    )
    p = patient_model.get_by_id(new_id)
    uhid = p["uhid"] if p and p.get("uhid") else patient_model.format_uhid(new_id)
    return jsonify({"patient_id": new_id, "uhid": uhid, "status": "created"}), 201


@patients_bp.route("/patients/<int:patient_id>/identifiers", methods=["GET"])
@require_any_permission("front_office.patient.view", "front_office.appointment.view")
def get_patient_identifiers(patient_id):
    identifiers = patient_model.get_identifiers(patient_id)
    return jsonify(identifiers), 200


@patients_bp.route("/patients/<int:patient_id>/identifiers", methods=["POST"])
@require_any_permission("front_office.patient.edit", "front_office.appointment.edit")
def add_patient_identifier(patient_id):
    data = request.json or {}
    id_type = data.get("id_type")
    id_value = data.get("id_value")
    verified_at = data.get("verified_at")
    if not id_type or not id_value:
        return jsonify({"error": "id_type and id_value are required"}), 400
    ident_id = patient_model.add_identifier(patient_id, id_type, id_value, verified_at)
    return jsonify({"identifier_id": ident_id, "status": "created"}), 201


@patients_bp.route("/patients/<int:patient_id>", methods=["PUT"])
@require_any_permission("front_office.patient.edit", "front_office.appointment.edit")
def update_patient(patient_id):
    data = request.json or {}
    room_id = data.get("room_id")
    room_id = int(room_id) if room_id else None
    
    patient_model.update(
        patient_id=patient_id,
        full_name=data.get("full_name"),
        gender=data.get("gender"),
        dob=data.get("dob"),
        blood_group=data.get("blood_group"),
        phone=data.get("phone"),
        address=data.get("address"),
        room_id=room_id,
        allergies=data.get("allergies", "None")
    )
    return jsonify({"status": "updated"})


@patients_bp.route("/patients/<int:patient_id>/deactivate", methods=["POST"])
@require_permission("front_office.patient.deactivate")
def deactivate_patient(patient_id):
    """Soft-delete a patient record with mandatory reason and Four-Eyes SoD approval log."""
    from datetime import datetime
    data = request.get_json() or {}
    reason = (data.get("reason") or "").strip()
    if not reason or len(reason) < 5:
        return jsonify({"error": "A deactivation reason (>= 5 characters) is required"}), 400
    actor = session.get("username", "admin")
    actor_role = session.get("role", "System Administrator")
    now_iso = datetime.now().isoformat(timespec="seconds")
    conn = get_connection()
    try:
        p = conn.execute("SELECT patient_id, full_name, COALESCE(is_active, 1) as is_active FROM patients WHERE patient_id = ?", (patient_id,)).fetchone()
        if not p:
            return jsonify({"error": "Patient not found"}), 404
        conn.execute(
            "UPDATE patients SET is_active = 0, deactivated_at = ?, deactivated_by = ?, deactivate_reason = ? WHERE patient_id = ?",
            (now_iso, actor, reason, patient_id),
        )
        conn.execute(
            "INSERT INTO pending_approvals (entity_type, entity_id, action_type, payload_json, requested_by, requested_role, reason, status, created_at) "
            "VALUES ('patient', ?, 'deactivate', ?, ?, ?, ?, 'Pending', ?)",
            (patient_id, f'{{"patient_id": {patient_id}}}', actor, actor_role, reason, now_iso),
        )
        from database.db_manager import log_audit
        log_audit(conn, "patients", patient_id, "DEACTIVATE", f"Soft-deactivated patient '{p['full_name']}': {reason}", actor)
        conn.commit()
        return jsonify({"status": "deactivated", "patient_id": patient_id, "pending_second_approver": True}), 200
    finally:
        conn.close()


@patients_bp.route("/patients/<int:patient_id>/discharge-summary", methods=["GET"])
@require_any_permission("inpatient.bed.view", "inpatient.admission.view", "ot.view")
def get_discharge_summary(patient_id):
    summary = patient_model.get_discharge_summary(patient_id)
    if not summary:
        return jsonify({"error": "Patient not found"}), 404
    return jsonify(summary)


@patients_bp.route("/patients/<int:patient_id>/discharge", methods=["POST"])
@require_permission("clinical.discharge.decide")
def discharge_patient(patient_id):
    data = request.json or {}
    if data.get("doctor_id") is not None and session.get("user_id"):
        from auth.permissions import resolve_session_doctor_id, AuthorMismatchError
        conn = get_connection()
        try:
            resolve_session_doctor_id(conn, data.get("doctor_id"))
        except AuthorMismatchError as e:
            return jsonify({"error": str(e), "code": "AUTHOR_MISMATCH"}), 403
        finally:
            conn.close()
    notes = data.get("discharge_notes", "").strip()
    room_status_after = data.get("room_status", "Available")
    result = patient_model.discharge(patient_id, discharge_notes=notes, room_status_after=room_status_after)
    if not result:
        return jsonify({"error": "Patient not found"}), 404
    return jsonify({"status": "discharged", "details": result})


@patients_bp.route("/patients/<int:patient_id>/allergies", methods=["GET"])
@require_any_permission("clinical.summary.view", "clinical.soap_note.view", "clinical.vitals.view", "clinical.mar.view", "clinical.order.view", "clinical.prescription.view")
def get_patient_allergies(patient_id):
    """Retrieve recorded patient allergies for prescription safety checking."""
    allergies = patient_model.get_allergies(patient_id)
    return jsonify({"patient_id": patient_id, "allergies": allergies})


@patients_bp.route("/patients/<int:patient_id>/allergy-check", methods=["POST"])
@require_any_permission("clinical.summary.view", "clinical.soap_note.view", "clinical.vitals.view", "clinical.mar.view", "clinical.order.view", "clinical.prescription.view")
def check_patient_allergy(patient_id):
    """Clinical Poka-Yoke: Pre-flight contraindication check for medications."""
    from utils.validators import check_drug_allergy_contraindication
    data = request.json or {}
    med_name = data.get("medicine_name", "")
    med_category = data.get("category", "")
    allergies = patient_model.get_allergies(patient_id)

    result = check_drug_allergy_contraindication(allergies, med_name, med_category)
    result["patient_id"] = patient_id
    result["documented_allergies"] = allergies
    return jsonify(result)


@patients_bp.route("/patients/<int:patient_id>/vitals", methods=["POST"])
@require_permission("clinical.vitals.record")
def add_patient_vitals(patient_id):
    """Clinical Poka-Yoke: Record triage vitals with boundary validation."""
    from utils.validators import validate_vital_signs
    data = request.json or {}
    parsed = validate_vital_signs(data)

    vital_id = patient_model.record_vitals(
        patient_id=patient_id,
        systolic=parsed.get("systolic"),
        diastolic=parsed.get("diastolic"),
        pulse=parsed.get("pulse"),
        temperature=parsed.get("temperature"),
        spo2=parsed.get("spo2"),
        triage_status=parsed.get("triage_status", "Normal"),
        user=session.get("username", "front_desk_user"),
    )
    from models.safety_dqi import compute_news2_score
    news2 = compute_news2_score(parsed)
    return jsonify({
        "vital_id": vital_id,
        "triage_status": parsed.get("triage_status"),
        "alerts": parsed.get("alerts", []),
        "news2": news2,
        "status": "recorded"
    }), 201


@patients_bp.route("/patients/<int:patient_id>/vitals", methods=["GET"])
@require_permission("clinical.vitals.view")
def get_patient_vitals(patient_id):
    """Retrieve chronological vitals history for patient chart."""
    role = session.get("role", "")
    username = session.get("username", "")
    if role:
        from auth.permissions import enforce_patient_scope
        conn = get_connection()
        try:
            if not enforce_patient_scope(conn, patient_id, role, username):
                return jsonify({"error": "Patient not found"}), 404
        finally:
            conn.close()
    rows = patient_model.get_vitals_history(patient_id)
    return jsonify(rows_to_list(rows))


@patients_bp.route("/patients/<int:patient_id>/timeline", methods=["GET"])
@require_any_permission("clinical.summary.view", "clinical.soap_note.view", "clinical.vitals.view", "clinical.mar.view", "clinical.order.view", "clinical.prescription.view")
def get_patient_timeline(patient_id):
    """Patient 360° Comprehensive Medical Journey timeline."""
    role = session.get("role", "")
    username = session.get("username", "")
    if role:
        from auth.permissions import enforce_patient_scope
        conn = get_connection()
        try:
            if not enforce_patient_scope(conn, patient_id, role, username):
                return jsonify({"error": f"Patient #{patient_id} not found"}), 404
        finally:
            conn.close()
    data = patient_model.get_patient_360_timeline(patient_id)
    if not data:
        return jsonify({"error": f"Patient #{patient_id} not found"}), 404
    role = session.get("role", "")
    username = session.get("username", "")
    if role in ("System Administrator", "Admin"):
        conn = get_connection()
        try:
            if not _has_active_break_glass(conn, username, patient_id):
                if isinstance(data.get("patient"), dict):
                    data["patient"] = _mask_patient_pii(data["patient"])
                data["encounters"] = [{"masked": True, "note": "[Masked — Break-Glass Required]"}] if data.get("encounters") else []
                data["prescriptions"] = [{"masked": True, "note": "[Masked — Break-Glass Required]"}] if data.get("prescriptions") else []
                data["pii_masked"] = True
        finally:
            conn.close()
    return jsonify(data), 200


@patients_bp.route("/patients/<int:patient_id>/break-glass", methods=["POST"])
@require_permission("admin.break_glass.use")
def break_glass_access(patient_id):
    """Emergency break-glass access with mandatory justification and Compliance review queue logging."""
    from datetime import datetime, timedelta
    data = request.json or {}
    reason = data.get("reason", "").strip()
    if not reason or len(reason) < 5:
        raise ValidationError("Emergency Break-Glass justification reason (>= 5 chars) is required", field="reason")

    try:
        duration_min = int(data.get("duration_minutes", 30))
    except (TypeError, ValueError):
        raise ValidationError("Duration must be an integer (5-240 minutes)", field="duration_minutes")
    if duration_min < 5 or duration_min > 240:
        raise ValidationError("Break-glass duration must be between 5 and 240 minutes", field="duration_minutes")

    user = session.get("username", "doctor")
    role = session.get("role", "Doctor")
    user_id = session.get("user_id")
    now_dt = datetime.now()
    now_iso = now_dt.isoformat(timespec="seconds")
    exp_iso = (now_dt + timedelta(minutes=duration_min)).isoformat(timespec="seconds")

    conn = get_connection()
    try:
        cur = conn.execute(
            "INSERT INTO break_glass_logs (user_id, username, role, patient_id, reason, duration_minutes, expires_at, review_status, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, 'Pending Review', ?)",
            (user_id, user, role, patient_id, reason, duration_min, exp_iso, now_iso),
        )
        bg_id = cur.lastrowid
        log_audit(
            conn=conn,
            table_name="break_glass_logs",
            record_id=bg_id,
            action="INSERT",
            details=f"{role} '{user}' invoked EMERGENCY BREAK-GLASS for patient #{patient_id} ({duration_min}m). Reason: {reason}",
            user=user
        )
        conn.commit()
    finally:
        conn.close()

    return jsonify({
        "message": "Break-glass access granted and logged for Compliance Officer review",
        "bg_id": bg_id,
        "patient_id": patient_id,
        "expires_at": exp_iso,
        "break_glass_active": True
    }), 200
