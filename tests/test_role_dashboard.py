"""
test_role_dashboard.py -- Verifies Role-Specific Dashboard API, server-side RBAC enforcement,
widget scoping, HTTP 403 audit logging, and ROLE_LANDING stability.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))

from web_app import app
from database.db_manager import init_db, get_connection, seed_demo_sample_data
from config import DASHBOARD_WIDGETS, ROLE_LANDING, get_dashboard_widgets, get_dashboard_title


class TestRoleDashboardRBAC(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        init_db()
        seed_demo_sample_data()

    def setUp(self):
        self.client = app.test_client()

    def _login_demo(self, username):
        resp = self.client.post("/api/auth/demo-login", json={"username": username})
        self.assertEqual(resp.status_code, 200, f"Demo login failed for {username}: {resp.get_data(as_text=True)}")
        return resp.get_json()

    def test_01_all_mapped_roles_receive_only_allowed_widgets_and_titles(self):
        """For each mapped role, /api/dashboard/stats returns exact allowed widgets and role-tailored page title."""
        role_users = [
            ("admin", "System Administrator"),
            ("hospital_manager", "Hospital Manager"),
            ("owner", "Hospital Owner"),
            ("fin_admin", "Finance Admin"),
            ("hr_admin", "HR Admin"),
            ("compliance", "Compliance Officer"),
            ("receptionist", "Receptionist"),
            ("desk_ent", "OPD Desk Attendant"),
            ("doctor", "Doctor"),
            ("nurse", "Nurse"),
            ("ward_manager", "Ward Manager"),
            ("lab_tech", "Lab Technician"),
            ("cashier", "Cashier"),
            ("quality_mgr", "Quality Manager"),
            ("patient", "Patient"),
        ]
        for username, role in role_users:
            with self.subTest(role=role):
                self._login_demo(username)
                resp = self.client.get("/api/dashboard/stats")
                self.assertEqual(resp.status_code, 200)
                data = resp.get_json()

                expected_widgets = set(DASHBOARD_WIDGETS[role])
                self.assertEqual(data["role"], role)
                self.assertEqual(data["page_title"], get_dashboard_title(role))
                self.assertEqual(set(data["allowed_widgets"]), expected_widgets)
                self.assertEqual(set(data["widgets"].keys()), expected_widgets)

    def test_02_receptionist_receives_no_revenue_clinical_or_quality_data(self):
        """Receptionist receives front-desk counts only, never revenue, quality, or clinical metrics."""
        self._login_demo("receptionist")
        resp = self.client.get("/api/dashboard/stats")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()

        self.assertNotIn("total_revenue", data)
        self.assertNotIn("sigma_level", data)
        self.assertNotIn("dpmo", data)
        self.assertNotIn("recent_audit", data)
        self.assertEqual(set(data["kpis"].keys()), {"no_show_rate"})
        self.assertEqual(data["page_title"], "Front Desk Overview")

    def test_03_receptionist_blocked_403_with_audit_on_revenue_and_quality_widgets(self):
        """Calling revenue, quality, or clinical widget endpoints directly as Receptionist returns HTTP 403 + audit entry."""
        self._login_demo("receptionist")

        for url in [
            "/api/dashboard/widgets/revenue",
            "/api/dashboard/widgets/total_revenue",
            "/api/dashboard/widgets/dpmo_sigma",
            "/api/dashboard/widgets/quality",
            "/api/dashboard/widgets/open_capa",
            "/api/dashboard/widgets/lab_tat",
            "/api/dashboard/stats?widget=revenue",
            "/api/dashboard/stats?widget=dpmo_sigma",
            "/api/dashboard/kpis?kpi=lab_tat",
            "/api/tqm/six-sigma",
        ]:
            with self.subTest(url=url):
                r = self.client.get(url)
                self.assertEqual(r.status_code, 403, f"Expected 403 on {url}, got {r.status_code}")

        conn = get_connection()
        try:
            row = conn.execute(
                """
                SELECT action, table_name, details
                FROM audit_log
                WHERE performed_by = 'receptionist' AND details LIKE '%FORBIDDEN_ACCESS%'
                ORDER BY log_id DESC LIMIT 1
                """
            ).fetchone()
            self.assertIsNotNone(row, "Expected FORBIDDEN_ACCESS audit record for receptionist widget probe")
            self.assertEqual(row["table_name"], "access_control")
        finally:
            conn.close()

    def test_04_cashier_and_patient_blocked_from_forbidden_widgets_and_kpis(self):
        """Cashier and Patient receive HTTP 403 on unauthorized KPIs and widgets."""
        self._login_demo("cashier")
        self.assertEqual(self.client.get("/api/dashboard/widgets/critical_lab_values").status_code, 403)
        self.assertEqual(self.client.get("/api/dashboard/kpis").status_code, 403)
        self.assertEqual(self.client.get("/api/dashboard/widgets/today_collections").status_code, 200)

        self._login_demo("patient")
        self.assertEqual(self.client.get("/api/dashboard/widgets/total_revenue").status_code, 403)
        self.assertEqual(self.client.get("/api/dashboard/widgets/open_capa").status_code, 403)
        self.assertEqual(self.client.get("/api/dashboard/kpis").status_code, 403)
        self.assertEqual(self.client.get("/api/dashboard/widgets/my_upcoming_appointments").status_code, 200)

    def test_05_unlisted_roles_get_minimal_welcome_with_permitted_modules(self):
        """Roles not listed in DASHBOARD_WIDGETS receive welcome_modules and 403 on clinical/revenue widgets."""
        for username, role in [("radiologist", "Radiologist"), ("security_officer", "Security Officer"), ("mrd_officer", "MRD Officer")]:
            with self.subTest(role=role):
                self._login_demo(username)
                resp = self.client.get("/api/dashboard/stats")
                self.assertEqual(resp.status_code, 200)
                data = resp.get_json()
                self.assertEqual(data["allowed_widgets"], ["welcome_modules"])
                self.assertIn("welcome_modules", data["widgets"])
                modules = data["widgets"]["welcome_modules"]["permitted_modules"]
                self.assertGreater(len(modules), 0)
                self.assertEqual(self.client.get("/api/dashboard/widgets/revenue").status_code, 403)

    def test_06_role_landing_unchanged(self):
        """ROLE_LANDING routes stay unchanged across all primary roles."""
        self.assertEqual(ROLE_LANDING["System Administrator"], "dashboard")
        self.assertEqual(ROLE_LANDING["Hospital Manager"], "dashboard")
        self.assertEqual(ROLE_LANDING["Doctor"], "emr")
        self.assertEqual(ROLE_LANDING["Nurse"], "nursing")
        self.assertEqual(ROLE_LANDING["Ward Manager"], "bedboard")
        self.assertEqual(ROLE_LANDING["Receptionist"], "patients")
        self.assertEqual(ROLE_LANDING["OPD Desk Attendant"], "opd-desk")
        self.assertEqual(ROLE_LANDING["Lab Technician"], "lab")
        self.assertEqual(ROLE_LANDING["Cashier"], "billing")
        self.assertEqual(ROLE_LANDING["Patient"], "portal")
        self.assertEqual(ROLE_LANDING["Quality Manager"], "audit")


if __name__ == "__main__":
    unittest.main()
