"""
test_real_hospital_features_phase5.py -- Phase 5 Verification Suite:
  - Sequential invoice numbering, tariff/package billing, IPD bed accrual
  - Four-Eyes discount & refund approvals + Cashier day-end closing + Simulated UPI QR
  - Lab sample barcode labels + abnormal flags
  - UHID QR card, Wristband print, Versioned Consents, MLC flag, Certificates
  - HR Roster conflict checks (duplicate shift + approved leave overlap -> 409) & Payroll/Payslips
  - Reports Centre (date range + CSV + Excel XLSX + L1 Owner masking)
  - In-App Notifications + Stubbed SMS/WhatsApp Gateway Adapter (not connected)
"""
import os
import sys
import tempfile
import unittest
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(BASE_DIR, "src")
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

import config
from database.db_manager import init_db, get_connection, seed_demo_sample_data
from web_app import app


class Phase5RealHospitalFeaturesTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp_dir = tempfile.mkdtemp(prefix="hms_p5_")
        self._orig_db = config.DB_PATH
        self._orig_demo_env = os.environ.get("HMS_DEMO_MODE")

        config.DB_PATH = os.path.join(self._tmp_dir, "test_p5.db")
        os.environ["HMS_DEMO_MODE"] = "1"
        init_db()
        seed_demo_sample_data()

        self.app = app
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def tearDown(self):
        config.DB_PATH = self._orig_db
        if self._orig_demo_env is None:
            os.environ.pop("HMS_DEMO_MODE", None)
        else:
            os.environ["HMS_DEMO_MODE"] = self._orig_demo_env

    def _login(self, username, password):
        self.client.post("/api/auth/logout", json={})
        res = self.client.post("/api/auth/login", json={"username": username, "password": password})
        self.assertEqual(res.status_code, 200, f"Login failed for {username}: {res.get_data(as_text=True)}")
        return {"X-CSRF-Token": res.get_json()["csrf_token"]}

    def test_01_billing_tariffs_ipd_accrual_discount_refund_upi_day_end(self):
        # Seed an active inpatient admission for IPD bed accrual
        hdrs_n = self._login("ward_manager", "ward123")
        conn = get_connection()
        try:
            avail_room = conn.execute("SELECT room_id FROM rooms WHERE status = 'Available' LIMIT 1").fetchone()["room_id"]
        finally:
            conn.close()
        self.assertEqual(
            self.client.post(
                "/api/admissions",
                json={"patient_id": 1, "room_id": avail_room, "diagnosis": "Observation stay"},
                headers=hdrs_n,
            ).status_code,
            201,
        )

        hdrs_c = self._login("cashier", "cash123")
        tariffs = self.client.get("/api/tariffs").get_json()
        tid = tariffs[0]["tariff_id"]
        t_amt = float(tariffs[0]["amount"])

        # Create bill using tariff + sequential invoice_no
        r1 = self.client.post(
            "/api/bills",
            json={
                "patient_id": 1,
                "room_charges": 0,
                "consultation_charges": 500,
                "medicine_charges": 0,
                "tariff_ids": [tid],
                "payment_method": "UPI",
                "payment_status": "Pending",
            },
            headers=hdrs_c,
        )
        self.assertEqual(r1.status_code, 201)
        b1 = r1.get_json()
        self.assertAlmostEqual(b1["total"], 500.0 + t_amt, places=2)

        bills = self.client.get("/api/bills").get_json()
        inv1 = next(b for b in bills if b["bill_id"] == b1["bill_id"])
        self.assertTrue(inv1["invoice_no"].startswith("INV-"))

        # IPD bed accrual
        acc = self.client.post("/api/bills/accrue-ipd", json={}, headers=hdrs_c)
        self.assertEqual(acc.status_code, 201)
        self.assertGreaterEqual(len(acc.get_json()["accrued"]), 1)

        # Simulated UPI QR
        qr = self.client.get(f"/api/bills/{b1['bill_id']}/upi-qr").get_json()
        self.assertTrue(qr["simulated"])
        self.assertIn("<svg", qr["qr_svg"])
        self.assertIn("SIMULATED", qr["disclaimer"])

        # Negative discount test: missing reason -> 400
        bad_disc = self.client.post(
            f"/api/bills/{b1['bill_id']}/discount-request",
            json={"discount_amount": 50, "reason": ""},
            headers=hdrs_c,
        )
        self.assertEqual(bad_disc.status_code, 400)

        # Valid discount request -> 202 pending_approvals; Finance Admin approves
        disc_req = self.client.post(
            f"/api/bills/{b1['bill_id']}/discount-request",
            json={"discount_amount": 100, "reason": "Senior citizen concession"},
            headers=hdrs_c,
        )
        self.assertEqual(disc_req.status_code, 202)
        aid = disc_req.get_json()["approval_id"]

        # Cashier cannot self-approve -> 403
        self.assertEqual(self.client.post(f"/api/approvals/{aid}/approve", json={}, headers=hdrs_c).status_code, 403)

        hdrs_fin = self._login("fin_admin", "fin123")
        self.assertEqual(self.client.post(f"/api/approvals/{aid}/approve", json={}, headers=hdrs_fin).status_code, 200)

        # Pay & Refund workflow
        hdrs_c2 = self._login("cashier", "cash123")
        # Refund blocked on Pending bill
        self.assertEqual(
            self.client.post(f"/api/bills/{b1['bill_id']}/refund-request", json={"reason": "Test refund"}, headers=hdrs_c2).status_code,
            400,
        )
        self.assertEqual(
            self.client.put(f"/api/bills/{b1['bill_id']}/status", json={"payment_status": "Paid"}, headers=hdrs_c2).status_code,
            200,
        )
        ref_req = self.client.post(
            f"/api/bills/{b1['bill_id']}/refund-request",
            json={"reason": "Duplicate billing correction"},
            headers=hdrs_c2,
        )
        self.assertEqual(ref_req.status_code, 202)
        ref_aid = ref_req.get_json()["approval_id"]

        # Cashier day-end closing
        de = self.client.post("/api/bills/day-end", json={"notes": "Evening drawer verified"}, headers=hdrs_c2)
        self.assertEqual(de.status_code, 201)
        self.assertIn("total_collected", de.get_json())

        hdrs_fin2 = self._login("fin_admin", "fin123")
        self.assertEqual(self.client.post(f"/api/approvals/{ref_aid}/approve", json={}, headers=hdrs_fin2).status_code, 200)

    def test_02_lab_barcode_labels_and_abnormal_flags(self):
        # Create a Paid bill for the lab test (SR-LAB-05 enforcement)
        hdrs_c = self._login("cashier", "cash123")
        b_res = self.client.post(
            "/api/bills",
            json={"patient_id": 1, "room_charges": 0, "consultation_charges": 0, "medicine_charges": 400, "payment_method": "Cash", "payment_status": "Paid"},
            headers=hdrs_c,
        )
        self.assertEqual(b_res.status_code, 201)
        paid_bid = b_res.get_json()["bill_id"]

        hdrs_d = self._login("doctor", "doctor123")
        o_res = self.client.post(
            "/api/lab-tests",
            json={"patient_id": 1, "doctor_id": 1, "test_name": "Hemoglobin (Hb)", "category": "Hematology", "unit": "g/dL", "ref_min": 12.0, "ref_max": 17.0, "status": "Sample Pending", "bill_id": paid_bid},
            headers=hdrs_d,
        )
        self.assertEqual(o_res.status_code, 201)
        tid = o_res.get_json()["lab_test"]["test_id"]

        hdrs_l = self._login("lab_tech", "lab123")
        bc = self.client.get(f"/api/lab-tests/{tid}/barcode")
        self.assertEqual(bc.status_code, 200)
        bdata = bc.get_json()
        self.assertTrue(bdata["sample_barcode"].startswith("LAB-"))
        self.assertIn("<svg", bdata["barcode_svg"])

        self.assertEqual(self.client.post(f"/api/lab-tests/{tid}/collect", json={}, headers=hdrs_l).status_code, 200)
        r_ent = self.client.post(
            f"/api/lab-tests/{tid}/result",
            json={"result_value": 6.5, "notes": "Critical low Hb"},
            headers=hdrs_l,
        )
        self.assertEqual(r_ent.status_code, 200)
        self.assertEqual(r_ent.get_json()["lab_test"]["abnormal_flag"], 1)

    def test_03_uhid_card_wristband_consents_mlc_and_certificates(self):
        hdrs_r = self._login("receptionist", "recep123")
        card = self.client.get("/api/patients/1/card").get_json()
        self.assertIn("<svg", card["qr_svg"])
        self.assertIn("UHID-", card["uhid"])

        band = self.client.get("/api/patients/1/wristband").get_json()
        self.assertIn("<svg", band["barcode_svg"])
        self.assertIn("<svg", band["qr_svg"])

        # Versioned Consents (negative missing signer -> 400; positive -> 201)
        self.assertEqual(
            self.client.post("/api/consents", json={"patient_id": 1, "template_name": "Surgical Consent", "signed_by": ""}, headers=hdrs_r).status_code,
            400,
        )
        c_res = self.client.post(
            "/api/consents",
            json={"patient_id": 1, "template_name": "General Treatment Consent", "version": "v2.0", "signed_by": "Rohan Sharma"},
            headers=hdrs_r,
        )
        self.assertEqual(c_res.status_code, 201)
        self.assertEqual(len(self.client.get("/api/consents?patient_id=1").get_json()), 1)

        # MLC Flag + Certificates as Doctor (admit patient first)
        hdrs_d = self._login("doctor", "doctor123")
        conn = get_connection()
        try:
            avail_room = conn.execute("SELECT room_id FROM rooms WHERE status = 'Available' LIMIT 1").fetchone()["room_id"]
        finally:
            conn.close()
        adm_res = self.client.post(
            "/api/admissions",
            json={"patient_id": 1, "room_id": avail_room, "diagnosis": "RTA Trauma"},
            headers=hdrs_d,
        )
        self.assertEqual(adm_res.status_code, 201)
        adm_id = adm_res.get_json()["admission_id"]
        mlc = self.client.post(
            "/api/mlc",
            json={"admission_id": adm_id, "mlc_number": "MLC-2026-0099", "police_station": "Connaught Place PS"},
            headers=hdrs_d,
        )
        self.assertEqual(mlc.status_code, 200)
        self.assertTrue(any(x["mlc_number"] == "MLC-2026-0099" for x in self.client.get("/api/mlc").get_json()))

        # Sick Leave certificate missing dates -> 400
        self.assertEqual(
            self.client.post("/api/certificates", json={"patient_id": 1, "cert_type": "Sick Leave", "diagnosis_summary": "Viral fever"}, headers=hdrs_d).status_code,
            400,
        )
        for ctype in ("Medical", "Fitness", "Sick Leave", "Referral Letter"):
            res = self.client.post(
                "/api/certificates",
                json={
                    "patient_id": 1,
                    "doctor_id": 1,
                    "cert_type": ctype,
                    "start_date": "2026-12-01",
                    "end_date": "2026-12-03",
                    "diagnosis_summary": f"{ctype} evaluation",
                },
                headers=hdrs_d,
            )
            self.assertEqual(res.status_code, 201)
            cid = res.get_json()["cert_id"]
            self.assertEqual(self.client.get(f"/api/certificates/{cid}/print").status_code, 200)

    def test_04_hr_roster_conflict_checks_and_payroll_payslip(self):
        hdrs_hr = self._login("hr_admin", "hradmin123")
        st_res = self.client.post(
            "/api/staff",
            json={"full_name": "Sunita Devi", "role": "Nurse", "shift": "Morning", "phone": "9811122334"},
            headers=hdrs_hr,
        )
        self.assertEqual(st_res.status_code, 201)
        sid = st_res.get_json()["staff_id"]

        today = datetime.now().strftime("%Y-%m-%d")
        s1 = self.client.post(
            "/api/people/shifts",
            json={"staff_id": sid, "shift_date": today, "shift_type": "Night", "department": "Emergency & Trauma"},
            headers=hdrs_hr,
        )
        self.assertEqual(s1.status_code, 201)

        # Duplicate shift -> 409 Conflict
        s_dup = self.client.post(
            "/api/people/shifts",
            json={"staff_id": sid, "shift_date": today, "shift_type": "Night", "department": "Cardiology"},
            headers=hdrs_hr,
        )
        self.assertEqual(s_dup.status_code, 409)

        # Approved leave conflict -> 409 Conflict
        leave_date = "2026-12-20"
        lv = self.client.post(
            "/api/people/leaves",
            json={"staff_id": sid, "leave_type": "Sick Leave", "start_date": "2026-12-19", "end_date": "2026-12-21", "reason": "Medical rest"},
            headers=hdrs_hr,
        )
        self.assertEqual(lv.status_code, 201)
        lid = lv.get_json()["leave_id"]
        self.assertEqual(self.client.put(f"/api/people/leaves/{lid}/decision", json={"status": "Approved"}, headers=hdrs_hr).status_code, 200)
        s_leave_conflict = self.client.post(
            "/api/people/shifts",
            json={"staff_id": sid, "shift_date": leave_date, "shift_type": "Morning", "department": "Cardiology"},
            headers=hdrs_hr,
        )
        self.assertEqual(s_leave_conflict.status_code, 409)

        # Payroll generation + payslip
        period = datetime.now().strftime("%Y-%m")
        pr = self.client.post("/api/people/payroll/run", json={"pay_period": period}, headers=hdrs_hr)
        self.assertEqual(pr.status_code, 201)
        slips = pr.get_json()["payslips"]
        self.assertGreater(len(slips), 0)
        slip = self.client.get(f"/api/people/payroll/{slips[0]['payroll_id']}/payslip")
        self.assertEqual(slip.status_code, 200)
        self.assertIn("Salary Payslip", slip.get_json()["html"])

    def test_05_reports_exports_and_stubbed_notifications(self):
        hdrs_q = self._login("quality_mgr", "quality123")
        r_json = self.client.get("/api/reports/bills?format=json")
        self.assertEqual(r_json.status_code, 200)
        self.assertIn("rows", r_json.get_json())

        r_csv = self.client.get("/api/reports/patients?format=csv")
        self.assertEqual(r_csv.status_code, 200)
        self.assertIn("text/csv", r_csv.content_type)

        r_xlsx = self.client.get("/api/reports/bills?format=xlsx")
        self.assertEqual(r_xlsx.status_code, 200)
        self.assertTrue(r_xlsx.data.startswith(b"PK"))  # Valid ZIP/XLSX container

        # Owner gets L1 redacted report
        self._login("owner", "owner123")
        r_own = self.client.get("/api/reports/patients?format=json").get_json()
        for row in r_own["rows"]:
            self.assertEqual(row["full_name"], "[L1 Redacted]")

        # Notifications & SMS/WhatsApp stub
        hdrs_a = self._login("admin", "admin123")
        notifs = self.client.get("/api/notifications").get_json()
        self.assertFalse(notifs["gateway_connected"])
        self.assertIn("Not Connected", notifs["gateway_label"])
        prev = self.client.post(
            "/api/notifications/gateway-preview",
            json={"channel": "WhatsApp", "phone": "9876543210", "message": "Your OPD appointment is tomorrow at 10:00"},
            headers=hdrs_a,
        )
        self.assertEqual(prev.status_code, 201)
        self.assertFalse(prev.get_json()["connected"])
        self.assertIn("NOT CONNECTED", prev.get_json()["disclaimer"])


if __name__ == "__main__":
    unittest.main()
