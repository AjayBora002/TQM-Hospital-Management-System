"""
test_kpis_task5.py -- Tests for Clinical & Operational KPIs derived from stored timestamps.
Verifies:
- OPD waiting time (check_in_time to consult_start_time)
- Doctor cycle time (consult_start_time to consult_end_time)
- Lab turnaround time (sample_collected_at to verified_at)
- Appointment no-show rate
- Configurable thresholds, breach counts, averages, and medians
- API endpoint /api/dashboard/kpis with query parameters
- Graceful handling of null/empty/malformed timestamps (negative test)
"""
import os
import sys
import unittest
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from database.db_manager import get_connection, init_db
import models.kpi as kpi_model
from web_app import app


class TestKPIsTask5(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        init_db()
        conn = get_connection()
        p = conn.execute("SELECT patient_id FROM patients LIMIT 1").fetchone()
        d = conn.execute("SELECT doctor_id FROM doctors LIMIT 1").fetchone()
        cls.patient_id = p["patient_id"] if p else 1
        cls.doctor_id = d["doctor_id"] if d else 2
        conn.close()

    def setUp(self):
        self.conn = get_connection()
        self.app = app.test_client()
        self.app.testing = True

        # Clean relevant tables for deterministic test results
        self.conn.execute("DELETE FROM opd_queue WHERE token_number IN (991, 992, 999)")
        self.conn.execute("DELETE FROM lab_tests WHERE notes LIKE '%TEST_KPI%'")
        self.conn.execute("DELETE FROM appointments WHERE notes LIKE '%TEST_KPI%'")
        self.conn.commit()

    def tearDown(self):
        self.conn.execute("DELETE FROM opd_queue WHERE token_number IN (991, 992, 999)")
        self.conn.execute("DELETE FROM lab_tests WHERE notes LIKE '%TEST_KPI%'")
        self.conn.execute("DELETE FROM appointments WHERE notes LIKE '%TEST_KPI%'")
        self.conn.commit()
        self.conn.close()

    def _login_as_admin(self):
        with self.app.session_transaction() as sess:
            sess["user_id"] = 1
            sess["username"] = "admin"
            sess["role"] = "Admin"
            sess["logged_in"] = True

    def test_opd_waiting_time_and_doctor_cycle_time(self):
        """Test OPD waiting time and cycle time computation from stored timestamps."""
        # Row 1: Check-in: 09:00, Start: 09:20, End: 09:35 -> Wait: 20m, Cycle: 15m
        self.conn.execute("""
            INSERT INTO opd_queue (patient_id, doctor_id, token_number, queue_date, check_in_time, consult_start_time, consult_end_time, status)
            VALUES (?, ?, 991, '2026-11-20', '2026-11-20T09:00:00', '2026-11-20T09:20:00', '2026-11-20T09:35:00', 'Completed')
        """, (self.patient_id, self.doctor_id))
        # Row 2: Check-in: 09:10, Start: 09:50, End: 10:15 -> Wait: 40m, Cycle: 25m
        self.conn.execute("""
            INSERT INTO opd_queue (patient_id, doctor_id, token_number, queue_date, check_in_time, consult_start_time, consult_end_time, status)
            VALUES (?, ?, 992, '2026-11-20', '2026-11-20T09:10:00', '2026-11-20T09:50:00', '2026-11-20T10:15:00', 'Completed')
        """, (self.patient_id, self.doctor_id))
        self.conn.commit()

        # OPD Wait test
        wait_kpi = kpi_model.get_opd_waiting_time_kpi(threshold_minutes=30.0)
        self.assertGreaterEqual(wait_kpi["count"], 2)
        # Check that values list includes 20.0 and 40.0
        self.assertIn(20.0, wait_kpi["values"])
        self.assertIn(40.0, wait_kpi["values"])
        self.assertGreaterEqual(wait_kpi["breached_count"], 1)

        # Doctor Cycle test
        cycle_kpi = kpi_model.get_doctor_cycle_time_kpi(threshold_minutes=20.0)
        self.assertGreaterEqual(cycle_kpi["count"], 2)
        self.assertIn(15.0, cycle_kpi["values"])
        self.assertIn(25.0, cycle_kpi["values"])

    def test_lab_tat_computation(self):
        """Test Lab turnaround time calculation from sample collection to verification."""
        # Lab 1: Collected 10:00, Verified 12:00 -> TAT: 120m
        self.conn.execute("""
            INSERT INTO lab_tests (patient_id, doctor_id, test_name, category, unit, ref_min, ref_max, status, abnormal_flag, created_at, sample_collected_at, verified_at, notes)
            VALUES (?, ?, 'CBC', 'Hematology', 'g/dL', 12.0, 16.0, 'Verified', 0, '2026-11-20 08:00:00', '2026-11-20T10:00:00', '2026-11-20T12:00:00', 'TEST_KPI_LAB1')
        """, (self.patient_id, self.doctor_id))
        # Lab 2: Collected 10:00, Verified 15:00 -> TAT: 300m (>240m breach)
        self.conn.execute("""
            INSERT INTO lab_tests (patient_id, doctor_id, test_name, category, unit, ref_min, ref_max, status, abnormal_flag, created_at, sample_collected_at, verified_at, notes)
            VALUES (?, ?, 'LFT', 'Biochemistry', 'U/L', 10.0, 40.0, 'Verified', 0, '2026-11-20 08:00:00', '2026-11-20T10:00:00', '2026-11-20T15:00:00', 'TEST_KPI_LAB2')
        """, (self.patient_id, self.doctor_id))
        self.conn.commit()

        tat_kpi = kpi_model.get_lab_tat_kpi(threshold_minutes=240.0)
        self.assertGreaterEqual(tat_kpi["count"], 2)
        self.assertIn(120.0, tat_kpi["values"])
        self.assertIn(300.0, tat_kpi["values"])
        self.assertGreaterEqual(tat_kpi["breached_count"], 1)

    def test_noshow_rate_computation(self):
        """Test No-Show rate calculation."""
        # Insert 4 completed and 1 no-show (different time slots to respect Task 2 unique index)
        slots = ['09:00', '09:15', '09:30', '09:45']
        for slot in slots:
            self.conn.execute("""
                INSERT INTO appointments (patient_id, doctor_id, appt_date, appt_time, status, notes, created_at)
                VALUES (?, ?, '2026-11-25', ?, 'Completed', 'TEST_KPI_APP', '2026-11-20 08:00:00')
            """, (self.patient_id, self.doctor_id, slot))
        self.conn.execute("""
            INSERT INTO appointments (patient_id, doctor_id, appt_date, appt_time, status, notes, created_at)
            VALUES (?, ?, '2026-11-25', '10:00', 'No-show', 'TEST_KPI_APP', '2026-11-20 08:00:00')
        """, (self.patient_id, self.doctor_id))
        self.conn.commit()

        noshow_kpi = kpi_model.get_noshow_rate_kpi(threshold_pct=5.0)
        self.assertGreater(noshow_kpi["total_appointments"], 0)
        self.assertGreaterEqual(noshow_kpi["noshow_count"], 1)
        self.assertIsInstance(noshow_kpi["noshow_rate_pct"], float)
        self.assertIn("breached", noshow_kpi)

    def test_kpi_dashboard_api_endpoint(self):
        """Test /api/dashboard/kpis endpoint returns all metrics and supports query params."""
        self._login_as_admin()
        resp = self.app.get("/api/dashboard/kpis?wait_threshold=25.0&cycle_threshold=10.0&tat_threshold=180.0&noshow_threshold=15.0")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()

        self.assertIn("opd_waiting_time", data)
        self.assertIn("doctor_cycle_time", data)
        self.assertIn("lab_tat", data)
        self.assertIn("no_show_rate", data)

        self.assertEqual(data["opd_waiting_time"]["threshold"], 25.0)
        self.assertEqual(data["doctor_cycle_time"]["threshold"], 10.0)
        self.assertEqual(data["lab_tat"]["threshold"], 180.0)
        self.assertEqual(data["no_show_rate"]["threshold_pct"], 15.0)

    def test_negative_malformed_timestamps_handling(self):
        """Negative test: corrupted or null timestamps should not crash KPI calculations."""
        self.conn.execute("""
            INSERT INTO opd_queue (patient_id, doctor_id, token_number, queue_date, check_in_time, consult_start_time, status)
            VALUES (?, ?, 999, '2026-11-20', 'INVALID_DATE', 'NOT_A_TIMESTAMP', 'Waiting')
        """, (self.patient_id, self.doctor_id))
        self.conn.execute("""
            INSERT INTO lab_tests (patient_id, doctor_id, test_name, category, unit, ref_min, ref_max, status, abnormal_flag, created_at, sample_collected_at, verified_at, notes)
            VALUES (?, ?, 'Corrupted', 'Other', 'unit', 0, 100, 'Pending', 0, '2026-11-20 08:00:00', 'GARBAGE', NULL, 'TEST_KPI_CORRUPT')
        """, (self.patient_id, self.doctor_id))
        self.conn.commit()

        # Should execute cleanly without raising UnboundLocalError or ValueError
        wait_kpi = kpi_model.get_opd_waiting_time_kpi()
        cycle_kpi = kpi_model.get_doctor_cycle_time_kpi()
        lab_tat_kpi = kpi_model.get_lab_tat_kpi()

        self.assertIsInstance(wait_kpi["average"], float)
        self.assertIsInstance(cycle_kpi["average"], float)
        self.assertIsInstance(lab_tat_kpi["average"], float)


if __name__ == "__main__":
    unittest.main()
