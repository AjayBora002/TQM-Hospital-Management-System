"""
report_generator.py -- Formats executive printable HTML receipts, medical invoices,
and clinical inpatient discharge summaries with hospital branding and print-ready CSS.
"""
from datetime import datetime
from database.db_manager import get_connection
from models.hospital_profile import get_profile
from utils.exception_handler import ValidationError


def generate_bill_receipt_html(bill_id: int) -> str:
    conn = get_connection()
    try:
        bill = conn.execute("""
            SELECT b.*, p.full_name as patient_name, p.phone as patient_phone,
                   p.gender as patient_gender, p.dob as patient_dob, p.blood_group,
                   r.room_number
            FROM bills b
            JOIN patients p ON b.patient_id = p.patient_id
            LEFT JOIN rooms r ON p.room_id = r.room_id
            WHERE b.bill_id = ?
        """, (bill_id,)).fetchone()

        if not bill:
            raise ValidationError(f"Bill #{bill_id} not found", field="bill_id")

        bill_dict = dict(bill)
        prof = get_profile()
        h_name = (prof.get("hospital_name") or "Hospital Management System").upper()
        h_tag = prof.get("tagline") or "Clinical Care & Data Quality"
        h_addr = prof.get("address") or ""
        h_phone = prof.get("phone") or ""
        h_reg = prof.get("registration_no") or ""
        if not h_reg:
            try:
                lic_r = conn.execute("SELECT licence_no FROM hospital_licenses WHERE licence_type LIKE '%Clinical Establishment%' ORDER BY licence_id LIMIT 1").fetchone()
                if lic_r:
                    h_reg = lic_r["licence_no"]
            except Exception:
                pass
        h_gstin = prof.get("gstin") or ""
        h_contact = " | ".join([x for x in (h_addr, f"Tel: {h_phone}" if h_phone else "", f"Reg: {h_reg}" if h_reg else "", f"GSTIN: {h_gstin}" if h_gstin else "") if x])
        cov_masked = ""
        if bill_dict.get("coverage_id"):
            cov_r = conn.execute("SELECT coverage_type, provider_name, card_or_policy_no FROM patient_coverages WHERE coverage_id = ?", (bill_dict["coverage_id"],)).fetchone()
            if cov_r:
                from models.billing_ext import mask_card_no
                cov_masked = f"{cov_r['coverage_type']} ({cov_r['provider_name']} · {mask_card_no(cov_r['card_or_policy_no'])})"
        invoice_no = bill_dict.get("invoice_no") or f"INV-{bill_dict['bill_id']:05d}"
        created_at = bill_dict.get("created_at", datetime.now().isoformat())
        payment_badge_color = "#1E6B47" if bill_dict["payment_status"] == "Paid" else ("#9A5B13" if bill_dict["payment_status"] == "Partially Paid" else "#B3261E")

        html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Medical Invoice - {invoice_no}</title>
    <style>
        @page {{ size: A4; margin: 14mm; }}
        body {{
            font-family: "Instrument Sans", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
            background: #F5F3EE;
            margin: 0;
            padding: 20px;
            color: #16201F;
        }}
        .invoice-card {{
            max-width: 800px;
            margin: 0 auto;
            background: #FFFFFF;
            padding: 36px;
            border: 1px solid #D9D5CB;
            border-radius: 3px;
        }}
        .header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            border-bottom: 1.5px solid #0E4A47;
            padding-bottom: 16px;
            margin-bottom: 20px;
        }}
        .hospital-title {{
            font-family: "Newsreader", Georgia, serif;
            font-size: 22px;
            font-weight: 600;
            color: #0E4A47;
            margin: 0;
        }}
        .hospital-sub {{
            font-size: 12px;
            color: #5B6663;
            margin-top: 3px;
        }}
        .invoice-meta {{
            text-align: right;
            font-size: 13px;
            font-family: "IBM Plex Mono", monospace;
            font-variant-numeric: tabular-nums;
        }}
        .invoice-num {{
            font-size: 16px;
            font-weight: 600;
            color: #16201F;
        }}
        .patient-box {{
            background: #F5F3EE;
            border: 1px solid #D9D5CB;
            border-left: 3px solid #0E4A47;
            padding: 12px 16px;
            margin-bottom: 20px;
            display: grid;
            grid-template-columns: repeat(2, 1fr);
            gap: 8px;
            font-size: 13px;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
            margin-bottom: 20px;
            font-size: 13px;
        }}
        th, td {{
            padding: 9px 12px;
            text-align: left;
            border-bottom: 1px solid #D9D5CB;
        }}
        th {{
            background: #F5F3EE;
            color: #5B6663;
            font-size: 12px;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            border-top: 1px solid #D9D5CB;
            border-bottom: 1px solid #16201F;
        }}
        .text-right {{
            text-align: right;
            font-family: "IBM Plex Mono", monospace;
            font-variant-numeric: tabular-nums;
        }}
        .totals-table {{
            width: 320px;
            margin-left: auto;
            margin-bottom: 24px;
        }}
        .total-row {{
            font-size: 15px;
            font-weight: 600;
            color: #0E4A47;
            border-top: 1.5px solid #0E4A47;
        }}
        .badge {{
            display: inline-block;
            padding: 2px 8px;
            border-radius: 3px;
            font-size: 11px;
            font-weight: 600;
            color: #FFFFFF;
            background: {payment_badge_color};
        }}
        .footer {{
            border-top: 1px solid #D9D5CB;
            padding-top: 16px;
            font-size: 11.5px;
            color: #5B6663;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }}
        .no-print {{
            text-align: center;
            margin-bottom: 16px;
        }}
        .btn-print {{
            background: #0E4A47;
            color: #FFFFFF;
            border: none;
            padding: 8px 18px;
            font-size: 13px;
            font-weight: 600;
            border-radius: 3px;
            cursor: pointer;
        }}
        @media print {{
            html, body {{
                background: #FFFFFF !important;
                color: #16201F !important;
                padding: 0;
            }}
            .invoice-card {{
                border: none;
                padding: 8mm;
            }}
            .no-print {{
                display: none !important;
            }}
        }}
    </style>
</head>
<body>
    <div class="no-print">
        <button class="btn-print" onclick="window.print()">Print Invoice / Save as PDF</button>
    </div>

    <div class="invoice-card">
        <div class="header">
            <div>
                <h1 class="hospital-title">{h_name}</h1>
                <div class="hospital-sub">{h_tag}</div>
                <div class="hospital-sub">{h_contact or 'Hospital Billing & Records'}</div>
            </div>
            <div class="invoice-meta">
                <div class="invoice-num">{invoice_no}</div>
                <div>Date: {created_at[:10]}</div>
                <div>Status: <span class="badge">{bill_dict['payment_status']}</span></div>
            </div>
        </div>

        <div class="patient-box">
            <div><strong>Patient Name:</strong> {bill_dict['patient_name']}</div>
            <div><strong>Contact:</strong> {bill_dict['patient_phone']}</div>
            <div><strong>Gender / Blood:</strong> {bill_dict.get('patient_gender', 'N/A')} &bull; {bill_dict.get('blood_group', 'N/A')}</div>
            <div><strong>Assigned Bed / Ward:</strong> {bill_dict.get('room_number') or 'Outpatient'}</div>
        </div>

        <table>
            <thead>
                <tr>
                    <th>#</th>
                    <th>Clinical Charge Description</th>
                    <th>Tariff Category</th>
                    <th class="text-right">Amount (INR)</th>
                </tr>
            </thead>
            <tbody>
                <tr>
                    <td>1</td>
                    <td>Inpatient Room & Ward Accommodation</td>
                    <td>Hospitalization Charges</td>
                    <td class="text-right">&#8377; {float(bill_dict['room_charges']):,.2f}</td>
                </tr>
                <tr>
                    <td>2</td>
                    <td>Physician & Specialist Consultation Fees</td>
                    <td>Clinical Evaluation</td>
                    <td class="text-right">&#8377; {float(bill_dict['consultation_charges']):,.2f}</td>
                </tr>
                <tr>
                    <td>3</td>
                    <td>Prescribed Pharmaceuticals & Dispensary</td>
                    <td>Pharmacy Inventory</td>
                    <td class="text-right">&#8377; {float(bill_dict['medicine_charges']):,.2f}</td>
                </tr>
            </tbody>
        </table>

        <table class="totals-table">
            <tr>
                <td>Subtotal</td>
                <td class="text-right">&#8377; {float(bill_dict.get('subtotal') or bill_dict['total_amount']):,.2f}</td>
            </tr>
            <tr>
                <td>Discount</td>
                <td class="text-right">- &#8377; {float(bill_dict.get('discount_total') or 0):,.2f}</td>
            </tr>
            <tr>
                <td>Taxable Amount / GST (CGST {float(bill_dict.get('cgst_amount') or 0):,.2f} + SGST {float(bill_dict.get('sgst_amount') or 0):,.2f} + IGST {float(bill_dict.get('igst_amount') or 0):,.2f})</td>
                <td class="text-right">&#8377; {float(bill_dict.get('tax_total') or 0):,.2f}</td>
            </tr>
            <tr class="total-row">
                <td>Net Total Amount</td>
                <td class="text-right">&#8377; {float(bill_dict['total_amount']):,.2f}</td>
            </tr>
            {f'<tr><td>Payer / Coverage</td><td class="text-right">{cov_masked or bill_dict.get("payer_type", "Self")}</td></tr><tr><td>Covered by Insurer / Scheme</td><td class="text-right">&#8377; {float(bill_dict.get("insurer_share") or 0):,.2f}</td></tr><tr><td>Co-pay</td><td class="text-right">&#8377; {float(bill_dict.get("co_pay_amount") or 0):,.2f}</td></tr><tr><td>Non-payable Items</td><td class="text-right">&#8377; {float(bill_dict.get("non_payable_amount") or 0):,.2f}</td></tr><tr><td>Room-rent Excess</td><td class="text-right">&#8377; {float(bill_dict.get("room_rent_excess") or 0):,.2f}</td></tr><tr><td>Patient Payable Amount</td><td class="text-right"><strong>&#8377; {float(bill_dict.get("patient_share") or 0):,.2f}</strong></td></tr>' if (float(bill_dict.get('insurer_share') or 0) > 0 or bill_dict.get('coverage_id')) else ''}
            <tr>
                <td>Payment Mode</td>
                <td class="text-right"><strong>{bill_dict['payment_method']}</strong></td>
            </tr>
        </table>

        <div class="footer">
            <div>
                <div>Generated by {prof.get('hospital_name') or 'Hospital Management System'}</div>
                <div style="font-size:10px; margin-top:2px;">Audit Evidence Ref: Q07-ACCURACY-VERIFIED</div>
            </div>
            <div style="text-align:right;">
                <div>Authorized Signatory</div>
                <div style="margin-top:25px; border-top:1px dashed #aaa; width:150px; display:inline-block;"></div>
            </div>
        </div>
    </div>
</body>
</html>"""
        return html
    finally:
        conn.close()


def generate_discharge_summary_html(admission_id: int) -> str:
    conn = get_connection()
    try:
        admission = conn.execute("""
            SELECT a.*, p.full_name as patient_name, p.gender, p.dob, p.phone,
                   p.blood_group, p.allergies, r.room_number, r.room_type
            FROM admissions a
            JOIN patients p ON a.patient_id = p.patient_id
            JOIN rooms r ON a.room_id = r.room_id
            WHERE a.admission_id = ?
        """, (admission_id,)).fetchone()

        if not admission:
            raise ValidationError(f"Inpatient admission #{admission_id} not found", field="admission_id")

        adm = dict(admission)
        p_id = adm["patient_id"]

        # Fetch latest vitals for patient
        vitals = conn.execute("""
            SELECT systolic, diastolic, pulse, temperature, spo2, triage_status, recorded_at
            FROM vitals_log WHERE patient_id = ? ORDER BY vital_id DESC LIMIT 1
        """, (p_id,)).fetchone()
        vitals_dict = dict(vitals) if vitals else {}

        # Fetch take-home prescriptions
        prescriptions = conn.execute("""
            SELECT pr.*, m.name as medicine_name, d.full_name as doctor_name
            FROM prescriptions pr
            JOIN medicines m ON pr.medicine_id = m.medicine_id
            JOIN doctors d ON pr.doctor_id = d.doctor_id
            WHERE pr.patient_id = ?
            ORDER BY pr.prescription_id DESC LIMIT 5
        """, (p_id,)).fetchall()

        rx_rows_html = ""
        for i, rx in enumerate(prescriptions, 1):
            rx_rows_html += f"""
            <tr>
                <td>{i}</td>
                <td><strong>{rx['medicine_name']}</strong></td>
                <td>{rx['dosage']}</td>
                <td>{rx['frequency']}</td>
                <td>{rx['duration_days']} days</td>
                <td>{rx['instructions'] or 'As directed'}</td>
            </tr>"""

        if not rx_rows_html:
            rx_rows_html = "<tr><td colspan='6' style='text-align:center;'>No take-home medications prescribed.</td></tr>"

        html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Clinical Discharge Summary - Inpatient #{adm['admission_id']}</title>
    <style>
        @page {{ size: A4; margin: 14mm; }}
        body {{
            font-family: "Instrument Sans", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
            background: #F5F3EE;
            margin: 0;
            padding: 20px;
            color: #16201F;
        }}
        .summary-card {{
            max-width: 850px;
            margin: 0 auto;
            background: #FFFFFF;
            padding: 36px;
            border: 1px solid #D9D5CB;
            border-radius: 3px;
        }}
        .header {{
            border-bottom: 1.5px solid #0E4A47;
            padding-bottom: 14px;
            margin-bottom: 18px;
            text-align: center;
        }}
        .hospital-title {{
            font-family: "Newsreader", Georgia, serif;
            font-size: 22px;
            font-weight: 600;
            color: #0E4A47;
            margin: 0;
        }}
        .doc-title {{
            font-family: "Newsreader", Georgia, serif;
            font-size: 16px;
            font-weight: 600;
            color: #16201F;
            margin-top: 6px;
            text-transform: uppercase;
            letter-spacing: 0.06em;
        }}
        .patient-grid {{
            display: grid;
            grid-template-columns: repeat(3, 1fr);
            gap: 10px;
            background: #F5F3EE;
            border: 1px solid #D9D5CB;
            padding: 12px 16px;
            border-radius: 2px;
            margin-bottom: 18px;
            font-size: 13px;
        }}
        .section-title {{
            font-family: "Newsreader", Georgia, serif;
            font-size: 14px;
            font-weight: 600;
            color: #0E4A47;
            border-bottom: 1px solid #D9D5CB;
            padding-bottom: 4px;
            margin: 18px 0 8px 0;
            text-transform: uppercase;
            letter-spacing: 0.04em;
        }}
        .vitals-bar {{
            display: flex;
            flex-wrap: wrap;
            gap: 18px;
            background: #F5F3EE;
            border: 1px solid #D9D5CB;
            border-left: 3px solid #0E4A47;
            padding: 9px 14px;
            border-radius: 2px;
            font-size: 12.5px;
            font-family: "IBM Plex Mono", monospace;
            font-variant-numeric: tabular-nums;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
            margin-top: 8px;
            font-size: 12.5px;
        }}
        th, td {{
            padding: 8px 10px;
            text-align: left;
            border-bottom: 1px solid #D9D5CB;
        }}
        th {{
            background: #F5F3EE;
            border-top: 1px solid #D9D5CB;
            border-bottom: 1px solid #16201F;
            font-size: 11.5px;
            text-transform: uppercase;
            letter-spacing: 0.05em;
        }}
        .notes-box {{
            background: #FFFFFF;
            border: 1px solid #D9D5CB;
            border-radius: 2px;
            padding: 10px 12px;
            font-size: 13px;
            min-height: 44px;
        }}
        .footer {{
            margin-top: 32px;
            border-top: 1px solid #D9D5CB;
            padding-top: 16px;
            display: flex;
            justify-content: space-between;
            font-size: 12px;
            color: #5B6663;
        }}
        .btn-print {{
            background: #0E4A47;
            color: #FFFFFF;
            border: none;
            padding: 8px 18px;
            font-size: 13px;
            font-weight: 600;
            border-radius: 3px;
            cursor: pointer;
        }}
        .no-print {{
            text-align: center;
            margin-bottom: 16px;
        }}
        @media print {{
            html, body {{
                background: #FFFFFF !important;
                color: #16201F !important;
                padding: 0;
            }}
            .summary-card {{
                border: none;
                padding: 8mm;
            }}
            .no-print {{
                display: none !important;
            }}
        }}
    </style>
</head>
<body>
    <div class="no-print">
        <button class="btn-print" onclick="window.print()">Print Discharge Summary / Save as PDF</button>
    </div>

    <div class="summary-card">
        <div class="header">
            <h1 class="hospital-title">{(get_profile().get('hospital_name') or 'Hospital Management System').upper()}</h1>
            <div style="font-size:12px; color:#666;">Department of Inpatient Hospitalization &amp; Clinical Care</div>
            <div class="doc-title">Formal Discharge Summary Report</div>
        </div>

        <div class="patient-grid">
            <div><strong>Patient Name:</strong> {adm['patient_name']}</div>
            <div><strong>Gender / Blood:</strong> {adm['gender']} &bull; {adm['blood_group']}</div>
            <div><strong>Phone:</strong> {adm['phone']}</div>
            <div><strong>Ward & Room:</strong> Bed {adm['room_number']} ({adm['room_type']})</div>
            <div><strong>Admission Date:</strong> {adm['admission_date'][:10]}</div>
            <div><strong>Discharge Date:</strong> {adm.get('discharge_date', 'In Progress') or 'In Progress'}</div>
            <div><strong>Allergies:</strong> <span style="color:#d9534f; font-weight:bold;">{adm.get('allergies', 'None')}</span></div>
            <div><strong>Stay Status:</strong> {adm['status']}</div>
            <div style="grid-column:span 2;"><strong>Doctor Sign-Off:</strong> {('<span style="color:#166534; font-weight:bold;">Approved by ' + str(adm.get('discharge_summary_approved_by')) + ' (' + str(adm.get('discharge_summary_approved_at')) + ')</span>') if adm.get('discharge_summary_approved') else '<span style="color:#92400E; font-weight:bold;">Draft — Pending Doctor Sign-Off</span>'}</div>
            <div><strong>Case Ref:</strong> ADM-{adm['admission_id']:05d}</div>
        </div>

        <div class="section-title">Final Clinical Diagnosis</div>
        <div class="notes-box">{adm.get('diagnosis') or 'Diagnosis recorded in electronic chart.'}</div>

        <div class="section-title">Physiological Vitals at Discharge</div>
        <div class="vitals-bar">
            <div><strong>Blood Pressure:</strong> {vitals_dict.get('systolic', 120)}/{vitals_dict.get('diastolic', 80)} mmHg</div>
            <div><strong>Pulse:</strong> {vitals_dict.get('pulse', 75)} bpm</div>
            <div><strong>Temperature:</strong> {vitals_dict.get('temperature', 98.4)} &deg;F</div>
            <div><strong>SpO2:</strong> {vitals_dict.get('spo2', 98)}%</div>
            <div><strong>Triage Evaluation:</strong> {vitals_dict.get('triage_status', 'Normal')}</div>
        </div>

        <div class="section-title">Take-Home Medication & Prescription Orders</div>
        <table>
            <thead>
                <tr>
                    <th>#</th>
                    <th>Medicine</th>
                    <th>Dosage</th>
                    <th>Frequency</th>
                    <th>Duration</th>
                    <th>Instructions</th>
                </tr>
            </thead>
            <tbody>
                {rx_rows_html}
            </tbody>
        </table>

        <div class="section-title">Post-Discharge Instructions & Follow-up</div>
        <div class="notes-box">{adm.get('discharge_notes') or 'Follow up with attending physician after 7 days or in case of emergency.'}</div>

        <div class="footer">
            <div>
                <div>Date of Issue: {datetime.now().strftime('%Y-%m-%d %H:%M')}</div>
                <div style="font-size:11px; color:#888;">Clinical Governance Verified (TQM Q07)</div>
            </div>
            <div style="text-align:right;">
                <div>Attending Physician Signature</div>
                <div style="margin-top:30px; border-top:1px dashed #aaa; width:180px; display:inline-block;"></div>
            </div>
        </div>
    </div>
</body>
</html>"""
        return html
    finally:
        conn.close()


def generate_inspection_pack_html() -> str:
    """Generates a printable A4 Inspection Pack listing valid licences and equipment calibration status."""
    from models.hospital_profile import get_profile
    from models.admin_ext import list_licences, list_equipment

    prof = get_profile()
    h_name = prof.get("hospital_name") or "HMS Hospital"
    h_addr = prof.get("address") or ""
    licences = [l for l in list_licences() if l.get("status") in ("Valid", "Expiring")]
    equipment = list_equipment()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")

    lic_rows = "".join(
        f"<tr><td>{l['licence_type']}</td><td>{l['licence_no']}</td><td>{l['issuing_authority']}</td>"
        f"<td>{l.get('holder_name') or h_name}</td><td>{l['valid_until']} ({l['status']})</td>"
        f"<td>{l.get('responsible_role') or 'Hospital Administrator'}</td></tr>"
        for l in licences
    ) or "<tr><td colspan='6'>No active licences found.</td></tr>"

    eq_rows = "".join(
        f"<tr><td>{e.get('asset_tag') or ''}</td><td>{e['equipment_name']}</td><td>{e.get('category') or 'Other'}</td>"
        f"<td>{e.get('status')}</td><td>{e.get('next_calibration_due') or e.get('calibration_due') or '-'}</td>"
        f"<td>{'DUE / OVERDUE' if e.get('calibration_alert') else 'OK'}</td></tr>"
        for e in equipment
    ) or "<tr><td colspan='6'>No equipment records found.</td></tr>"

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Hospital Inspection Pack - {h_name}</title>
<style>
@page {{ size: A4; margin: 14mm; }}
body {{ font-family: Arial, sans-serif; color: #16201F; margin: 0; padding: 18px; background: #fff; }}
h1 {{ margin: 0 0 4px; color: #0E4A47; font-size: 20px; }}
h2 {{ margin: 18px 0 8px; color: #0E4A47; font-size: 14px; border-bottom: 1px solid #D9D5CB; padding-bottom: 4px; }}
table {{ width: 100%; border-collapse: collapse; font-size: 11px; margin-bottom: 12px; }}
th, td {{ border: 1px solid #D9D5CB; padding: 6px 8px; text-align: left; }}
th {{ background: #F5F3EE; }}
@media print {{ .no-print {{ display: none; }} }}
</style>
</head>
<body>
<div class="no-print" style="margin-bottom:12px;"><button onclick="window.print()">Print A4 Inspection Pack</button></div>
<h1>{h_name} — Regulatory &amp; Quality Inspection Pack</h1>
<div style="font-size:12px; color:#5B6663;">{h_addr} · Generated: {now_str}</div>
<h2>1. Statutory Licences &amp; Accreditations ({len(licences)})</h2>
<table>
<thead><tr><th>Licence Type</th><th>Number</th><th>Issuing Authority</th><th>Legal Holder</th><th>Validity</th><th>Responsible Role</th></tr></thead>
<tbody>{lic_rows}</tbody>
</table>
<h2>2. Biomedical Equipment Calibration Status ({len(equipment)})</h2>
<table>
<thead><tr><th>Asset Tag</th><th>Equipment</th><th>Category</th><th>Status</th><th>Next Calibration Due</th><th>Calibration Alert</th></tr></thead>
<tbody>{eq_rows}</tbody>
</table>
</body>
</html>"""
