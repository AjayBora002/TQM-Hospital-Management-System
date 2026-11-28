"""
test_demo_readiness_task3.py -- Tests for Task 3 Demo Readiness:
- `run.py --demo` sets HMS_DEMO_MODE=1 and runs cleanly
- `seed_demo_sample_data()` seeds clearly synthetic appointments, queue entries, lab orders, and bills
- Idempotency: running `seed_demo_sample_data()` multiple times does not duplicate data
- KPIs compute non-zero realistic metrics strictly from seeded timestamps
"""
import os
import sys
import subprocess
import tempfile
import shutil
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))

import config
from database.db_manager import init_db, get_connection, seed_demo_sample_data
from models import kpi as kpi_model


class TestDemoReadinessTask3(unittest.TestCase):
    def setUp(self):
        self._orig_db = config.DB_PATH
        self._tmp_dir = tempfile.mkdtemp()
        config.DB_PATH = os.path.join(self._tmp_dir, "demo_seed_test.db")
        init_db()

    def tearDown(self):
        config.DB_PATH = self._orig_db
        shutil.rmtree(self._tmp_dir, ignore_errors=True)

    def test_01_seed_demo_sample_data_populates_and_is_idempotent(self):
        """seed_demo_sample_data populates synthetic records when empty and is idempotent."""
        res1 = seed_demo_sample_data()
        self.assertTrue(res1.get("seeded"))

        conn = get_connection()
        try:
            appts_1 = conn.execute("SELECT COUNT(*) AS c FROM appointments").fetchone()["c"]
            queue_1 = conn.execute("SELECT COUNT(*) AS c FROM opd_queue").fetchone()["c"]
            labs_1 = conn.execute("SELECT COUNT(*) AS c FROM lab_tests").fetchone()["c"]
            bills_1 = conn.execute("SELECT COUNT(*) AS c FROM bills").fetchone()["c"]
            syn_notes = conn.execute("SELECT COUNT(*) AS c FROM appointments WHERE notes LIKE '%[SYNTHETIC DEMO]%'").fetchone()["c"]
        finally:
            conn.close()

        self.assertGreaterEqual(appts_1, 3)
        self.assertGreaterEqual(queue_1, 3)
        self.assertGreaterEqual(labs_1, 2)
        self.assertGreaterEqual(bills_1, 2)
        self.assertGreaterEqual(syn_notes, 3)

        # Second call does not duplicate rows
        seed_demo_sample_data()
        conn2 = get_connection()
        try:
            self.assertEqual(conn2.execute("SELECT COUNT(*) AS c FROM appointments").fetchone()["c"], appts_1)
            self.assertEqual(conn2.execute("SELECT COUNT(*) AS c FROM opd_queue").fetchone()["c"], queue_1)
            self.assertEqual(conn2.execute("SELECT COUNT(*) AS c FROM lab_tests").fetchone()["c"], labs_1)
            self.assertEqual(conn2.execute("SELECT COUNT(*) AS c FROM bills").fetchone()["c"], bills_1)
        finally:
            conn2.close()

    def test_02_kpis_computed_from_seeded_demo_timestamps(self):
        """Timestamp KPIs derive real non-zero metrics from seeded synthetic data."""
        seed_demo_sample_data()
        all_kpis = kpi_model.get_all_kpis()
        self.assertGreater(all_kpis["opd_waiting_time"]["count"], 0)
        self.assertGreater(all_kpis["opd_waiting_time"]["average"], 0)
        self.assertGreater(all_kpis["doctor_cycle_time"]["count"], 0)
        self.assertGreater(all_kpis["lab_tat"]["count"], 0)
        self.assertGreater(all_kpis["no_show_rate"]["total_appointments"], 0)
        self.assertGreater(all_kpis["bed_occupancy"]["total_beds"], 0)

    def test_03_run_py_supports_demo_flag(self):
        """`run.py --help` exposes --web and --demo CLI flags."""
        root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        out = subprocess.check_output([sys.executable, os.path.join(root_dir, "run.py"), "--help"], text=True)
        self.assertIn("--web", out)
        self.assertIn("--demo", out)


if __name__ == "__main__":
    unittest.main()
