"""
finance_ext_api.py -- REST API Blueprint for Advance Deposits & Insurance/TPA Claims.
"""
from flask import Blueprint, request, jsonify, session
from database.db_manager import get_connection, log_audit
from auth.permissions import require_permission, require_any_permission
from utils.exception_handler import ValidationError
from datetime import datetime

finance_ext_bp = Blueprint("finance_ext", __name__)


# ---------------- ADVANCE DEPOSITS ----------------
@finance_ext_bp.route("/finance/advance-deposits", methods=["GET"])
@require_any_permission("billing.view", "insurance.view")
def list_advance_deposits():
    patient_id = request.args.get("patient_id")
    query = """
        SELECT d.*, p.full_name as patient_name, p.gender, p.blood_group
        FROM advance_deposits d
        JOIN patients p ON d.patient_id = p.patient_id
        WHERE 1=1
    """
    params = []
    if patient_id:
        query += " AND d.patient_id = ?"
        params.append(patient_id)
    query += " ORDER BY d.deposit_id DESC"

    conn = get_connection()
    try:
        rows = conn.execute(query, params).fetchall()
        return jsonify([dict(r) for r in rows]), 200
    finally:
        conn.close()


@finance_ext_bp.route("/finance/advance-deposits", methods=["POST"])
@require_permission("billing.advance.manage")
def collect_advance_deposit():
    data = request.get_json() or {}
    patient_id = data.get("patient_id")
    admission_id = data.get("admission_id")
    amount = float(data.get("amount", 0.0))
    payment_method = data.get("payment_method", "Cash")
    transaction_ref = data.get("transaction_ref", "").strip()
    notes = data.get("notes", "")
    user = session.get("username", "cashier")

    if not patient_id:
        raise ValidationError("Patient is required", field="patient_id")
    if amount <= 0:
        raise ValidationError("Deposit amount must be greater than zero", field="amount")

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO advance_deposits (patient_id, admission_id, amount, payment_method, transaction_ref, received_by, receipt_date, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (patient_id, admission_id, amount, payment_method, transaction_ref, user, now_str, notes))
        deposit_id = cursor.lastrowid
        log_audit(conn, "advance_deposits", deposit_id, "INSERT", f"Collected advance deposit of Rs. {amount:.2f} via {payment_method}", user)
        conn.commit()
        return jsonify({"message": "Advance deposit recorded successfully", "deposit_id": deposit_id, "receipt_no": f"REC-ADV-{deposit_id:04d}"}), 201
    finally:
        conn.close()


# ---------------- INSURANCE & TPA CLAIMS ----------------
@finance_ext_bp.route("/finance/insurance-claims", methods=["GET"])
@require_any_permission("billing.view", "insurance.view")
def list_insurance_claims():
    conn = get_connection()
    try:
        rows = conn.execute("""
            SELECT c.*, p.full_name as patient_name, b.total_amount as bill_total,
                   b.payer_type, b.coverage_id, pc.provider_name AS coverage_provider, pc.card_or_policy_no AS raw_card_no
            FROM insurance_claims c
            JOIN patients p ON c.patient_id = p.patient_id
            LEFT JOIN bills b ON c.bill_id = b.bill_id
            LEFT JOIN patient_coverages pc ON pc.coverage_id = b.coverage_id
            ORDER BY c.claim_id DESC
        """).fetchall()
        from models.billing_ext import mask_card_no
        out = []
        for r in rows:
            d = dict(r)
            raw_c = d.pop("raw_card_no", None)
            d["card_or_policy_masked"] = mask_card_no(raw_c) if raw_c else mask_card_no(d.get("policy_number") or "")
            out.append(d)
        return jsonify(out), 200
    finally:
        conn.close()


@finance_ext_bp.route("/finance/insurance-claims", methods=["POST"])
@require_permission("insurance.claims.manage")
def submit_insurance_claim():
    data = request.get_json() or {}
    patient_id = data.get("patient_id")
    bill_id = data.get("bill_id")
    tpa_name = data.get("tpa_name", "").strip()
    policy_number = data.get("policy_number", "").strip()
    claim_amount = float(data.get("claim_amount", 0.0))
    pre_auth_number = data.get("pre_auth_number", "").strip()
    notes = data.get("notes", "")
    user = session.get("username", "tpa_desk")

    if not patient_id:
        raise ValidationError("Patient selection is required", field="patient_id")
    if not tpa_name or not policy_number:
        raise ValidationError("TPA company name and Policy Number are required", field="tpa_name")
    if claim_amount <= 0:
        raise ValidationError("Claim amount must be greater than zero", field="claim_amount")

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO insurance_claims (patient_id, bill_id, tpa_name, policy_number, claim_amount, approved_amount, pre_auth_status, pre_auth_number, claim_status, submission_date, notes)
            VALUES (?, ?, ?, ?, ?, 0.0, 'Approved' if pre_auth_number else 'Pending', ?, 'Submitted', ?, ?)
        """, (patient_id, bill_id, tpa_name, policy_number, claim_amount, pre_auth_number, now_str, notes))
        claim_id = cursor.lastrowid
        log_audit(conn, "insurance_claims", claim_id, "INSERT", f"Submitted TPA claim Rs. {claim_amount:.2f} to {tpa_name}", user)
        conn.commit()
        return jsonify({"message": "Insurance claim submitted", "claim_id": claim_id}), 201
    finally:
        conn.close()


@finance_ext_bp.route("/finance/insurance-claims/<int:claim_id>/settle", methods=["PUT"])
@require_permission("insurance.claims.manage")
def settle_claim(claim_id):
    data = request.get_json() or {}
    approved_amount = float(data.get("approved_amount", 0.0))
    claim_status = data.get("claim_status", "Settled")
    notes = data.get("notes", "")
    user = session.get("username", "tpa_desk")

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE insurance_claims 
            SET approved_amount = ?, claim_status = ?, settled_date = ?, notes = ?
            WHERE claim_id = ?
        """, (approved_amount, claim_status, now_str, notes, claim_id))
        if cursor.rowcount == 0:
            return jsonify({"error": "Claim not found"}), 404
        if claim_status == "Settled":
            cl = conn.execute("SELECT bill_id FROM insurance_claims WHERE claim_id = ?", (claim_id,)).fetchone()
            if cl and cl["bill_id"]:
                brow = conn.execute("SELECT bill_id, patient_share FROM bills WHERE bill_id = ?", (cl["bill_id"],)).fetchone()
                if brow:
                    paid_pat = float(conn.execute(
                        "SELECT COALESCE(SUM(amount), 0) FROM payments WHERE bill_id = ? AND status IN ('Paid', 'Partial')",
                        (brow["bill_id"],),
                    ).fetchone()[0] or 0)
                    if paid_pat >= float(brow["patient_share"] or 0) - 0.01:
                        conn.execute("UPDATE bills SET payment_status = 'Paid' WHERE bill_id = ?", (brow["bill_id"],))
        log_audit(conn, "insurance_claims", claim_id, "UPDATE", f"Settled claim {claim_id}: Approved Rs. {approved_amount:.2f} ({claim_status})", user)
        conn.commit()
        return jsonify({"message": "Claim status updated successfully"}), 200
    finally:
        conn.close()


# ---------------- PATIENT COVERAGES (PM-JAY / INSURANCE) ----------------
@finance_ext_bp.route("/coverages", methods=["GET"])
@require_any_permission("billing.coverage.verify", "billing.coverage.manage")
def list_all_coverages_route():
    from models.billing_ext import list_all_coverages
    exp_d = request.args.get("expiring_days")
    res = list_all_coverages(
        status=request.args.get("status") or None,
        coverage_type=request.args.get("type") or request.args.get("coverage_type") or None,
        provider=request.args.get("provider") or None,
        q=request.args.get("q") or None,
        expiring_days=int(exp_d) if exp_d else None,
    )
    return jsonify(res), 200


@finance_ext_bp.route("/patients/<int:patient_id>/coverages", methods=["GET"])
@require_any_permission("front_office.patient.view", "billing.view", "insurance.view", "billing.coverage.manage")
def get_patient_coverages(patient_id):
    from models.billing_ext import list_patient_coverages
    return jsonify(list_patient_coverages(patient_id, mask=True)), 200


@finance_ext_bp.route("/patients/<int:patient_id>/coverages", methods=["POST"])
@require_permission("billing.coverage.manage")
def add_patient_coverage(patient_id):
    from models.billing_ext import create_coverage
    data = request.get_json() or {}
    row = create_coverage(patient_id, data, created_by=session.get("username", "staff"))
    return jsonify(row), 201


@finance_ext_bp.route("/coverages/<int:coverage_id>", methods=["PUT"])
@require_permission("billing.coverage.manage")
def edit_patient_coverage(coverage_id):
    from models.billing_ext import update_coverage
    data = request.get_json() or {}
    row = update_coverage(coverage_id, data, actor=session.get("username", "staff"))
    return jsonify(row), 200


@finance_ext_bp.route("/coverages/<int:coverage_id>/verify", methods=["POST"])
@require_permission("billing.coverage.verify")
def verify_patient_coverage(coverage_id):
    from models.billing_ext import verify_coverage_simulated
    row = verify_coverage_simulated(coverage_id, verified_by=session.get("username", "tpa_desk"))
    return jsonify(row), 200



@finance_ext_bp.route("/finance/insurance-claims/<int:claim_id>/checklist", methods=["PUT"])
@require_permission("insurance.claims.manage")
def update_claim_checklist_route(claim_id):
    from models.billing_ext import update_claim_checklist
    data = request.get_json(silent=True) or {}
    actor = session.get("username", "tpa_desk")
    return jsonify(update_claim_checklist(claim_id, data.get("checklist") or data, actor)), 200


@finance_ext_bp.route("/finance/insurance-claims/<int:claim_id>/transition", methods=["PUT"])
@require_permission("insurance.claims.manage")
def transition_claim_status_route(claim_id):
    from models.billing_ext import transition_claim_status
    data = request.get_json(silent=True) or {}
    actor = session.get("username", "tpa_desk")
    return jsonify(transition_claim_status(claim_id, data.get("claim_status"), data, actor)), 200


@finance_ext_bp.route("/finance/insurance-claims/<int:claim_id>/record-settlement", methods=["PUT"])
@require_permission("insurance.claims.manage")
def record_claim_settlement_route(claim_id):
    from models.billing_ext import record_claim_settlement
    data = request.get_json(silent=True) or {}
    actor = session.get("username", "tpa_desk")
    return jsonify(record_claim_settlement(claim_id, data, actor)), 200


@finance_ext_bp.route("/finance/insurance-claims/<int:claim_id>/history", methods=["GET"])
@require_any_permission("billing.view", "insurance.view")
def get_claim_history_route(claim_id):
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM claim_status_history WHERE claim_id = ? ORDER BY history_id ASC",
            (int(claim_id),),
        ).fetchall()
        return jsonify({"history": [dict(r) for r in rows]}), 200
    finally:
        conn.close()


@finance_ext_bp.route("/finance/insurance-receivables", methods=["GET"])
@require_any_permission("billing.view", "insurance.view", "reports.financial.view")
def get_insurance_receivables_route():
    from models.billing_ext import get_insurer_receivables_report
    return jsonify(get_insurer_receivables_report()), 200


@finance_ext_bp.route("/finance/insurance-receivables/export", methods=["GET"])
@require_any_permission("billing.view", "insurance.view", "reports.financial.view")
def export_insurance_receivables_route():
    import csv, io
    from flask import Response
    from models.billing_ext import get_insurer_receivables_report
    rep = get_insurer_receivables_report()
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["Insurer / TPA", "Outstanding (INR)"])
    for row in rep["by_insurer"]:
        w.writerow([row["insurer"], row["outstanding"]])
    w.writerow([])
    w.writerow(["Ageing Bucket", "Amount (INR)"])
    for b, amt in rep["ageing_buckets"].items():
        w.writerow([b, amt])
    return Response(buf.getvalue(), mimetype="text/csv", headers={"Content-Disposition": "attachment; filename=insurer_receivables.csv"})
