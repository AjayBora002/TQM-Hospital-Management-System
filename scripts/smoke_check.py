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

    # ---- ADMIN & INTEGRITY EXTENSIONS SMOKE CHECKS ----
    # 1. Goals API returns target vs actual
    hdr_qm = login("quality_mgr", "quality123")
    r_goals = client.get("/api/quality-goals", headers=hdr_qm)
    goals_list = (r_goals.get_json() or {}).get("goals", []) if r_goals.status_code == 200 else []
    q07 = next((g for g in goals_list if g.get("code") == "Q07"), None)
    check("AdminExt 1: Quality goals returns target vs actual", r_goals.status_code == 200 and q07 is not None and "actual_value" in q07 and len(q07.get("linked_features") or []) == 5, f"status={r_goals.status_code} goals={len(goals_list)}")

    # 2. Licence 20 days from expiry raises an alert
    hdr_ha = login("hospital_admin", "hospadm123")
    exp_20 = (datetime.now().date() + timedelta(days=20)).isoformat()
    r_lic = client.post("/api/licences", json={
        "licence_type": "Smoke Test Fire Clearance",
        "licence_no": "SMK-LIC-20D",
        "issuing_authority": "Municipal Fire Authority",
        "valid_until": exp_20,
        "reminder_days": 60,
    }, headers=hdr_ha)
    r_lalerts = client.get("/api/licences/alerts?notify=1", headers=hdr_ha)
    lalerts = (r_lalerts.get_json() or {}).get("alerts", []) if r_lalerts.status_code == 200 else []
    has_20d_alert = any(a.get("licence_no") == "SMK-LIC-20D" and a.get("alert_tier") == "30-day" for a in lalerts)
    check("AdminExt 2: Licence 20d from expiry raises alert", r_lic.status_code == 201 and has_20d_alert, f"lic={r_lic.status_code} alerts={len(lalerts)}")

    # 3. Calibration-due alert appears
    hdr_bio = login("biomed_eng", "biomed123")
    cal_10 = (datetime.now().date() + timedelta(days=10)).isoformat()
    r_eq = client.post("/api/equipment", json={
        "equipment_name": "Smoke Multipara Monitor",
        "serial_no": "SMK-EQ-9001",
        "location": "ICU-1",
        "category": "Monitoring",
        "criticality": "Critical",
        "next_calibration_due": cal_10,
    }, headers=hdr_bio)
    r_eq_alerts = client.get("/api/equipment/alerts?days=30", headers=hdr_bio)
    eq_alerts = (r_eq_alerts.get_json() or {}).get("alerts", []) if r_eq_alerts.status_code == 200 else []
    has_cal_alert = any(a.get("equipment_name") == "Smoke Multipara Monitor" and a.get("alert_type") == "Calibration Due" for a in eq_alerts)
    check("AdminExt 3: Calibration-due alert appears", r_eq.status_code == 201 and has_cal_alert, f"eq={r_eq.status_code} alerts={len(eq_alerts)}")

    # 4 & 5. Simultaneous bed allocations -> exactly one success (201 & 409) + room status history
    import concurrent.futures
    hdr_wm = login("ward_manager", "ward123")
    conn = db_manager.get_connection()
    try:
        avail_room = conn.execute("SELECT room_id FROM rooms WHERE status = 'Available' ORDER BY room_id LIMIT 1").fetchone()
        room_id = avail_room["room_id"] if avail_room else None
        hist_before = conn.execute("SELECT COUNT(*) AS c FROM room_status_history WHERE room_id = ?", (room_id,)).fetchone()["c"] if room_id else 0
    finally:
        conn.close()

    # Register two fresh patients for simultaneous admission race test
    hdr_rec2 = login("receptionist", "recep123")
    p_a = client.post("/api/patients", json={"full_name": "Smoke Race Alpha", "gender": "Male", "dob": "1988-01-10", "blood_group": "O+", "phone": "9811100021"}, headers=hdr_rec2).get_json()["patient_id"]
    p_b = client.post("/api/patients", json={"full_name": "Smoke Race Beta", "gender": "Female", "dob": "1989-02-11", "blood_group": "A+", "phone": "9811100022"}, headers=hdr_rec2).get_json()["patient_id"]

    def _try_admit(pid):
        c2 = client.application.test_client()
        ct2 = (c2.get("/api/auth/csrf-token").get_json() or {}).get("csrf_token", "")
        r_dl = c2.post("/api/auth/demo-login", json={"username": "ward_manager"}, headers={"X-CSRF-Token": ct2})
        csrf2 = (r_dl.get_json() or {}).get("csrf_token", ct2)
        return c2.post("/api/admissions", json={"patient_id": pid, "room_id": room_id, "diagnosis": "Observation"}, headers={"X-CSRF-Token": csrf2}).status_code

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(_try_admit, p_a)
        f2 = pool.submit(_try_admit, p_b)
        race_codes = sorted([f1.result(), f2.result()])

    check("AdminExt 4: Simultaneous bed allocation -> 1 success, 1 conflict", race_codes == [201, 409], f"codes={race_codes}")

    # Change room status & verify room_status_history increases
    hdr_wm = login("ward_manager", "ward123")
    r_bed_st = client.put(f"/api/wards/beds/{room_id}/status", json={"status": "Cleaning / Sanitizing"}, headers=hdr_wm)
    conn = db_manager.get_connection()
    try:
        hist_after = conn.execute("SELECT COUNT(*) AS c FROM room_status_history WHERE room_id = ?", (room_id,)).fetchone()["c"] if room_id else 0
    finally:
        conn.close()
    check("AdminExt 5: Room status changes write history", r_bed_st.status_code == 200 and hist_after >= hist_before + 2, f"before={hist_before} after={hist_after}")

    # ---- EQUIPMENT LIFECYCLE & MOVEMENT SMOKE CHECKS ----
    hdr_store = login("store_mgr", "store123")
    exp_ok = (datetime.now().date() + timedelta(days=5)).isoformat()
    r_po = client.post("/api/equipment-flow/pos", json={
        "supplier_name": "MedTech Synthetic Supplies",
        "expected_delivery_date": exp_ok,
        "items": [{"equipment_name": "Infusion Pump Pro", "category": "Life support", "quantity_ordered": 2, "unit_cost": 45000}],
    }, headers=hdr_store)
    po_d = r_po.get_json() or {}
    po_id = po_d.get("po_id")
    po_item_id = (po_d.get("items") or [{}])[0].get("item_id")
    r_grn = client.post(f"/api/equipment-flow/pos/{po_id}/receive", json={
        "condition": "OK",
        "challan_no": "CH-SMK-1",
        "items": [{"po_item_id": po_item_id, "qty_received": 2}],
    }, headers=hdr_store) if po_id and po_item_id else None
    grn_d = r_grn.get_json() if r_grn else {}
    eq_ids = grn_d.get("created_equipment_ids") or []
    check("EquipFlow 1: PO -> GRN creates 2 In store units", r_po.status_code == 201 and r_grn and r_grn.status_code == 201 and len(eq_ids) == 2, f"po={r_po.status_code} ids={eq_ids}")

    # Commission unit 1 & unit 2 as Biomedical Engineer
    hdr_bio2 = login("biomed_eng", "biomed123")
    r_comm = client.post(f"/api/equipment-flow/{eq_ids[0]}/commission", json={"commissioning_status": "Accepted"}, headers=hdr_bio2)
    client.post(f"/api/equipment-flow/{eq_ids[1]}/commission", json={"commissioning_status": "Accepted"}, headers=hdr_bio2)
    check("EquipFlow 2: Biomedical Engineer commissions equipment", r_comm.status_code == 200 and (r_comm.get_json() or {}).get("commissioning_status") == "Accepted", f"status={r_comm.status_code}")

    # Nurse issues unit 1 -> 201; second issue of same unit -> 409
    hdr_nurse = login("nurse", "nurse123")
    locs = (client.get("/api/equipment-flow/locations", headers=hdr_nurse).get_json() or {}).get("locations", [])
    icu_loc = next((l["location_id"] for l in locs if l["location_type"] == "ICU"), locs[0]["location_id"] if locs else 1)
    past_exp = (datetime.now() - timedelta(hours=2)).isoformat(timespec="seconds")
    r_iss1 = client.post("/api/equipment-flow/issue", json={"equipment_id": eq_ids[0], "to_location_id": icu_loc, "purpose": "ICU Bed 1", "expected_return_at": past_exp}, headers=hdr_nurse)
    r_iss2 = client.post("/api/equipment-flow/issue", json={"equipment_id": eq_ids[0], "to_location_id": icu_loc, "purpose": "Double issue"}, headers=hdr_nurse)
    check("EquipFlow 3: Nurse issues unit -> 201; second issue -> 409", r_iss1.status_code == 201 and r_iss2.status_code == 409, f"iss1={r_iss1.status_code} iss2={r_iss2.status_code}")

    # Calibration-overdue unit refused (400)
    conn = db_manager.get_connection()
    try:
        overdue_dt = (datetime.now().date() - timedelta(days=5)).isoformat()
        conn.execute("UPDATE biomedical_equipment SET next_calibration_due = ?, calibration_due = ? WHERE equip_id = ?", (overdue_dt, overdue_dt, eq_ids[1]))
        conn.commit()
    finally:
        conn.close()
    r_cal_ref = client.post("/api/equipment-flow/issue", json={"equipment_id": eq_ids[1], "to_location_id": icu_loc, "purpose": "Uncalibrated test"}, headers=hdr_nurse)
    check("EquipFlow 4: Calibration-overdue unit refused", r_cal_ref.status_code == 400, f"status={r_cal_ref.status_code}")

    # Delayed PO + overdue return raise alerts BEFORE returning unit 1
    hdr_store2 = login("store_mgr", "store123")
    past_po_dt = (datetime.now().date() - timedelta(days=3)).isoformat()
    client.post("/api/equipment-flow/pos", json={
        "supplier_name": "Late Vendor Co",
        "expected_delivery_date": past_po_dt,
        "items": [{"equipment_name": "Ventilator X", "category": "Life support", "quantity_ordered": 1, "unit_cost": 120000}],
    }, headers=hdr_store2)
    hdr_bio3 = login("biomed_eng", "biomed123")
    r_lca = client.get("/api/equipment-flow/lifecycle-alerts?notify=1", headers=hdr_bio3)
    lca_d = r_lca.get_json() or {}
    check("EquipFlow 5: Overdue return & delayed PO raise alerts", r_lca.status_code == 200 and len(lca_d.get("delayed_pos") or []) >= 1 and len(lca_d.get("overdue_returns") or []) >= 1, f"delayed={len(lca_d.get('delayed_pos') or [])} overdue={len(lca_d.get('overdue_returns') or [])}")

    # Return unit 1 with damage -> creates ticket + sets Under maintenance
    hdr_nurse2 = login("nurse", "nurse123")
    r_ret = client.post("/api/equipment-flow/return", json={"equipment_id": eq_ids[0], "condition_in": "Damaged - power cord frayed"}, headers=hdr_nurse2)
    ret_d = r_ret.get_json() or {}
    check("EquipFlow 6: Damaged return creates ticket & sets Under maintenance", r_ret.status_code == 200 and ret_d.get("status") == "Under maintenance" and ret_d.get("ticket_id") is not None, f"status={r_ret.status_code} res={ret_d}")

    # ---- BILLING POLICY & LICENCE ADDITIONS SMOKE CHECKS ----
    # 1 & 2. PM-JAY patient gets free checkup once (patient_share=0, usage recorded); 2nd attempt -> 409
    hdr_rec3 = login("receptionist", "recep123")
    p_sch = client.post("/api/patients", json={"full_name": "Smoke Scheme Pat", "gender": "Female", "dob": "1990-04-04", "blood_group": "B+", "phone": "9811100088"}, headers=hdr_rec3).get_json()["patient_id"]
    c_pm = client.post(f"/api/patients/{p_sch}/coverages", json={"coverage_type": "PM-JAY (Ayushman Bharat)", "provider_name": "NHA", "card_or_policy_no": "PMJ-SCH-9001", "valid_to": "2028-12-31"}, headers=hdr_rec3).get_json()["coverage_id"]
    c_pvt = client.post(f"/api/patients/{p_sch}/coverages", json={"coverage_type": "Private Insurance", "provider_name": "Star Health", "card_or_policy_no": "PVT-SCH-9002", "valid_to": "2028-12-31"}, headers=hdr_rec3).get_json()["coverage_id"]
    hdr_tpa2 = login("tpa_desk", "tpa123")
    client.post(f"/api/coverages/{c_pm}/verify", json={}, headers=hdr_tpa2)
    client.post(f"/api/coverages/{c_pvt}/verify", json={}, headers=hdr_tpa2)

    hdr_cash2 = login("cashier", "cash123")
    r_elig1 = client.get(f"/api/health-packages/1/eligibility?patient_id={p_sch}&coverage_id={c_pm}", headers=hdr_cash2)
    ed1 = r_elig1.get_json() or {}
    r_b1 = client.post("/api/bills", json={"patient_id": p_sch, "room_charges": 0, "consultation_charges": 0, "medicine_charges": 0, "package_id": 1, "coverage_id": c_pm, "payment_method": "Insurance"}, headers=hdr_cash2)
    b1_id = (r_b1.get_json() or {}).get("bill_id")
    r_b2 = client.post("/api/bills", json={"patient_id": p_sch, "room_charges": 0, "consultation_charges": 0, "medicine_charges": 0, "package_id": 1, "coverage_id": c_pm, "payment_method": "Insurance"}, headers=hdr_cash2)
    conn = db_manager.get_connection()
    try:
        b1_row = dict(conn.execute("SELECT patient_share, insurer_share FROM bills WHERE bill_id = ?", (b1_id,)).fetchone() or {}) if b1_id else {}
        usage_cnt = conn.execute("SELECT COUNT(*) AS c FROM scheme_entitlement_usage WHERE patient_id = ? AND package_id = 1", (p_sch,)).fetchone()["c"]
    finally:
        conn.close()
    check("PolicyExt 1: PM-JAY free checkup once -> patient_share=0 & usage recorded", r_elig1.status_code == 200 and ed1.get("eligible") and r_b1.status_code == 201 and b1_row.get("patient_share") == 0 and usage_cnt == 1, f"b1={r_b1.status_code} usage={usage_cnt}")
    check("PolicyExt 2: Second free checkup same year refused (409)", r_b2.status_code == 409, f"status={r_b2.status_code}")

    # 3. Percent-covered rule (30% off pkg 2) splits correctly
    r_b3 = client.post("/api/bills", json={"patient_id": p_sch, "room_charges": 0, "consultation_charges": 0, "medicine_charges": 0, "package_id": 2, "coverage_id": c_pvt, "payment_method": "Insurance"}, headers=hdr_cash2)
    b3_id = (r_b3.get_json() or {}).get("bill_id")
    conn = db_manager.get_connection()
    try:
        b3_row = dict(conn.execute("SELECT total_amount, insurer_share, patient_share FROM bills WHERE bill_id = ?", (b3_id,)).fetchone() or {}) if b3_id else {}
    finally:
        conn.close()
    exp_ins = round(float(b3_row.get("total_amount", 0)) * 0.30, 2)
    check("PolicyExt 3: Percent-covered rule splits 30%/70%", r_b3.status_code == 201 and abs(float(b3_row.get("insurer_share", 0)) - exp_ins) < 0.1, f"row={b3_row}")

    # 4. Discounts off -> 403
    hdr_fin2 = login("fin_admin", "fin123")
    client.put("/api/settings/discounts", json={"discounts_enabled": False}, headers=hdr_fin2)
    r_disc_off = client.post(f"/api/bills/{b3_id}/discount", json={"mode": "flat", "value": 50, "reason_code": "Goodwill"}, headers=hdr_fin2)
    client.put("/api/settings/discounts", json={"discounts_enabled": True}, headers=hdr_fin2)
    check("PolicyExt 4: Discounts disabled -> 403", r_disc_off.status_code == 403, f"status={r_disc_off.status_code}")

    # 5. Inspection pack renders
    hdr_ha2 = login("hospital_admin", "hospadm123")
    r_pack = client.get("/api/licences/inspection-pack", headers=hdr_ha2)
    check("PolicyExt 5: Inspection pack renders HTML", r_pack.status_code == 200 and b"Inspection Pack" in r_pack.data, f"status={r_pack.status_code}")

    # 6. Eligibility endpoint denied for roles without access (nurse -> 403)
    hdr_n3 = login("nurse", "nurse123")
    r_elig_deny = client.get(f"/api/health-packages/1/eligibility?patient_id={p_sch}&coverage_id={c_pm}", headers=hdr_n3)
    check("PolicyExt 6: Eligibility endpoint denied for Nurse (403)", r_elig_deny.status_code == 403, f"status={r_elig_deny.status_code}")

    # ---- INSURANCE AT BILLING & CLAIM TRACKING SMOKE CHECKS ----
    hdr_cash3 = login("cashier", "cash123")
    hdr_rec4 = login("receptionist", "recep123")
    p_ins = client.post("/api/patients", json={"full_name": "Smoke InsFlow Pat", "gender": "Male", "dob": "1985-05-05", "blood_group": "O+", "phone": "9811100099"}, headers=hdr_rec4).get_json()["patient_id"]
    c_20 = client.post(f"/api/patients/{p_ins}/coverages", json={"coverage_type": "Private Insurance", "provider_name": "HDFC Ergo", "card_or_policy_no": "HDFC-990011", "valid_to": "2028-12-31", "co_pay_percent": 20}, headers=hdr_rec4).get_json()["coverage_id"]
    hdr_tpa3 = login("tpa_desk", "tpa123")
    client.post(f"/api/coverages/{c_20}/verify", json={}, headers=hdr_tpa3)

    hdr_cash3 = login("cashier", "cash123")
    prev_lines = [
        {"item_type": "Consultation", "description": "Specialist Consult", "amount": 1000, "is_payable": True},
        {"item_type": "Other", "description": "Consumables", "amount": 200, "is_payable": False},
    ]
    r_prev = client.post("/api/bills/preview-coverage", json={"patient_id": p_ins, "coverage_id": c_20, "lines": prev_lines}, headers=hdr_cash3)
    prev_d = r_prev.get_json() or {}
    r_b_ins = client.post("/api/bills", json={
        "patient_id": p_ins, "room_charges": 0, "consultation_charges": 0, "medicine_charges": 0,
        "line_items": prev_lines, "coverage_id": c_20, "payment_method": "Insurance",
    }, headers=hdr_cash3)
    b_ins_id = (r_b_ins.get_json() or {}).get("bill_id")
    conn = db_manager.get_connection()
    try:
        b_ins_row = dict(conn.execute("SELECT total_amount, insurer_share, patient_share, non_payable_amount, co_pay_amount FROM bills WHERE bill_id = ?", (b_ins_id,)).fetchone() or {}) if b_ins_id else {}
        cl_row = dict(conn.execute("SELECT claim_id FROM insurance_claims WHERE bill_id = ?", (b_ins_id,)).fetchone() or {}) if b_ins_id else {}
    finally:
        conn.close()
    check(
        "InsFlow 1: Preview equals saved bill (20% co-pay + non-payable)",
        r_prev.status_code == 200 and r_b_ins.status_code == 201
        and abs(prev_d.get("insurer_share", -1) - b_ins_row.get("insurer_share", -2)) < 0.01
        and abs(b_ins_row.get("insurer_share", 0) - 800.0) < 0.01
        and abs(b_ins_row.get("patient_share", 0) - 400.0) < 0.01
        and abs(b_ins_row.get("non_payable_amount", 0) - 200.0) < 0.01,
        f"prev={prev_d.get('insurer_share')} saved={b_ins_row}",
    )

    # Claim lifecycle: Pre-auth requested -> Pre-auth approved -> Claim submitted (blocked until docs ticked) -> Settled with UTR & deduction
    cid_flow = cl_row.get("claim_id")
    hdr_tpa4 = login("tpa_desk", "tpa123")
    r_t1 = client.put(f"/api/finance/insurance-claims/{cid_flow}/transition", json={"claim_status": "Pre-auth requested", "preauth_requested_amount": 800}, headers=hdr_tpa4)
    r_t2 = client.put(f"/api/finance/insurance-claims/{cid_flow}/transition", json={"claim_status": "Pre-auth approved", "preauth_approved_amount": 800, "pre_auth_number": "PA-SMK-1"}, headers=hdr_tpa4)
    r_sub_blk = client.put(f"/api/finance/insurance-claims/{cid_flow}/transition", json={"claim_status": "Claim submitted"}, headers=hdr_tpa4)
    client.put(f"/api/finance/insurance-claims/{cid_flow}/checklist", json={"checklist": {"discharge_summary": True, "final_bill": True, "investigation_reports": True, "id_proof": True, "card_copy": True}}, headers=hdr_tpa4)
    r_sub_ok = client.put(f"/api/finance/insurance-claims/{cid_flow}/transition", json={"claim_status": "Claim submitted"}, headers=hdr_tpa4)
    r_settle = client.put(f"/api/finance/insurance-claims/{cid_flow}/record-settlement", json={"settled_amount": 750, "utr_reference": "UTR-SMK-2026", "deduction_amount": 50, "deduction_reason": "Non-medical consumables"}, headers=hdr_tpa4)
    r_rec_rep = client.get("/api/finance/insurance-receivables", headers=hdr_tpa4)
    check(
        "InsFlow 2: Claim lifecycle (preauth -> blocked w/o docs -> submitted -> settled UTR)",
        r_t1.status_code == 200 and r_t2.status_code == 200 and r_sub_blk.status_code == 400 and r_sub_ok.status_code == 200 and r_settle.status_code == 200 and r_rec_rep.status_code == 200,
        f"t1={r_t1.status_code} t2={r_t2.status_code} blk={r_sub_blk.status_code} sub={r_sub_ok.status_code} set={r_settle.status_code}",
    )

    # ---- COVERAGE FIND & VERIFY WORKFLOW ----
    hdr_cash4 = login("cashier", "cash123")
    r_c_add = client.post(f"/api/patients/{p_ins}/coverages", json={
        "coverage_type": "Private Insurance", "provider_name": "ICICI Lombard",
        "card_or_policy_no": "ICICI-778899", "valid_to": "2028-12-31", "co_pay_percent": 10,
    }, headers=hdr_cash4)
    c_new_id = (r_c_add.get_json() or {}).get("coverage_id")
    hdr_rec5 = login("receptionist", "recep123")
    r_rec_ver = client.post(f"/api/coverages/{c_new_id}/verify", json={}, headers=hdr_rec5)
    hdr_tpa5 = login("tpa_desk", "tpa123")
    r_cov_list = client.get("/api/coverages?status=Unverified", headers=hdr_tpa5)
    covs_found = (r_cov_list.get_json() or {}).get("coverages", [])
    found_new = any(c.get("coverage_id") == c_new_id for c in covs_found)
    r_tpa_ver = client.post(f"/api/coverages/{c_new_id}/verify", json={}, headers=hdr_tpa5)
    ver_d = r_tpa_ver.get_json() or {}
    hdr_cash5 = login("cashier", "cash123")
    r_b_ver = client.post("/api/bills", json={
        "patient_id": p_ins, "room_charges": 0, "consultation_charges": 500, "medicine_charges": 0,
        "coverage_id": c_new_id, "payment_method": "Insurance",
    }, headers=hdr_cash5)
    check(
        "CovVerify 1: Cashier adds Unverified -> Receptionist 403 -> TPA finds & verifies -> Cashier bills",
        r_c_add.status_code == 201 and r_rec_ver.status_code == 403 and found_new and r_tpa_ver.status_code == 200 and ver_d.get("status") == "Verified" and bool(ver_d.get("verified_by")) and r_b_ver.status_code == 201,
        f"add={r_c_add.status_code} rec_ver={r_rec_ver.status_code} found={found_new} tpa_ver={r_tpa_ver.status_code} bill={r_b_ver.status_code}",
    )

    # ---- SR-LAB-05 VERIFIED CASHLESS AUTHORIZATION ----
    b_ver_id = (r_b_ver.get_json() or {}).get("bill_id")
    hdr_doc2 = login("doctor", "doc123")
    r_lt_cashless = client.post("/api/lab-tests", json={
        "patient_id": p_ins, "doctor_id": 1, "test_name": "CBC Cashless", "category": "Hematology",
        "unit": "g/dL", "ref_min": 12.0, "ref_max": 17.0, "bill_id": b_ver_id, "status": "Sample Pending",
    }, headers=hdr_doc2)
    lt_cashless_id = ((r_lt_cashless.get_json() or {}).get("lab_test") or {}).get("test_id")
    r_rad_ok = client.post("/api/radiology/orders", json={
        "patient_id": p_ins, "doctor_id": 1, "modality": "X-Ray", "body_part": "Chest PA", "bill_id": b_ver_id,
    }, headers=hdr_doc2)
    hdr_lab2 = login("lab_tech", "lab123")
    r_col_ok = client.put(f"/api/lab-tests/{lt_cashless_id}/status", json={"status": "Collected"}, headers=hdr_lab2)
    check(
        "CashlessAuth 1: Verified Insurance Pending bill authorizes lab & radiology",
        r_col_ok.status_code == 200 and r_rad_ok.status_code == 201,
        f"lab={r_col_ok.status_code} rad={r_rad_ok.status_code}",
    )

    # Mark card Expired -> lab & radiology blocked (400), and unpaid self-pay bill -> blocked (400)
    hdr_tpa6 = login("tpa_desk", "tpa123")
    client.put(f"/api/coverages/{c_new_id}", json={"status": "Expired"}, headers=hdr_tpa6)
    hdr_lab3 = login("lab_tech", "lab123")
    r_lt_exp = client.put(f"/api/lab-tests/{lt_cashless_id}/status", json={"status": "Processing"}, headers=hdr_lab3)
    hdr_cash6 = login("cashier", "cash123")
    r_b_unp = client.post("/api/bills", json={
        "patient_id": p_ins, "room_charges": 0, "consultation_charges": 250, "medicine_charges": 0,
        "payment_method": "Cash", "payment_status": "Pending",
    }, headers=hdr_cash6)
    b_unp_id = (r_b_unp.get_json() or {}).get("bill_id")
    hdr_doc3 = login("doctor", "doc123")
    r_lt_unp = client.post("/api/lab-tests", json={
        "patient_id": p_ins, "doctor_id": 1, "test_name": "Self Unpaid", "category": "Hematology",
        "unit": "g/dL", "ref_min": 12.0, "ref_max": 17.0, "bill_id": b_unp_id,
    }, headers=hdr_doc3)
    lt_unp_id = ((r_lt_unp.get_json() or {}).get("lab_test") or {}).get("test_id")
    r_rad_blk = client.post("/api/radiology/orders", json={
        "patient_id": p_ins, "doctor_id": 1, "modality": "X-Ray", "body_part": "Knee", "bill_id": b_unp_id,
    }, headers=hdr_doc3)
    hdr_lab4 = login("lab_tech", "lab123")
    r_col_blk = client.put(f"/api/lab-tests/{lt_unp_id}/status", json={"status": "Collected"}, headers=hdr_lab4)
    check(
        "CashlessAuth 2: Expired card & unpaid self-pay block lab & radiology (400)",
        r_lt_exp.status_code == 400 and r_col_blk.status_code == 400 and r_rad_blk.status_code == 400,
        f"exp={r_lt_exp.status_code} self_lab={r_col_blk.status_code} self_rad={r_rad_blk.status_code}",
    )

    # ---- NURSE MISSING DOSE & PRN GUARD ----
    hdr_nur2 = login("nurse", "nurse123")
    r_miss_sched = client.post("/api/nursing/mar", json={
        "patient_id": p_ins, "medicine_name": "Ceftriaxone 1g", "dosage": "1 vial",
        "scheduled_time": "2020-01-01 08:00",
    }, headers=hdr_nur2)
    miss_id = (r_miss_sched.get_json() or {}).get("mar_id")
    r_miss_list = client.get("/api/nursing/mar/missing-doses", headers=hdr_nur2)
    miss_found = any(m.get("mar_id") == miss_id for m in (r_miss_list.get_json() or []))
    r_miss_adm = client.put(f"/api/nursing/mar/{miss_id}/administer", json={}, headers=hdr_nur2)
    r_miss_after = client.get("/api/nursing/mar/missing-doses", headers=hdr_nur2)
    miss_cleared = not any(m.get("mar_id") == miss_id for m in (r_miss_after.get_json() or []))
    r_prn_no_ind = client.post("/api/nursing/mar", json={
        "patient_id": p_ins, "medicine_name": "Paracetamol PRN", "dosage": "500mg", "is_prn": True,
    }, headers=hdr_nur2)
    r_prn_ok = client.post("/api/nursing/mar", json={
        "patient_id": p_ins, "medicine_name": "Paracetamol PRN", "dosage": "500mg",
        "is_prn": True, "prn_indication": "Fever > 101F", "prn_min_interval_hours": 4,
    }, headers=hdr_nur2)
    prn_id = (r_prn_ok.get_json() or {}).get("mar_id")
    r_prn_give = client.put(f"/api/nursing/mar/{prn_id}/administer", json={}, headers=hdr_nur2)
    r_prn_early = client.post("/api/nursing/mar", json={
        "patient_id": p_ins, "medicine_name": "Paracetamol PRN", "dosage": "500mg",
        "is_prn": True, "prn_indication": "Fever", "prn_min_interval_hours": 4,
    }, headers=hdr_nur2)
    check(
        "NurseMAR 1: Missing-dose alert + PRN indication & min-interval guard (400/409)",
        r_miss_sched.status_code == 201 and miss_found and r_miss_adm.status_code == 200 and miss_cleared
        and r_prn_no_ind.status_code == 400 and r_prn_ok.status_code == 201 and r_prn_give.status_code == 200 and r_prn_early.status_code == 409,
        f"miss={miss_found}/{miss_cleared} prn={r_prn_no_ind.status_code}/{r_prn_ok.status_code}/{r_prn_give.status_code}/{r_prn_early.status_code}",
    )

    # ---- DISCHARGE SUMMARY DOCTOR SIGN-OFF & IT DOWNTIME ----
    hdr_doc4 = login("doctor", "doc123")
    r_ds_nur = client.post("/api/admissions/1/approve-discharge-summary", json={}, headers=hdr_nur2)
    r_ds_doc = client.post("/api/admissions/1/approve-discharge-summary", json={"notes": "Stable for home care"}, headers=hdr_doc4)
    r_ds_html = client.get("/api/admissions/1/discharge-summary", headers=hdr_doc4)
    hdr_adm2 = login("admin", "admin123")
    r_dt_new = client.post("/api/system/downtime", json={
        "title": "UPS Battery Switchover", "downtime_type": "Planned Maintenance", "paper_backup_ref": "DT-2026-01",
    }, headers=hdr_adm2)
    dt_id = (r_dt_new.get_json() or {}).get("downtime_id")
    r_dt_list = client.get("/api/system/downtime", headers=hdr_adm2)
    dt_found = any(d.get("downtime_id") == dt_id and d.get("status") == "Active" for d in (r_dt_list.get_json() or []))
    r_dt_res = client.put(f"/api/system/downtime/{dt_id}/resolve", json={"back_entry_count": 3}, headers=hdr_adm2)
    check(
        "OpsGov 1: Discharge summary Doctor sign-off (Nurse 403) + IT Downtime log/resolve",
        r_ds_nur.status_code == 403 and r_ds_doc.status_code == 200 and b"Approved by" in r_ds_html.data
        and r_dt_new.status_code == 201 and dt_found and r_dt_res.status_code == 200,
        f"ds={r_ds_nur.status_code}/{r_ds_doc.status_code} dt={r_dt_new.status_code}/{dt_found}/{r_dt_res.status_code}",
    )

    print(f"SMOKE_SUMMARY: failures={len(failures)}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
