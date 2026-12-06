"""
test_phase1_audit_fixes.py -- Regression & Negative Tests for Phase 1 Audit Fixes.
Covers:
  - Single sidebar toggle button in shell HTML (no duplicate sidebar-toggle-btn)
  - /api/visitors GET, POST, validation (missing name, bad phone), checkout, and RBAC 403
  - /api/icu and /api/transfers endpoints and RBAC 403
  - /api/audit allows quality:view (Quality Manager) and denies Receptionist/Cashier (403)
  - /api/doctors, /api/doctors/choices, /api/departments allow Doctor/HR Manager and deny Patient (403)
  - /api/clinical-orders and /api/communication/messages allow Ward Manager (inpatient:view) and deny Cashier (403)
  - #fb-comments required attribute and accessible aria-label attributes on 6 search/filter inputs
"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import config
from database.db_manager import init_db, seed_demo_sample_data
from web_app import app


class TestPhase1AuditFixes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmpdir = tempfile.TemporaryDirectory()
        cls._orig_db = config.DB_PATH
        config.DB_PATH = os.path.join(cls._tmpdir.name, "test_phase1_audit.db")
        init_db()
        seed_demo_sample_data()
        cls.client = app.test_client()

    @classmethod
    def tearDownClass(cls):
        config.DB_PATH = cls._orig_db
        cls._tmpdir.cleanup()

    def _login_as(self, username, password):
        self.client.post("/api/auth/logout")
        resp = self.client.post("/api/auth/login", json={"username": username, "password": password})
        self.assertEqual(resp.status_code, 200, f"Login failed for {username}: {resp.get_data(as_text=True)}")
        token = resp.get_json().get("csrf_token")
        return {"X-CSRF-Token": token} if token else {}

    def test_01_single_sidebar_toggle_and_accessible_controls(self):
        self._login_as("admin", "admin123")
        html = self.client.get("/").get_data(as_text=True)
        self.assertEqual(html.count("sidebar-toggle-btn"), 1)
        self.assertEqual(html.count('id="sidebarToggleBtn"'), 1)

        # Single sidebar toggle & proper RBAC data-module attributes
        self.assertIn('data-tab="icu" data-module="inpatient"', html)
        self.assertIn('data-tab="radiology" data-module="diagnostics"', html)

        # Required feedback comments & labeled search/filter inputs
        self.assertIn('id="fb-comments" class="form-control" rows="2" required', html)
        for input_id in (
            'id="search-patients"',
            'id="search-appointments"',
            'id="emrSearchPatientInput"',
            'id="search-prescriptions"',
            'id="search-bills"',
            'id="doc-dept-filter"',
        ):
            self.assertIn(input_id, html)
            idx = html.index(input_id)
            snippet = html[idx:idx + 180]
            self.assertIn("aria-label=", snippet, f"Missing aria-label on {input_id}")

    def test_02_visitors_endpoint_crud_validation_and_rbac(self):
        headers = self._login_as("receptionist", "recep123")
        res_list = self.client.get("/api/visitors")
        self.assertEqual(res_list.status_code, 200)
        self.assertIsInstance(res_list.get_json(), list)

        # Validation: missing visitor_name -> 400
        res_bad = self.client.post("/api/visitors", json={"visitor_name": "", "phone": "9876543210"}, headers=headers)
        self.assertEqual(res_bad.status_code, 400)

        # Validation: non-10-digit phone -> 400
        res_bad_phone = self.client.post("/api/visitors", json={"visitor_name": "Karan", "phone": "123"}, headers=headers)
        self.assertEqual(res_bad_phone.status_code, 400)

        # Create valid visitor pass -> 201 & checkout -> 200
        res_ok = self.client.post(
            "/api/visitors",
            json={"visitor_name": "Meera Sharma", "phone": "9812345678", "relation": "Sister"},
            headers=headers,
        )
        self.assertEqual(res_ok.status_code, 201)
        vis_id = res_ok.get_json()["visitor_id"]

        res_co = self.client.post(f"/api/visitors/{vis_id}/checkout", json={}, headers=headers)
        self.assertEqual(res_co.status_code, 200)

        # Negative RBAC: Patient cannot view or create visitors -> 403
        pat_headers = self._login_as("patient", "patient123")
        self.assertEqual(self.client.get("/api/visitors").status_code, 403)
        self.assertEqual(
            self.client.post("/api/visitors", json={"visitor_name": "Blocked"}, headers=pat_headers).status_code,
            403,
        )

    def test_03_icu_and_transfers_endpoints_and_rbac(self):
        self._login_as("nurse", "nurse123")
        res_icu = self.client.get("/api/icu")
        self.assertEqual(res_icu.status_code, 200)
        self.assertIsInstance(res_icu.get_json(), list)

        res_tr = self.client.get("/api/transfers")
        self.assertEqual(res_tr.status_code, 200)
        self.assertIsInstance(res_tr.get_json(), list)

        # Negative RBAC: Receptionist does not have inpatient view -> 403
        self._login_as("receptionist", "recep123")
        self.assertEqual(self.client.get("/api/icu").status_code, 403)
        self.assertEqual(self.client.get("/api/transfers").status_code, 403)

    def test_04_audit_endpoint_allows_quality_manager_and_blocks_receptionist(self):
        self._login_as("quality_mgr", "quality123")
        res_qm = self.client.get("/api/audit")
        self.assertEqual(res_qm.status_code, 200)
        self.assertIsInstance(res_qm.get_json(), list)

        self._login_as("hospital_manager", "hosp123")
        self.assertEqual(self.client.get("/api/audit").status_code, 200)

        # Negative RBAC: Receptionist and Cashier blocked -> 403
        self._login_as("receptionist", "recep123")
        self.assertEqual(self.client.get("/api/audit").status_code, 403)
        self._login_as("cashier", "cash123")
        self.assertEqual(self.client.get("/api/audit").status_code, 403)

    def test_05_doctors_departments_and_inpatient_cross_module_permissions(self):
        # Doctor needs doctor choices for prescriptions/EMR
        self._login_as("doctor", "doctor123")
        self.assertEqual(self.client.get("/api/doctors/choices").status_code, 200)

        # HR Manager needs doctors & departments
        self._login_as("hr_admin", "hradmin123")
        self.assertEqual(self.client.get("/api/doctors").status_code, 200)
        self.assertEqual(self.client.get("/api/departments").status_code, 200)

        # Ward Manager (inpatient:view) needs clinical orders & ward comms
        self._login_as("ward_manager", "ward123")
        self.assertEqual(self.client.get("/api/clinical-orders").status_code, 200)
        self.assertEqual(self.client.get("/api/communication/messages").status_code, 200)

        # Negative RBAC checks
        self._login_as("patient", "patient123")
        self.assertEqual(self.client.post("/api/doctors", json={"full_name": "Unauthorized Doc", "department": "Cardiology", "phone": "9800000000"}).status_code, 403)
        self.assertEqual(self.client.get("/api/departments").status_code, 403)

        self._login_as("cashier", "cash123")
        self.assertEqual(self.client.get("/api/clinical-orders").status_code, 403)
        self.assertEqual(self.client.get("/api/communication/messages").status_code, 403)


if __name__ == "__main__":
    unittest.main()
