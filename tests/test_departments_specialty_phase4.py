"""
test_departments_specialty_phase4.py -- Phase 4 Verification Suite:
  - 13 new clinical, support & administrative departments (zero Pharmacy)
  - Every OPD-enabled department has an active synthetic doctor + weekly schedule
  - Appointment booking succeeds in EVERY OPD-enabled department
  - Booking blocked with 'No doctor available' when department lacks an active doctor
  - All 6 specialty consultation templates + General SOAP (schema validation, JSON storage, timeline)
  - Department detail API (/api/departments/<id>/detail) with head, schedules, desk, KPIs & role-filtered queue
"""
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(BASE_DIR, "src")
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

import config
from database.db_manager import init_db, get_connection, seed_demo_sample_data
from web_app import app


class Phase4DepartmentsAndSpecialtyTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp_dir = tempfile.mkdtemp(prefix="hms_p4_")
        self._orig_db = config.DB_PATH
        self._orig_demo_env = os.environ.get("HMS_DEMO_MODE")

        config.DB_PATH = os.path.join(self._tmp_dir, "test_p4.db")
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

    def test_01_all_13_new_departments_exist_no_pharmacy_and_all_opd_have_doctor_with_schedule(self):
        expected_new = [
            "Paediatric Surgery",
            "Neurosurgery",
            "Radiotherapy",
            "Day Care",
            "Pre-anaesthesia Clinic",
            "IVF/Fertility",
            "Audiology and Speech",
            "Sleep Lab",
            "Medical Social Work and Patient Grievance",
            "IT",
            "Accounts/Finance",
            "Purchase",
            "Biomedical Waste",
        ]
        conn = get_connection()
        try:
            names = {r["name"] for r in conn.execute("SELECT name FROM departments").fetchall()}
            for name in expected_new:
                self.assertIn(name, names, f"Missing Phase 4 department: {name}")
            self.assertNotIn("Pharmacy", names)

            opd_depts = conn.execute("SELECT department_id, name FROM departments WHERE has_opd = 1 AND active = 1").fetchall()
            self.assertGreaterEqual(len(opd_depts), 30)
            for od in opd_depts:
                docs = conn.execute(
                    "SELECT doctor_id FROM doctors WHERE department = ? AND COALESCE(is_active, 1) = 1",
                    (od["name"],),
                ).fetchall()
                self.assertGreaterEqual(len(docs), 1, f"OPD department '{od['name']}' has no active doctor")
                sched_cnt = conn.execute(
                    "SELECT COUNT(*) FROM doctor_schedule WHERE doctor_id = ?",
                    (docs[0]["doctor_id"],),
                ).fetchone()[0]
                self.assertGreaterEqual(sched_cnt, 5, f"Doctor in '{od['name']}' missing weekly schedule")
        finally:
            conn.close()

    def test_02_book_appointment_in_every_opd_dept_and_block_no_doctor_departments(self):
        hdrs_r = self._login("receptionist", "recep123")
        pat = self.client.post(
            "/api/patients",
            json={"full_name": "Kiran Rao", "dob": "1990-06-15", "gender": "Female", "phone": "9812345678"},
            headers=hdrs_r,
        )
        self.assertEqual(pat.status_code, 201)
        pid = pat.get_json()["patient_id"]

        depts = self.client.get("/api/departments?active_only=1").get_json()
        opd_depts = [d for d in depts if int(d.get("has_opd", 0)) == 1]
        self.assertGreaterEqual(len(opd_depts), 30)

        # Pick distinct slot times/dates across all OPD departments cleanly
        base_date = datetime.now().date() + timedelta(days=2)
        for idx, d in enumerate(opd_depts):
            appt_dt = (base_date + timedelta(days=idx // 20)).strftime("%Y-%m-%d")
            hour = 9 + ((idx % 20) // 2)
            minute = "00" if (idx % 2) == 0 else "30"
            appt_tm = f"{hour:02d}:{minute}"
            res = self.client.post(
                "/api/appointments",
                json={
                    "patient_id": pid,
                    "department": d["name"],
                    "appt_date": appt_dt,
                    "appt_time": appt_tm,
                    "status": "Scheduled",
                },
                headers=hdrs_r,
            )
            self.assertEqual(res.status_code, 201, f"Booking failed in OPD dept '{d['name']}': {res.get_data(as_text=True)}")

        # Negative test: booking in department without active doctors -> 400 "No doctor available"
        blk1 = self.client.post(
            "/api/appointments",
            json={
                "patient_id": pid,
                "department": "Biomedical Waste",
                "appt_date": (base_date + timedelta(days=5)).strftime("%Y-%m-%d"),
                "appt_time": "10:00",
            },
            headers=hdrs_r,
        )
        self.assertEqual(blk1.status_code, 400)
        self.assertIn("No doctor available", blk1.get_json()["error"])

        # Negative test: inactive doctor blocked with "No doctor available"
        conn = get_connection()
        try:
            doc_row = conn.execute("SELECT doctor_id FROM doctors WHERE department = 'Sleep Lab' LIMIT 1").fetchone()
            conn.execute("UPDATE doctors SET is_active = 0 WHERE doctor_id = ?", (doc_row["doctor_id"],))
            conn.commit()
        finally:
            conn.close()

        blk2 = self.client.post(
            "/api/appointments",
            json={
                "patient_id": pid,
                "department": "Sleep Lab",
                "appt_date": (base_date + timedelta(days=6)).strftime("%Y-%m-%d"),
                "appt_time": "11:00",
            },
            headers=hdrs_r,
        )
        self.assertEqual(blk2.status_code, 400)
        self.assertIn("No doctor available", blk2.get_json()["error"])

    def test_03_specialty_consultation_templates_validate_store_and_appear_in_timeline(self):
        hdrs_d = self._login("doctor", "doctor123")
        tpl_res = self.client.get("/api/encounters/templates")
        self.assertEqual(tpl_res.status_code, 200)
        tpls = tpl_res.get_json()
        for expected_spec in ("Ophthalmology", "Dental", "Oncology", "Psychiatry", "Pediatrics", "Obstetrics", "General SOAP"):
            self.assertIn(expected_spec, tpls)

        # Negative test: Ophthalmology missing IOP or out-of-range IOP fails 400 ValidationError
        bad_oph = self.client.post(
            "/api/encounters",
            json={
                "patient_id": 1,
                "doctor_id": 1,
                "specialty": "Ophthalmology",
                "specialty_data": {"visual_acuity_od": "6/6", "visual_acuity_os": "6/6", "iop_od": 14},
                "chief_complaint": "Blurry vision",
                "diagnosis": "Myopia",
            },
            headers=hdrs_d,
        )
        self.assertEqual(bad_oph.status_code, 400)

        bad_obs = self.client.post(
            "/api/encounters",
            json={
                "patient_id": 1,
                "doctor_id": 1,
                "specialty": "Obstetrics",
                "specialty_data": {"lmp": "not-a-date", "edd": "2026-10-01", "anc_visits": 2},
                "chief_complaint": "ANC check",
                "diagnosis": "Pregnancy G1P0",
            },
            headers=hdrs_d,
        )
        self.assertEqual(bad_obs.status_code, 400)

        # Positive tests for all 6 specialties + General SOAP
        valid_cases = [
            ("Ophthalmology", {"visual_acuity_od": "6/6", "visual_acuity_os": "6/9", "iop_od": 14, "iop_os": 15}),
            ("Dental", {"tooth_chart": "16, 46", "procedure": "Composite Restoration"}),
            ("Oncology", {"diagnosis": "IDC Breast", "stage": "IIA", "treatment_cycle": "Cycle 2 of 6"}),
            ("Psychiatry", {"mental_status_exam": "Alert, oriented", "risk_screen": "Low", "phq9_score": 4}),
            ("Pediatrics", {"growth_percentile": "65th percentile", "immunisation_status": "Up to date"}),
            ("Obstetrics", {"lmp": "2026-01-10", "edd": "2026-10-17", "anc_visits": 4}),
            ("General SOAP", {"notes": "Routine follow-up"}),
        ]
        for spec, sdata in valid_cases:
            res = self.client.post(
                "/api/encounters",
                json={
                    "patient_id": 1,
                    "doctor_id": 1,
                    "specialty": spec,
                    "specialty_data": sdata,
                    "chief_complaint": f"{spec} chief complaint",
                    "diagnosis": f"{spec} confirmed diagnosis",
                    "plan": "Follow up in 2 weeks",
                },
                headers=hdrs_d,
            )
            self.assertEqual(res.status_code, 201, f"Failed for specialty {spec}: {res.get_data(as_text=True)}")

        # Check EMR encounters & timeline both include parsed specialty JSON
        enc_list = self.client.get("/api/encounters/patient/1").get_json()
        saved_specs = {e["specialty"] for e in enc_list}
        for spec, _ in valid_cases:
            self.assertIn(spec, saved_specs)

        tl = self.client.get("/api/patients/1/timeline").get_json()
        self.assertGreaterEqual(len(tl["encounters"]), 7)
        oph = next(e for e in tl["encounters"] if e["specialty"] == "Ophthalmology")
        self.assertEqual(oph["specialty_data"]["visual_acuity_od"], "6/6")
        self.assertEqual(oph["specialty_data"]["iop_os"], 15)

    def test_04_department_detail_endpoint_and_role_filtered_queue(self):
        # Find Cardiology dept ID
        conn = get_connection()
        try:
            card_id = conn.execute("SELECT department_id FROM departments WHERE name = 'Cardiology'").fetchone()["department_id"]
        finally:
            conn.close()

        # OPD Desk Attendant sees head, schedules, desk, KPIs AND queue
        self._login("desk_ent", "desk123")
        r_desk = self.client.get(f"/api/departments/{card_id}/detail")
        self.assertEqual(r_desk.status_code, 200)
        d_desk = r_desk.get_json()
        self.assertTrue(d_desk["head_of_dept"])
        self.assertGreaterEqual(len(d_desk["doctors"]), 1)
        self.assertGreaterEqual(len(d_desk["doctors"][0]["schedules"]), 5)
        self.assertFalse(d_desk["queue_restricted"])
        self.assertIn("wait_avg_minutes", d_desk["kpis"])
        self.assertIn("no_show_rate_pct", d_desk["kpis"])

        # HR Admin can view department metadata & doctors/schedules, but queue is restricted (no clinical/front_office view)
        self._login("hr_admin", "hradmin123")
        r_hr = self.client.get(f"/api/departments/{card_id}/detail")
        self.assertEqual(r_hr.status_code, 200)
        d_hr = r_hr.get_json()
        self.assertTrue(d_hr["queue_restricted"])
        self.assertEqual(d_hr["queue"], [])


if __name__ == "__main__":
    unittest.main()
