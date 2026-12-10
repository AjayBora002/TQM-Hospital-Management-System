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
        room_limit = data.get("room_rent_limit_per_day")
        room_limit_val = float(room_limit) if room_limit not in (None, "", "null") else None
        np_note = (data.get("non_payable_note") or "").strip() or None
        cur = conn.execute(
            """
            INSERT INTO patient_coverages
            (patient_id, coverage_type, provider_name, card_or_policy_no, member_id, holder_name, relation,
             valid_from, valid_to, sum_insured, co_pay_percent, status, document_note,
             room_rent_limit_per_day, non_payable_note, created_by, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                int(patient_id), ctype, provider, card_no,
                (data.get("member_id") or "").strip(),
                (data.get("holder_name") or "").strip(),
                (data.get("relation") or "Self").strip(),
                valid_from, valid_to, sum_ins_val, co_pay, status,
                (data.get("document_note") or "").strip(), room_limit_val, np_note, created_by, ts,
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
        new_status = "Expired" if (data.get("status") == "Expired" or (valid_to and valid_to < today)) else existing["status"]
        room_limit = data.get("room_rent_limit_per_day")
        room_limit_val = float(room_limit) if room_limit not in (None, "", "null") else existing["room_rent_limit_per_day"]
        np_note = data.get("non_payable_note") if data.get("non_payable_note") is not None else existing["non_payable_note"]
        conn.execute(
            """
            UPDATE patient_coverages
            SET coverage_type=?, provider_name=?, card_or_policy_no=?, member_id=?, holder_name=?, relation=?,
                valid_from=?, valid_to=?, sum_insured=?, co_pay_percent=?, status=?, document_note=?,
                room_rent_limit_per_day=?, non_payable_note=?
            WHERE coverage_id=?
            """,
            (
                ctype, provider, card_no,
                (data.get("member_id") if data.get("member_id") is not None else existing["member_id"]).strip(),
                (data.get("holder_name") if data.get("holder_name") is not None else existing["holder_name"]).strip(),
                (data.get("relation") if data.get("relation") is not None else existing["relation"]).strip(),
                valid_from, valid_to, sum_ins_val, co_pay, new_status,
                (data.get("document_note") if data.get("document_note") is not None else existing["document_note"]).strip(),
                room_limit_val, np_note,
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


# ==============================================================================
# 4. DISCOUNT SWITCH, SCHEME PACKAGE ELIGIBILITY & GST POLICY
# ==============================================================================

def is_discounts_enabled(conn=None) -> bool:
    own = conn is None
    c = conn or get_connection()
    try:
        cols = {r["name"] for r in c.execute("PRAGMA table_info(hospital_profile)").fetchall()}
        if "discounts_enabled" not in cols:
            return True
        row = c.execute("SELECT discounts_enabled FROM hospital_profile WHERE profile_id = 1").fetchone()
        return bool(row["discounts_enabled"]) if row and row["discounts_enabled"] is not None else True
    finally:
        if own:
            c.close()


def set_discounts_enabled(enabled: bool, actor: str) -> dict:
    conn = get_connection()
    try:
        val = 1 if enabled else 0
        conn.execute("UPDATE hospital_profile SET discounts_enabled = ?, updated_at = ? WHERE profile_id = 1", (val, _now()))
        log_audit(conn, "hospital_profile", 1, "UPDATE", f"Set hospital discounts_enabled = {val}", actor)
        conn.commit()
        return {"discounts_enabled": bool(val)}
    finally:
        conn.close()


def list_scheme_rules() -> list:
    conn = get_connection()
    try:
        rows = conn.execute("""
            SELECT r.*, hp.package_name, hp.code AS package_code, hp.price AS package_price
            FROM scheme_package_rules r
            JOIN health_packages hp ON r.package_id = hp.package_id
            ORDER BY r.rule_id ASC
        """).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def create_scheme_rule(data: dict, actor: str) -> dict:
    ctype = (data.get("coverage_type") or "").strip()
    pkg_id = data.get("package_id")
    mode = data.get("coverage_mode") or "Percent"
    if not ctype or not pkg_id:
        raise ValidationError("coverage_type and package_id are required", field="coverage_type")
    if mode not in ("Free", "Percent", "FixedAmount"):
        raise ValidationError("coverage_mode must be Free, Percent, or FixedAmount", field="coverage_mode")
    val = float(data.get("coverage_value") or (100.0 if mode == "Free" else 0.0))
    limit_cnt = int(data.get("annual_limit_count") or 1)
    now_ts = _now()
    conn = get_connection()
    try:
        cur = conn.execute("""
            INSERT INTO scheme_package_rules
                (coverage_type, provider_name, package_id, coverage_mode, coverage_value, annual_limit_count,
                 min_age, max_age, requires_preauth, valid_from, valid_to, active, note, created_by, created_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """, (
            ctype, (data.get("provider_name") or "").strip() or None, int(pkg_id),
            mode, val, limit_cnt, data.get("min_age"), data.get("max_age"),
            1 if data.get("requires_preauth") else 0,
            data.get("valid_from"), data.get("valid_to"),
            1 if data.get("active", True) else 0,
            (data.get("note") or "EXAMPLE / Hospital-configured scheme rule").strip(),
            actor, now_ts,
        ))
        rid = cur.lastrowid
        log_audit(conn, "scheme_package_rules", rid, "INSERT", f"Created scheme rule #{rid} ({ctype} -> pkg #{pkg_id})", actor)
        conn.commit()
        return next(r for r in list_scheme_rules() if r["rule_id"] == rid)
    finally:
        conn.close()


def update_scheme_rule(rule_id: int, data: dict, actor: str) -> dict:
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM scheme_package_rules WHERE rule_id = ?", (int(rule_id),)).fetchone()
        if not row:
            raise ValidationError("Scheme rule not found", field="rule_id")
        mode = data.get("coverage_mode", row["coverage_mode"])
        if mode not in ("Free", "Percent", "FixedAmount"):
            raise ValidationError("Invalid coverage_mode", field="coverage_mode")
        conn.execute("""
            UPDATE scheme_package_rules SET
                coverage_type = ?, provider_name = ?, coverage_mode = ?, coverage_value = ?,
                annual_limit_count = ?, min_age = ?, max_age = ?, requires_preauth = ?,
                valid_from = ?, valid_to = ?, active = ?, note = ?
            WHERE rule_id = ?
        """, (
            data.get("coverage_type", row["coverage_type"]),
            data.get("provider_name", row["provider_name"]),
            mode,
            float(data.get("coverage_value", row["coverage_value"])),
            int(data.get("annual_limit_count", row["annual_limit_count"])),
            data.get("min_age", row["min_age"]),
            data.get("max_age", row["max_age"]),
            1 if data.get("requires_preauth", row["requires_preauth"]) else 0,
            data.get("valid_from", row["valid_from"]),
            data.get("valid_to", row["valid_to"]),
            1 if data.get("active", row["active"]) else 0,
            data.get("note", row["note"]),
            int(rule_id),
        ))
        log_audit(conn, "scheme_package_rules", int(rule_id), "UPDATE", f"Updated scheme rule #{rule_id}", actor)
        conn.commit()
        return next(r for r in list_scheme_rules() if r["rule_id"] == int(rule_id))
    finally:
        conn.close()


def evaluate_package_eligibility(package_id: int, patient_id=None, coverage_id=None, conn=None) -> dict:
    own = conn is None
    c = conn or get_connection()
    try:
        pkg = c.execute("SELECT * FROM health_packages WHERE package_id = ?", (int(package_id),)).fetchone()
        if not pkg:
            raise ValidationError("Health package not found", field="package_id")
        pkg_price = float(pkg["price"] or 0.0)
        if not coverage_id:
            return {
                "eligible": False, "rule_id": None, "mode": "Self",
                "package_price": pkg_price, "scheme_share": 0.0, "patient_share": pkg_price,
                "annual_limit_count": 0, "used_this_year": 0, "remaining_this_year": 0,
                "reason": "Self-pay (no coverage card selected)",
            }
        cov = c.execute("SELECT * FROM patient_coverages WHERE coverage_id = ?", (int(coverage_id),)).fetchone()
        if not cov:
            raise ValidationError("Coverage card not found", field="coverage_id")
        today = datetime.now().strftime("%Y-%m-%d")
        if cov["status"] != "Verified" or (cov["valid_to"] and cov["valid_to"] < today):
            return {
                "eligible": False, "rule_id": None, "mode": cov["coverage_type"],
                "package_price": pkg_price, "scheme_share": 0.0, "patient_share": pkg_price,
                "annual_limit_count": 0, "used_this_year": 0, "remaining_this_year": 0,
                "reason": f"Coverage card is {cov['status']} (expired or unverified)",
            }

        rule = c.execute("""
            SELECT * FROM scheme_package_rules
            WHERE active = 1 AND package_id = ? AND coverage_type = ?
              AND (provider_name IS NULL OR provider_name = '' OR provider_name = ?)
              AND (valid_from IS NULL OR valid_from <= ?)
              AND (valid_to IS NULL OR valid_to >= ?)
            ORDER BY CASE WHEN provider_name IS NOT NULL AND provider_name != '' THEN 0 ELSE 1 END, rule_id ASC
            LIMIT 1
        """, (int(package_id), cov["coverage_type"], cov["provider_name"] or "", today, today)).fetchone()

        if not rule:
            return {
                "eligible": False, "rule_id": None, "mode": "None",
                "package_price": pkg_price, "scheme_share": 0.0, "patient_share": pkg_price,
                "annual_limit_count": 0, "used_this_year": 0, "remaining_this_year": 0,
                "reason": f"No active scheme rule for {cov['coverage_type']} on {pkg['package_name']}",
            }

        pid = int(patient_id or cov["patient_id"])
        yr = today[:4]
        used = c.execute("""
            SELECT COUNT(*) AS c FROM scheme_entitlement_usage
            WHERE rule_id = ? AND patient_id = ? AND substr(used_on, 1, 4) = ?
        """, (rule["rule_id"], pid, yr)).fetchone()["c"]
        limit_cnt = int(rule["annual_limit_count"] or 1)
        remaining = max(0, limit_cnt - int(used))

        mode = rule["coverage_mode"]
        val = float(rule["coverage_value"] or 0.0)
        if mode == "Free":
            scheme_share = pkg_price
        elif mode == "Percent":
            scheme_share = round(pkg_price * (min(100.0, max(0.0, val)) / 100.0), 2)
        else:
            scheme_share = round(min(pkg_price, max(0.0, val)), 2)
        patient_share = round(max(0.0, pkg_price - scheme_share), 2)

        if remaining <= 0:
            return {
                "eligible": False, "rule_id": rule["rule_id"], "mode": mode,
                "package_price": pkg_price, "scheme_share": 0.0, "patient_share": pkg_price,
                "annual_limit_count": limit_cnt, "used_this_year": int(used), "remaining_this_year": 0,
                "reason": f"Annual entitlement exhausted ({used} of {limit_cnt} used this year)",
                "is_example_rule": "EXAMPLE" in (rule["note"] or "").upper(),
            }

        label = "Free" if mode == "Free" else (f"{val:.0f}% off" if mode == "Percent" else f"₹{val:.0f} off")
        return {
            "eligible": True, "rule_id": rule["rule_id"], "mode": mode,
            "package_price": pkg_price, "scheme_share": scheme_share, "patient_share": patient_share,
            "annual_limit_count": limit_cnt, "used_this_year": int(used), "remaining_this_year": remaining,
            "reason": f"{label} under {cov['coverage_type']}, {used} of {limit_cnt} used this year",
            "is_example_rule": "EXAMPLE" in (rule["note"] or "").upper(),
        }
    finally:
        if own:
            c.close()


def record_scheme_entitlement_usage(conn, rule_id: int, patient_id: int, package_id: int, bill_id: int, actor: str, override_reason: str = None):
    today = datetime.now().strftime("%Y-%m-%d")
    conn.execute("""
        INSERT INTO scheme_entitlement_usage
            (rule_id, patient_id, package_id, bill_id, used_on, override_reason, created_by, created_at)
        VALUES (?,?,?,?,?,?,?,?)
    """, (int(rule_id), int(patient_id), int(package_id), int(bill_id), today, override_reason, actor, _now()))


def get_gst_policy_overview() -> dict:
    conn = get_connection()
    try:
        prof = dict(conn.execute("SELECT * FROM hospital_profile WHERE profile_id = 1").fetchone() or {})
        rules = [dict(r) for r in conn.execute("SELECT * FROM gst_rules ORDER BY rule_id ASC").fetchall()]
        tariffs = [dict(r) for r in conn.execute(
            "SELECT tariff_id, service_code, service_name, category, amount, hsn_sac_code, gst_rate, tax_category FROM service_tariffs WHERE is_active = 1 ORDER BY category, service_name"
        ).fetchall()]
        for t in tariffs:
            rate = float(t.get("gst_rate") or 0)
            t["gst_label"] = "GST exempt" if (t.get("tax_category") == "Exempt" or rate == 0) else f"incl. {rate:g}% GST"
        pkgs = [dict(r) for r in conn.execute("SELECT package_id, package_name, code, price, active FROM health_packages ORDER BY package_id ASC").fetchall()]
        for p in pkgs:
            p["gst_label"] = "GST exempt"
        return {
            "hospital_tax_profile": {
                "gstin": prof.get("gstin") or "",
                "pan": prof.get("pan") or "",
                "state_code": prof.get("state_code") or "",
                "discounts_enabled": bool(prof.get("discounts_enabled", 1)),
            },
            "gst_rules": rules,
            "tariffs": tariffs,
            "health_packages": pkgs,
            "disclaimer": "All GST rates and exemptions are configurable and MUST be confirmed by a Chartered Accountant before statutory filing.",
        }
    finally:
        conn.close()


# ==============================================================================
# 5. SHARED COVERAGE PREVIEW, LINE-LEVEL SPLIT & CLAIM LIFECYCLE
# ==============================================================================

def get_billing_policy_settings(conn=None) -> dict:
    own = conn is None
    c = conn or get_connection()
    try:
        defaults = {
            "non_payable_categories": ["Consumables", "Admin Charges", "Registration Fee", "Dietary Extras"],
            "claim_document_checklist": [
                {"key": "discharge_summary", "label": "Discharge Summary", "mandatory": True},
                {"key": "final_bill", "label": "Final Itemized Bill", "mandatory": True},
                {"key": "investigation_reports", "label": "Investigation Reports", "mandatory": True},
                {"key": "id_proof", "label": "Patient ID Proof", "mandatory": True},
                {"key": "card_copy", "label": "Insurance / Ayushman Card Copy", "mandatory": True},
            ],
        }
        tbls = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        if "billing_policy_settings" in tbls:
            for row in c.execute("SELECT setting_key, setting_value_json FROM billing_policy_settings").fetchall():
                try:
                    defaults[row["setting_key"]] = json.loads(row["setting_value_json"])
                except Exception:
                    pass
        return defaults
    finally:
        if own:
            c.close()


def update_billing_policy_setting(key: str, value, actor: str) -> dict:
    if key not in ("non_payable_categories", "claim_document_checklist"):
        raise ValidationError("Invalid billing policy setting key", field="setting_key")
    conn = get_connection()
    try:
        now_ts = _now()
        conn.execute("""
            INSERT INTO billing_policy_settings (setting_key, setting_value_json, updated_by, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(setting_key) DO UPDATE SET
                setting_value_json = excluded.setting_value_json,
                updated_by = excluded.updated_by,
                updated_at = excluded.updated_at
        """, (key, json.dumps(value), actor, now_ts))
        log_audit(conn, "billing_policy_settings", 1, "UPDATE", f"Updated billing policy '{key}'", actor)
        conn.commit()
        return get_billing_policy_settings(conn)
    finally:
        conn.close()


def calculate_coverage_breakdown(conn, lines: list, coverage_id=None, package_id=None, patient_id=None,
                                 is_ipd: bool = False, pre_auth_number: str = "", approved_preauth: float = None,
                                 override_reason: str = "", actor: str = "cashier", actor_role: str = "Cashier",
                                 enforce_gates: bool = True) -> dict:
    """
    Single source of truth for payer split & line-level breakdown.
    Called by BOTH the read-only preview endpoint and bill.add() on save.
    """
    settings = get_billing_policy_settings(conn)
    np_cats = {str(x).strip().lower() for x in (settings.get("non_payable_categories") or [])}

    norm_lines = []
    total_bill = 0.0
    non_payable_amt = 0.0
    package_amt = 0.0
    room_amt = 0.0
    room_days = 1

    for ln in (lines or []):
        amt = round(float(ln.get("amount") or 0.0), 2)
        if amt < 0:
            amt = 0.0
        itype = (ln.get("item_type") or "Other").strip()
        desc = (ln.get("description") or itype).strip()
        explicit_payable = ln.get("is_payable")
        if explicit_payable is not None:
            is_pay = bool(explicit_payable)
        else:
            is_pay = (itype.lower() not in np_cats) and (desc.lower() not in np_cats)
        is_pkg = bool(ln.get("is_package_item"))
        total_bill = round(total_bill + amt, 2)
        if not is_pay:
            non_payable_amt = round(non_payable_amt + amt, 2)
        if is_pkg:
            package_amt = round(package_amt + amt, 2)
        if itype.lower() == "room":
            room_amt = round(room_amt + amt, 2)
            room_days = max(1, int(ln.get("quantity") or 1))
        norm_lines.append({
            "item_type": itype,
            "description": desc,
            "quantity": float(ln.get("quantity") or 1),
            "unit_price": float(ln.get("unit_price") or amt),
            "amount": amt,
            "is_payable": 1 if is_pay else 0,
            "is_package_item": is_pkg,
            "insurer_amount": 0.0,
            "patient_amount": amt,
        })

    if not coverage_id:
        return {
            "total_bill": total_bill,
            "insurer_share": 0.0,
            "co_pay_amount": 0.0,
            "non_payable_amount": non_payable_amt,
            "room_rent_excess": 0.0,
            "patient_share": total_bill,
            "remaining_sum_insured": None,
            "payer_type": "Self",
            "coverage": None,
            "cashless_blocked": False,
            "block_reason": None,
            "requires_preauth": False,
            "lines": norm_lines,
        }

    cov = conn.execute("SELECT * FROM patient_coverages WHERE coverage_id = ?", (int(coverage_id),)).fetchone()
    if not cov:
        raise ValidationError("Selected coverage not found", field="coverage_id")
    cov_d = dict(cov)
    today = datetime.now().strftime("%Y-%m-%d")
    is_expired = (cov_d["status"] == "Expired") or bool(cov_d.get("valid_to") and cov_d["valid_to"] < today)
    blocked = is_expired or cov_d["status"] != "Verified"
    block_reason = (f"Coverage is {cov_d['status']}" + (" (expired)" if is_expired else " (unverified)")) if blocked else None

    if enforce_gates and blocked:
        if actor_role == "Insurance/TPA Desk" and (override_reason or "").strip():
            log_audit(conn, "patient_coverages", cov_d["coverage_id"], "UPDATE",
                      f"TPA cashless override on {cov_d['status']} coverage #{cov_d['coverage_id']}: {override_reason.strip()}", actor)
        else:
            raise ValidationError(f"Cashless billing blocked: {block_reason}", field="coverage_id")

    req_preauth = bool(is_ipd)
    if package_id:
        r_pre = conn.execute(
            "SELECT requires_preauth FROM scheme_package_rules WHERE active = 1 AND package_id = ? AND coverage_type = ? LIMIT 1",
            (int(package_id), cov_d["coverage_type"]),
        ).fetchone()
        if r_pre and r_pre["requires_preauth"]:
            req_preauth = True
    if enforce_gates and req_preauth and not (pre_auth_number or "").strip():
        raise ValidationError("Pre-auth number is required for IPD / pre-auth cashless billing", field="pre_auth_number")

    room_limit = cov_d.get("room_rent_limit_per_day")
    room_excess = 0.0
    if room_limit is not None and float(room_limit) > 0 and room_amt > 0:
        allowed_room = round(float(room_limit) * room_days, 2)
        if room_amt > allowed_room:
            room_excess = round(room_amt - allowed_room, 2)

    ctype = cov_d["coverage_type"]
    co_pay_pct = float(cov_d.get("co_pay_percent") or 0.0)
    co_pay_amt = 0.0
    insurer_share = 0.0

    if ctype == "Self":
        insurer_share = 0.0
    elif ctype == "PM-JAY (Ayushman Bharat)":
        insurer_share = round(min(total_bill - non_payable_amt, package_amt), 2)
        if cov_d.get("sum_insured") is not None and float(cov_d["sum_insured"]) > 0:
            insurer_share = min(insurer_share, float(cov_d["sum_insured"]))
    else:
        payable_pool = max(0.0, round(total_bill - non_payable_amt - room_excess, 2))
        co_pay_amt = round(payable_pool * co_pay_pct / 100.0, 2)
        insurer_share = round(max(0.0, payable_pool - co_pay_amt), 2)
        cap = None
        if cov_d.get("sum_insured") is not None and float(cov_d["sum_insured"]) > 0:
            cap = float(cov_d["sum_insured"])
        if approved_preauth is not None and float(approved_preauth) > 0:
            cap = min(cap, float(approved_preauth)) if cap is not None else float(approved_preauth)
        if cap is not None:
            insurer_share = min(insurer_share, cap)

    insurer_share = round(max(0.0, insurer_share), 2)
    patient_share = round(max(0.0, total_bill - insurer_share), 2)

    # Distribute insurer_amount across payable lines proportionally
    rem_ins = insurer_share
    for ln in norm_lines:
        if not ln["is_payable"] or ln["amount"] <= 0 or rem_ins <= 0:
            ln["insurer_amount"] = 0.0
            ln["patient_amount"] = ln["amount"]
            continue
        if ctype == "PM-JAY (Ayushman Bharat)" and not ln["is_package_item"]:
            ln["insurer_amount"] = 0.0
            ln["patient_amount"] = ln["amount"]
            continue
        take = min(ln["amount"], rem_ins)
        if ctype != "PM-JAY (Ayushman Bharat)" and co_pay_pct > 0:
            take = min(take, round(ln["amount"] * (100.0 - co_pay_pct) / 100.0, 2))
        ln["insurer_amount"] = round(take, 2)
        ln["patient_amount"] = round(max(0.0, ln["amount"] - ln["insurer_amount"]), 2)
        rem_ins = round(max(0.0, rem_ins - ln["insurer_amount"]), 2)

    sum_ins = cov_d.get("sum_insured")
    rem_sum_ins = round(max(0.0, float(sum_ins) - insurer_share), 2) if (sum_ins is not None and float(sum_ins) > 0) else None

    return {
        "total_bill": total_bill,
        "insurer_share": insurer_share,
        "co_pay_amount": co_pay_amt,
        "non_payable_amount": non_payable_amt,
        "room_rent_excess": room_excess,
        "patient_share": patient_share,
        "remaining_sum_insured": rem_sum_ins,
        "payer_type": ctype,
        "coverage": cov_d,
        "cashless_blocked": blocked,
        "block_reason": block_reason,
        "requires_preauth": req_preauth,
        "lines": norm_lines,
    }


def preview_bill_coverage(data: dict) -> dict:
    """Read-only preview wrapper calling calculate_coverage_breakdown without DB writes."""
    conn = get_connection()
    try:
        lines = list(data.get("lines") or [])
        if not lines:
            if float(data.get("consultation_charges") or 0) > 0:
                lines.append({"item_type": "Consultation", "description": "Consultation Fee", "amount": float(data["consultation_charges"]), "is_payable": True})
            if float(data.get("room_charges") or 0) > 0:
                lines.append({"item_type": "Room", "description": "Room Charges", "amount": float(data["room_charges"]), "quantity": float(data.get("room_days") or 1), "is_payable": True})
            if float(data.get("medicine_charges") or 0) > 0:
                lines.append({"item_type": "Procedure", "description": "Procedures / Lab / Radiology", "amount": float(data["medicine_charges"]), "is_payable": True})
            if data.get("package_id"):
                prow = conn.execute("SELECT package_name, price FROM health_packages WHERE package_id = ?", (int(data["package_id"]),)).fetchone()
                if prow:
                    lines.append({"item_type": "Package", "description": prow["package_name"], "amount": float(prow["price"]), "is_payable": True, "is_package_item": True})
        res = calculate_coverage_breakdown(
            conn,
            lines=lines,
            coverage_id=data.get("coverage_id"),
            package_id=data.get("package_id"),
            patient_id=data.get("patient_id"),
            is_ipd=bool(data.get("is_ipd")),
            pre_auth_number=data.get("pre_auth_number") or "",
            approved_preauth=data.get("approved_preauth"),
            enforce_gates=False,
        )
        res.pop("coverage", None)
        return res
    finally:
        conn.close()


CLAIM_STATUS_TRANSITIONS = {
    "Draft": {"Pre-auth requested", "Claim submitted", "Submitted"},
    "Pre-auth requested": {"Pre-auth approved", "Query", "Rejected"},
    "Pre-auth approved": {"Claim submitted", "Submitted", "Query", "Rejected"},
    "Query": {"Pre-auth requested", "Pre-auth approved", "Claim submitted", "Rejected"},
    "Claim submitted": {"Settled", "Partially settled", "Rejected"},
    "Submitted": {"Pre-auth requested", "Pre-auth approved", "Claim submitted", "Settled", "Partially settled", "Rejected", "In Review"},
    "In Review": {"Settled", "Partially settled", "Rejected"},
    "Partially settled": {"Settled"},
    "Settled": set(),
    "Rejected": set(),
}


def update_claim_checklist(claim_id: int, checklist: dict, actor: str) -> dict:
    conn = get_connection()
    try:
        row = conn.execute("SELECT claim_id FROM insurance_claims WHERE claim_id = ?", (int(claim_id),)).fetchone()
        if not row:
            raise ValidationError("Claim not found", field="claim_id")
        conn.execute("UPDATE insurance_claims SET checklist_json = ? WHERE claim_id = ?", (json.dumps(checklist or {}), int(claim_id)))
        log_audit(conn, "insurance_claims", int(claim_id), "UPDATE", f"Updated document checklist on claim #{claim_id}", actor)
        conn.commit()
        return dict(conn.execute("SELECT * FROM insurance_claims WHERE claim_id = ?", (int(claim_id),)).fetchone())
    finally:
        conn.close()


def transition_claim_status(claim_id: int, new_status: str, data: dict, actor: str) -> dict:
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM insurance_claims WHERE claim_id = ?", (int(claim_id),)).fetchone()
        if not row:
            raise ValidationError("Claim not found", field="claim_id")
        cur_status = row["claim_status"]
        allowed = CLAIM_STATUS_TRANSITIONS.get(cur_status, set())
        if new_status != cur_status and new_status not in allowed:
            raise ValidationError(f"Invalid claim transition '{cur_status}' -> '{new_status}'", field="claim_status")

        if new_status in ("Claim submitted", "Submitted"):
            settings = get_billing_policy_settings(conn)
            req_docs = [d["key"] for d in (settings.get("claim_document_checklist") or []) if d.get("mandatory")]
            try:
                chk = json.loads(row["checklist_json"] or "{}")
            except Exception:
                chk = {}
            missing = [k for k in req_docs if not chk.get(k)]
            if missing:
                raise ValidationError(f"Cannot submit claim: mandatory checklist documents missing ({', '.join(missing)})", field="checklist")

        now_ts = _now()
        updates = ["claim_status = ?"]
        params = [new_status]
        if new_status == "Pre-auth requested":
            updates.append("preauth_requested_amount = ?")
            params.append(float(data.get("preauth_requested_amount") or row["claim_amount"] or 0))
            updates.append("pre_auth_status = 'Pending'")
        elif new_status == "Pre-auth approved":
            app_amt = float(data.get("preauth_approved_amount") or data.get("approved_amount") or row["claim_amount"] or 0)
            enh_amt = float(data.get("preauth_enhancement_amount") or 0)
            updates.extend(["preauth_approved_amount = ?", "approved_amount = ?", "preauth_enhancement_amount = ?", "pre_auth_status = 'Approved'"])
            params.extend([app_amt, app_amt, enh_amt])
            if data.get("pre_auth_number"):
                updates.append("pre_auth_number = ?")
                params.append(data["pre_auth_number"])
        elif new_status == "Query":
            updates.append("pre_auth_status = 'Queried'")
        elif new_status in ("Claim submitted", "Submitted"):
            updates.append("submission_date = COALESCE(submission_date, ?)")
            params.append(now_ts[:10])
        elif new_status == "Rejected":
            updates.append("pre_auth_status = 'Rejected'")

        params.append(int(claim_id))
        conn.execute(f"UPDATE insurance_claims SET {', '.join(updates)} WHERE claim_id = ?", tuple(params))
        conn.execute(
            "INSERT INTO claim_status_history (claim_id, from_status, to_status, changed_by, changed_at, note) VALUES (?,?,?,?,?,?)",
            (int(claim_id), cur_status, new_status, actor, now_ts, (data.get("note") or "").strip()),
        )
        log_audit(conn, "insurance_claims", int(claim_id), "UPDATE", f"Claim #{claim_id}: {cur_status} -> {new_status}", actor)
        conn.commit()
        return dict(conn.execute("SELECT * FROM insurance_claims WHERE claim_id = ?", (int(claim_id),)).fetchone())
    finally:
        conn.close()


def record_claim_settlement(claim_id: int, data: dict, actor: str) -> dict:
    utr = (data.get("utr_reference") or "").strip()
    settled_amt = float(data.get("settled_amount") or data.get("approved_amount") or 0)
    ded_amt = float(data.get("deduction_amount") or 0)
    ded_reason = (data.get("deduction_reason") or "").strip()
    if settled_amt < 0 or not utr:
        raise ValidationError("settled_amount (>=0) and utr_reference are required", field="utr_reference")
    if ded_amt > 0 and not ded_reason:
        raise ValidationError("deduction_reason is required when deduction_amount > 0", field="deduction_reason")

    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM insurance_claims WHERE claim_id = ?", (int(claim_id),)).fetchone()
        if not row:
            raise ValidationError("Claim not found", field="claim_id")
        cur_status = row["claim_status"]
        new_status = "Partially settled" if (settled_amt + ded_amt < float(row["claim_amount"] or 0) and data.get("partial")) else "Settled"
        now_ts = _now()
        conn.execute("""
            UPDATE insurance_claims
            SET claim_status = ?, approved_amount = ?, settled_amount = ?, utr_reference = ?,
                deduction_amount = ?, deduction_reason = ?, settled_date = ?
            WHERE claim_id = ?
        """, (new_status, settled_amt, settled_amt, utr, ded_amt, ded_reason, now_ts[:10], int(claim_id)))
        conn.execute(
            "INSERT INTO claim_status_history (claim_id, from_status, to_status, changed_by, changed_at, note) VALUES (?,?,?,?,?,?)",
            (int(claim_id), cur_status, new_status, actor, now_ts, f"UTR {utr}, settled {settled_amt}, deduction {ded_amt}"),
        )
        if row["bill_id"] and new_status == "Settled":
            b = conn.execute("SELECT bill_id, patient_share, payment_status FROM bills WHERE bill_id = ?", (row["bill_id"],)).fetchone()
            if b:
                paid_pat = conn.execute(
                    "SELECT COALESCE(SUM(amount), 0) FROM payments WHERE bill_id = ? AND status IN ('Paid','Partial')",
                    (b["bill_id"],),
                ).fetchone()[0] or 0.0
                if float(paid_pat) >= float(b["patient_share"] or 0):
                    conn.execute("UPDATE bills SET payment_status = 'Paid' WHERE bill_id = ?", (b["bill_id"],))
        log_audit(conn, "insurance_claims", int(claim_id), "UPDATE", f"Claim #{claim_id} {new_status} (UTR: {utr}, Settled: {settled_amt})", actor)
        conn.commit()
        return dict(conn.execute("SELECT * FROM insurance_claims WHERE claim_id = ?", (int(claim_id),)).fetchone())
    finally:
        conn.close()


def get_insurer_receivables_report() -> dict:
    conn = get_connection()
    try:
        today = datetime.now().date()
        rows = conn.execute("""
            SELECT claim_id, tpa_name, claim_amount, settled_amount, claim_status, submission_date
            FROM insurance_claims
            WHERE claim_status NOT IN ('Settled', 'Rejected')
        """).fetchall()
        by_insurer = {}
        buckets = {"0-30d": 0.0, "31-60d": 0.0, "61-90d": 0.0, ">90d": 0.0}
        for r in rows:
            ins = r["tpa_name"] or "Unknown"
            out_amt = round(max(0.0, float(r["claim_amount"] or 0) - float(r["settled_amount"] or 0)), 2)
            by_insurer[ins] = round(by_insurer.get(ins, 0.0) + out_amt, 2)
            sub = (r["submission_date"] or "")[:10]
            try:
                days = (today - datetime.strptime(sub, "%Y-%m-%d").date()).days if sub else 0
            except Exception:
                days = 0
            if days <= 30:
                buckets["0-30d"] = round(buckets["0-30d"] + out_amt, 2)
            elif days <= 60:
                buckets["31-60d"] = round(buckets["31-60d"] + out_amt, 2)
            elif days <= 90:
                buckets["61-90d"] = round(buckets["61-90d"] + out_amt, 2)
            else:
                buckets[">90d"] = round(buckets[">90d"] + out_amt, 2)
        return {
            "total_outstanding": round(sum(by_insurer.values()), 2),
            "by_insurer": [{"insurer": k, "outstanding": v} for k, v in sorted(by_insurer.items())],
            "ageing_buckets": buckets,
            "open_claim_count": len(rows),
        }
    finally:
        conn.close()


def list_all_coverages(status: str = None, coverage_type: str = None, provider: str = None,
                       q: str = None, expiring_days: int = None) -> dict:
    conn = get_connection()
    try:
        sql = """
            SELECT pc.*, p.full_name AS patient_name, p.uhid
            FROM patient_coverages pc
            JOIN patients p ON pc.patient_id = p.patient_id
            WHERE 1=1
        """
        params = []
        if status:
            sql += " AND pc.status = ?"
            params.append(status.strip())
        if coverage_type:
            sql += " AND pc.coverage_type = ?"
            params.append(coverage_type.strip())
        if provider:
            sql += " AND UPPER(pc.provider_name) LIKE UPPER(?)"
            params.append(f"%{provider.strip()}%")
        if q:
            like = f"%{q.strip()}%"
            sql += " AND (UPPER(p.full_name) LIKE UPPER(?) OR UPPER(p.uhid) LIKE UPPER(?))"
            params.extend([like, like])
        if expiring_days is not None:
            today = datetime.now().strftime("%Y-%m-%d")
            cutoff = (datetime.now() + timedelta(days=int(expiring_days))).strftime("%Y-%m-%d")
            sql += " AND pc.valid_to IS NOT NULL AND pc.valid_to >= ? AND pc.valid_to <= ?"
            params.extend([today, cutoff])
        sql += " ORDER BY CASE WHEN pc.status = 'Unverified' THEN 0 ELSE 1 END, pc.coverage_id DESC"

        rows = []
        for r in conn.execute(sql, tuple(params)).fetchall():
            d = dict(r)
            masked = mask_card_no(d.get("card_or_policy_no") or "")
            d["card_or_policy_masked"] = masked
            d["card_or_policy_no"] = masked
            rows.append(d)
        unverified_cnt = conn.execute("SELECT COUNT(*) AS c FROM patient_coverages WHERE status = 'Unverified'").fetchone()["c"]
        return {"coverages": rows, "unverified_count": int(unverified_cnt)}
    finally:
        conn.close()


def is_bill_authorized_for_diagnostics(conn, bill_id: int) -> tuple[bool, str]:
    """
    SR-LAB-05 authorization check for lab & radiology:
    Authorizes if bill is Paid, OR if bill is 'Insurance Pending' with a Verified, non-expired
    coverage (PM-JAY covered or cashless with approved pre-auth where required).
    Blocks unpaid self-pay bills and bills with expired or unverified coverage cards.
    """
    bill = conn.execute("SELECT * FROM bills WHERE bill_id = ?", (int(bill_id),)).fetchone()
    if not bill:
        return False, f"Linked bill #{bill_id} is missing"
    b = dict(bill)
    if b.get("payment_status") == "Paid":
        return True, "Bill Paid"

    if b.get("payment_status") == "Insurance Pending" and b.get("coverage_id"):
        cov = conn.execute("SELECT * FROM patient_coverages WHERE coverage_id = ?", (b["coverage_id"],)).fetchone()
        if not cov:
            return False, f"Linked coverage #{b['coverage_id']} not found"
        today = datetime.now().strftime("%Y-%m-%d")
        is_expired = (cov["status"] == "Expired") or bool(cov["valid_to"] and cov["valid_to"] < today)
        if is_expired or cov["status"] != "Verified":
            return False, f"Cashless coverage is {cov['status']}" + (" (expired)" if is_expired else " (unverified)")

        claim = conn.execute(
            "SELECT pre_auth_status, pre_auth_number, claim_status FROM insurance_claims WHERE bill_id = ? ORDER BY claim_id DESC LIMIT 1",
            (int(bill_id),),
        ).fetchone()
        if claim and claim["pre_auth_status"] == "Rejected":
            return False, "Insurance pre-auth was rejected"

        if cov["coverage_type"] == "PM-JAY (Ayushman Bharat)" and float(b.get("insurer_share") or 0) > 0:
            return True, "PM-JAY covered"

        # If patient is currently admitted (IPD), require approved pre-auth
        is_ipd = bool(conn.execute("SELECT 1 FROM admissions WHERE patient_id = ? AND status = 'Admitted' LIMIT 1", (b["patient_id"],)).fetchone())
        if is_ipd and (not claim or (claim["pre_auth_status"] != "Approved" and not claim["pre_auth_number"])):
            return False, "Approved pre-auth required for IPD cashless diagnostics"

        return True, "Verified cashless insurance"

    return False, f"Linked bill #{bill_id} is unpaid (Status: {b.get('payment_status')})"
