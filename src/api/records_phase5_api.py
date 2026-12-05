"""
records_phase5_api.py -- Phase 5 REST API Blueprint:
  - Patient UHID Card (with QR) & Wristband Printable
  - Versioned Consent Forms (/api/consents)
  - Medico-Legal Case (MLC) Flags (/api/mlc)
  - Medical / Fitness / Sick-Leave / Referral Certificates (/api/certificates)
  - Reports Centre with date-range filters & CSV / XLSX (openpyxl) exports (/api/reports/<module>)
  - In-App Notifications & Stubbed SMS/WhatsApp Gateway Adapter (/api/notifications)
"""
import csv
import html as _html
import io
import os
from datetime import datetime
from flask import Blueprint, Response, jsonify, request, session
from database.db_manager import get_connection, log_audit
from auth.permissions import require_permission, require_any_permission
from models.hospital_profile import get_profile
from utils.barcode_qr import render_qr_svg, render_barcode_svg
from utils.exception_handler import ValidationError

records_phase5_bp = Blueprint("records_phase5_api", __name__)


def _now():
    return datetime.now().isoformat(timespec="seconds")


# ==============================================================================
# 1. UHID CARD (QR) & PATIENT WRISTBAND
# ==============================================================================
@records_phase5_bp.route("/patients/<int:patient_id>/card", methods=["GET"])
@require_any_permission("front_office.patient.view", "front_office.appointment.view", "clinical.summary.view", "clinical.soap_note.view", "clinical.vitals.view", "clinical.mar.view", "clinical.order.view", "clinical.prescription.view", "inpatient.bed.view", "inpatient.admission.view", "ot.view")
def get_patient_uhid_card(patient_id):
    from api.patients import _has_active_break_glass, _mask_patient_pii
    conn = get_connection()
    try:
        p = conn.execute("SELECT * FROM patients WHERE patient_id = ?", (patient_id,)).fetchone()
        if not p:
            return jsonify({"error": "Patient not found"}), 404
        pdata = dict(p)
        role = session.get("role", "")
        username = session.get("username", "")
        if role in ("System Administrator", "Admin") and not _has_active_break_glass(conn, username, patient_id):
            pdata = _mask_patient_pii(pdata)
        uhid = pdata.get("uhid") or f"UHID-2026-{patient_id:04d}"
        prof = get_profile()
        qr_payload = f"HMS|UHID:{uhid}|NAME:{pdata['full_name']}|BG:{pdata.get('blood_group','')}|HOSP:{prof.get('hospital_name','')}"
        qr_svg = render_qr_svg(qr_payload, size=112, label=f"QR for {uhid}")
        card_html = f"""
        <div class="uhid-card-print" style="border:1.5px solid #0E4A47; padding:16px; border-radius:4px; max-width:440px; font-family:sans-serif; background:#fff; color:#16201F;">
            <div style="display:flex; justify-content:space-between; border-bottom:1px solid #D9D5CB; padding-bottom:8px; margin-bottom:10px;">
                <div><strong>{_html.escape(prof.get('hospital_name', 'Apex Central Hospital'))}</strong><div style="font-size:11px; color:#5B6663;">PATIENT UHID IDENTITY CARD</div></div>
                <span style="font-family:monospace; font-weight:700; color:#0E4A47;">{_html.escape(uhid)}</span>
            </div>
            <div style="display:flex; gap:14px; align-items:center;">
                <div>{qr_svg}</div>
                <div style="font-size:13px; line-height:1.5;">
                    <div><strong>{_html.escape(pdata['full_name'])}</strong></div>
                    <div>Gender/DOB: {_html.escape(pdata.get('gender','-'))} / {_html.escape(pdata.get('dob','-'))}</div>
                    <div>Blood Group: <strong>{_html.escape(pdata.get('blood_group','-'))}</strong></div>
                    <div>Phone: <span style="font-family:monospace;">{_html.escape(pdata.get('phone','-'))}</span></div>
                    <div>Allergies: <strong style="color:#B3261E;">{_html.escape(pdata.get('allergies') or 'None')}</strong></div>
                </div>
            </div>
        </div>
        """
        return jsonify({
            "patient_id": patient_id,
            "uhid": uhid,
            "full_name": pdata["full_name"],
            "gender": pdata.get("gender"),
            "dob": pdata.get("dob"),
            "blood_group": pdata.get("blood_group"),
            "allergies": pdata.get("allergies") or "None",
            "qr_svg": qr_svg,
            "html": card_html,
        }), 200
    finally:
        conn.close()


@records_phase5_bp.route("/patients/<int:patient_id>/wristband", methods=["GET"])
@require_any_permission("front_office.patient.view", "front_office.appointment.view", "inpatient.bed.view", "inpatient.admission.view", "ot.view", "clinical.summary.view", "clinical.soap_note.view", "clinical.vitals.view", "clinical.mar.view", "clinical.order.view", "clinical.prescription.view")
def get_patient_wristband(patient_id):
    from api.patients import _has_active_break_glass, _mask_patient_pii
    conn = get_connection()
    try:
        p = conn.execute(
            "SELECT p.*, r.room_number FROM patients p LEFT JOIN rooms r ON r.room_id = p.room_id WHERE p.patient_id = ?",
            (patient_id,),
        ).fetchone()
        if not p:
            return jsonify({"error": "Patient not found"}), 404
        pdata = dict(p)
        role = session.get("role", "")
        username = session.get("username", "")
        if role in ("System Administrator", "Admin") and not _has_active_break_glass(conn, username, patient_id):
            pdata = _mask_patient_pii(pdata)
        uhid = pdata.get("uhid") or f"UHID-2026-{patient_id:04d}"
        prof = get_profile()
        barcode_svg = render_barcode_svg(uhid, width=190, height=44)
        qr_svg = render_qr_svg(uhid, size=68, label=f"Wristband QR {uhid}")
        band_html = f"""
        <div class="wristband-strip" style="border:1.5px dashed #16201F; padding:10px 14px; display:flex; align-items:center; justify-content:space-between; gap:12px; max-width:620px; background:#fff; color:#16201F; font-family:sans-serif;">
            <div>{qr_svg}</div>
            <div style="flex:1; font-size:12px;">
                <div style="font-size:10px; color:#5B6663;">{_html.escape(prof.get('hospital_name', 'Apex Central Hospital'))} · INPATIENT WRISTBAND</div>
                <div style="font-size:15px; font-weight:700;">{_html.escape(pdata['full_name'])} <span style="font-family:monospace;">({_html.escape(uhid)})</span></div>
                <div>DOB: {_html.escape(pdata.get('dob','-'))} | Sex: {_html.escape(pdata.get('gender','-'))} | Bed: <strong>{_html.escape(pdata.get('room_number') or 'OPD')}</strong></div>
                <div style="color:#B3261E; font-weight:600;">ALLERGY ALERT: {_html.escape(pdata.get('allergies') or 'None Documented')}</div>
            </div>
            <div>{barcode_svg}</div>
        </div>
        """
        return jsonify({
            "patient_id": patient_id,
            "uhid": uhid,
            "full_name": pdata["full_name"],
            "allergies": pdata.get("allergies") or "None",
            "qr_svg": qr_svg,
            "barcode_svg": barcode_svg,
            "html": band_html,
        }), 200
    finally:
        conn.close()


# ==============================================================================
# 2. VERSIONED CONSENT FORMS
# ==============================================================================
@records_phase5_bp.route("/consents", methods=["GET"])
@require_any_permission("front_office.patient.view", "front_office.appointment.view", "clinical.summary.view", "clinical.soap_note.view", "clinical.vitals.view", "clinical.mar.view", "clinical.order.view", "clinical.prescription.view", "inpatient.bed.view", "inpatient.admission.view", "ot.view", "mrd.clinical_doc.view", "compliance.audit.view", "compliance.consent.view")
def list_consents():
    pid = request.args.get("patient_id")
    conn = get_connection()
    try:
        sql = """
            SELECT c.*, p.full_name AS patient_name, p.uhid
            FROM patient_consents c
            JOIN patients p ON p.patient_id = c.patient_id
            WHERE 1=1
        """
        params = []
        if pid:
            sql += " AND c.patient_id = ?"
            params.append(int(pid))
        sql += " ORDER BY c.consent_id DESC"
        rows = conn.execute(sql, tuple(params)).fetchall()
        return jsonify([dict(r) for r in rows]), 200
    finally:
        conn.close()


@records_phase5_bp.route("/consents", methods=["POST"])
@require_any_permission("front_office.patient.register", "front_office.appointment.book", "front_office.visitor.manage", "clinical.soap_note.create", "clinical.prescription.create", "clinical.order.create", "clinical.vitals.record", "clinical.nursing_note.create", "clinical.handover.manage", "inpatient.bed.allocate", "inpatient.admission.order", "clinical.mar.schedule", "ot.schedule.manage", "mrd.record.index", "mrd.certificate.issue")
def create_consent():
    data = request.get_json() or {}
    pid = data.get("patient_id")
    template_name = (data.get("template_name") or "").strip()
    version = (data.get("version") or "v1.0").strip()
    signed_by = (data.get("signed_by") or "").strip()
    witness_name = (data.get("witness_name") or "").strip()
    notes = (data.get("notes") or "").strip()
    user = session.get("username", "staff")

    if not pid or not template_name or not signed_by:
        raise ValidationError("patient_id, template_name, and signed_by are required", field="signed_by")

    conn = get_connection()
    try:
        if not conn.execute("SELECT 1 FROM patients WHERE patient_id = ?", (int(pid),)).fetchone():
            return jsonify({"error": "Patient not found"}), 404
        cur = conn.execute(
            "INSERT INTO patient_consents (patient_id, template_name, version, signed_by, witness_name, notes, status, signed_at) "
            "VALUES (?, ?, ?, ?, ?, ?, 'Signed', ?)",
            (int(pid), template_name, version, signed_by, witness_name, notes, _now()),
        )
        cid = cur.lastrowid
        log_audit(conn, "patient_consents", cid, "INSERT", f"Recorded signed consent '{template_name}' ({version}) for patient #{pid}", user)
        conn.commit()
        return jsonify({"message": "Consent form recorded", "consent_id": cid, "version": version}), 201
    finally:
        conn.close()


# ==============================================================================
# 3. MEDICO-LEGAL CASE (MLC) FLAG
# ==============================================================================
@records_phase5_bp.route("/mlc", methods=["GET"])
@require_any_permission("front_office.patient.view", "front_office.appointment.view", "clinical.summary.view", "clinical.soap_note.view", "clinical.vitals.view", "clinical.mar.view", "clinical.order.view", "clinical.prescription.view", "inpatient.bed.view", "inpatient.admission.view", "ot.view", "mrd.clinical_doc.view")
def list_mlc_cases():
    conn = get_connection()
    try:
        rows = conn.execute("""
            SELECT a.admission_id, a.patient_id, p.full_name AS patient_name, p.uhid,
                   a.admission_date, a.is_mlc, a.mlc_number, a.police_station, a.mlc_notes, a.status
            FROM admissions a
            JOIN patients p ON p.patient_id = a.patient_id
            WHERE COALESCE(a.is_mlc, 0) = 1
            ORDER BY a.admission_id DESC
        """).fetchall()
        return jsonify([dict(r) for r in rows]), 200
    finally:
        conn.close()


@records_phase5_bp.route("/mlc", methods=["POST"])
@require_any_permission("inpatient.bed.allocate", "inpatient.admission.order", "clinical.mar.schedule", "ot.schedule.manage", "clinical.soap_note.create", "clinical.prescription.create", "clinical.order.create", "clinical.vitals.record", "clinical.nursing_note.create", "clinical.handover.manage", "mrd.record.index", "mrd.certificate.issue")
def flag_mlc_admission():
    data = request.get_json() or {}
    adm_id = data.get("admission_id")
    mlc_number = (data.get("mlc_number") or "").strip()
    police_station = (data.get("police_station") or "").strip()
    mlc_notes = (data.get("mlc_notes") or "").strip()
    user = session.get("username", "doctor")

    if not adm_id or not mlc_number or not police_station:
        raise ValidationError("admission_id, mlc_number, and police_station are required", field="mlc_number")

    conn = get_connection()
    try:
        row = conn.execute("SELECT admission_id FROM admissions WHERE admission_id = ?", (int(adm_id),)).fetchone()
        if not row:
            return jsonify({"error": "Admission not found"}), 404
        conn.execute(
            "UPDATE admissions SET is_mlc = 1, mlc_number = ?, police_station = ?, mlc_notes = ? WHERE admission_id = ?",
            (mlc_number, police_station, mlc_notes, int(adm_id)),
        )
        log_audit(conn, "admissions", int(adm_id), "UPDATE", f"Flagged Admission #{adm_id} as MLC [{mlc_number}] PS: {police_station}", user)
        conn.commit()
        return jsonify({"message": f"Admission #{adm_id} flagged as MLC", "mlc_number": mlc_number}), 200
    finally:
        conn.close()


# ==============================================================================
# 4. MEDICAL / FITNESS / SICK-LEAVE / REFERRAL CERTIFICATES
# ==============================================================================
@records_phase5_bp.route("/certificates", methods=["GET"])
@require_any_permission("clinical.summary.view", "clinical.soap_note.view", "clinical.vitals.view", "clinical.mar.view", "clinical.order.view", "clinical.prescription.view", "mrd.clinical_doc.view", "front_office.patient.view", "front_office.appointment.view")
def list_certificates():
    pid = request.args.get("patient_id")
    conn = get_connection()
    try:
        sql = """
            SELECT c.*, p.full_name AS patient_name, p.uhid, d.full_name AS doctor_name
            FROM medical_certificates c
            JOIN patients p ON p.patient_id = c.patient_id
            LEFT JOIN doctors d ON d.doctor_id = c.doctor_id
            WHERE 1=1
        """
        params = []
        if pid:
            sql += " AND c.patient_id = ?"
            params.append(int(pid))
        sql += " ORDER BY c.cert_id DESC"
        rows = conn.execute(sql, tuple(params)).fetchall()
        return jsonify([dict(r) for r in rows]), 200
    finally:
        conn.close()


@records_phase5_bp.route("/certificates", methods=["POST"])
@require_any_permission("clinical.soap_note.create", "clinical.prescription.create", "clinical.order.create", "clinical.vitals.record", "clinical.nursing_note.create", "clinical.handover.manage", "mrd.record.index", "mrd.certificate.issue")
def issue_certificate():
    data = request.get_json() or {}
    pid = data.get("patient_id")
    did = data.get("doctor_id") or 1
    ctype = (data.get("cert_type") or "").strip()
    start_date = (data.get("start_date") or "").strip()
    end_date = (data.get("end_date") or "").strip()
    diag = (data.get("diagnosis_summary") or "").strip()
    remarks = (data.get("remarks") or "").strip()
    user = session.get("username", "doctor")

    if ctype not in ("Medical", "Fitness", "Sick Leave", "Referral Letter"):
        raise ValidationError("cert_type must be Medical, Fitness, Sick Leave, or Referral Letter", field="cert_type")
    if not pid or not diag:
        raise ValidationError("patient_id and diagnosis_summary are required", field="diagnosis_summary")
    if ctype == "Sick Leave" and (not start_date or not end_date):
        raise ValidationError("Sick Leave certificates require start_date and end_date", field="start_date")

    conn = get_connection()
    try:
        if not conn.execute("SELECT 1 FROM patients WHERE patient_id = ?", (int(pid),)).fetchone():
            return jsonify({"error": "Patient not found"}), 404
        cur = conn.execute(
            "INSERT INTO medical_certificates (patient_id, doctor_id, cert_type, start_date, end_date, diagnosis_summary, remarks, issued_by, issued_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (int(pid), int(did), ctype, start_date, end_date, diag, remarks, user, _now()),
        )
        cid = cur.lastrowid
        log_audit(conn, "medical_certificates", cid, "INSERT", f"Issued {ctype} certificate #{cid} for patient #{pid}", user)
        conn.commit()
        return jsonify({"message": f"{ctype} certificate issued", "cert_id": cid}), 201
    finally:
        conn.close()


@records_phase5_bp.route("/certificates/<int:cert_id>/print", methods=["GET"])
@require_any_permission("clinical.summary.view", "clinical.soap_note.view", "clinical.vitals.view", "clinical.mar.view", "clinical.order.view", "clinical.prescription.view", "mrd.clinical_doc.view", "front_office.patient.view", "front_office.appointment.view")
def print_certificate(cert_id):
    conn = get_connection()
    try:
        row = conn.execute("""
            SELECT c.*, p.full_name AS patient_name, p.uhid, p.gender, p.dob,
                   d.full_name AS doctor_name, d.department
            FROM medical_certificates c
            JOIN patients p ON p.patient_id = c.patient_id
            LEFT JOIN doctors d ON d.doctor_id = c.doctor_id
            WHERE c.cert_id = ?
        """, (cert_id,)).fetchone()
        if not row:
            return jsonify({"error": "Certificate not found"}), 404
        prof = get_profile()
        c = dict(row)
        html_doc = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>{_html.escape(c['cert_type'])} Certificate</title></head>
        <body style="font-family:sans-serif; max-width:720px; margin:24px auto; padding:24px; border:1px solid #D9D5CB;">
            <h2 style="margin:0; color:#0E4A47;">{_html.escape(prof.get('hospital_name', 'Apex Central Hospital'))}</h2>
            <p style="font-size:12px; color:#5B6663;">{_html.escape(prof.get('address', ''))} · Reg: {_html.escape(prof.get('registration_no', ''))}</p>
            <hr><h3 style="text-transform:uppercase;">{_html.escape(c['cert_type'])} Certificate (#CERT-{c['cert_id']:04d})</h3>
            <p><strong>Patient:</strong> {_html.escape(c['patient_name'])} ({_html.escape(c.get('uhid') or '')})</p>
            <p><strong>Clinical Findings / Summary:</strong> {_html.escape(c['diagnosis_summary'])}</p>
            {f"<p><strong>Leave / Validity Period:</strong> {_html.escape(c['start_date'])} to {_html.escape(c['end_date'])}</p>" if c.get('start_date') else ""}
            <p><strong>Remarks:</strong> {_html.escape(c.get('remarks') or 'Clinically reviewed.')}</p>
            <p style="margin-top:32px;"><strong>Signed By:</strong> {_html.escape(c.get('doctor_name') or c['issued_by'])} ({_html.escape(c.get('department') or 'Medical Officer')}) · Date: {_html.escape(c['issued_at'][:10])}</p>
        </body></html>"""
        return Response(html_doc, mimetype="text/html")
    finally:
        conn.close()


# ==============================================================================
# 5. REPORTS CENTRE (DATE-RANGE + CSV / EXCEL XLSX / JSON PRINTABLE)
# ==============================================================================
REPORT_SPECS = {
    "patients": {
        "title": "Patient Registration & UHID Report",
        "date_col": "substr(p.created_at, 1, 10)",
        "sql": "SELECT p.patient_id, COALESCE(p.uhid, '') AS uhid, p.full_name, p.gender, p.dob, p.blood_group, p.phone, substr(p.created_at, 1, 10) AS created_date FROM patients p WHERE 1=1",
        "cols": ["patient_id", "uhid", "full_name", "gender", "dob", "blood_group", "phone", "created_date"],
    },
    "appointments": {
        "title": "OPD Appointments & No-Show Report",
        "date_col": "a.appt_date",
        "sql": "SELECT a.appointment_id, p.full_name AS patient_name, d.full_name AS doctor_name, d.department, a.appt_date, a.appt_time, a.status FROM appointments a JOIN patients p ON p.patient_id = a.patient_id JOIN doctors d ON d.doctor_id = a.doctor_id WHERE 1=1",
        "cols": ["appointment_id", "patient_name", "doctor_name", "department", "appt_date", "appt_time", "status"],
    },
    "bills": {
        "title": "Revenue & Billing Ledger Report",
        "date_col": "substr(b.created_at, 1, 10)",
        "sql": "SELECT b.bill_id, COALESCE(b.invoice_no, '') AS invoice_no, p.full_name AS patient_name, b.room_charges, b.consultation_charges, b.medicine_charges AS procedure_lab_charges, b.total_amount, b.payment_method, b.payment_status, substr(b.created_at, 1, 10) AS bill_date FROM bills b JOIN patients p ON p.patient_id = b.patient_id WHERE 1=1",
        "cols": ["bill_id", "invoice_no", "patient_name", "room_charges", "consultation_charges", "procedure_lab_charges", "total_amount", "payment_method", "payment_status", "bill_date"],
    },
    "lab_tests": {
        "title": "Laboratory Diagnostics & Abnormal Values Report",
        "date_col": "substr(l.created_at, 1, 10)",
        "sql": "SELECT l.test_id, COALESCE(l.sample_barcode, '') AS sample_barcode, p.full_name AS patient_name, l.test_name, l.category, l.result_value, l.unit, l.abnormal_flag, l.status, substr(l.created_at, 1, 10) AS order_date FROM lab_tests l JOIN patients p ON p.patient_id = l.patient_id WHERE 1=1",
        "cols": ["test_id", "sample_barcode", "patient_name", "test_name", "category", "result_value", "unit", "abnormal_flag", "status", "order_date"],
    },
    "admissions": {
        "title": "IPD Admissions & Bed Stay Report",
        "date_col": "substr(a.admission_date, 1, 10)",
        "sql": "SELECT a.admission_id, p.full_name AS patient_name, r.room_number, r.room_type, substr(a.admission_date, 1, 10) AS admit_date, COALESCE(a.discharge_date, '') AS discharge_date, a.status, COALESCE(a.is_mlc, 0) AS is_mlc FROM admissions a JOIN patients p ON p.patient_id = a.patient_id JOIN rooms r ON r.room_id = a.room_id WHERE 1=1",
        "cols": ["admission_id", "patient_name", "room_number", "room_type", "admit_date", "discharge_date", "status", "is_mlc"],
    },
}


@records_phase5_bp.route("/reports/<module_name>", methods=["GET"])
@require_any_permission("reports.operational.view", "reports.financial.view", "reports.l1_owner.view", "quality.view", "quality.spc_fmea.view", "admin.logs.view", "admin.health.view", "admin.users.manage", "admin.masters.manage", "governance.approval.manage", "billing.view", "insurance.view")
def generate_module_report(module_name):
    spec = REPORT_SPECS.get(module_name)
    if not spec:
        return jsonify({"error": f"Unknown report module '{module_name}'"}), 404

    start_date = (request.args.get("start_date") or "").strip()
    end_date = (request.args.get("end_date") or "").strip()
    fmt = (request.args.get("format") or "json").strip().lower()

    conn = get_connection()
    try:
        sql = spec["sql"]
        params = []
        if start_date:
            sql += f" AND {spec['date_col']} >= ?"
            params.append(start_date)
        if end_date:
            sql += f" AND {spec['date_col']} <= ?"
            params.append(end_date)
        sql += " ORDER BY 1 DESC LIMIT 500"
        rows = [dict(r) for r in conn.execute(sql, tuple(params)).fetchall()]

        # Role PII masking for Hospital Owner or masked SysAdmin
        role = session.get("role", "")
        if role == "Hospital Owner":
            for r in rows:
                for pii_key in ("full_name", "patient_name", "phone", "dob"):
                    if pii_key in r:
                        r[pii_key] = "[L1 Redacted]"

        if fmt == "csv":
            buf = io.StringIO()
            w = csv.DictWriter(buf, fieldnames=spec["cols"], extrasaction="ignore")
            w.writeheader()
            for r in rows:
                w.writerow(r)
            return Response(
                buf.getvalue(),
                mimetype="text/csv",
                headers={"Content-Disposition": f"attachment; filename=hms_report_{module_name}.csv"},
            )

        if fmt == "xlsx":
            import openpyxl
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = module_name[:30]
            ws.append(spec["cols"])
            for r in rows:
                ws.append([r.get(c, "") for c in spec["cols"]])
            bio = io.BytesIO()
            wb.save(bio)
            bio.seek(0)
            return Response(
                bio.getvalue(),
                mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                headers={"Content-Disposition": f"attachment; filename=hms_report_{module_name}.xlsx"},
            )

        prof = get_profile()
        return jsonify({
            "module": module_name,
            "title": spec["title"],
            "hospital_name": prof.get("hospital_name", "Apex Central Hospital"),
            "start_date": start_date,
            "end_date": end_date,
            "columns": spec["cols"],
            "rows": rows,
            "row_count": len(rows),
        }), 200
    finally:
        conn.close()


# ==============================================================================
# 6. IN-APP NOTIFICATIONS & SMS/WHATSAPP GATEWAY ADAPTER (STUBBED)
# ==============================================================================
class MessagingGatewayAdapter:
    """Offline academic stub for external SMS / WhatsApp dispatch — never connects externally."""

    CONNECTED = False

    @classmethod
    def dispatch(cls, channel: str, recipient_phone: str, message: str) -> dict:
        ch = (channel or "SMS").strip()
        if ch not in ("SMS", "WhatsApp"):
            raise ValidationError("channel must be SMS or WhatsApp", field="channel")
        if not recipient_phone or len(recipient_phone.strip()) < 7:
            raise ValidationError("Valid recipient phone number required", field="phone")
        if not message or len(message.strip()) < 3:
            raise ValidationError("Message text required", field="message")
        return {
            "connected": cls.CONNECTED,
            "channel": ch,
            "recipient": recipient_phone.strip(),
            "status": "Stubbed (Not Connected)",
            "disclaimer": f"{ch} Gateway Adapter is NOT CONNECTED in this academic offline build. Preview logged locally only.",
        }


@records_phase5_bp.route("/notifications", methods=["GET"])
@require_permission("dashboard.view")
def get_in_app_notifications():
    today_str = datetime.now().strftime("%Y-%m-%d")
    conn = get_connection()
    try:
        items = []
        # Persisted system notifications
        persisted = conn.execute(
            "SELECT * FROM notifications ORDER BY notification_id DESC LIMIT 20"
        ).fetchall()
        for n in persisted:
            items.append({
                "notification_id": n["notification_id"],
                "category": "System",
                "title": n["title"],
                "message": n["message"],
                "severity": (n["type"] or "INFO").lower(),
                "is_read": bool(n["is_read"]),
                "created_at": n["created_at"],
                "source": "persisted",
            })

        # Dynamic live operational reminders (Appointments today, Lab reports ready, Pending Bills)
        appts_today = conn.execute(
            "SELECT COUNT(*) AS c FROM appointments WHERE appt_date = ? AND status IN ('Scheduled','Confirmed')",
            (today_str,),
        ).fetchone()["c"]
        if appts_today:
            items.append({
                "notification_id": "rem-appt-today",
                "category": "Appointment Reminder",
                "title": f"{appts_today} Scheduled OPD Appointment(s) Today",
                "message": "Front Desk & OPD Desk: check in arriving patients promptly.",
                "severity": "info",
                "is_read": False,
                "created_at": _now(),
                "source": "live",
            })

        released_labs = conn.execute(
            "SELECT COUNT(*) AS c FROM lab_tests WHERE status IN ('Verified','Released')"
        ).fetchone()["c"]
        if released_labs:
            items.append({
                "notification_id": "rem-labs-ready",
                "category": "Report Ready",
                "title": f"{released_labs} Verified/Released Diagnostic Report(s)",
                "message": "Patients and attending doctors can review released lab results.",
                "severity": "info",
                "is_read": False,
                "created_at": _now(),
                "source": "live",
            })

        unpaid = conn.execute("SELECT COUNT(*) AS c FROM bills WHERE payment_status != 'Paid'").fetchone()["c"]
        if unpaid:
            items.append({
                "notification_id": "rem-unpaid-bills",
                "category": "Billing Follow-up",
                "title": f"{unpaid} Pending / Partially Paid Invoice(s)",
                "message": "Cashier Desk: settle open invoices or run day-end closing.",
                "severity": "warning",
                "is_read": False,
                "created_at": _now(),
                "source": "live",
            })

        unread_count = sum(1 for x in items if not x.get("is_read"))
        return jsonify({
            "unread_count": unread_count,
            "gateway_connected": MessagingGatewayAdapter.CONNECTED,
            "gateway_label": "SMS/WhatsApp Gateway: Not Connected (Offline Stub)",
            "items": items,
        }), 200
    finally:
        conn.close()


@records_phase5_bp.route("/notifications/<int:nid>/read", methods=["POST"])
@require_permission("dashboard.view")
def mark_notification_read(nid):
    conn = get_connection()
    try:
        conn.execute("UPDATE notifications SET is_read = 1 WHERE notification_id = ?", (nid,))
        conn.commit()
        return jsonify({"message": "Notification marked read", "notification_id": nid}), 200
    finally:
        conn.close()


@records_phase5_bp.route("/notifications/gateway-preview", methods=["POST"])
@require_any_permission("front_office.patient.register", "front_office.appointment.book", "front_office.visitor.manage", "admin.users.manage", "admin.masters.manage", "admin.backups.manage", "opd_desk.checkin", "opd_desk.token.issue")
def send_gateway_stub_preview():
    data = request.get_json() or {}
    res = MessagingGatewayAdapter.dispatch(
        channel=data.get("channel", "SMS"),
        recipient_phone=data.get("phone", ""),
        message=data.get("message", ""),
    )
    user = session.get("username", "staff")
    conn = get_connection()
    try:
        cur = conn.execute(
            "INSERT INTO notifications (role, title, message, type, is_read, created_at) "
            "VALUES (?, ?, ?, 'INFO', 0, ?)",
            (session.get("role", "All"), f"[{res['channel']} STUB — Not Connected] To {res['recipient']}", data.get("message", "").strip(), _now()),
        )
        nid = cur.lastrowid
        log_audit(conn, "notifications", nid, "INSERT", f"Stubbed {res['channel']} gateway preview to {res['recipient']} (not connected)", user)
        conn.commit()
        res["notification_id"] = nid
        return jsonify(res), 201
    finally:
        conn.close()
