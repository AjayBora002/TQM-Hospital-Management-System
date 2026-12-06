"""
test_ui_polish_task2.py -- Automated tests for Task 2: UI Polish, KPIs, Search, Accessibility & Static Assets
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))

from web_app import app
from database.db_manager import init_db
from models import kpi as kpi_model
from models import patient as patient_model


class TestUiPolishTask2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        init_db()
        cls.client = app.test_client()

    def setUp(self):
        self.client = app.test_client()
        self.client.post("/api/auth/demo-login", json={"username": "admin"})

    def test_01_bed_occupancy_kpi_and_dashboard_breakdowns(self):
        """Bed occupancy KPI and real appointment/room breakdowns are returned from stored DB records."""
        occ = kpi_model.get_bed_occupancy_kpi(threshold_pct=85.0)
        self.assertIn("total_beds", occ)
        self.assertIn("occupied_beds", occ)
        self.assertIn("occupancy_pct", occ)
        self.assertGreater(occ["total_beds"], 0)

        res = self.client.get("/api/dashboard/stats")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertIn("kpis", data)
        self.assertIn("bed_occupancy", data["kpis"])
        self.assertIn("appointment_status_breakdown", data)
        self.assertIn("room_status_breakdown", data)

    def test_02_global_patient_search_by_uhid_and_phone(self):
        """GET /api/patients?q= matches patient by UHID, phone number, or full name."""
        patients = patient_model.list_all()
        self.assertTrue(len(patients) > 0)
        sample = patients[0]
        uhid = sample["uhid"] or patient_model.format_uhid(sample["patient_id"])
        phone = sample["phone"]

        res_uhid = self.client.get(f"/api/patients?q={uhid}")
        self.assertEqual(res_uhid.status_code, 200)
        ids_uhid = [p["patient_id"] for p in res_uhid.get_json()]
        self.assertIn(sample["patient_id"], ids_uhid)

        # Search by last 5 digits of phone
        digits = "".join(ch for ch in phone if ch.isdigit())[-5:]
        res_phone = self.client.get(f"/api/patients?q={digits}")
        self.assertEqual(res_phone.status_code, 200)
        ids_phone = [p["patient_id"] for p in res_phone.get_json()]
        self.assertIn(sample["patient_id"], ids_phone)

    def test_03_ui_shell_contains_accessibility_charts_kpis_and_shortcuts(self):
        """Main SPA shell contains skip link, shortcuts modal, 5 KPI cards, 2 SVG chart containers, and ui_polish.js."""
        res = self.client.get("/")
        self.assertEqual(res.status_code, 200)
        html = res.get_data(as_text=True)

        self.assertIn('class="skip-link"', html)
        self.assertIn('id="shortcutsModal"', html)
        self.assertIn('id="shortcutsHelpBtn"', html)
        self.assertIn('id="card-kpi-bed-occupancy"', html)
        self.assertIn('id="kpiThresholdSvgChart"', html)
        self.assertIn('id="apptBreakdownSvgChart"', html)
        self.assertIn("ui_polish.js", html)

    def test_04_static_ui_polish_and_dark_mode_css_tokens(self):
        """Static CSS tokens and ui_polish.js load with HTTP 200 and contain expected dark theme & responsive rules."""
        js_res = self.client.get("/static/js/core/ui_polish.js")
        self.assertEqual(js_res.status_code, 200)
        js_txt = js_res.get_data(as_text=True)
        self.assertIn("prefers-color-scheme", js_txt)
        self.assertIn("renderKpiThresholdSvgChart", js_txt)
        self.assertIn("mobile-card-table", js_txt)
        js_res.close()

        tok_res = self.client.get("/static/css/tokens.css")
        self.assertEqual(tok_res.status_code, 200)
        tok_txt = tok_res.get_data(as_text=True)
        self.assertIn('[data-theme="dark"]', tok_txt)
        tok_res.close()

        comp_res = self.client.get("/static/css/components.css")
        self.assertEqual(comp_res.status_code, 200)
        comp_txt = comp_res.get_data(as_text=True)
        self.assertIn("kpi-status-pill", comp_txt)
        self.assertIn("mobile-card-table", comp_txt)
        comp_res.close()

    def test_module_layout_single_column_collapse_rules_present(self):
        """Global CSS and JS collapse .module-layout when .form-card is hidden by RBAC."""
        css_res = self.client.get("/static/css/style.css")
        self.assertEqual(css_res.status_code, 200)
        css_txt = css_res.get_data(as_text=True)
        self.assertIn(".module-layout:has(> .form-card[hidden])", css_txt)
        self.assertIn(".module-layout.module-layout--single", css_txt)
        self.assertIn("grid-column: 1 / -1", css_txt)
        self.assertIn("#tab-doctors table", css_txt)
        css_res.close()

        app_res = self.client.get("/static/js/app.js")
        self.assertEqual(app_res.status_code, 200)
        app_txt = app_res.get_data(as_text=True)
        self.assertIn("syncModuleLayoutState", app_txt)
        self.assertIn("module-layout--single", app_txt)
        self.assertIn("TAB_REQUIRED_FINE_PERMS", app_txt)
        app_res.close()


if __name__ == "__main__":
    unittest.main()
