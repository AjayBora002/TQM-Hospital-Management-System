"""
bills.py -- Patient billing and invoice REST API endpoints with server-side RBAC.
"""
from flask import Blueprint, request, jsonify, Response, session
import models.bill as bill_model
from auth.permissions import require_permission, require_any_permission
from .helpers import rows_to_list

bills_bp = Blueprint("bills", __name__)


@bills_bp.route("/bills", methods=["GET"])
@require_any_permission("billing.view", "patient_portal.self.pay")
def get_bills():
    bills_list = rows_to_list(bill_model.list_all())
    user_role = session.get("role", "")
    if user_role == "Patient":
        from api.patient_portal_api import _resolve_current_patient_id
        pid = _resolve_current_patient_id()
        bills_list = [b for b in bills_list if b.get("patient_id") == pid]
    # Field-level security: Cashiers and front desk cannot access clinical data
    if user_role in ("Cashier", "Receptionist"):
        for b in bills_list:
            b.pop("diagnosis", None)
            b.pop("allergies", None)
            b.pop("clinical_notes", None)
    return jsonify(bills_list)


@bills_bp.route("/bills", methods=["POST"])
@require_permission("billing.invoice.create")
def create_bill():
    data = request.json or {}
    new_id, total = bill_model.add(
        patient_id=int(data.get("patient_id")),
        room_charges=float(data.get("room_charges", 0)),
        consultation_charges=float(data.get("consultation_charges", 0)),
        medicine_charges=float(data.get("medicine_charges", 0)),
        payment_method=data.get("payment_method", "Cash"),
        payment_status=data.get("payment_status", "Paid"),
        tariff_items=data.get("tariff_ids"),
        package_id=data.get("package_id"),
        coverage_id=data.get("coverage_id"),
        pre_auth_number=data.get("pre_auth_number", ""),
        approved_preauth=data.get("approved_preauth"),
        override_reason=data.get("override_reason", ""),
        is_ipd=bool(data.get("is_ipd", False)),
        is_interstate=bool(data.get("is_interstate", False)),
        line_items=data.get("line_items"),
        performed_by=session.get("username", "cashier"),
        actor_role=session.get("role", "Cashier"),
    )
    return jsonify({"bill_id": new_id, "total": total, "status": "created"}), 201


@bills_bp.route("/bills/accrue-ipd", methods=["POST"])
@require_any_permission("billing.invoice.create", "billing.payment.take", "billing.tariff.manage")
def accrue_ipd_bed_charges():
    """Accrues daily IPD bed charges from active admissions using room rate_per_day."""
    from datetime import datetime
    from database.db_manager import get_connection, log_audit
    data = request.get_json() or {}
    target_pid = data.get("patient_id")
    user = session.get("username", "cashier")
    today_dt = datetime.now().date()
    conn = get_connection()
    try:
        sql = """
            SELECT a.admission_id, a.patient_id, a.admission_date, r.room_number, r.rate_per_day
            FROM admissions a
            JOIN rooms r ON r.room_id = a.room_id
            WHERE a.status = 'Admitted'
        """
        params = []
        if target_pid:
            sql += " AND a.patient_id = ?"
            params.append(int(target_pid))
        stays = conn.execute(sql, tuple(params)).fetchall()
        accrued = []
        for s in stays:
            try:
                adm_dt = datetime.strptime(str(s["admission_date"])[:10], "%Y-%m-%d").date()
            except ValueError:
                adm_dt = today_dt
            days = max(1, (today_dt - adm_dt).days + 1)
            room_amt = round(days * float(s["rate_per_day"] or 1500.0), 2)
            bid, tot = bill_model.add(
                patient_id=s["patient_id"],
                room_charges=room_amt,
                consultation_charges=0.0,
                medicine_charges=0.0,
                payment_method="Card",
                payment_status="Pending",
                performed_by=user,
            )
            log_audit(conn, "bills", bid, "INSERT", f"IPD daily bed accrual ({days}d @ {s['rate_per_day']}/d = {room_amt}) for admission #{s['admission_id']}", user)
            accrued.append({"bill_id": bid, "patient_id": s["patient_id"], "days": days, "room_charges": room_amt})
        conn.commit()
        return jsonify({"message": f"Accrued IPD bed charges for {len(accrued)} active stay(s)", "accrued": accrued}), 201
    finally:
        conn.close()


@bills_bp.route("/bills/<int:bill_id>/discount-request", methods=["POST"])
@require_any_permission("billing.invoice.create", "billing.payment.take", "billing.refund.request")
def request_bill_discount(bill_id):
    from database.db_manager import get_connection
    from api.governance_sod_api import queue_pending_approval
    data = request.get_json() or {}
    reason = (data.get("reason") or "").strip()
    try:
        disc = float(data.get("discount_amount", 0))
    except (TypeError, ValueError):
        return jsonify({"error": "Numeric discount_amount is required"}), 400
    if not reason or len(reason) < 3:
        return jsonify({"error": "Discount reason (>= 3 chars) is required"}), 400
    if disc <= 0:
        return jsonify({"error": "Discount amount must be > 0"}), 400

    conn = get_connection()
    try:
        brow = conn.execute("SELECT bill_id, total_amount FROM bills WHERE bill_id = ?", (bill_id,)).fetchone()
        if not brow:
            return jsonify({"error": "Bill not found"}), 404
        if disc > float(brow["total_amount"]):
            return jsonify({"error": "Discount cannot exceed bill total"}), 400
        aid = queue_pending_approval(
            conn, "BILL_DISCOUNT", "bills", bill_id,
            {"discount_amount": disc, "reason": reason},
            session.get("username", "cashier"), session.get("role", "Cashier"),
        )
        conn.commit()
        return jsonify({"pending_approval": True, "approval_id": aid, "message": "Discount queued for second-role approval"}), 202
    finally:
        conn.close()


@bills_bp.route("/bills/<int:bill_id>/refund-request", methods=["POST"])
@require_any_permission("billing.refund.request", "billing.refund.approve")
def request_bill_refund(bill_id):
    from database.db_manager import get_connection
    from api.governance_sod_api import queue_pending_approval
    data = request.get_json() or {}
    reason = (data.get("reason") or "").strip()
    if not reason or len(reason) < 3:
        return jsonify({"error": "Refund reason (>= 3 chars) is required"}), 400

    conn = get_connection()
    try:
        brow = conn.execute("SELECT bill_id, payment_status FROM bills WHERE bill_id = ?", (bill_id,)).fetchone()
        if not brow:
            return jsonify({"error": "Bill not found"}), 404
        if brow["payment_status"] not in ("Paid", "Partially Paid"):
            return jsonify({"error": f"Only Paid/Partially Paid bills can be refunded (current: {brow['payment_status']})"}), 400
        aid = queue_pending_approval(
            conn, "BILL_REFUND", "bills", bill_id,
            {"reason": reason},
            session.get("username", "cashier"), session.get("role", "Cashier"),
        )
        conn.commit()
        return jsonify({"pending_approval": True, "approval_id": aid, "message": "Refund queued for second-role approval"}), 202
    finally:
        conn.close()


@bills_bp.route("/bills/<int:bill_id>/upi-qr", methods=["GET"])
@require_any_permission("billing.view", "insurance.view")
def get_simulated_upi_qr(bill_id):
    from database.db_manager import get_connection
    from utils.barcode_qr import render_qr_svg
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT b.bill_id, b.invoice_no, b.total_amount, p.full_name FROM bills b JOIN patients p ON p.patient_id = b.patient_id WHERE b.bill_id = ?",
            (bill_id,),
        ).fetchone()
        if not row:
            return jsonify({"error": "Bill not found"}), 404
        inv = row["invoice_no"] or f"INV-{row['bill_id']:05d}"
        amt = round(float(row["total_amount"]), 2)
        upi_uri = f"upi://pay?pa=demo@apexhms&pn=ApexCentralHospital&tr={inv}&am={amt:.2f}&cu=INR"
        svg = render_qr_svg(upi_uri, size=144, label=f"Simulated UPI QR for {inv}")
        return jsonify({
            "bill_id": bill_id,
            "invoice_no": inv,
            "amount": amt,
            "patient_name": row["full_name"],
            "upi_uri": upi_uri,
            "qr_svg": svg,
            "simulated": True,
            "disclaimer": "SIMULATED DEMO UPI QR — No real payment gateway connected",
        }), 200
    finally:
        conn.close()


@bills_bp.route("/bills/day-end", methods=["GET"])
@require_any_permission("billing.view", "insurance.view")
def get_cashier_day_end():
    return cashier_day_end()


@bills_bp.route("/bills/day-end", methods=["POST"])
@require_permission("billing.day_end.reconcile")
def post_cashier_day_end():
    return cashier_day_end()


def cashier_day_end():
    from datetime import datetime
    from database.db_manager import get_connection, log_audit
    from auth.permissions import has_permission
    today_str = datetime.now().strftime("%Y-%m-%d")
    conn = get_connection()
    try:
        if request.method == "GET":
            closings = conn.execute("SELECT * FROM cashier_day_end ORDER BY closing_id DESC LIMIT 20").fetchall()
            paid_today = conn.execute(
                "SELECT payment_method, COALESCE(SUM(total_amount), 0) AS amt, COUNT(*) AS cnt "
                "FROM bills WHERE payment_status = 'Paid' AND substr(created_at, 1, 10) = ? GROUP BY payment_method",
                (today_str,),
            ).fetchall()
            fd_row = conn.execute(
                "SELECT COALESCE(SUM(total_amount), 0) AS amt, COUNT(*) AS cnt "
                "FROM bills WHERE payment_status = 'Paid' AND collection_source = 'front_desk' AND substr(created_at, 1, 10) = ?",
                (today_str,),
            ).fetchone()
            summary = {
                "Cash": 0.0, "Card": 0.0, "UPI": 0.0, "Insurance": 0.0, "bill_count": 0,
                "front_desk_collections": round(float(fd_row["amt"] or 0), 2) if fd_row else 0.0,
                "front_desk_count": int(fd_row["cnt"] or 0) if fd_row else 0,
            }
            for r in paid_today:
                m = r["payment_method"]
                summary[m] = round(float(r["amt"] or 0), 2)
                summary["bill_count"] += int(r["cnt"] or 0)
            summary["total_collected"] = round(summary["Cash"] + summary["Card"] + summary["UPI"] + summary["Insurance"], 2)
            return jsonify({"today": summary, "history": [dict(c) for c in closings]}), 200

        if not has_permission(session.get("role", ""), "billing.day_end.reconcile"):
            return jsonify({"error": "Permission denied for closing cashier register"}), 403
        data = request.get_json() or {}
        closing_date = (data.get("closing_date") or today_str).strip()
        notes = (data.get("notes") or "Day-end drawer balanced").strip()
        user = session.get("username", "cashier")
        paid_rows = conn.execute(
            "SELECT payment_method, COALESCE(SUM(total_amount), 0) AS amt, COUNT(*) AS cnt "
            "FROM bills WHERE payment_status = 'Paid' AND substr(created_at, 1, 10) = ? GROUP BY payment_method",
            (closing_date,),
        ).fetchall()
        sums = {"Cash": 0.0, "Card": 0.0, "UPI": 0.0, "Insurance": 0.0}
        bcnt = 0
        for r in paid_rows:
            if r["payment_method"] in sums:
                sums[r["payment_method"]] = round(float(r["amt"] or 0), 2)
            bcnt += int(r["cnt"] or 0)
        tot = round(sum(sums.values()), 2)
        cur = conn.execute(
            "INSERT INTO cashier_day_end (closing_date, closed_by, total_cash, total_card, total_upi, total_insurance, total_collected, bill_count, notes, closed_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?)",
            (closing_date, user, sums["Cash"], sums["Card"], sums["UPI"], sums["Insurance"], tot, bcnt, notes, datetime.now().isoformat(timespec="seconds")),
        )
        cid = cur.lastrowid
        log_audit(conn, "cashier_day_end", cid, "INSERT", f"Day-end register closed for {closing_date}: Rs.{tot:.2f} ({bcnt} paid bills)", user)
        conn.commit()
        return jsonify({"message": "Cashier day-end register closed", "closing_id": cid, "total_collected": tot, "bill_count": bcnt}), 201
    finally:
        conn.close()


@bills_bp.route("/bills/consultation-fee", methods=["POST"])
@require_permission("billing.consultation_fee.collect")
def collect_consultation_fee():
    """Front-desk or cashier atomic consultation-fee collection (server-computed fee, idempotent per appointment)."""
    from datetime import datetime
    from database.db_manager import get_connection, log_audit
    data = request.get_json() or {}
    appt_id = data.get("appointment_id")
    payment_mode = (data.get("payment_mode") or "Cash").strip()
    ref = (data.get("reference") or "").strip()
    if not appt_id:
        return jsonify({"error": "appointment_id is required"}), 400
    if payment_mode not in ("Cash", "Card", "UPI", "Insurance"):
        return jsonify({"error": "Invalid payment_mode"}), 400

    actor = session.get("username", "receptionist")
    now_iso = datetime.now().isoformat(timespec="seconds")
    conn = get_connection()
    try:
        appt = conn.execute(
            """
            SELECT a.appointment_id, a.patient_id, a.doctor_id, d.full_name as doctor_name,
                   COALESCE(dp.consultation_fee, 500.0) as consultation_fee
            FROM appointments a
            JOIN doctors d ON a.doctor_id = d.doctor_id
            LEFT JOIN doctor_profiles dp ON dp.doctor_id = d.doctor_id
            WHERE a.appointment_id = ?
            """,
            (int(appt_id),),
        ).fetchone()
        if not appt:
            return jsonify({"error": "Appointment not found"}), 404

        existing = conn.execute(
            "SELECT bill_id, invoice_no FROM bills WHERE appointment_id = ? AND payment_status = 'Paid' LIMIT 1",
            (int(appt_id),),
        ).fetchone()
        if existing:
            return jsonify({"error": "Consultation fee already paid for this appointment", "bill_id": existing["bill_id"], "invoice_no": existing["invoice_no"]}), 409

        fee = round(float(appt["consultation_fee"] or 500.0), 2)
        cnt = conn.execute("SELECT COUNT(*) as c FROM bills").fetchone()["c"] + 1
        inv_no = f"INV-{datetime.now().year}-{cnt:05d}"
        cur = conn.execute(
            """
            INSERT INTO bills (patient_id, appointment_id, invoice_no, consultation_fee, medicine_cost, room_charges, lab_charges,
                               total_amount, payment_status, payment_method, collection_source, notes, created_at)
            VALUES (?, ?, ?, ?, 0, 0, 0, ?, 'Paid', ?, 'front_desk', ?, ?)
            """,
            (appt["patient_id"], int(appt_id), inv_no, fee, fee, payment_mode, f"OPD Consultation - {appt['doctor_name']} {ref}".strip(), now_iso),
        )
        bid = cur.lastrowid
        tbls = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        if "bill_items" in tbls:
            conn.execute(
                "INSERT INTO bill_items (bill_id, service_id, item_type, description, quantity, unit_price, amount) VALUES (?, NULL, 'Consultation', ?, 1, ?, ?)",
                (bid, f"OPD Consultation - {appt['doctor_name']}", fee, fee),
            )
        if "payments" in tbls:
            conn.execute(
                "INSERT INTO payments (bill_id, amount, method, reference, status, paid_at, received_by, created_at) VALUES (?, ?, ?, ?, 'Paid', ?, ?, ?)",
                (bid, fee, payment_mode, inv_no, now_iso, actor, now_iso),
            )
        log_audit(conn, "bills", bid, "INSERT", f"Front-desk consultation fee {inv_no}: Rs.{fee:.2f} via {payment_mode} (Appt #{appt_id})", actor)
        conn.commit()
        return jsonify({"message": "Consultation fee collected", "bill_id": bid, "invoice_no": inv_no, "amount": fee, "receipt_ready": True}), 201
    finally:
        conn.close()


@bills_bp.route("/bills/<int:bill_id>/status", methods=["PUT"])
@require_permission("billing.payment.take")
def update_bill_status(bill_id):
    data = request.json or {}
    bill_model.update_status(
        bill_id,
        data.get("payment_status", "Paid"),
        payment_method=data.get("payment_method"),
        performed_by=session.get("username", "cashier"),
        reference=data.get("reference", ""),
    )
    return jsonify({"status": "updated"})


@bills_bp.route("/bills/<int:bill_id>/payments", methods=["POST"])
@require_permission("billing.payment.take")
def record_bill_payment(bill_id):
    data = request.get_json() or {}
    payment, bill_status = bill_model.record_payment(
        bill_id=bill_id,
        amount=float(data.get("amount") or 0),
        method=(data.get("method") or data.get("payment_method") or "Cash").strip(),
        reference=(data.get("reference") or "").strip(),
        received_by=session.get("username", "cashier"),
        idempotency_key=data.get("idempotency_key"),
    )
    return jsonify({"payment": payment, "payment_status": bill_status}), 201


@bills_bp.route("/bills/<int:bill_id>", methods=["DELETE"])
@require_permission("billing.refund.approve")
def delete_bill(bill_id):
    bill_model.delete(bill_id)
    return jsonify({"status": "deleted"})


@bills_bp.route("/bills/<int:bill_id>/receipt", methods=["GET"])
@require_any_permission("billing.view", "insurance.view")
def get_bill_receipt(bill_id):
    from utils.report_generator import generate_bill_receipt_html
    try:
        html = generate_bill_receipt_html(bill_id)
        return Response(html, mimetype="text/html")
    except Exception as e:
        return jsonify({"error": str(e)}), 404


# ---------------- DISCOUNTS & DISCOUNT RULES ----------------
@bills_bp.route("/bills/<int:bill_id>/discount", methods=["POST"])
@require_permission("billing.discount.apply")
def apply_bill_discount_route(bill_id):
    from models.billing_ext import apply_or_request_discount, is_discounts_enabled
    if not is_discounts_enabled():
        return jsonify({"error": "Discounts are disabled"}), 403
    data = request.get_json() or {}
    res, code = apply_or_request_discount(
        bill_id=bill_id,
        actor=session.get("username", "cashier"),
        actor_role=session.get("role", "Cashier"),
        data=data,
    )
    return jsonify(res), code


@bills_bp.route("/discount-rules", methods=["GET"])
@require_any_permission("billing.view", "billing.discount.apply", "billing.discount.approve")
def get_discount_rules():
    from database.db_manager import get_connection
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM discount_rules ORDER BY max_percent ASC").fetchall()
        return jsonify([dict(r) for r in rows]), 200
    finally:
        conn.close()


@bills_bp.route("/discount-rules/<role_name>", methods=["PUT"])
@require_permission("billing.tax.manage")
def update_discount_rule(role_name):
    from datetime import datetime
    from database.db_manager import get_connection, log_audit
    data = request.get_json() or {}
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM discount_rules WHERE role = ?", (role_name,)).fetchone()
        if not row:
            return jsonify({"error": "Discount rule not found"}), 404
        mp = float(data.get("max_percent", row["max_percent"]))
        ma = float(data.get("max_amount", row["max_amount"]))
        act = int(data.get("active", row["active"]))
        actor = session.get("username", "finance_admin")
        conn.execute(
            "UPDATE discount_rules SET max_percent=?, max_amount=?, active=?, updated_by=?, updated_at=? WHERE role=?",
            (mp, ma, act, actor, datetime.now().isoformat(timespec="seconds"), role_name),
        )
        log_audit(conn, "discount_rules", row["rule_id"], "UPDATE", f"Updated {role_name} limit: {mp}% / Rs.{ma}", actor)
        conn.commit()
        return jsonify({"role": role_name, "max_percent": mp, "max_amount": ma, "active": act}), 200
    finally:
        conn.close()


@bills_bp.route("/reports/discounts", methods=["GET"])
@require_any_permission("billing.view", "reports.financial.view", "billing.discount.approve")
def get_discount_report():
    from models.billing_ext import is_discounts_enabled
    if not is_discounts_enabled():
        return jsonify({"error": "Discounts are disabled"}), 403
    from database.db_manager import get_connection
    d_from = request.args.get("date_from", "").strip()
    d_to = request.args.get("date_to", "").strip()
    reason = request.args.get("reason_code", "").strip()
    dept = request.args.get("department", "").strip()
    user_f = request.args.get("user", "").strip()
    conn = get_connection()
    try:
        sql = """
            SELECT bd.*, b.invoice_no, b.total_amount AS bill_total, p.full_name AS patient_name
            FROM bill_discounts bd
            JOIN bills b ON b.bill_id = bd.bill_id
            JOIN patients p ON p.patient_id = b.patient_id
            WHERE 1=1
        """
        params = []
        if d_from:
            sql += " AND substr(bd.created_at, 1, 10) >= ?"
            params.append(d_from)
        if d_to:
            sql += " AND substr(bd.created_at, 1, 10) <= ?"
            params.append(d_to)
        if reason:
            sql += " AND bd.reason_code = ?"
            params.append(reason)
        if dept:
            sql += " AND bd.department = ?"
            params.append(dept)
        if user_f:
            sql += " AND bd.applied_by = ?"
            params.append(user_f)
        sql += " ORDER BY bd.discount_id DESC"
        rows = [dict(r) for r in conn.execute(sql, tuple(params)).fetchall()]
        billed_sum = float(conn.execute("SELECT COALESCE(SUM(COALESCE(subtotal, total_amount)), 0) FROM bills").fetchone()[0] or 0)
        disc_sum = round(sum(float(r["discount_amount"] or 0) for r in rows if r["status"] == "Applied"), 2)
        pct_of_billed = round((disc_sum / billed_sum * 100.0), 2) if billed_sum > 0 else 0.0
        return jsonify({
            "rows": rows,
            "total_discount_applied": disc_sum,
            "total_billed": round(billed_sum, 2),
            "discount_pct_of_billed": pct_of_billed,
        }), 200
    finally:
        conn.close()


@bills_bp.route("/reports/discounts/export", methods=["GET"])
@require_any_permission("billing.view", "reports.financial.view", "billing.discount.approve")
def export_discount_report():
    from models.billing_ext import is_discounts_enabled
    if not is_discounts_enabled():
        return jsonify({"error": "Discounts are disabled"}), 403
    import csv, io
    from database.db_manager import get_connection
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT bd.discount_id, b.invoice_no, bd.reason_code, bd.discount_amount, bd.status, bd.applied_by, bd.approved_by, bd.department, bd.created_at "
            "FROM bill_discounts bd JOIN bills b ON b.bill_id = bd.bill_id ORDER BY bd.discount_id DESC"
        ).fetchall()
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["Discount ID", "Invoice", "Reason", "Amount", "Status", "Applied By", "Approved By", "Department", "Date"])
        for r in rows:
            w.writerow(list(r))
        return Response(buf.getvalue(), mimetype="text/csv", headers={"Content-Disposition": "attachment; filename=discount_report.csv"})
    finally:
        conn.close()


# ---------------- GST RULES, TAX PROFILE & SUMMARY ----------------
@bills_bp.route("/gst-rules", methods=["GET"])
@require_any_permission("billing.view", "billing.tax.manage", "billing.tariff.manage")
def get_gst_rules():
    from database.db_manager import get_connection
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM gst_rules ORDER BY rule_id ASC").fetchall()
        return jsonify([dict(r) for r in rows]), 200
    finally:
        conn.close()


@bills_bp.route("/gst-rules", methods=["POST"])
@require_permission("billing.tax.manage")
def create_gst_rule():
    from datetime import datetime
    from database.db_manager import get_connection, log_audit
    data = request.get_json() or {}
    applies_to = (data.get("applies_to") or "Procedure").strip()
    cond = data.get("condition_json") or "{}"
    rate = float(data.get("rate") or 0)
    active = int(data.get("active", 0))
    note = (data.get("note") or "verify with a chartered accountant").strip()
    actor = session.get("username", "finance_admin")
    conn = get_connection()
    try:
        cur = conn.execute(
            "INSERT INTO gst_rules (applies_to, condition_json, rate, active, note, updated_by, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (applies_to, cond, rate, active, note, actor, datetime.now().isoformat(timespec="seconds")),
        )
        rid = cur.lastrowid
        log_audit(conn, "gst_rules", rid, "INSERT", f"Created GST rule #{rid} ({applies_to} @ {rate}%, active={active})", actor)
        conn.commit()
        return jsonify({"rule_id": rid, "applies_to": applies_to, "rate": rate, "active": active}), 201
    finally:
        conn.close()


@bills_bp.route("/gst-rules/<int:rule_id>", methods=["PUT"])
@require_permission("billing.tax.manage")
def update_gst_rule(rule_id):
    from datetime import datetime
    from database.db_manager import get_connection, log_audit
    data = request.get_json() or {}
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM gst_rules WHERE rule_id = ?", (rule_id,)).fetchone()
        if not row:
            return jsonify({"error": "GST rule not found"}), 404
        rate = float(data.get("rate", row["rate"]))
        active = int(data.get("active", row["active"]))
        cond = data.get("condition_json", row["condition_json"])
        note = (data.get("note") or row["note"]).strip()
        actor = session.get("username", "finance_admin")
        conn.execute(
            "UPDATE gst_rules SET condition_json=?, rate=?, active=?, note=?, updated_by=?, updated_at=? WHERE rule_id=?",
            (cond, rate, active, note, actor, datetime.now().isoformat(timespec="seconds"), rule_id),
        )
        log_audit(conn, "gst_rules", rule_id, "UPDATE", f"Updated GST rule #{rule_id}: rate={rate}%, active={active}", actor)
        conn.commit()
        return jsonify({"rule_id": rule_id, "rate": rate, "active": active}), 200
    finally:
        conn.close()


@bills_bp.route("/hospital-profile/tax", methods=["PUT"])
@require_permission("billing.tax.manage")
def update_hospital_tax_profile():
    from datetime import datetime
    from database.db_manager import get_connection, log_audit
    data = request.get_json() or {}
    actor = session.get("username", "finance_admin")
    conn = get_connection()
    try:
        conn.execute(
            "UPDATE hospital_profile SET gstin=?, pan=?, state_code=?, updated_at=? WHERE profile_id = 1",
            ((data.get("gstin") or "").strip() or None, (data.get("pan") or "").strip() or None, (data.get("state_code") or "").strip() or None, datetime.now().isoformat(timespec="seconds")),
        )
        log_audit(conn, "hospital_profile", 1, "UPDATE", f"Updated hospital GSTIN/PAN/state_code", actor)
        conn.commit()
        return jsonify({"status": "updated"}), 200
    finally:
        conn.close()


@bills_bp.route("/reports/gst-summary", methods=["GET"])
@require_any_permission("billing.view", "billing.tax.manage", "reports.financial.view")
def get_gst_summary():
    from database.db_manager import get_connection
    d_from = request.args.get("date_from", "").strip()
    d_to = request.args.get("date_to", "").strip()
    conn = get_connection()
    try:
        sql = """
            SELECT bi.gst_rate, bi.tax_category,
                   COALESCE(SUM(bi.taxable_amount), 0) AS taxable_amount,
                   COALESCE(SUM(bi.cgst_amount), 0) AS cgst_amount,
                   COALESCE(SUM(bi.sgst_amount), 0) AS sgst_amount,
                   COALESCE(SUM(bi.igst_amount), 0) AS igst_amount,
                   COALESCE(SUM(bi.tax_total), 0) AS tax_total
            FROM bill_items bi
            JOIN bills b ON b.bill_id = bi.bill_id
            WHERE 1=1
        """
        params = []
        if d_from:
            sql += " AND substr(b.created_at, 1, 10) >= ?"
            params.append(d_from)
        if d_to:
            sql += " AND substr(b.created_at, 1, 10) <= ?"
            params.append(d_to)
        sql += " GROUP BY bi.gst_rate, bi.tax_category ORDER BY bi.gst_rate ASC"
        by_rate = [dict(r) for r in conn.execute(sql, tuple(params)).fetchall()]
        ref = conn.execute(
            "SELECT COALESCE(SUM(base_amount),0) AS base_reversed, COALESCE(SUM(tax_total),0) AS tax_reversed, COALESCE(SUM(total_refund),0) AS total_refunded FROM bill_refunds"
        ).fetchone()
        return jsonify({"by_rate": by_rate, "refund_reversals": dict(ref) if ref else {}}), 200
    finally:
        conn.close()


@bills_bp.route("/reports/gst-summary/export", methods=["GET"])
@require_any_permission("billing.view", "billing.tax.manage", "reports.financial.view")
def export_gst_summary():
    import csv, io
    from database.db_manager import get_connection
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT gst_rate, tax_category, COALESCE(SUM(taxable_amount),0), COALESCE(SUM(cgst_amount),0), COALESCE(SUM(sgst_amount),0), COALESCE(SUM(igst_amount),0), COALESCE(SUM(tax_total),0) "
            "FROM bill_items GROUP BY gst_rate, tax_category ORDER BY gst_rate ASC"
        ).fetchall()
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["GST Rate %", "Tax Category", "Taxable Amount", "CGST", "SGST", "IGST", "Total Tax"])
        for r in rows:
            w.writerow(list(r))
        return Response(buf.getvalue(), mimetype="text/csv", headers={"Content-Disposition": "attachment; filename=gst_summary.csv"})
    finally:
        conn.close()


# ==============================================================================
# BILLING POLICY: DISCOUNT SWITCH, GST POLICY, SCHEME PACKAGE RULES
# ==============================================================================

@bills_bp.route("/settings/discounts", methods=["GET"])
@require_any_permission("billing.discount.toggle", "billing.discount.apply", "billing.view")
def get_discount_setting():
    from models.billing_ext import is_discounts_enabled
    return jsonify({"discounts_enabled": is_discounts_enabled()}), 200


@bills_bp.route("/settings/discounts", methods=["PUT"])
@require_permission("billing.discount.toggle")
def update_discount_setting():
    from models.billing_ext import set_discounts_enabled
    data = request.get_json(silent=True) or {}
    enabled = bool(data.get("discounts_enabled", True))
    actor = session.get("username", "fin_admin")
    return jsonify(set_discounts_enabled(enabled, actor)), 200


@bills_bp.route("/gst-policy", methods=["GET"])
@require_any_permission("billing.tax.manage", "billing.view", "billing.scheme_rules.view")
def get_gst_policy():
    from models.billing_ext import get_gst_policy_overview
    return jsonify(get_gst_policy_overview()), 200


@bills_bp.route("/scheme-rules", methods=["GET"])
@require_any_permission("billing.scheme_rules.manage", "billing.scheme_rules.view")
def list_scheme_rules_route():
    from models.billing_ext import list_scheme_rules
    return jsonify({"rules": list_scheme_rules()}), 200


@bills_bp.route("/scheme-rules", methods=["POST"])
@require_permission("billing.scheme_rules.manage")
def create_scheme_rule_route():
    from models.billing_ext import create_scheme_rule
    data = request.get_json(silent=True) or {}
    actor = session.get("username", "fin_admin")
    return jsonify(create_scheme_rule(data, actor)), 201


@bills_bp.route("/scheme-rules/<int:rule_id>", methods=["PUT"])
@require_permission("billing.scheme_rules.manage")
def update_scheme_rule_route(rule_id):
    from models.billing_ext import update_scheme_rule
    data = request.get_json(silent=True) or {}
    actor = session.get("username", "fin_admin")
    return jsonify(update_scheme_rule(rule_id, data, actor)), 200


@bills_bp.route("/bills/preview-coverage", methods=["POST"])
@require_any_permission("billing.invoice.create", "billing.view")
def preview_bill_coverage_route():
    from models.billing_ext import preview_bill_coverage
    data = request.get_json(silent=True) or {}
    return jsonify(preview_bill_coverage(data)), 200


@bills_bp.route("/settings/billing-policy", methods=["GET"])
@require_any_permission("billing.tax.manage", "billing.view", "insurance.view", "billing.invoice.create")
def get_billing_policy_route():
    from models.billing_ext import get_billing_policy_settings
    return jsonify(get_billing_policy_settings()), 200


@bills_bp.route("/settings/billing-policy", methods=["PUT"])
@require_permission("billing.tax.manage")
def update_billing_policy_route():
    from models.billing_ext import update_billing_policy_setting
    data = request.get_json(silent=True) or {}
    actor = session.get("username", "fin_admin")
    res = None
    for k in ("non_payable_categories", "claim_document_checklist"):
        if k in data:
            res = update_billing_policy_setting(k, data[k], actor)
    if res is None:
        return jsonify({"error": "Provide non_payable_categories or claim_document_checklist"}), 400
    return jsonify(res), 200
