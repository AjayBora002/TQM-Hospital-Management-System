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
    rows = conn.execute("""
        SELECT b.*, p.full_name AS patient_name
        FROM bills b JOIN patients p ON p.patient_id = b.patient_id
        ORDER BY b.bill_id DESC
    """).fetchall()
    conn.close()
    return rows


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
        log_audit(conn, "bills", new_id, "INSERT", f"Generated invoice {invoice_no} (total {total})", performed_by)
        conn.commit()
        return new_id, total
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def update_status(bill_id, payment_status):
    allowed_statuses = set(PAYMENT_STATUS) | {"Unpaid", "Partial", "Refunded"}
    if payment_status not in allowed_statuses:
        raise ValidationError(f"Invalid payment status '{payment_status}'. Allowed: {sorted(allowed_statuses)}", field="payment_status")
    conn = get_connection()
    conn.execute("UPDATE bills SET payment_status=? WHERE bill_id=?", (payment_status, bill_id))
    log_audit(conn, "bills", bill_id, "UPDATE", f"Payment status set to {payment_status}")
    conn.commit()
    conn.close()


def delete(bill_id):
    conn = get_connection()
    conn.execute("DELETE FROM bills WHERE bill_id=?", (bill_id,))
    log_audit(conn, "bills", bill_id, "DELETE", "Bill deleted")
    conn.commit()
    conn.close()
