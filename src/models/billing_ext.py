"""
billing_ext.py -- Coverage cards (PM-JAY / Insurance), Discount Rules, and Configurable GST helpers.
"""
import json
from datetime import datetime
from database.db_manager import get_connection, log_audit
from utils.exception_handler import ValidationError

REASON_CODES = ("Staff", "Senior citizen", "Charity/BPL", "Package", "Goodwill", "Other")
SCHEME_REASON_CODES = ("Staff", "Senior citizen", "Charity/BPL", "Package")
COVERAGE_TYPES = ("Self", "Private Insurance", "PM-JAY (Ayushman Bharat)", "Government Scheme", "Corporate")


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def mask_card_no(val: str) -> str:
    s = (val or "").strip()
    if not s:
        return ""
    if len(s) <= 4:
        return "****"
    return ("*" * (len(s) - 4)) + s[-4:]


# ---------------- 1. COVERAGE CARDS ----------------
def list_patient_coverages(patient_id: int, mask: bool = True) -> list:
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM patient_coverages WHERE patient_id = ? ORDER BY coverage_id DESC",
            (int(patient_id),),
        ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            if mask:
                d["card_or_policy_masked"] = mask_card_no(d.get("card_or_policy_no", ""))
                d["card_or_policy_no"] = d["card_or_policy_masked"]
            out.append(d)
        return out
    finally:
        conn.close()


def create_coverage(patient_id: int, data: dict, created_by: str = "staff") -> dict:
    ctype = (data.get("coverage_type") or "Private Insurance").strip()
    if ctype not in COVERAGE_TYPES:
        raise ValidationError(f"Invalid coverage_type '{ctype}'", field="coverage_type")
    provider = (data.get("provider_name") or "").strip()
    card_no = (data.get("card_or_policy_no") or "").strip()
    if ctype != "Self" and (not provider or not card_no):
        raise ValidationError("Provider name and card/policy number are required", field="card_or_policy_no")
    co_pay = float(data.get("co_pay_percent") or 0.0)
    if co_pay < 0 or co_pay > 100:
        raise ValidationError("co_pay_percent must be between 0 and 100", field="co_pay_percent")
    sum_ins = data.get("sum_insured")
    sum_ins_val = float(sum_ins) if sum_ins not in (None, "", "null") else None
    valid_from = (data.get("valid_from") or "").strip()
    valid_to = (data.get("valid_to") or "").strip()
    today = datetime.now().strftime("%Y-%m-%d")
    status = "Expired" if (valid_to and valid_to < today) else "Unverified"
    ts = _now()

    conn = get_connection()
    try:
        cur = conn.execute(
            """
            INSERT INTO patient_coverages
            (patient_id, coverage_type, provider_name, card_or_policy_no, member_id, holder_name, relation,
             valid_from, valid_to, sum_insured, co_pay_percent, status, document_note, created_by, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                int(patient_id), ctype, provider, card_no,
                (data.get("member_id") or "").strip(),
                (data.get("holder_name") or "").strip(),
                (data.get("relation") or "Self").strip(),
                valid_from, valid_to, sum_ins_val, co_pay, status,
                (data.get("document_note") or "").strip(), created_by, ts,
            ),
        )
        cid = cur.lastrowid
        log_audit(conn, "patient_coverages", cid, "INSERT", f"Added {ctype} coverage ({mask_card_no(card_no)}) for patient #{patient_id}", created_by)
        conn.commit()
        row = dict(conn.execute("SELECT * FROM patient_coverages WHERE coverage_id = ?", (cid,)).fetchone())
        row["card_or_policy_masked"] = mask_card_no(row["card_or_policy_no"])
        row["card_or_policy_no"] = row["card_or_policy_masked"]
        return row
    finally:
        conn.close()


def update_coverage(coverage_id: int, data: dict, actor: str = "staff") -> dict:
    conn = get_connection()
    try:
        existing = conn.execute("SELECT * FROM patient_coverages WHERE coverage_id = ?", (int(coverage_id),)).fetchone()
        if not existing:
            raise ValidationError("Coverage not found", field="coverage_id")
        ctype = (data.get("coverage_type") or existing["coverage_type"]).strip()
        if ctype not in COVERAGE_TYPES:
            raise ValidationError(f"Invalid coverage_type '{ctype}'", field="coverage_type")
        provider = (data.get("provider_name") if data.get("provider_name") is not None else existing["provider_name"]).strip()
        card_no = (data.get("card_or_policy_no") if data.get("card_or_policy_no") is not None else existing["card_or_policy_no"]).strip()
        valid_from = (data.get("valid_from") if data.get("valid_from") is not None else existing["valid_from"]).strip()
        valid_to = (data.get("valid_to") if data.get("valid_to") is not None else existing["valid_to"]).strip()
        co_pay = float(data["co_pay_percent"]) if data.get("co_pay_percent") is not None else float(existing["co_pay_percent"] or 0)
        sum_ins = data.get("sum_insured")
        sum_ins_val = float(sum_ins) if sum_ins not in (None, "", "null") else existing["sum_insured"]
        today = datetime.now().strftime("%Y-%m-%d")
        new_status = "Expired" if (valid_to and valid_to < today) else existing["status"]
        conn.execute(
            """
            UPDATE patient_coverages
            SET coverage_type=?, provider_name=?, card_or_policy_no=?, member_id=?, holder_name=?, relation=?,
                valid_from=?, valid_to=?, sum_insured=?, co_pay_percent=?, status=?, document_note=?
            WHERE coverage_id=?
            """,
            (
                ctype, provider, card_no,
                (data.get("member_id") if data.get("member_id") is not None else existing["member_id"]).strip(),
                (data.get("holder_name") if data.get("holder_name") is not None else existing["holder_name"]).strip(),
                (data.get("relation") if data.get("relation") is not None else existing["relation"]).strip(),
                valid_from, valid_to, sum_ins_val, co_pay, new_status,
                (data.get("document_note") if data.get("document_note") is not None else existing["document_note"]).strip(),
                int(coverage_id),
            ),
        )
        log_audit(conn, "patient_coverages", coverage_id, "UPDATE", f"Updated coverage #{coverage_id} ({mask_card_no(card_no)})", actor)
        conn.commit()
        row = dict(conn.execute("SELECT * FROM patient_coverages WHERE coverage_id = ?", (int(coverage_id),)).fetchone())
        row["card_or_policy_masked"] = mask_card_no(row["card_or_policy_no"])
        row["card_or_policy_no"] = row["card_or_policy_masked"]
        return row
    finally:
        conn.close()


def verify_coverage_simulated(coverage_id: int, verified_by: str = "tpa_desk") -> dict:
    """Simulated Insurance/PM-JAY verification: checks format, dates, and cross-patient duplicate card."""
    conn = get_connection()
    try:
        cov = conn.execute("SELECT * FROM patient_coverages WHERE coverage_id = ?", (int(coverage_id),)).fetchone()
        if not cov:
            raise ValidationError("Coverage not found", field="coverage_id")
        card_no = (cov["card_or_policy_no"] or "").strip()
        if cov["coverage_type"] != "Self" and len(card_no) < 6:
            raise ValidationError("Invalid policy/card number format (min 6 characters)", field="card_or_policy_no")
        dup = conn.execute(
            "SELECT patient_id FROM patient_coverages WHERE card_or_policy_no = ? AND patient_id != ? LIMIT 1",
            (card_no, cov["patient_id"]),
        ).fetchone()
        today = datetime.now().strftime("%Y-%m-%d")
        valid_to = (cov["valid_to"] or "").strip()
        valid_from = (cov["valid_from"] or "").strip()
        is_expired = bool(valid_to and valid_to < today) or bool(valid_from and valid_from > today and False)
        new_status = "Expired" if (valid_to and valid_to < today) else "Verified"
        ts = _now()
        conn.execute(
            "UPDATE patient_coverages SET status = ?, verified_by = ?, verified_at = ? WHERE coverage_id = ?",
            (new_status, verified_by, ts, int(coverage_id)),
        )
        log_audit(
            conn, "patient_coverages", coverage_id, "UPDATE",
            f"Simulated verification -> {new_status} ({mask_card_no(card_no)})" + (f" [DUPLICATE_CARD patient #{dup['patient_id']}]" if dup else ""),
            verified_by,
        )
        conn.commit()
        row = dict(conn.execute("SELECT * FROM patient_coverages WHERE coverage_id = ?", (int(coverage_id),)).fetchone())
        row["card_or_policy_masked"] = mask_card_no(row["card_or_policy_no"])
        row["card_or_policy_no"] = row["card_or_policy_masked"]
        row["duplicate_warning"] = (f"Card matches patient #{dup['patient_id']}" if dup else None)
        row["simulated"] = True
        return row
    finally:
        conn.close()


def compute_payer_split(conn, coverage_id, total_payable: float, package_amount: float = 0.0,
                        is_ipd: bool = False, pre_auth_number: str = "", approved_preauth: float = None,
                        override_reason: str = "", actor: str = "cashier", actor_role: str = "Cashier") -> dict:
    if not coverage_id:
        return {
            "payer_type": "Self",
            "coverage": None,
            "insurer_share": 0.0,
            "patient_share": round(total_payable, 2),
        }
    cov = conn.execute("SELECT * FROM patient_coverages WHERE coverage_id = ?", (int(coverage_id),)).fetchone()
    if not cov:
        raise ValidationError("Selected coverage not found", field="coverage_id")
    today = datetime.now().strftime("%Y-%m-%d")
    is_expired = (cov["status"] == "Expired") or bool(cov["valid_to"] and cov["valid_to"] < today)
    if is_expired or cov["status"] != "Verified":
        if actor_role == "Insurance/TPA Desk" and (override_reason or "").strip():
            log_audit(
                conn, "patient_coverages", cov["coverage_id"], "UPDATE",
                f"TPA cashless override on {cov['status']} coverage #{cov['coverage_id']}: {override_reason.strip()}",
                actor,
            )
        else:
            raise ValidationError(
                f"Cashless billing blocked: coverage is {cov['status']}" + (" (expired)" if is_expired else " (unverified)"),
                field="coverage_id",
            )
    if is_ipd and not (pre_auth_number or "").strip():
        raise ValidationError("Pre-auth number is required for IPD cashless billing", field="pre_auth_number")

    ctype = cov["coverage_type"]
    if ctype == "Self":
        return {"payer_type": "Self", "coverage": dict(cov), "insurer_share": 0.0, "patient_share": round(total_payable, 2)}

    if ctype == "PM-JAY (Ayushman Bharat)":
        covered_amt = min(total_payable, float(package_amount or 0.0))
        if cov["sum_insured"] is not None and float(cov["sum_insured"]) > 0:
            covered_amt = min(covered_amt, float(cov["sum_insured"]))
        ins_share = round(max(0.0, covered_amt), 2)
        pat_share = round(max(0.0, total_payable - ins_share), 2)
    else:
        co_pay = float(cov["co_pay_percent"] or 0.0)
        eligible = round(total_payable * max(0.0, 100.0 - co_pay) / 100.0, 2)
        cap = None
        if cov["sum_insured"] is not None and float(cov["sum_insured"]) > 0:
            cap = float(cov["sum_insured"])
        if approved_preauth is not None and float(approved_preauth) > 0:
            cap = min(cap, float(approved_preauth)) if cap is not None else float(approved_preauth)
        if cap is not None:
            eligible = min(eligible, cap)
        ins_share = round(max(0.0, eligible), 2)
        pat_share = round(max(0.0, total_payable - ins_share), 2)

    return {"payer_type": ctype, "coverage": dict(cov), "insurer_share": ins_share, "patient_share": pat_share}


# ---------------- 2. GST & TAX RECOMPUTATION ----------------
def _matching_gst_rate(conn, item_type: str, unit_price: float, gst_rate: float, tax_category: str) -> tuple[float, str]:
    rate = float(gst_rate or 0.0)
    tcat = (tax_category or "Exempt").strip()
    if rate > 0 and tcat == "Taxable":
        return rate, "Taxable"
    rules = conn.execute("SELECT * FROM gst_rules WHERE active = 1").fetchall()
    for r in rules:
        if r["applies_to"].lower() != (item_type or "").lower() and r["applies_to"].lower() != "all":
            continue
        try:
            cond = json.loads(r["condition_json"] or "{}")
        except Exception:
            cond = {}
        matched = True
        if "per_day_over" in cond and float(unit_price or 0) <= float(cond["per_day_over"]):
            matched = False
        if "tax_category" in cond and tcat.lower() != str(cond["tax_category"]).lower():
            matched = False
        if matched and float(r["rate"] or 0) > 0:
            return float(r["rate"]), "Taxable"
    if tcat == "Taxable" and rate > 0:
        return rate, "Taxable"
    return 0.0, "Exempt"


def recompute_bill_totals(conn, bill_id: int, is_interstate: bool = False) -> dict:
    items = conn.execute("SELECT * FROM bill_items WHERE bill_id = ? ORDER BY item_id ASC", (int(bill_id),)).fetchall()
    subtotal = 0.0
    disc_total = 0.0
    taxable_total = 0.0
    cgst_total = 0.0
    sgst_total = 0.0
    igst_total = 0.0

    for it in items:
        gross = round(float(it["quantity"] or 1) * float(it["unit_price"] or 0), 2)
        if gross == 0 and float(it["amount"] or 0) != 0:
            gross = round(float(it["amount"] or 0), 2)
        if gross < 0:
            # legacy discount adjustment line
            disc_total += abs(gross)
            continue
        subtotal += gross
        line_disc = min(gross, round(float(it["discount_amount"] or 0), 2))
        disc_total += line_disc
        net = round(max(0.0, gross - line_disc), 2)
        rate, tcat = _matching_gst_rate(conn, it["item_type"], float(it["unit_price"] or gross), float(it["gst_rate"] or 0), it["tax_category"] or "Exempt")
        tax = round(net * rate / 100.0, 2) if (tcat == "Taxable" and rate > 0) else 0.0
        if tax > 0:
            taxable_total += net
        if is_interstate:
            cgst, sgst, igst = 0.0, 0.0, tax
        else:
            cgst = round(tax / 2.0, 2)
            sgst = round(tax - cgst, 2)
            igst = 0.0
        cgst_total += cgst
        sgst_total += sgst
        igst_total += igst
        line_final = round(net + tax, 2)
        conn.execute(
            """
            UPDATE bill_items
            SET gst_rate = ?, tax_category = ?, taxable_amount = ?, cgst_amount = ?, sgst_amount = ?, igst_amount = ?, tax_total = ?, amount = ?
            WHERE item_id = ?
            """,
            (rate, tcat, net if tax > 0 else 0.0, cgst, sgst, igst, tax, line_final, it["item_id"]),
        )

    # Bill-level discount if not already on lines
    b_row = conn.execute("SELECT discount_amount, payer_type, insurer_share FROM bills WHERE bill_id = ?", (int(bill_id),)).fetchone()
    bill_level_disc = round(float((b_row["discount_amount"] if b_row else 0) or 0), 2)
    if bill_level_disc > disc_total:
        extra_disc = bill_level_disc - disc_total
        disc_total = bill_level_disc
        # reduce proportionally before tax if any
        if subtotal > 0:
            ratio = max(0.0, (subtotal - disc_total) / subtotal)
            taxable_total = round(taxable_total * ratio, 2)
            cgst_total = round(cgst_total * ratio, 2)
            sgst_total = round(sgst_total * ratio, 2)
            igst_total = round(igst_total * ratio, 2)

    tax_total = round(cgst_total + sgst_total + igst_total, 2)
    total_amt = round(max(0.0, subtotal - disc_total + tax_total), 2)
    rounded_amt = round(total_amt, 2)
    ins_share = float((b_row["insurer_share"] if b_row else 0) or 0)
    pat_share = round(max(0.0, rounded_amt - ins_share), 2)

    conn.execute(
        """
        UPDATE bills
        SET subtotal = ?, discount_total = ?, taxable_amount = ?, cgst_amount = ?, sgst_amount = ?, igst_amount = ?,
            tax_total = ?, total_amount = ?, rounded_total = ?, patient_share = ?
        WHERE bill_id = ?
        """,
        (round(subtotal, 2), round(disc_total, 2), round(taxable_total, 2),
         round(cgst_total, 2), round(sgst_total, 2), round(igst_total, 2),
         tax_total, rounded_amt, rounded_amt, pat_share, int(bill_id)),
    )
    return {
        "subtotal": round(subtotal, 2),
        "discount_total": round(disc_total, 2),
        "taxable_amount": round(taxable_total, 2),
        "cgst_amount": round(cgst_total, 2),
        "sgst_amount": round(sgst_total, 2),
        "igst_amount": round(igst_total, 2),
        "tax_total": tax_total,
        "total_amount": rounded_amt,
        "rounded_total": rounded_amt,
        "patient_share": pat_share,
    }


def record_refund_with_tax(conn, bill_id: int, reason: str, approver: str, payment_id: int = None) -> dict:
    b = conn.execute("SELECT total_amount, tax_total, cgst_amount, sgst_amount, igst_amount FROM bills WHERE bill_id = ?", (int(bill_id),)).fetchone()
    if not b:
        return {}
    tot = float(b["total_amount"] or 0.0)
    tax = float(b["tax_total"] or 0.0)
    cgst = float(b["cgst_amount"] or 0.0)
    sgst = float(b["sgst_amount"] or 0.0)
    igst = float(b["igst_amount"] or 0.0)
    base = round(max(0.0, tot - tax), 2)
    ts = _now()
    cnt = conn.execute("SELECT COUNT(*) FROM bill_refunds").fetchone()[0] + 1
    cn_no = f"CN-{datetime.now().year}-{cnt:05d}"
    cur = conn.execute(
        """
        INSERT INTO bill_refunds (bill_id, payment_id, base_amount, cgst_amount, sgst_amount, igst_amount, tax_total, total_refund, credit_note_no, reason, approved_by, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (int(bill_id), payment_id, -base, -cgst, -sgst, -igst, -tax, -tot, cn_no, reason, approver, ts),
    )
    rid = cur.lastrowid
    log_audit(conn, "bill_refunds", rid, "INSERT", f"Credit note {cn_no} for bill #{bill_id}: base={-base}, tax={-tax}, total={-tot}", approver)
    return {"refund_id": rid, "credit_note_no": cn_no, "base_amount": -base, "tax_total": -tax, "total_refund": -tot}


# ---------------- 3. DISCOUNTS ----------------
def apply_or_request_discount(bill_id: int, actor: str, actor_role: str, data: dict) -> tuple[dict, int]:
    scope = (data.get("scope") or "bill").strip()
    item_id = data.get("item_id")
    d_type = (data.get("discount_type") or "flat").strip()
    d_val = float(data.get("discount_value") or data.get("discount_amount") or 0.0)
    reason_code = (data.get("reason_code") or "Other").strip()
    reason_text = (data.get("reason_text") or data.get("reason") or reason_code).strip()
    ref_text = (data.get("reference_text") or "").strip()
    dept = (data.get("department") or "OPD").strip()

    if reason_code not in REASON_CODES:
        raise ValidationError(f"Invalid reason_code '{reason_code}'", field="reason_code")
    if reason_code in SCHEME_REASON_CODES and not ref_text:
        raise ValidationError(f"Reference text is required for '{reason_code}' discount", field="reference_text")
    if d_val <= 0:
        raise ValidationError("Discount value must be positive", field="discount_value")

    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        b = conn.execute("SELECT * FROM bills WHERE bill_id = ?", (int(bill_id),)).fetchone()
        if not b:
            raise ValidationError("Bill not found", field="bill_id")
        subtotal = float(b["subtotal"] or b["total_amount"] or 0.0)
        if b["payer_type"] == "PM-JAY (Ayushman Bharat)" and float(b["patient_share"] or 0) <= 0:
            raise ValidationError("Cannot discount PM-JAY covered items", field="bill_id")

        target_base = subtotal
        if scope == "line" and item_id:
            it = conn.execute("SELECT * FROM bill_items WHERE item_id = ? AND bill_id = ?", (int(item_id), int(bill_id))).fetchone()
            if not it:
                raise ValidationError("Bill item not found", field="item_id")
            if it["covered_by_scheme"]:
                raise ValidationError("Cannot discount PM-JAY covered item", field="item_id")
            target_base = float(it["quantity"] or 1) * float(it["unit_price"] or 0) or float(it["amount"] or 0)

        disc_amt = round(target_base * d_val / 100.0, 2) if d_type == "percent" else round(d_val, 2)
        if disc_amt <= 0 or disc_amt > target_base:
            raise ValidationError("Discount cannot exceed target amount", field="discount_value")
        pct = round((disc_amt / subtotal * 100.0), 2) if subtotal > 0 else 100.0

        rule = conn.execute("SELECT * FROM discount_rules WHERE role = ? AND active = 1", (actor_role,)).fetchone()
        within_limit = False
        if rule:
            max_p = float(rule["max_percent"] or 0.0)
            max_a = float(rule["max_amount"] or 0.0)
            within_limit = (pct <= max_p + 0.01) and (max_a <= 0 or disc_amt <= max_a + 0.01)

        ts = _now()
        if within_limit:
            if scope == "line" and item_id:
                conn.execute("UPDATE bill_items SET discount_amount = COALESCE(discount_amount,0) + ? WHERE item_id = ?", (disc_amt, int(item_id)))
            else:
                conn.execute(
                    "UPDATE bills SET discount_amount = COALESCE(discount_amount,0) + ?, discount_reason = ?, discount_reason_code = ?, discount_status = 'Applied' WHERE bill_id = ?",
                    (disc_amt, f"{reason_code}: {reason_text}", reason_code, int(bill_id)),
                )
            totals = recompute_bill_totals(conn, bill_id)
            conn.execute(
                "INSERT INTO bill_discounts (bill_id, item_id, scope, discount_type, discount_value, discount_amount, reason_code, reason_text, reference_text, status, applied_by, approved_by, department, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'Applied', ?, ?, ?, ?)",
                (int(bill_id), int(item_id) if item_id else None, scope, d_type, d_val, disc_amt, reason_code, reason_text, ref_text, actor, actor, dept, ts),
            )
            log_audit(conn, "bills", bill_id, "UPDATE", f"Applied {reason_code} discount Rs.{disc_amt:.2f} ({pct}%)", actor)
            conn.commit()
            return {"status": "Applied", "discount_amount": disc_amt, "totals": totals}, 200
        else:
            from api.governance_sod_api import queue_pending_approval
            aid = queue_pending_approval(
                conn,
                "BILL_DISCOUNT",
                "bills",
                int(bill_id),
                {
                    "discount_amount": disc_amt,
                    "reason": f"{reason_code}: {reason_text}",
                    "reason_code": reason_code,
                    "reference_text": ref_text,
                    "scope": scope,
                    "item_id": item_id,
                },
                actor,
                actor_role,
            )
            conn.execute("UPDATE bills SET discount_status = 'Discount pending approval', discount_reason_code = ? WHERE bill_id = ?", (reason_code, int(bill_id)))
            conn.execute(
                "INSERT INTO bill_discounts (bill_id, item_id, scope, discount_type, discount_value, discount_amount, reason_code, reason_text, reference_text, status, approval_id, applied_by, department, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'Pending', ?, ?, ?, ?)",
                (int(bill_id), int(item_id) if item_id else None, scope, d_type, d_val, disc_amt, reason_code, reason_text, ref_text, aid, actor, dept, ts),
            )
            log_audit(conn, "bills", bill_id, "UPDATE", f"Discount Rs.{disc_amt:.2f} ({pct}%) exceeds {actor_role} limit; queued approval #{aid}", actor)
            conn.commit()
            return {"status": "Discount pending approval", "pending_approval": True, "approval_id": aid, "discount_amount": disc_amt}, 202
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
