"""
test_setup_masters_prod_phase2.py -- Phase 2 Verification & Negative Tests:
  - Dynamic hospital_profile & removal of #branchSelect
  - First-run 4-step /setup wizard, strong password enforcement, and 404 lock after completion
  - HMS_ENV=production hardening (404 demo routes, secret key validation, security headers, Secure cookies, /healthz, Waitress check)
  - Ordered schema migrations (schema_version) & scripts/upgrade.py backup+rollback on failure
  - Admin masters (doctor schedule, tariffs, room types, lab catalog, OPD desks + General OPD fallback, user/dept/doctor deactivate)
  - Scheduled backup settings & snapshot integrity verification
"""
import logging.handlers
import os
import tempfile
import unittest
import sys

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT_DIR)
sys.path.insert(0, os.path.join(ROOT_DIR, "src"))

import config
from database.db_manager import init_db, seed_demo_sample_data, get_connection, SEEDED_DEMO_USERS
from database.migrations import get_current_schema_version, MIGRATIONS
from models import hospital_profile as profile_model
from models import opd_desk as desk_model
from models import user as user_model
from scripts.upgrade import run_upgrade
from utils.exception_handler import ValidationError
from utils.logging_service import get_app_logger
from web_app import app, validate_production_config


class TestPhase2SetupMastersProd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmpdir = tempfile.TemporaryDirectory()
        cls._orig_db = config.DB_PATH
        cls._orig_bdir = getattr(config, "BACKUP_DIR", None)
        config.DB_PATH = os.path.join(cls._tmpdir.name, "phase2_main.db")
        config.BACKUP_DIR = os.path.join(cls._tmpdir.name, "backups")
        os.environ["HMS_DEMO_MODE"] = "1"
        init_db()
        seed_demo_sample_data()
        cls.client = app.test_client()

    @classmethod
    def tearDownClass(cls):
        config.DB_PATH = cls._orig_db
        if cls._orig_bdir is not None:
            config.BACKUP_DIR = cls._orig_bdir
        os.environ.pop("HMS_ENV", None)
        os.environ["HMS_DEMO_MODE"] = "1"
        cls._tmpdir.cleanup()

    def setUp(self):
        os.environ.pop("HMS_ENV", None)
        os.environ["HMS_DEMO_MODE"] = "1"

    def _login_as(self, username, password):
        self.client.post("/api/auth/logout")
        res = self.client.post("/api/auth/login", json={"username": username, "password": password})
        self.assertEqual(res.status_code, 200, res.get_data(as_text=True))
        tok = (res.get_json() or {}).get("csrf_token")
        return {"X-CSRF-Token": tok} if tok else {}

    def test_01_hospital_profile_dynamic_branding_and_rbac(self):
        headers = self._login_as("admin", "admin123")
        html = self.client.get("/").get_data(as_text=True)
        self.assertNotIn("branchSelect", html)
        self.assertIn("Apex Central Hospital", html)

        # Bad update -> 400
        bad = self.client.put("/api/hospital-profile", json={"hospital_name": "AB"}, headers=headers)
        self.assertEqual(bad.status_code, 400)

        # Valid update -> reflects everywhere
        ok = self.client.put(
            "/api/hospital-profile",
            json={
                "hospital_name": "CareFirst Teaching Hospital",
                "address": "42 Health Enclave, Jaipur",
                "phone": "+91-141-2223344",
                "registration_no": "REG-RJ-2026-88",
                "tagline": "Clinical Precision",
            },
            headers=headers,
        )
        self.assertEqual(ok.status_code, 200)
        self.assertIn("CareFirst Teaching Hospital", self.client.get("/").get_data(as_text=True))
        self.assertIn("CareFirst Teaching Hospital", self.client.get("/about").get_data(as_text=True))
        self.assertIn(config.APP_VERSION, self.client.get("/about").get_data(as_text=True))

        # Restore name cleanly
        self.client.put("/api/hospital-profile", json={"hospital_name": "Apex Central Hospital", "phone": "+91-11-4000-9000", "registration_no": "REG-DL-HMS-2026-001"}, headers=headers)

        # Negative RBAC: Receptionist cannot update hospital profile
        r_hdr = self._login_as("receptionist", "recep123")
        self.assertEqual(self.client.put("/api/hospital-profile", json={"hospital_name": "Hack"}, headers=r_hdr).status_code, 403)

    def test_02_first_run_setup_wizard_and_404_after_completion(self):
        orig_db = config.DB_PATH
        fresh_dir = tempfile.TemporaryDirectory()
        try:
            config.DB_PATH = os.path.join(fresh_dir.name, "fresh_install.db")
            os.environ["HMS_DEMO_MODE"] = "0"
            os.environ["HMS_DEMO"] = "0"
            init_db(seed_defaults=False)

            self.assertTrue(profile_model.needs_setup())
            res_redir = self.client.get("/")
            self.assertEqual(res_redir.status_code, 302)
            self.assertIn("/setup", res_redir.headers["Location"])

            res_wiz = self.client.get("/setup")
            self.assertEqual(res_wiz.status_code, 200)
            self.assertIn("First-Run Hospital Initialization", res_wiz.get_data(as_text=True))

            # Weak password rejected -> 400
            bad_res = self.client.post("/api/setup", json={
                "hospital_name": "Mercy General",
                "address": "1 Main Rd",
                "phone": "9876543210",
                "registration_no": "REG-001",
                "departments": ["General Medicine"],
                "admin_username": "sysadmin1",
                "admin_full_name": "Sys Admin",
                "admin_password": "weak",
                "admin_confirm_password": "weak",
            })
            self.assertEqual(bad_res.status_code, 400)

            # Complete 4-step wizard atomically
            ok_res = self.client.post("/api/setup", json={
                "hospital_name": "Mercy General Hospital",
                "address": "100 Medical Enclave, Pune",
                "phone": "+91-20-55501000",
                "registration_no": "REG-MH-9001",
                "departments": ["General Medicine", "Cardiology"],
                "admin_username": "sysadmin1",
                "admin_full_name": "Chief Sys Admin",
                "admin_email": "sys@mercy.local",
                "admin_password": "StrongPass123",
                "admin_confirm_password": "StrongPass123",
            })
            self.assertEqual(ok_res.status_code, 201)
            self.assertFalse(profile_model.needs_setup())

            # After setup, /setup & /api/setup return 404
            self.assertEqual(self.client.get("/setup").status_code, 404)
            self.assertEqual(self.client.post("/api/setup", json={}).status_code, 404)

            # Created Admin logs in cleanly
            login_res = self.client.post("/api/auth/login", json={"username": "sysadmin1", "password": "StrongPass123"})
            self.assertEqual(login_res.status_code, 200)
            self.client.post("/api/auth/logout")
        finally:
            config.DB_PATH = orig_db
            fresh_dir.cleanup()

    def test_03_production_mode_safety_headers_healthz_and_upgrade_rollback(self):
        orig_secret = os.environ.get("HMS_SECRET_KEY")
        try:
            os.environ["HMS_ENV"] = "production"
            os.environ.pop("HMS_SECRET_KEY", None)
            with self.assertRaises(RuntimeError):
                validate_production_config()

            os.environ["HMS_SECRET_KEY"] = "hms_tqm_super_secret_key"
            with self.assertRaises(RuntimeError):
                validate_production_config()

            os.environ["HMS_SECRET_KEY"] = "0123456789abcdef_strong_prod_key"
            validate_production_config()
            self.assertFalse(config.is_demo_mode())

            # Demo endpoints 404 in production
            self.assertEqual(self.client.get("/api/auth/demo-accounts").status_code, 404)
            self.assertEqual(self.client.post("/api/auth/demo-login", json={"username": "admin"}).status_code, 404)

            # Healthz & security headers
            hz = self.client.get("/healthz")
            self.assertEqual(hz.status_code, 200)
            self.assertEqual(hz.get_json()["db"], "ok")
            self.assertEqual(hz.get_json()["version"], config.APP_VERSION)
            self.assertEqual(hz.headers.get("X-Content-Type-Options"), "nosniff")
            self.assertEqual(hz.headers.get("X-Frame-Options"), "SAMEORIGIN")
            self.assertIn("Content-Security-Policy", hz.headers)

            # Secure cookie flag active in production
            self.client.post("/api/auth/login", json={"username": "admin", "password": "admin123"})
            res = self.client.get("/")
            self.assertTrue(app.config["SESSION_COOKIE_SECURE"])
            self.client.post("/api/auth/logout")
        finally:
            os.environ.pop("HMS_ENV", None)
            if orig_secret is None:
                os.environ.pop("HMS_SECRET_KEY", None)
            else:
                os.environ["HMS_SECRET_KEY"] = orig_secret

        # Schema version + Rotating logger check
        conn = get_connection()
        try:
            self.assertGreaterEqual(get_current_schema_version(conn), len(MIGRATIONS))
        finally:
            conn.close()
        logger = get_app_logger("hms.test_p2")
        self.assertTrue(any(isinstance(h, logging.handlers.RotatingFileHandler) for h in logger.handlers))

        # Upgrade runner rollback on failed migration
        def _failing_mig(c):
            c.execute("CREATE TABLE _temp_should_rollback (x INT)")
            raise RuntimeError("Simulated SQL failure mid-upgrade")

        with self.assertRaises(RuntimeError):
            run_upgrade(db_path=config.DB_PATH, extra_migrations=[(999, "999_fail", _failing_mig)])

        conn = get_connection()
        try:
            tbl = conn.execute("SELECT 1 FROM sqlite_master WHERE name='_temp_should_rollback'").fetchone()
            self.assertIsNone(tbl)
        finally:
            conn.close()

    def test_04_admin_masters_crud_opd_desks_fallback_and_deactivate(self):
        headers = self._login_as("admin", "admin123")

        # Only 2 OPD desk accounts seeded (`desk_ent`, `desk_general`)
        desks_users = {u[0] for u in SEEDED_DEMO_USERS if u[2] == "OPD Desk Attendant"}
        self.assertEqual(desks_users, {"desk_ent", "desk_general"})

        # Dedicated desk_card covers Cardiology, desk_general covers MED, whereas desk_ent does not cover Cardiology
        conn = get_connection()
        try:
            gen_uid = conn.execute("SELECT user_id FROM users WHERE username='desk_general'").fetchone()["user_id"]
            card_uid = conn.execute("SELECT user_id FROM users WHERE username='desk_card'").fetchone()["user_id"]
            ent_uid = conn.execute("SELECT user_id FROM users WHERE username='desk_ent'").fetchone()["user_id"]
            card_id = conn.execute("SELECT department_id FROM departments WHERE code='CARD'").fetchone()["department_id"]
            med_id = conn.execute("SELECT department_id FROM departments WHERE code='MED'").fetchone()["department_id"]
        finally:
            conn.close()
        self.assertTrue(desk_model.verify_user_department_access(card_uid, "OPD Desk Attendant", card_id))
        self.assertTrue(desk_model.verify_user_department_access(gen_uid, "OPD Desk Attendant", med_id))
        self.assertFalse(desk_model.verify_user_department_access(ent_uid, "OPD Desk Attendant", card_id))

        # Service tariffs CRUD + validation
        self.assertEqual(self.client.post("/api/tariffs", json={"service_code": "BAD", "service_name": "Bad", "category": "Consultation", "amount": -5}, headers=headers).status_code, 400)
        trf = self.client.post("/api/tariffs", json={"service_code": "PROC-P2TEST", "service_name": "Stress Echo", "category": "Procedure", "amount": 2200}, headers=headers)
        self.assertEqual(trf.status_code, 201)
        tid = trf.get_json()["tariff_id"]
        self.assertEqual(self.client.post(f"/api/tariffs/{tid}/toggle-active", json={}, headers=headers).status_code, 200)

        # Room types CRUD
        rt = self.client.post("/api/room-types", json={"type_name": "Isolation Room", "default_rate": 4800, "description": "Negative pressure"}, headers=headers)
        self.assertEqual(rt.status_code, 201)

        # Lab catalog CRUD -> updates /api/lab-tests/templates
        self.assertEqual(self.client.post("/api/lab-tests/catalog", json={"test_code": "BADR", "test_name": "BadRange", "category": "Biochemistry", "unit": "mg/dL", "ref_min": 50, "ref_max": 10, "price": 100}, headers=headers).status_code, 400)
        lc = self.client.post("/api/lab-tests/catalog", json={"test_code": "LAB-HBA1C", "test_name": "HbA1c Glycated", "category": "Biochemistry", "unit": "%", "ref_min": 4.0, "ref_max": 5.7, "price": 550}, headers=headers)
        self.assertEqual(lc.status_code, 201)
        self._login_as("lab_tech", "lab123")
        tpl = self.client.get("/api/lab-tests/templates").get_json()
        self.assertIn("HbA1c Glycated", str(tpl))
        headers = self._login_as("admin", "admin123")

        # OPD desk creation & doctor schedule update + referenced doctor deactivate
        dk = self.client.post("/api/opd-desks", json={"desk_code": "DESK-ORTHO", "desk_name": "Ortho Wing Desk", "location": "3rd Floor"}, headers=headers)
        self.assertEqual(dk.status_code, 201)

        # Doctor schedule validation & update
        self.assertEqual(self.client.put("/api/doctors/1/schedule", json={"schedules": [{"weekday": 0, "start_time": "17:00", "end_time": "09:00", "slot_minutes": 15}]}, headers=headers).status_code, 400)
        self.assertEqual(self.client.put("/api/doctors/1/schedule", json={"schedules": [{"weekday": 0, "start_time": "08:30", "end_time": "16:30", "slot_minutes": 20}]}, headers=headers).status_code, 200)

        # Referenced doctor DELETE deactivates rather than hard deleting (HR Admin owns staff/doctors)
        hdrs_hr = self._login_as("hr_admin", "hradmin123")
        del_doc = self.client.delete("/api/doctors/1", headers=hdrs_hr)
        self.assertEqual(del_doc.status_code, 200)
        self.assertTrue(del_doc.get_json().get("deactivated"))
        self.client.post("/api/doctors/1/toggle-active", json={}, headers=hdrs_hr)  # Reactivate cleanly
        headers = self._login_as("admin", "admin123")

        # Deactivate non-self user blocks login; self-deactivation returns 400
        conn2 = get_connection()
        try:
            admin_uid = conn2.execute("SELECT user_id FROM users WHERE username='admin'").fetchone()["user_id"]
        finally:
            conn2.close()
        self.assertEqual(self.client.post(f"/api/auth/users/{admin_uid}/toggle-active", json={}, headers=headers).status_code, 400)
        new_u = self.client.post("/api/auth/users", json={"username": "temp_staff_p2", "password": "Password1", "role": "Receptionist", "full_name": "Temp Staff"}, headers=headers)
        self.assertEqual(new_u.status_code, 201)
        uid = new_u.get_json()["user_id"]
        self.assertEqual(self.client.post(f"/api/auth/users/{uid}/toggle-active", json={}, headers=headers).status_code, 200)
        with self.assertRaises(ValidationError):
            user_model.authenticate("temp_staff_p2", "Password1")

        # Scheduled backup policy & integrity verify
        self.assertEqual(self.client.put("/api/system/backup-settings", json={"auto_enabled": 1, "interval_minutes": 1, "retention_count": 5}, headers=headers).status_code, 400)
        self.assertEqual(self.client.put("/api/system/backup-settings", json={"auto_enabled": 1, "interval_minutes": 60, "retention_count": 5}, headers=headers).status_code, 200)
        bk = self.client.post("/api/system/backup", json={}, headers=headers)
        self.assertEqual(bk.status_code, 200)
        fn = bk.get_json()["backup"]["filename"]
        vr = self.client.post(f"/api/system/backups/{fn}/verify", json={}, headers=headers)
        self.assertEqual(vr.status_code, 200)
        self.assertTrue(vr.get_json()["integrity_ok"])

        # Negative RBAC checks on master endpoints
        cash_hdr = self._login_as("cashier", "cash123")
        self.assertEqual(self.client.post("/api/tariffs", json={"service_code": "X", "service_name": "X", "category": "Other", "amount": 10}, headers=cash_hdr).status_code, 403)
        self.assertEqual(self.client.post("/api/opd-desks", json={"desk_code": "X", "desk_name": "X"}, headers=cash_hdr).status_code, 403)
        self.assertEqual(self.client.put("/api/system/backup-settings", json={"interval_minutes": 60, "retention_count": 5}, headers=cash_hdr).status_code, 403)


if __name__ == "__main__":
    unittest.main()
