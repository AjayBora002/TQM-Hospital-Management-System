"""
test_pharmacy_removed.py -- Verifies the Pharmacy Out-of-Scope Amendment:
- Pharmacist role and Pharmacy department are absent.
- Pharmacy dispensing, PO, expiry, stock, and return routes return HTTP 404.
- Prescribing via Drug Formulary, allergy safety checks, formulary Admin CRUD,
  and Rx printable patient-choice footer remain fully operational.
"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import config
from database.db_manager import init_db, seed_demo_sample_data, get_connection
from auth.permissions import ALL_ROLES, ROLE_PERMISSIONS
from models import patient as patient_model
from models import doctor as doctor_model
from models import medicine as medicine_model
from models import prescription as prescription_model
from web_app import app


class TestPharmacyRemovedAmendment(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmpdir = tempfile.TemporaryDirectory()
        cls._orig_db = config.DB_PATH
        config.DB_PATH = os.path.join(cls._tmpdir.name, "test_pharma_amend.db")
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
        self.assertEqual(resp.status_code, 200)
        token = resp.get_json().get("csrf_token")
        return {"X-CSRF-Token": token} if token else {}

    def test_01_pharmacist_role_and_pharmacy_department_removed(self):
        self.assertNotIn("Pharmacist", ALL_ROLES)
        self.assertNotIn("Pharmacist", ROLE_PERMISSIONS)
        self.assertNotIn("Pharmacy", config.DEPARTMENTS)
        with get_connection() as conn:
            dept = conn.execute("SELECT 1 FROM departments WHERE name = 'Pharmacy'").fetchone()
            self.assertIsNone(dept)
            user = conn.execute("SELECT 1 FROM users WHERE LOWER(role) = 'pharmacist'").fetchone()
            self.assertIsNone(user)

    def test_02_pharmacy_routes_return_404(self):
        headers = self._login_as("admin", "admin123")
        removed_get = [
            "/api/medicines",
            "/api/medicines/expired",
            "/api/purchase-orders",
            "/api/pharmacy-returns",
            "/api/export/medicines",
        ]
        for path in removed_get:
            resp = self.client.get(path)
            self.assertEqual(resp.status_code, 404, f"Expected 404 for GET {path}, got {resp.status_code}")

        removed_post = [
            ("/api/medicines", {"name": "Test"}),
            ("/api/purchase-orders", {"medicine_id": 1}),
            ("/api/purchase-orders/auto-generate", {}),
            ("/api/pharmacy-returns", {"uhid": "UHID-2026-000001"}),
            ("/api/prescriptions/1/dispense", {}),
        ]
        for path, body in removed_post:
            resp = self.client.post(path, json=body, headers=headers)
            self.assertEqual(resp.status_code, 404, f"Expected 404 for POST {path}, got {resp.status_code}")

    def test_03_formulary_admin_crud_prescribing_safety_and_footer_work(self):
        admin_hdrs = self._login_as("admin", "admin123")
        create_resp = self.client.post(
            "/api/formulary",
            json={
                "name": "Cetirizine-Test-Uniq",
                "form": "Tablet",
                "strength": "10mg",
                "category": "Antihistamine",
                "allergy_class": "None",
            },
            headers=admin_hdrs,
        )
        self.assertEqual(create_resp.status_code, 201)
        fid = create_resp.get_json()["formulary_id"]
        dup_resp = self.client.post(
            "/api/formulary",
            json={
                "name": "Cetirizine-Test-Uniq",
                "form": "Tablet",
                "strength": "10mg",
                "category": "Antihistamine",
                "allergy_class": "None",
            },
            headers=admin_hdrs,
        )
        self.assertEqual(dup_resp.status_code, 409)

        doc_hdrs = self._login_as("doctor", "doctor123")
        form_list = self.client.get("/api/formulary")
        self.assertEqual(form_list.status_code, 200)
        items = form_list.get_json()
        self.assertTrue(any(f["name"] == "Cetirizine-Test-Uniq" for f in items))

        p_id = patient_model.add("Allergic Test", "Male", "1991-03-10", "O+", "9876500112", "Delhi", allergies="Penicillin")
        d_id = 1
        amox = next(f for f in items if "Amoxicillin" in f["name"])

        # Allergy contraindication check still blocks
        bad_rx = self.client.post(
            "/api/prescriptions",
            json={
                "patient_id": p_id,
                "doctor_id": d_id,
                "medicine_id": amox["formulary_id"],
                "dosage": "500mg",
                "frequency": "Twice daily",
                "duration_days": 5,
            },
            headers=doc_hdrs,
        )
        self.assertEqual(bad_rx.status_code, 400)
        self.assertIn("CLINICAL SAFETY ALERT", bad_rx.get_json()["error"])

        # Safe prescription succeeds and prints patient-choice footer
        ok_rx = self.client.post(
            "/api/prescriptions",
            json={
                "patient_id": p_id,
                "doctor_id": d_id,
                "medicine_id": fid,
                "dosage": "10mg",
                "frequency": "Once daily",
                "duration_days": 5,
            },
            headers=doc_hdrs,
        )
        self.assertEqual(ok_rx.status_code, 201)
        rx_id = ok_rx.get_json()["prescription_id"]
        print_resp = self.client.get(f"/api/prescriptions/{rx_id}/print")
        self.assertEqual(print_resp.status_code, 200)
        self.assertEqual(
            print_resp.get_json()["notice"],
            "Medicines to be purchased from the pharmacy of the patient's choice",
        )


if __name__ == "__main__":
    unittest.main()
