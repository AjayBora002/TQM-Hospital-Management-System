"""bill.py -- Data-access functions for the bills table (Billing/Invoicing module)."""
from datetime import datetime
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from database.db_manager import get_connection, log_audit, stamp_audit_columns  # noqa: E402
from utils.validators import validate_billing_payload  # noqa: E402
from utils.exception_handler import ValidationError, ConflictError  # noqa: E402
from config import PAYMENT_STATUS  # noqa: E402


def now():
    return datetime.now().isoformat(timespec="seconds")


def list_all():
    conn = get_connection()
    try:
        rows = conn.execute("""
            SELECT b.*, p.full_name AS patient_name
            FROM bills b JOIN patients p ON p.patient_id = b.patient_id
            ORDER BY b.bill_id DESC
        """).fetchall()
        tbls = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        has_pay = "payments" in tbls
        has_bi = "bill_items" in tbls
        pay_by_bill = {}
        if has_pay:
            for pr in conn.execute("SELECT * FROM payments ORDER BY payment_id ASC").fetchall():
                d = dict(pr)
                pay_by_bill.setdefault(d["bill_id"], []).append(d)
        bi_by_bill = {}
        if has_bi:
            for ir in conn.execute("SELECT * FROM bill_items ORDER BY item_id ASC").fetchall():
                d = dict(ir)
                bi_by_bill.setdefault(d["bill_id"], []).append(d)

        out = []
        for r in rows:
            b = dict(r)
            plist = pay_by_bill.get(b["bill_id"], [])
            b["payments"] = plist
            b["amount_paid"] = round(sum(float(x["amount"] or 0) for x in plist if x.get("status") in ("Paid", "Partial")), 2)
            b["bill_items"] = bi_by_bill.get(b["bill_id"], [])
            out.append(b)
        return out
    finally:
        conn.close()


def _next_invoice_no(conn) -> str:
    yr = datetime.now().strftime("%Y")
    row = conn.execute("SELECT COALESCE(MAX(bill_id), 0) AS m FROM bills").fetchone()
    next_seq = int(row["m"] or 0) + 1
    candidate = f"INV-{yr}-{next_seq:05d}"
    while conn.execute("SELECT 1 FROM bills WHERE invoice_no = ?", (candidate,)).fetchone():
        next_seq += 1
        candidate = f"INV-{yr}-{next_seq:05d}"
    return candidate


def add(patient_id, room_charges, consultation_charges, medicine_charges,
        payment_method, payment_status, tariff_items=None, package_id=None,
        coverage_id=None, pre_auth_number="", approved_preauth=None, override_reason="",
        is_ipd=False, is_interstate=False, line_items=None, performed_by="cashier", actor_role="Cashier"):
    import json
    from models import billing_ext
    validate_billing_payload({
        "patient_id": patient_id,
        "room_charges": room_charges,
        "consultation_charges": consultation_charges,
        "medicine_charges": medicine_charges,
        "payment_method": payment_method,
        "payment_status": payment_status
    })
    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        extra_amt = 0.0
        pkg_amt = 0.0
        tariff_summary = []
        tcols = {r["name"] for r in conn.execute("PRAGMA table_info(service_tariffs)").fetchall()}
        sel_t = "tariff_id, service_code, service_name, category, amount"
        if "hsn_sac_code" in tcols:
            sel_t += ", hsn_sac_code, gst_rate, tax_category"
        if tariff_items:
            for tid in tariff_items:
                trow = conn.execute(f"SELECT {sel_t} FROM service_tariffs WHERE tariff_id = ? AND is_active = 1", (int(tid),)).fetchone()
                if trow:
                    extra_amt += float(trow["amount"])
                    tariff_summary.append(dict(trow))
        if package_id:
            prow = conn.execute("SELECT package_id, package_name, price FROM health_packages WHERE package_id = ?", (int(package_id),)).fetchone()
            if prow:
                pkg_amt = float(prow["price"])
                extra_amt += pkg_amt
                tariff_summary.append({"package_id": prow["package_id"], "service_name": prow["package_name"], "amount": pkg_amt, "is_package": True})

        proc_charges = float(medicine_charges) + extra_amt
        total = round(float(room_charges) + float(consultation_charges) + proc_charges, 2)
        invoice_no = _next_invoice_no(conn)
        cur = conn.cursor()
        cols = [r["name"] for r in conn.execute("PRAGMA table_info(bills)").fetchall()]
        if "invoice_no" in cols:
            cur.execute(
                "INSERT INTO bills (patient_id, room_charges, consultation_charges, medicine_charges, "
                "total_amount, payment_method, payment_status, invoice_no, tariff_items_json, package_id, created_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (patient_id, float(room_charges), float(consultation_charges), proc_charges, total,
                 payment_method, payment_status, invoice_no, json.dumps(tariff_summary), int(package_id) if package_id else None, now())
            )
        else:
            cur.execute(
                "INSERT INTO bills (patient_id, room_charges, consultation_charges, medicine_charges, "
                "total_amount, payment_method, payment_status, created_at) VALUES (?,?,?,?,?,?,?,?)",
                (patient_id, float(room_charges), float(consultation_charges), proc_charges, total,
                 payment_method, payment_status, now())
            )
        new_id = cur.lastrowid
        ts = now()
        tbls = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        bicols = {r["name"] for r in conn.execute("PRAGMA table_info(bill_items)").fetchall()} if "bill_items" in tbls else set()
        if "bill_items" in tbls:
            if line_items:
                for li in line_items:
                    amt = float(li.get("amount") or 0)
                    if amt <= 0:
                        continue
                    itype = (li.get("item_type") or "Other").strip()
                    if itype not in ("Consultation", "Room", "Medicine", "Lab", "Radiology", "Procedure", "Other"):
                        itype = "Other"
                    desc = (li.get("description") or itype).strip()
                    is_pay = 1 if li.get("is_payable", True) else 0
                    if "is_payable" in bicols:
                        conn.execute(
                            "INSERT INTO bill_items (bill_id, service_id, item_type, description, quantity, unit_price, amount, is_payable) VALUES (?, NULL, ?, ?, ?, ?, ?, ?)",
                            (new_id, itype, desc, float(li.get("quantity") or 1), float(li.get("unit_price") or amt), amt, is_pay),
                        )
                    else:
                        conn.execute(
                            "INSERT INTO bill_items (bill_id, service_id, item_type, description, quantity, unit_price, amount) VALUES (?, NULL, ?, ?, ?, ?, ?)",
                            (new_id, itype, desc, float(li.get("quantity") or 1), float(li.get("unit_price") or amt), amt),
                        )
                    extra_amt += amt
                    conn.execute("UPDATE bills SET total_amount = total_amount + ?, subtotal = COALESCE(subtotal, total_amount) + ? WHERE bill_id = ?", (amt, amt, new_id))
            for itype, desc, val in (
                ("Room", "Room & Bed Charges", float(room_charges or 0)),
                ("Consultation", "Consultation Charges", float(consultation_charges or 0)),
                ("Medicine", "Medicine Charges", float(medicine_charges or 0)),
            ):
                if val > 0:
                    conn.execute(
                        "INSERT INTO bill_items (bill_id, service_id, item_type, description, quantity, unit_price, amount) VALUES (?, NULL, ?, ?, 1, ?, ?)",
                        (new_id, itype, desc, val, val),
                    )
            for ti in tariff_summary:
                amt = float(ti.get("amount") or 0)
                tcat = ti.get("tax_category") or "Exempt"
                grate = float(ti.get("gst_rate") or 0)
                hsn = ti.get("hsn_sac_code") or ""
                cov_scheme = 1 if ti.get("is_package") else 0
                raw_cat = ti.get("category") or "Procedure"
                itype = raw_cat if raw_cat in ("Consultation", "Room", "Medicine", "Lab", "Radiology", "Procedure", "Other") else "Procedure"
                if "gst_rate" in bicols:
                    conn.execute(
                        "INSERT INTO bill_items (bill_id, service_id, item_type, description, quantity, unit_price, amount, hsn_sac_code, gst_rate, tax_category, covered_by_scheme) VALUES (?, ?, ?, ?, 1, ?, ?, ?, ?, ?, ?)",
                        (new_id, ti.get("tariff_id"), itype, ti.get("service_name") or "Service Charge", amt, amt, hsn, grate, tcat, cov_scheme),
                    )
                else:
                    conn.execute(
                        "INSERT INTO bill_items (bill_id, service_id, item_type, description, quantity, unit_price, amount) VALUES (?, ?, ?, ?, 1, ?, ?)",
                        (new_id, ti.get("tariff_id"), itype, ti.get("service_name") or "Service Charge", amt, amt),
                    )

        if "payer_type" in cols:
            totals = billing_ext.recompute_bill_totals(conn, new_id, is_interstate=bool(is_interstate))
            total = totals["total_amount"]
            pkg_elig = None
            if package_id and coverage_id and "scheme_package_rules" in tbls:
                pkg_elig = billing_ext.evaluate_package_eligibility(int(package_id), patient_id=patient_id, coverage_id=int(coverage_id), conn=conn)
                if pkg_elig.get("rule_id") and not pkg_elig.get("eligible"):
                    if override_reason and actor_role == "Insurance/TPA Desk":
                        log_audit(conn, "scheme_entitlement_usage", int(package_id), "OVERRIDE", f"TPA override for exhausted entitlement: {override_reason}", performed_by)
                    else:
                        conn.rollback()
                        raise ConflictError(pkg_elig.get("reason") or "Annual scheme entitlement exhausted", field="package_id")

            bi_rows = conn.execute("SELECT * FROM bill_items WHERE bill_id = ? ORDER BY item_id ASC", (new_id,)).fetchall()
            calc_lines = [
                {
                    "item_id": r["item_id"],
                    "item_type": r["item_type"],
                    "description": r["description"],
                    "quantity": r["quantity"],
                    "unit_price": r["unit_price"],
                    "amount": r["amount"],
                    "is_payable": r["is_payable"] if "is_payable" in bicols else 1,
                    "is_package_item": bool(r["covered_by_scheme"]) if "covered_by_scheme" in bicols else False,
                }
                for r in bi_rows
            ]
            split = billing_ext.calculate_coverage_breakdown(
                conn, lines=calc_lines, coverage_id=coverage_id, package_id=package_id, patient_id=patient_id,
                is_ipd=bool(is_ipd), pre_auth_number=pre_auth_number, approved_preauth=approved_preauth,
                override_reason=override_reason, actor=performed_by, actor_role=actor_role, enforce_gates=True,
            )
            if pkg_elig and pkg_elig.get("rule_id"):
                non_pkg = max(0.0, total - pkg_amt)
                if non_pkg > 0 and pkg_amt > 0:
                    non_pkg_split = billing_ext.calculate_coverage_breakdown(
                        conn, lines=[l for l in calc_lines if not l.get("is_package_item")],
                        coverage_id=coverage_id, package_id=None, patient_id=patient_id,
                        is_ipd=bool(is_ipd), pre_auth_number=pre_auth_number, approved_preauth=approved_preauth,
                        override_reason=override_reason, actor=performed_by, actor_role=actor_role, enforce_gates=False,
                    )
                    split["insurer_share"] = round(float(pkg_elig["scheme_share"]) + float(non_pkg_split["insurer_share"]), 2)
                else:
                    split["insurer_share"] = round(float(pkg_elig["scheme_share"]), 2)
                split["patient_share"] = round(max(0.0, total - split["insurer_share"]), 2)
                billing_ext.record_scheme_entitlement_usage(
                    conn, pkg_elig["rule_id"], patient_id, int(package_id), new_id, performed_by,
                    override_reason=override_reason if not pkg_elig.get("eligible") else None,
                )

            if "is_payable" in bicols and len(split.get("lines") or []) == len(bi_rows):
                for br, sl in zip(bi_rows, split["lines"]):
                    conn.execute(
                        "UPDATE bill_items SET is_payable = ?, insurer_amount = ?, patient_amount = ? WHERE item_id = ?",
                        (sl["is_payable"], sl["insurer_amount"], sl["patient_amount"], br["item_id"]),
                    )

            eff_status = "Insurance Pending" if split["insurer_share"] > 0 else payment_status
            if "co_pay_amount" in cols:
                conn.execute(
                    "UPDATE bills SET payer_type=?, coverage_id=?, insurer_share=?, patient_share=?, co_pay_amount=?, non_payable_amount=?, room_rent_excess=?, payment_status=? WHERE bill_id=?",
                    (split["payer_type"], int(coverage_id) if coverage_id else None, split["insurer_share"], split["patient_share"],
                     split["co_pay_amount"], split["non_payable_amount"], split["room_rent_excess"], eff_status, new_id),
                )
            else:
                conn.execute(
                    "UPDATE bills SET payer_type=?, coverage_id=?, insurer_share=?, patient_share=?, payment_status=? WHERE bill_id=?",
                    (split["payer_type"], int(coverage_id) if coverage_id else None, split["insurer_share"], split["patient_share"], eff_status, new_id),
                )
            if split["insurer_share"] > 0 and "insurance_claims" in tbls and split.get("coverage"):
                cov = split["coverage"]
                masked_pol = billing_ext.mask_card_no(cov.get("card_or_policy_no", ""))
                conn.execute(
                    """
                    INSERT INTO insurance_claims (patient_id, bill_id, tpa_name, policy_number, claim_amount, approved_amount, pre_auth_status, pre_auth_number, claim_status, submission_date, notes)
                    VALUES (?, ?, ?, ?, ?, 0.0, ?, ?, 'Submitted', ?, ?)
                    """,
                    (
                        patient_id, new_id, cov.get("provider_name") or split["payer_type"],
                        masked_pol, split["insurer_share"],
                        "Approved" if pre_auth_number else "Pending",
                        pre_auth_number or None, ts,
                        f"Auto-linked {split['payer_type']} claim",
                    ),
                )
            payment_status = eff_status

        if "payments" in tbls and payment_status in ("Paid", "Partial", "Partially Paid", "Refunded"):
            p_st = "Refunded" if payment_status == "Refunded" else ("Partial" if payment_status in ("Partial", "Partially Paid") else "Paid")
            conn.execute(
                "INSERT INTO payments (bill_id, amount, method, reference, status, paid_at, received_by, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (new_id, total, payment_method, invoice_no, p_st, ts, performed_by, ts),
            )
        log_audit(conn, "bills", new_id, "INSERT", f"Generated invoice {invoice_no} (total {total})", performed_by)
        stamp_audit_columns(conn, "bills", "bill_id", new_id, performed_by, is_insert=True)
        conn.commit()
        return new_id, total
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def update_status(bill_id, payment_status, payment_method=None, performed_by="cashier", reference=""):
    allowed_statuses = set(PAYMENT_STATUS) | {"Unpaid", "Partial", "Partially Paid", "Refunded", "Insurance Pending"}
    if payment_status not in allowed_statuses:
        raise ValidationError(f"Invalid payment status '{payment_status}'. Allowed: {sorted(allowed_statuses)}", field="payment_status")
    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        bill = conn.execute("SELECT * FROM bills WHERE bill_id = ?", (bill_id,)).fetchone()
        if payment_method:
            conn.execute("UPDATE bills SET payment_status=?, payment_method=? WHERE bill_id=?", (payment_status, payment_method, bill_id))
        else:
            conn.execute("UPDATE bills SET payment_status=? WHERE bill_id=?", (payment_status, bill_id))

        tbls = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        if bill and "payments" in tbls and payment_status in ("Paid", "Partial", "Partially Paid", "Refunded"):
            ts = now()
            method = payment_method or bill["payment_method"] or "Cash"
            total_amt = float(bill["total_amount"] or 0)
            already = conn.execute(
                "SELECT COALESCE(SUM(amount), 0) FROM payments WHERE bill_id = ? AND status IN ('Paid', 'Partial')",
                (bill_id,),
            ).fetchone()[0]
            if payment_status == "Refunded":
                conn.execute(
                    "INSERT INTO payments (bill_id, amount, method, reference, status, paid_at, received_by, created_at) VALUES (?, ?, ?, ?, 'Refunded', ?, ?, ?)",
                    (bill_id, total_amt, method, reference or f"REF-{bill_id}", ts, performed_by, ts),
                )
            else:
                rem = round(max(0.0, total_amt - float(already or 0)), 2)
                if rem > 0 or not conn.execute("SELECT 1 FROM payments WHERE bill_id = ?", (bill_id,)).fetchone():
                    p_st = "Partial" if payment_status in ("Partial", "Partially Paid") else "Paid"
                    conn.execute(
                        "INSERT INTO payments (bill_id, amount, method, reference, status, paid_at, received_by, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                        (bill_id, rem if rem > 0 else total_amt, method, reference or f"PAY-{bill_id}", p_st, ts, performed_by, ts),
                    )
        log_audit(conn, "bills", bill_id, "UPDATE", f"Payment status set to {payment_status}", performed_by)
        stamp_audit_columns(conn, "bills", "bill_id", bill_id, performed_by, is_insert=False)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def record_payment(bill_id: int, amount: float, method: str = "Cash", reference: str = "",
                   received_by: str = "cashier", idempotency_key: str = None):
    amt = round(float(amount or 0), 2)
    if amt <= 0:
        raise ValidationError("Payment amount must be positive", field="amount")
    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        bill = conn.execute("SELECT * FROM bills WHERE bill_id = ?", (bill_id,)).fetchone()
        if not bill:
            raise ValidationError("Bill not found", field="bill_id")
        if idempotency_key:
            dup = conn.execute("SELECT * FROM payments WHERE idempotency_key = ? LIMIT 1", (idempotency_key,)).fetchone()
            if dup:
                return dict(dup), bill["payment_status"]

        already = float(conn.execute(
            "SELECT COALESCE(SUM(amount), 0) FROM payments WHERE bill_id = ? AND status IN ('Paid', 'Partial')",
            (bill_id,),
        ).fetchone()[0] or 0)
        total_amt = float(bill["total_amount"] or 0)
        bkeys = bill.keys()
        ins_share = float(bill["insurer_share"] or 0) if "insurer_share" in bkeys else 0.0
        target_cap = float(bill["patient_share"] or 0) if ("patient_share" in bkeys and ins_share > 0) else total_amt
        if ins_share > 0 and target_cap <= 0:
            raise ValidationError("Patient share is 0 (covered by insurer/scheme)", field="amount")
        new_paid_total = round(already + amt, 2)
        if ins_share > 0 and new_paid_total > target_cap + 0.01:
            raise ValidationError(f"Payment exceeds patient share (Rs.{target_cap:.2f})", field="amount")
        is_full = new_paid_total >= (target_cap - 0.01)
        p_st = "Paid" if is_full else "Partial"
        b_st = "Insurance Pending" if ins_share > 0 else ("Paid" if is_full else "Partially Paid")
        ts = now()

        cur = conn.execute(
            "INSERT INTO payments (bill_id, amount, method, reference, status, paid_at, received_by, idempotency_key, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (bill_id, amt, method, reference, p_st, ts, received_by, idempotency_key, ts),
        )
        pid = cur.lastrowid
        conn.execute("UPDATE bills SET payment_status = ?, payment_method = ? WHERE bill_id = ?", (b_st, method, bill_id))
        log_audit(conn, "payments", pid, "INSERT", f"Recorded {p_st} payment Rs.{amt:.2f} via {method} for bill #{bill_id}", received_by)
        conn.commit()
        row = conn.execute("SELECT * FROM payments WHERE payment_id = ?", (pid,)).fetchone()
        return dict(row), b_st
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def delete(bill_id):
    conn = get_connection()
    conn.execute("DELETE FROM bills WHERE bill_id=?", (bill_id,))
    log_audit(conn, "bills", bill_id, "DELETE", "Bill deleted")
    conn.commit()
    conn.close()
