"""bill.py -- Data-access functions for the bills table (Billing/Invoicing module)."""
from datetime import datetime
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from database.db_manager import get_connection, log_audit  # noqa: E402
from utils.validators import validate_billing_payload  # noqa: E402
from utils.exception_handler import ValidationError  # noqa: E402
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
        payment_method, payment_status, tariff_items=None, package_id=None, performed_by="cashier"):
    import json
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
        tariff_summary = []
        if tariff_items:
            for tid in tariff_items:
                trow = conn.execute("SELECT tariff_id, service_code, service_name, amount FROM service_tariffs WHERE tariff_id = ? AND is_active = 1", (int(tid),)).fetchone()
                if trow:
                    extra_amt += float(trow["amount"])
                    tariff_summary.append(dict(trow))
        if package_id:
            prow = conn.execute("SELECT package_id, package_name, price FROM health_packages WHERE package_id = ?", (int(package_id),)).fetchone()
            if prow:
                extra_amt += float(prow["price"])
                tariff_summary.append({"package_id": prow["package_id"], "service_name": prow["package_name"], "amount": float(prow["price"])})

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
        if "bill_items" in tbls:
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
                conn.execute(
                    "INSERT INTO bill_items (bill_id, service_id, item_type, description, quantity, unit_price, amount) VALUES (?, ?, 'Procedure', ?, 1, ?, ?)",
                    (new_id, ti.get("tariff_id"), ti.get("service_name") or "Service Charge", amt, amt),
                )
        if "payments" in tbls and payment_status in ("Paid", "Partial", "Partially Paid", "Refunded"):
            p_st = "Refunded" if payment_status == "Refunded" else ("Partial" if payment_status in ("Partial", "Partially Paid") else "Paid")
            conn.execute(
                "INSERT INTO payments (bill_id, amount, method, reference, status, paid_at, received_by, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (new_id, total, payment_method, invoice_no, p_st, ts, performed_by, ts),
            )
        log_audit(conn, "bills", new_id, "INSERT", f"Generated invoice {invoice_no} (total {total})", performed_by)
        conn.commit()
        return new_id, total
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def update_status(bill_id, payment_status, payment_method=None, performed_by="cashier", reference=""):
    allowed_statuses = set(PAYMENT_STATUS) | {"Unpaid", "Partial", "Partially Paid", "Refunded"}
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
        new_paid_total = round(already + amt, 2)
        is_full = new_paid_total >= (total_amt - 0.01)
        p_st = "Paid" if is_full else "Partial"
        b_st = "Paid" if is_full else "Partially Paid"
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
