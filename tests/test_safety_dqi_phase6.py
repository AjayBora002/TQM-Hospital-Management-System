"""
test_safety_dqi_phase6.py -- Phase 6 Tests: Safety Net (NEWS2, Critical Lab/Rad, Rx Override, Auto-CAPA, DQI, Merge/Undo, Owner Zero-PII).
"""
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta

os.environ["HMS_DEMO_MODE"] = "1"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

import config
from database import db_manager
from web_app import app


class TestSafetyDqiPhase6(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp_dir = tempfile.mkdtemp(prefix="hms_p6_")
        cls._orig_db = config.DB_PATH
        cls.db_path = os.path.join(cls.tmp_dir, "hms_p6.db")
        config.DB_PATH = cls.db_path
        db_manager.init_db()
        db_manager.seed_demo_sample_data()
        cls.app = app
        cls.app.config["TESTING"] = True

    @classmethod
    def tearDownClass(cls):
        config.DB_PATH = cls._orig_db

    def _login(self, client, username, password):
        client.post("/api/auth/logout", json={})
        res = client.post("/api/auth/login", json={"username": username, "password": password})
        self.assertEqual(res.status_code, 200, res.get_data(as_text=True))
        return {"X-CSRF-Token": res.get_json()["csrf_token"]}

    def test_01_news2_auto_alert_and_acknowledge(self):
        client = self.app.test_client()
        hdrs = self._login(client, "nurse", "nurse123")
        pats = client.get("/api/patients").get_json()
        pid = pats[0]["patient_id"]

        res = client.post(
            f"/api/patients/{pid}/vitals",
            json={"systolic": 85, "diastolic": 55, "pulse": 134, "temperature": 103.5, "spo2": 89},
            headers=hdrs,
        )
        self.assertEqual(res.status_code, 201, res.get_data(as_text=True))
        body = res.get_json()
        self.assertGreaterEqual(body["news2"]["score"], 5)
        self.assertTrue(body["news2"]["requires_alert"])

        hdrs_q = self._login(client, "quality_mgr", "quality123")
        cc = client.get("/api/safety/command-centre", headers=hdrs_q).get_json()
        news_alerts = [a for a in cc["alerts"] if a["alert_type"] == "NEWS2" and a["patient_id"] == pid]
        self.assertGreaterEqual(len(news_alerts), 1)
        aid = news_alerts[0]["alert_id"]

        ack = client.post(f"/api/safety/alerts/{aid}/acknowledge", headers=hdrs_q)
        self.assertEqual(ack.status_code, 200, ack.get_data(as_text=True))
        self.assertEqual(ack.get_json()["status"], "Acknowledged")

    def test_02_critical_lab_and_radiology_alerts(self):
        client = self.app.test_client()
        hdrs_lab = self._login(client, "lab_tech", "lab123")
        tests = client.get("/api/lab-tests").get_json()
        pending = next((t for t in tests if t["status"] in ("Ordered", "Pending", "Collected")), None)
        if not pending:
            hdrs_doc = self._login(client, "doctor", "doctor123")
            pid = client.get("/api/patients").get_json()[0]["patient_id"]
            docs = client.get("/api/doctors").get_json()
            did = next((d["doctor_id"] for d in docs if "Rajesh Sharma" in (d.get("full_name") or "")), docs[0]["doctor_id"])
            created = client.post("/api/lab-tests", json={"patient_id": pid, "doctor_id": did, "test_name": "Hemoglobin", "category": "Hematology", "ref_min": 12.0, "ref_max": 16.0, "unit": "g/dL"}, headers=hdrs_doc).get_json()
            test_id = created.get("test_id") or created.get("lab_test", {}).get("test_id")
            hdrs_lab = self._login(client, "lab_tech", "lab123")
        else:
            test_id = pending["test_id"]

        res = client.post(f"/api/lab-tests/{test_id}/result", json={"result_value": 999.0, "notes": "Critical test"}, headers=hdrs_lab)
        self.assertEqual(res.status_code, 200, res.get_data(as_text=True))

        hdrs_rad = self._login(client, "radiologist", "radio123")
        orders = client.get("/api/radiology/orders").get_json()
        if orders:
            oid = orders[0]["order_id"]
            rad = client.put(
                f"/api/radiology/orders/{oid}/report",
                json={"findings": "Small apical air", "impression": "Critical pneumothorax suspected", "is_critical": True},
                headers=hdrs_rad,
            )
            self.assertEqual(rad.status_code, 200, rad.get_data(as_text=True))
            self.assertTrue(rad.get_json()["critical_alert"])

        hdrs_q = self._login(client, "quality_mgr", "quality123")
        cc = client.get("/api/safety/command-centre", headers=hdrs_q).get_json()
        types = {a["alert_type"] for a in cc["alerts"]}
        self.assertIn("CRITICAL_LAB", types)

    def test_03_prescribing_ddi_and_override_required(self):
        client = self.app.test_client()
        hdrs = self._login(client, "doctor", "doctor123")
        pid = client.get("/api/patients").get_json()[1]["patient_id"]
        docs = client.get("/api/doctors").get_json()
        did = next((d["doctor_id"] for d in docs if "Rajesh Sharma" in (d.get("full_name") or "")), docs[0]["doctor_id"])

        conn = db_manager.get_connection()
        try:
            cur = conn.cursor()
            now_s = datetime.now().isoformat(timespec="seconds")
            cur.execute("INSERT INTO formulary (name, form, strength, category, allergy_class, created_at) VALUES ('Warfarin 5mg', 'Tablet', '5mg', 'Anticoagulant', '', ?)", (now_s,))
            warfarin_id = cur.lastrowid
            cur.execute("INSERT INTO formulary (name, form, strength, category, allergy_class, created_at) VALUES ('Aspirin 75mg', 'Tablet', '75mg', 'Antiplatelet', '', ?)", (now_s,))
            aspirin_id = cur.lastrowid
            conn.commit()
        finally:
            conn.close()

        r1 = client.post("/api/prescriptions", json={
            "patient_id": pid, "doctor_id": did, "medicine_id": warfarin_id,
            "dosage": "5mg", "frequency": "Once daily", "duration_days": 14,
        }, headers=hdrs)
        self.assertEqual(r1.status_code, 201, r1.get_data(as_text=True))

        # Without override_reason -> 409 conflict
        r2 = client.post("/api/prescriptions", json={
            "patient_id": pid, "doctor_id": did, "medicine_id": aspirin_id,
            "dosage": "75mg", "frequency": "Once daily", "duration_days": 14,
        }, headers=hdrs)
        self.assertEqual(r2.status_code, 409, r2.get_data(as_text=True))
        self.assertTrue(r2.get_json()["requires_override"])

        # With override_reason -> 201 & tracked in KPI
        r3 = client.post("/api/prescriptions", json={
            "patient_id": pid, "doctor_id": did, "medicine_id": aspirin_id,
            "dosage": "75mg", "frequency": "Once daily", "duration_days": 14,
            "override_reason": "Cardiology dual-therapy approved with INR monitoring",
        }, headers=hdrs)
        self.assertEqual(r3.status_code, 201, r3.get_data(as_text=True))
        hdrs_q = self._login(client, "quality_mgr", "quality123")
        cc = client.get("/api/safety/command-centre", headers=hdrs_q).get_json()
        self.assertGreaterEqual(cc["prescribing_kpi"]["overridden_rx"], 1)

    def test_04_dqi_merge_undo_and_expired_negative(self):
        client = self.app.test_client()
        hdrs_rec = self._login(client, "receptionist", "recep123")
        p1 = client.post("/api/patients", json={"full_name": "Merge Primary Test", "dob": "1995-05-10", "gender": "Male", "phone": "9811112233"}, headers=hdrs_rec).get_json()["patient_id"]
        p2 = client.post("/api/patients", json={"full_name": "Merge Dup Test", "dob": "1995-05-10", "gender": "Male", "phone": "9811112244"}, headers=hdrs_rec).get_json()["patient_id"]
        hdrs = self._login(client, "admin", "admin123")

        m = client.post("/api/dqi/merge-patients", json={"primary_id": p1, "duplicate_id": p2}, headers=hdrs)
        self.assertEqual(m.status_code, 200, m.get_data(as_text=True))
        merge_id = m.get_json()["merge_id"]

        u = client.post(f"/api/dqi/merge-patients/{merge_id}/undo", headers=hdrs)
        self.assertEqual(u.status_code, 200, u.get_data(as_text=True))

        # Negative test: expired undo returns 400
        m2 = client.post("/api/dqi/merge-patients", json={"primary_id": p1, "duplicate_id": p2}, headers=hdrs).get_json()
        conn = db_manager.get_connection()
        try:
            past = (datetime.now() - timedelta(hours=48)).isoformat(timespec="seconds")
            conn.execute("UPDATE patient_merge_history SET undo_expires_at = ? WHERE merge_id = ?", (past, m2["merge_id"]))
            conn.commit()
        finally:
            conn.close()
        expired = client.post(f"/api/dqi/merge-patients/{m2['merge_id']}/undo", headers=hdrs)
        self.assertEqual(expired.status_code, 400)

        mask = client.get("/api/safety/mask-preview").get_json()
        self.assertIn("XXXX", mask["abha"])
        self.assertIn("***", mask["pincode"])

    def test_05_feedback_auto_capa_and_owner_zero_pii(self):
        client = self.app.test_client()
        hdrs = self._login(client, "quality_mgr", "quality123")
        fb = client.post("/api/feedback", json={"department": "ENT", "rating": 1, "comments": "Long wait at registration"}, headers=hdrs)
        self.assertEqual(fb.status_code, 201, fb.get_data(as_text=True))
        fb_id = fb.get_json()["feedback_id"]

        conn = db_manager.get_connection()
        try:
            row = conn.execute("SELECT auto_capa_id FROM patient_feedback WHERE feedback_id = ?", (fb_id,)).fetchone()
            self.assertIsNotNone(row["auto_capa_id"])
        finally:
            conn.close()

        self._login(client, "owner", "owner123")
        cc = client.get("/api/safety/command-centre")
        self.assertEqual(cc.status_code, 200, cc.get_data(as_text=True))
        data = cc.get_json()
        self.assertTrue(data["l1_redacted"])
        for a in data["alerts"]:
            self.assertIsNone(a["patient_id"])
            self.assertEqual(a["uhid"], "REDACTED")


if __name__ == "__main__":
    unittest.main()
