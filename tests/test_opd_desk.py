"""
test_opd_desk.py -- Comprehensive tests for Department-Level OPD Desks:
1. Wrong-department access returns 403 Forbidden and creates audit log.
2. Token numbering is sequential per department per day (<DEPT>-NNN).
3. Duplicate token prevention for the same appointment.
4. Public display board shows token and doctor name only, strictly NO patient names.
"""
import os
import sys
import unittest
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from web_app import app
from database.db_manager import init_db, get_connection
import models.patient as patient_model
import models.doctor as doctor_model
import models.appointment as appointment_model
import models.opd_desk as opd_desk_model


class TestOPDDesk(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        init_db()
        cls.client = app.test_client()

    def test_01_token_numbering_sequential_per_department(self):
        """Tokens must be numbered per department per day with format <DEPT>-NNN."""
        today_str = datetime.now().strftime("%Y-%m-%d")

        conn = get_connection()
        p = conn.execute("SELECT patient_id FROM patients LIMIT 1").fetchone()[0]
        # Get ENT doctor
        d_ent = conn.execute("SELECT doctor_id FROM doctors WHERE department = 'ENT' LIMIT 1").fetchone()
        if not d_ent:
            d_ent_id = doctor_model.add("Dr. ENT Specialist", "ENT", "9876543201")
        else:
            d_ent_id = d_ent[0]
        conn.close()

        # Create two appointments for today
        appt1_id = appointment_model.add(p, d_ent_id, today_str, "09:00", "Confirmed")
        appt2_id = appointment_model.add(p, d_ent_id, today_str, "09:30", "Confirmed")

        # Check in with token issue directly via model
        t1 = opd_desk_model.checkin_patient_and_issue_token(
            appointment_id=appt1_id,
            priority="Normal",
            performed_by="desk_ent"
        )
        self.assertTrue(t1["token_display"].startswith("ENT-"))

        # Issue another
        t2 = opd_desk_model.checkin_patient_and_issue_token(
            appointment_id=appt2_id,
            priority="Urgent",
            performed_by="desk_ent"
        )
        self.assertTrue(t2["token_display"].startswith("ENT-"))
        self.assertEqual(t2["token_number"], t1["token_number"] + 1)

    def test_02_duplicate_token_prevention_for_same_appointment(self):
        """Prevent duplicate tokens for the same appointment on the same day."""
        today_str = datetime.now().strftime("%Y-%m-%d")
        conn = get_connection()
        p = conn.execute("SELECT patient_id FROM patients LIMIT 1").fetchone()[0]
        d_ent = conn.execute("SELECT doctor_id FROM doctors WHERE department = 'ENT' LIMIT 1").fetchone()
        d_ent_id = d_ent[0] if d_ent else doctor_model.add("Dr. ENT Specialist", "ENT", "9876543201")
        conn.close()

        appt_id = appointment_model.add(p, d_ent_id, today_str, "10:00", "Confirmed")

        # Check in first time -> succeeds
        res1 = opd_desk_model.checkin_patient_and_issue_token(
            appointment_id=appt_id,
            priority="Normal",
            performed_by="desk_ent"
        )
        self.assertIsNotNone(res1["queue_id"])

        # Check in second time -> returns already_queued=True without generating new token
        res2 = opd_desk_model.checkin_patient_and_issue_token(
            appointment_id=appt_id,
            priority="Normal",
            performed_by="desk_ent"
        )
        self.assertTrue(res2.get("already_queued"))
        self.assertEqual(res2["queue_id"], res1["queue_id"])
        self.assertEqual(res2["token_display"], res1["token_display"])

    def test_03_wrong_department_access_returns_403_and_audited(self):
        """OPD Desk Attendant accessing unauthorized department gets 403 Forbidden."""
        # Find Cardiology department_id
        conn = get_connection()
        card_dept = conn.execute("SELECT department_id FROM departments WHERE code = 'CARD'").fetchone()[0]
        user_ent = conn.execute("SELECT user_id FROM users WHERE username = 'desk_ent'").fetchone()[0]
        conn.close()

        with self.client.session_transaction() as sess:
            sess["user_id"] = user_ent
            sess["username"] = "desk_ent"
            sess["role"] = "OPD Desk Attendant"
            sess["strict_auth"] = True

        # desk_ent tries to access Cardiology queue (dept_id=card_dept)
        resp = self.client.get(f"/api/opd-desk/queue?department_id={card_dept}")
        self.assertEqual(resp.status_code, 403)
        data = resp.get_json()
        self.assertIn("Access Denied", data.get("error", ""))

        # Verify audit log was created
        conn = get_connection()
        audit_entry = conn.execute(
            "SELECT * FROM audit_log WHERE table_name = 'opd_queue' AND details LIKE '%FORBIDDEN_ACCESS%' ORDER BY log_id DESC LIMIT 1"
        ).fetchone()
        conn.close()
        self.assertIsNotNone(audit_entry)
        self.assertIn("OPD Desk Attendant", audit_entry["details"])

    def test_04_display_board_shows_no_patient_names(self):
        """The public display endpoint must return NO patient names or PII."""
        # Query public display data for ENT
        resp = self.client.get("/api/display-data/ENT")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertIn("department_name", data)
        self.assertIn("now_serving", data)
        self.assertIn("upcoming_tokens", data)

        # Assert no patient_name key exists in now_serving or upcoming_tokens
        if data["now_serving"]:
            self.assertNotIn("patient_name", data["now_serving"])
            self.assertNotIn("patient", data["now_serving"])
            self.assertNotIn("full_name", data["now_serving"])

        for tok in data["upcoming_tokens"]:
            self.assertNotIn("patient_name", tok)
            self.assertNotIn("patient", tok)
            self.assertNotIn("full_name", tok)

        # Assert public HTML view renders without login
        html_resp = self.client.get("/display/ENT")
        self.assertEqual(html_resp.status_code, 200)
        self.assertIn("OPD Live Display Board", html_resp.get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
