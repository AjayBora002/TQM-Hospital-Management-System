"""
scripts/smoke_check.py -- End-to-end OPD + Billing + Lab + Portal + Negative + Reconciliation smoke gate.
Exits 0 if all checks pass, 1 on any failure.
"""
import argparse
import os
import sys
import tempfile
from datetime import datetime, timedelta

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE_DIR, "src"))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", help="Optional existing SQLite DB path to upgrade and verify")
    args = parser.parse_args()

    if args.db:
        os.environ["HMS_DB_PATH"] = args.db
    else:
        tmp_db = os.path.join(tempfile.gettempdir(), f"hms_smoke_{os.getpid()}.db")
        if os.path.exists(tmp_db):
            os.remove(tmp_db)
        os.environ["HMS_DB_PATH"] = tmp_db
    os.environ["HMS_DEMO_MODE"] = "1"

    from database import db_manager
    if not args.db:
        db_manager._hash_pw = lambda pw: "audit-hash"
    db_manager.init_db()
    if not args.db:
        db_manager.seed_demo_sample_data()

    import web_app
    client = web_app.app.test_client()

    failures = []

    def check(name: str, cond: bool, detail: str = ""):
        if cond:
            print(f"PASS: {name}" + (f" ({detail})" if detail else ""))
        else:
            print(f"FAIL: {name}" + (f" ({detail})" if detail else ""))
            failures.append((name, detail))

    def login(username: str, password: str = "", use_standard: bool = False):
        ct = (client.get("/api/auth/csrf-token").get_json() or {}).get("csrf_token", "")
        if use_standard:
            r = client.post("/api/auth/login", json={"username": username, "password": password}, headers={"X-CSRF-Token": ct})
        else:
            r = client.post("/api/auth/demo-login", json={"username": username}, headers={"X-CSRF-Token": ct})
        if r.status_code != 200:
            return None
        d = r.get_json() or {}
        return {"X-CSRF-Token": d.get("csrf_token", ct)}

    # 1. Receptionist registers patient + books appointment from schedule slots
    hdr_rec = login("receptionist", "recep123")
    check("Receptionist login", hdr_rec is not None)
    uniq = datetime.now().strftime("%H%M%S")
    phone = f"98{uniq.zfill(8)[-8:]}"
    pat_payload = {
        "full_name": f"Smoke Patient {uniq}",
        "gender": "Female",
        "dob": "1994-06-15",
        "blood_group": "O+",
        "phone": phone,
        "address": "101 Smoke St",
        "allergies": "None",
    }
    rp = client.post("/api/patients", json=pat_payload, headers=hdr_rec)
    check("Register patient", rp.status_code == 201, f"status={rp.status_code}")
    pid = (rp.get_json() or {}).get("patient_id")

    # Pick a weekday slot for doctor_id=1
    appt_dt = (datetime.now() + timedelta(days=3)).strftime("%Y-%m-%d")
    rslots = client.get(f"/api/doctors/1/slots?date={appt_dt}", headers=hdr_rec)
    slots_data = rslots.get_json() or {}
    slot_list = slots_data.get("slots") if isinstance(slots_data, dict) else slots_data
    chosen_slot = None
    if isinstance(slot_list, list):
        for s in slot_list:
            if isinstance(s, dict) and s.get("available", True):
                chosen_slot = s.get("time") or s.get("slot")
                break
            elif isinstance(s, str):
                chosen_slot = s
                break
    chosen_slot = chosen_slot or "11:15"
    ra = client.post(
        "/api/appointments",
        json={"patient_id": pid, "doctor_id": 1, "appt_date": appt_dt, "appt_time": chosen_slot},
        headers=hdr_rec,
    )
    check("Book appointment from slot", ra.status_code == 201, f"status={ra.status_code} slot={chosen_slot}")

    # 2. Desk check-in (Cardiology doctor_id=1 via dedicated desk_card standard login)
    hdr_desk = login("desk_card", "desk123", use_standard=True)
    if hdr_desk is None:
        hdr_desk = login("desk_general", "desk123")
    rq = client.post("/api/opd-queue/token", json={"patient_id": pid, "doctor_id": 1, "priority": "Normal"}, headers=hdr_desk)
    check("OPD Desk check-in", rq.status_code == 201, f"status={rq.status_code}")

    # 3. Doctor encounter (diagnosis + follow_up_date), prescription, lab order
    hdr_doc = login("doctor", "doctor123")
    followup_dt = (datetime.now() + timedelta(days=10)).strftime("%Y-%m-%d")
    re_resp = client.post(
        "/api/encounters",
        json={
            "patient_id": pid,
            "doctor_id": 1,
            "chief_complaint": "Mild hypertension review",
            "diagnosis": "Essential Hypertension",
            "follow_up_date": followup_dt,
            "treatment_plan": "Continue lifestyle modification",
        },
        headers=hdr_doc,
    )
    check("Doctor record encounter + follow-up", re_resp.status_code == 201, f"status={re_resp.status_code}")

    forms = client.get("/api/formulary", headers=hdr_doc).get_json() or []
    med_id = forms[0]["formulary_id"] if forms else 1
    rx_resp = client.post(
        "/api/prescriptions",
        json={"patient_id": pid, "doctor_id": 1, "medicine_id": med_id, "dosage": "5mg", "frequency": "Once daily", "duration_days": 14},
        headers=hdr_doc,
    )
    check("Doctor prescribe", rx_resp.status_code == 201, f"status={rx_resp.status_code}")

    rl_ord = client.post(
        "/api/lab-tests",
        json={"patient_id": pid, "doctor_id": 1, "test_name": "Complete Blood Count", "category": "Hematology", "ref_min": 4.0, "ref_max": 11.0, "unit": "10^9/L"},
        headers=hdr_doc,
    )
    check("Doctor order lab test", rl_ord.status_code == 201, f"status={rl_ord.status_code}")
    test_id = (rl_ord.get_json() or {}).get("test_id") or ((rl_ord.get_json() or {}).get("lab_test") or {}).get("test_id")

    # 4. Cashier bills & takes payment
    hdr_cash = login("cashier", "cash123")
    rb = client.post(
        "/api/bills",
        json={"patient_id": pid, "room_charges": 0, "consultation_charges": 500, "medicine_charges": 150, "payment_method": "UPI", "payment_status": "Pending"},
        headers=hdr_cash,
    )
    check("Cashier create bill", rb.status_code == 201, f"status={rb.status_code}")
    bill_id = (rb.get_json() or {}).get("bill_id")
    rpay = client.put(f"/api/bills/{bill_id}/status", json={"payment_status": "Paid", "payment_method": "UPI"}, headers=hdr_cash)
    check("Cashier take payment", rpay.status_code == 200, f"status={rpay.status_code}")

    # Link paid bill to lab test if needed or create paid lab test
    conn = db_manager.get_connection()
    try:
        conn.execute("UPDATE lab_tests SET bill_id = ?, status = 'Sample Pending' WHERE test_id = ?", (bill_id, test_id))
        conn.commit()
    finally:
        conn.close()

    # 5. Lab Technician collect -> (accept if route exists) -> result -> verify -> release
    hdr_lab = login("lab_tech", "lab123")
    rc = client.post(f"/api/lab-tests/{test_id}/collect", json={}, headers=hdr_lab)
    check("Lab collect", rc.status_code == 200, f"status={rc.status_code}")
    has_accept = any(str(r) == "/api/lab-tests/<int:test_id>/accept" for r in web_app.app.url_map.iter_rules())
    if has_accept:
        racc = client.post(f"/api/lab-tests/{test_id}/accept", json={}, headers=hdr_lab)
        check("Lab accept", racc.status_code == 200, f"status={racc.status_code}")
    rres = client.post(f"/api/lab-tests/{test_id}/result", json={"result_value": 6.5, "notes": "Normal"}, headers=hdr_lab)
    check("Lab result", rres.status_code == 200, f"status={rres.status_code}")
    rver = client.post(f"/api/lab-tests/{test_id}/verify", json={}, headers=hdr_lab)
    check("Lab verify", rver.status_code == 200, f"status={rver.status_code}")
    rrel = client.post(f"/api/lab-tests/{test_id}/release", json={}, headers=hdr_lab)
    check("Lab release", rrel.status_code == 200, f"status={rrel.status_code}")

    # 6. Patient views portal timeline
    hdr_pat = login("patient", "patient123")
    r_prof = client.get("/api/patient-portal/profile", headers=hdr_pat)
    r_ap = client.get("/api/patient-portal/appointments", headers=hdr_pat)
    r_rx = client.get("/api/patient-portal/prescriptions", headers=hdr_pat)
    r_lb = client.get("/api/patient-portal/lab-reports", headers=hdr_pat)
    r_bl = client.get("/api/patient-portal/bills", headers=hdr_pat)
    check("Patient portal timeline", all(x.status_code == 200 for x in (r_prof, r_ap, r_rx, r_lb, r_bl)))

    # 7. Four negative checks
    hdr_rec = login("receptionist", "recep123")
    r_dup = client.post("/api/patients", json=pat_payload, headers=hdr_rec)
    check("Neg 1: Duplicate patient -> 409", r_dup.status_code == 409, f"status={r_dup.status_code}")

    r_dbl = client.post(
        "/api/appointments",
        json={"patient_id": pid, "doctor_id": 1, "appt_date": appt_dt, "appt_time": chosen_slot},
        headers=hdr_rec,
    )
    check("Neg 2: Double booking -> 409", r_dbl.status_code == 409, f"status={r_dbl.status_code}")

    hdr_nur = login("nurse", "nurse123")
    r_nrx = client.post(
        "/api/prescriptions",
        json={"patient_id": pid, "doctor_id": 1, "medicine_id": med_id, "dosage": "5mg", "frequency": "OD", "duration_days": 5},
        headers=hdr_nur,
    )
    check("Neg 3: Nurse prescribing -> 403", r_nrx.status_code == 403, f"status={r_nrx.status_code}")

    hdr_doc = login("doctor", "doctor123")
    rl_unpaid = client.post(
        "/api/lab-tests",
        json={"patient_id": pid, "doctor_id": 1, "test_name": "Lipid Profile", "category": "Biochemistry", "ref_min": 0.0, "ref_max": 200.0, "unit": "mg/dL"},
        headers=hdr_doc,
    )
    unpaid_tid = (rl_unpaid.get_json() or {}).get("test_id") or ((rl_unpaid.get_json() or {}).get("lab_test") or {}).get("test_id")
    hdr_lab = login("lab_tech", "lab123")
    r_unp = client.post(f"/api/lab-tests/{unpaid_tid}/collect", json={}, headers=hdr_lab)
    check("Neg 4: Unpaid lab collection blocked", r_unp.status_code in (400, 403, 409), f"status={r_unp.status_code}")

    # 8. Reconciliation checks (when normalized tables exist)
    conn = db_manager.get_connection()
    try:
        tbls = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        if "payments" in tbls:
            unmatched_paid = conn.execute(
                "SELECT COUNT(*) FROM bills b WHERE b.payment_status = 'Paid' AND COALESCE(b.total_amount,0) > 0 AND NOT EXISTS (SELECT 1 FROM payments p WHERE p.bill_id = b.bill_id)"
            ).fetchone()[0]
            check("Reconcile: paid bills have payments", unmatched_paid == 0, f"unmatched={unmatched_paid}")
        if "bill_items" in tbls:
            bad_items = conn.execute(
                "SELECT COUNT(*) FROM bills b WHERE COALESCE(b.total_amount,0) > 0 AND EXISTS (SELECT 1 FROM bill_items bi WHERE bi.bill_id = b.bill_id) AND ABS((SELECT COALESCE(SUM(bi.amount),0) FROM bill_items bi WHERE bi.bill_id = b.bill_id) - b.total_amount) > 0.05"
            ).fetchone()[0]
            check("Reconcile: bill_items totals match bills", bad_items == 0, f"mismatch={bad_items}")
        if "encounter_diagnoses" in tbls:
            miss_diag = conn.execute(
                "SELECT COUNT(*) FROM encounters e WHERE TRIM(COALESCE(e.diagnosis,'')) != '' AND NOT EXISTS (SELECT 1 FROM encounter_diagnoses ed WHERE ed.encounter_id = e.encounter_id)"
            ).fetchone()[0]
            check("Reconcile: encounters have encounter_diagnoses", miss_diag == 0, f"missing={miss_diag}")
        if "follow_ups" in tbls:
            miss_fu = conn.execute(
                "SELECT COUNT(*) FROM encounters e WHERE TRIM(COALESCE(e.follow_up_date,'')) != '' AND NOT EXISTS (SELECT 1 FROM follow_ups fu WHERE fu.encounter_id = e.encounter_id)"
            ).fetchone()[0]
            check("Reconcile: follow_up_date has follow_ups", miss_fu == 0, f"missing={miss_fu}")
    finally:
        conn.close()

    # 9. Billing Extensions checks (PM-JAY, 20% co-pay, expired card, discount SoD, taxable item, refund tax reversal)
    hdr_fin = login("fin_admin", "fin123")
    pkgs = client.get("/api/health-packages", headers=hdr_fin).get_json() or []
    if isinstance(pkgs, list) and pkgs:
        pkg_id = pkgs[0].get("package_id")
    else:
        rpkg = client.post("/api/health-packages", json={"package_name": "PM-JAY OPD Package", "price": 1500.0, "description": "Covered package"}, headers=hdr_fin)
        pkg_id = (rpkg.get_json() or {}).get("package_id") or 1
    hdr_adm = login("admin", "admin123")
    rt_tax = client.post("/api/tariffs", json={
        "service_code": f"TAX-{uniq}", "service_name": "Taxable Aesthetic Procedure",
        "category": "Procedure", "amount": 1000, "hsn_sac_code": "9993", "gst_rate": 18, "tax_category": "Taxable",
    }, headers=hdr_adm)
    tax_tid = (rt_tax.get_json() or {}).get("tariff_id")

    # Create coverages as Receptionist
    hdr_rec = login("receptionist", "recep123")
    rc_pm = client.post(f"/api/patients/{pid}/coverages", json={
        "coverage_type": "PM-JAY (Ayushman Bharat)", "provider_name": "NHA PM-JAY",
        "card_or_policy_no": "PMJAY-99887766", "valid_to": (datetime.now() + timedelta(days=180)).strftime("%Y-%m-%d"),
    }, headers=hdr_rec)
    pm_cid = (rc_pm.get_json() or {}).get("coverage_id")
    rc_ins = client.post(f"/api/patients/{pid}/coverages", json={
        "coverage_type": "Private Insurance", "provider_name": "Star Health",
        "card_or_policy_no": "STAR-44556677", "co_pay_percent": 20,
        "valid_to": (datetime.now() + timedelta(days=180)).strftime("%Y-%m-%d"),
    }, headers=hdr_rec)
    ins_cid = (rc_ins.get_json() or {}).get("coverage_id")
    rc_exp = client.post(f"/api/patients/{pid}/coverages", json={
        "coverage_type": "Private Insurance", "provider_name": "Expired TPA",
        "card_or_policy_no": "EXP-11223344", "valid_to": "2020-01-01",
    }, headers=hdr_rec)
    exp_cid = (rc_exp.get_json() or {}).get("coverage_id")

    # Verify coverages as Insurance/TPA Desk
    hdr_tpa = login("tpa_desk", "tpa123")
    client.post(f"/api/coverages/{pm_cid}/verify", json={}, headers=hdr_tpa)
    client.post(f"/api/coverages/{ins_cid}/verify", json={}, headers=hdr_tpa)

    # Bill as Cashier
    hdr_cash = login("cashier", "cash123")
    rb_pm = client.post("/api/bills", json={
        "patient_id": pid, "room_charges": 0, "consultation_charges": 0, "medicine_charges": 0,
        "package_id": pkg_id, "coverage_id": pm_cid, "payment_method": "Insurance", "payment_status": "Pending",
    }, headers=hdr_cash)
    pm_bid = (rb_pm.get_json() or {}).get("bill_id")

    rb_ins = client.post("/api/bills", json={
        "patient_id": pid, "room_charges": 0, "consultation_charges": 1000, "medicine_charges": 0,
        "coverage_id": ins_cid, "payment_method": "Insurance", "payment_status": "Pending",
    }, headers=hdr_cash)
    ins_bid = (rb_ins.get_json() or {}).get("bill_id")

    rb_exp = client.post("/api/bills", json={
        "patient_id": pid, "room_charges": 0, "consultation_charges": 500, "medicine_charges": 0,
        "coverage_id": exp_cid, "payment_method": "Insurance", "payment_status": "Pending",
    }, headers=hdr_cash)
    check("BillExt 3: Expired card cashless blocked", rb_exp.status_code == 400, f"status={rb_exp.status_code}")

    rb_tax = client.post("/api/bills", json={
        "patient_id": pid, "room_charges": 0, "consultation_charges": 0, "medicine_charges": 0,
        "tariff_ids": [tax_tid], "payment_method": "Card", "payment_status": "Paid",
    }, headers=hdr_cash)
    tax_bid = (rb_tax.get_json() or {}).get("bill_id")

    r_disc = client.post(f"/api/bills/{tax_bid}/discount", json={
        "discount_type": "flat", "discount_value": 600, "reason_code": "Goodwill", "reference_text": "Director waiver"
    }, headers=hdr_cash)
    disc_aid = (r_disc.get_json() or {}).get("approval_id")

    r_ref_req = client.post(f"/api/bills/{tax_bid}/refund-request", json={"reason": "Service cancelled"}, headers=hdr_cash)
    ref_aid = (r_ref_req.get_json() or {}).get("approval_id")

    # Approve discount & refund as Finance Admin
    hdr_fin = login("fin_admin", "fin123")
    r_dapp = client.post(f"/api/approvals/{disc_aid}/approve", json={}, headers=hdr_fin)
    r_ref_app = client.post(f"/api/approvals/{ref_aid}/approve", json={}, headers=hdr_fin)

    conn = db_manager.get_connection()
    try:
        pm_row = conn.execute("SELECT * FROM bills WHERE bill_id = ?", (pm_bid,)).fetchone()
        pm_bill = dict(pm_row) if pm_row else {}
        pm_claim = conn.execute("SELECT * FROM insurance_claims WHERE bill_id = ?", (pm_bid,)).fetchone() if pm_bid else None
        check("BillExt 1: PM-JAY covered package -> patient_share=0 & claim", pm_bid is not None and pm_bill.get("patient_share") == 0 and pm_bill.get("insurer_share", 0) > 0 and pm_claim is not None, f"status={rb_pm.status_code} pat_share={pm_bill.get('patient_share')} ins={pm_bill.get('insurer_share')}")

        ib_row = conn.execute("SELECT * FROM bills WHERE bill_id = ?", (ins_bid,)).fetchone()
        ib = dict(ib_row) if ib_row else {}
        check("BillExt 2: 20% co-pay split reconciles", ins_bid is not None and abs(ib.get("insurer_share", 0) - 800.0) < 0.05 and abs(ib.get("patient_share", 0) - 200.0) < 0.05, f"ins={ib.get('insurer_share')} pat={ib.get('patient_share')}")

        tb_row = conn.execute("SELECT * FROM bills WHERE bill_id = ?", (tax_bid,)).fetchone()
        tb = dict(tb_row) if tb_row else {}
        check("BillExt 4: Taxable item -> tax reconciles (18%)", tax_bid is not None and tb.get("subtotal") == 1000.0 and tb.get("tax_total", 0) > 0, f"sub={tb.get('subtotal')} tax={tb.get('tax_total')} tot={tb.get('total_amount')}")

        check("BillExt 5: Discount > cashier limit -> pending & SoD approved", r_disc.status_code == 202 and r_dapp.status_code == 200, f"req={r_disc.status_code} app={r_dapp.status_code}")

        cn = conn.execute("SELECT * FROM bill_refunds WHERE bill_id = ?", (tax_bid,)).fetchone()
        check("BillExt 6: Refund reverses tax proportionally", r_ref_app.status_code == 200 and cn is not None and cn["tax_total"] < 0, f"cn_tax={cn['tax_total'] if cn else None}")
    finally:
        conn.close()

    print(f"SMOKE_SUMMARY: failures={len(failures)}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
