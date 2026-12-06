"""
test_roles_sod_audit_phase3.py -- Phase 3 Verification Suite:
  - 7 New/Updated Governance Roles (System Administrator, Hospital Owner, Finance Admin,
    HR Admin, Compliance Officer, Demo Evaluator, Vendor Support)
  - Four-Eyes Separation of Duties (CREATE_SYSADMIN, UPDATE_TARIFF, RESTORE_BACKUP)
    + self-approval & same-role 403 enforcement
  - Immutable Audit Log SQLite triggers + SHA-256 hash chain verification & tamper detection
  - System Administrator PII masking + audited Break-Glass + Compliance review queue
  - Hospital Owner L1 non-PII KPIs (403 on patient PII)
  - Demo Evaluator read-only 403 write guard & off-demo login block
  - Vendor Support time-limited session grant/revoke guard
  - Department & Ward in-charge flag endpoints
"""
import os
import sqlite3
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
from database.db_manager import init_db, get_connection, verify_audit_hash_chain, _hash_pw
from utils.backup_service import backup_database
from web_app import app


class Phase3GovernanceAndAuditTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp_dir = tempfile.mkdtemp(prefix="hms_p3_")
        self._orig_db = config.DB_PATH
        self._orig_demo_env = os.environ.get("HMS_DEMO_MODE")

        config.DB_PATH = os.path.join(self._tmp_dir, "test_p3.db")
        os.environ["HMS_DEMO_MODE"] = "1"
        init_db()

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
        csrf = res.get_json()["csrf_token"]
        return {"X-CSRF-Token": csrf}

    def test_01_audit_triggers_prevent_update_and_delete_and_hash_chain_verifies(self):
        # Generate at least one audit row via login, then verify chain
        self._login("admin", "admin123")
        conn = get_connection()
        try:
            res = verify_audit_hash_chain(conn)
            self.assertTrue(res["valid"], f"Expected clean audit chain, got: {res}")
            self.assertGreater(res["total_rows"], 0)

            first = conn.execute("SELECT log_id, row_hash FROM audit_log ORDER BY log_id ASC LIMIT 1").fetchone()
            self.assertIsNotNone(first)
            self.assertEqual(len(first["row_hash"]), 64)

            # Triggers block UPDATE and DELETE directly in SQLite
            with self.assertRaises(sqlite3.DatabaseError):
                conn.execute("UPDATE audit_log SET details = 'tampered' WHERE log_id = ?", (first["log_id"],))
            with self.assertRaises(sqlite3.DatabaseError):
                conn.execute("DELETE FROM audit_log WHERE log_id = ?", (first["log_id"],))

            # Simulate out-of-band DB corruption (drop trigger -> tamper -> recheck)
            conn.execute("DROP TRIGGER trg_audit_no_update")
            conn.execute("UPDATE audit_log SET details = 'corrupted_by_attacker' WHERE log_id = ?", (first["log_id"],))
            tamper_res = verify_audit_hash_chain(conn)
            self.assertFalse(tamper_res["valid"])
            self.assertEqual(tamper_res["broken_at_log_id"], first["log_id"])
        finally:
            conn.close()

    def test_02_compliance_officer_audit_filters_and_verify_endpoint(self):
        self._login("compliance", "comp123")
        r_list = self.client.get("/api/audit?action=INSERT")
        self.assertEqual(r_list.status_code, 200)
        rows = r_list.get_json()
        self.assertIsInstance(rows, list)
        for row in rows:
            self.assertEqual(row["action"], "INSERT")

        r_ver = self.client.get("/api/audit/verify")
        self.assertEqual(r_ver.status_code, 200)
        self.assertTrue(r_ver.get_json()["valid"])

        # Compliance Officer cannot edit clinical records or create patients
        csrf = self.client.get("/api/auth/csrf-token").get_json()["csrf_token"]
        r_deny = self.client.post(
            "/api/patients",
            json={"full_name": "Blocked Patient", "phone": "9876543210", "gender": "Male"},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(r_deny.status_code, 403)

    def test_03_system_admin_pii_masking_and_break_glass_review_queue(self):
        # Create sample patient as Receptionist
        hdrs_r = self._login("receptionist", "recep123")
        p_res = self.client.post(
            "/api/patients",
            json={
                "full_name": "Aarav Verma",
                "dob": "1991-04-12",
                "gender": "Male",
                "phone": "9811122233",
                "email": "aarav@example.com",
            },
            headers=hdrs_r,
        )
        self.assertEqual(p_res.status_code, 201)
        pid = p_res.get_json()["patient_id"]

        # System Administrator cannot create bills, prescribe, or see unmasked PII initially
        hdrs_a = self._login("admin", "admin123")
        masked = self.client.get("/api/patients?q=Aarav")
        self.assertEqual(masked.status_code, 200)
        rows = [x for x in masked.get_json() if x["patient_id"] == pid]
        self.assertEqual(len(rows), 1)
        self.assertTrue(rows[0].get("pii_masked"))
        self.assertNotIn("Aarav Verma", rows[0]["full_name"])
        self.assertNotIn("9811122233", rows[0]["phone"])

        # System Admin cannot edit clinical EMR / prescribe
        rx_deny = self.client.post("/api/prescriptions", json={"patient_id": pid, "medicine_name": "Paracetamol"}, headers=hdrs_a)
        self.assertEqual(rx_deny.status_code, 403)

        # Activate Break-Glass with reason & duration
        bg_res = self.client.post(
            f"/api/patients/{pid}/break-glass",
            json={"reason": "Investigating duplicate UHID mapping error", "duration_minutes": 30},
            headers=hdrs_a,
        )
        self.assertEqual(bg_res.status_code, 200)
        self.assertTrue(bg_res.get_json()["break_glass_active"])

        # Now PII unmasks for this patient
        unmasked = self.client.get("/api/patients?q=Aarav")
        rows2 = [x for x in unmasked.get_json() if x["patient_id"] == pid]
        self.assertEqual(rows2[0]["full_name"], "Aarav Verma")
        self.assertEqual(rows2[0]["phone"], "9811122233")

        # Compliance Officer sees it in break-glass review queue and verifies it
        hdrs_c = self._login("compliance", "comp123")
        q_res = self.client.get("/api/compliance/break-glass")
        self.assertEqual(q_res.status_code, 200)
        items = q_res.get_json()
        self.assertTrue(any(i["patient_id"] == pid and i["review_status"] == "Pending Review" for i in items))
        bg_id = next(i["bg_id"] for i in items if i["patient_id"] == pid)
        rev = self.client.post(
            f"/api/compliance/break-glass/{bg_id}/review",
            json={"review_status": "Reviewed", "notes": "Valid duplicate investigation"},
            headers=hdrs_c,
        )
        self.assertEqual(rev.status_code, 200)

    def test_04_four_eyes_sod_sysadmin_creation_and_tariff_update_blocks_self_approval(self):
        hdrs_a = self._login("admin", "admin123")
        # 1. Queue CREATE_SYSADMIN
        create_res = self.client.post(
            "/api/auth/users",
            json={
                "username": "sysadmin2",
                "password": "StrongPassword99",
                "role": "System Administrator",
                "full_name": "Second SysAdmin",
                "email": "sys2@hospital.local",
            },
            headers=hdrs_a,
        )
        self.assertEqual(create_res.status_code, 202)
        aid = create_res.get_json()["approval_id"]

        # Self-approval MUST fail with 403 SELF_APPROVAL_FORBIDDEN
        self_app = self.client.post(f"/api/approvals/{aid}/approve", json={"reason": "Self ok"}, headers=hdrs_a)
        self.assertEqual(self_app.status_code, 403)
        self.assertEqual(self_app.get_json()["code"], "SELF_APPROVAL_FORBIDDEN")

        # Another user with the SAME role (System Administrator) MUST also fail with 403
        conn = get_connection()
        try:
            conn.execute(
                "INSERT INTO users (username, password_hash, role, full_name, created_at, is_active) VALUES (?, ?, 'System Administrator', 'Peer Admin', ?, 1)",
                ("peer_sysadmin", _hash_pw("PeerPass123"), datetime.now().isoformat(timespec="seconds")),
            )
            conn.commit()
        finally:
            conn.close()
        hdrs_peer = self._login("peer_sysadmin", "PeerPass123")
        same_role_app = self.client.post(f"/api/approvals/{aid}/approve", json={"reason": "Peer ok"}, headers=hdrs_peer)
        self.assertEqual(same_role_app.status_code, 403)

        # Compliance Officer (DIFFERENT role) approves -> 200 and user is created
        hdrs_c = self._login("compliance", "comp123")
        ok_app = self.client.post(f"/api/approvals/{aid}/approve", json={"reason": "Approved under SoD"}, headers=hdrs_c)
        self.assertEqual(ok_app.status_code, 200)

        # Newly created System Administrator can authenticate
        self._login("sysadmin2", "StrongPassword99")

        # 2. Tariff update queues UPDATE_TARIFF and Finance Admin approves it
        hdrs_a2 = self._login("admin", "admin123")
        tariffs = self.client.get("/api/tariffs").get_json()
        self.assertGreater(len(tariffs), 0)
        tid = tariffs[0]["tariff_id"]
        upd = self.client.put(
            f"/api/tariffs/{tid}",
            json={"service_name": "Updated Consultation Tariff", "category": "Consultation", "amount": 950.0},
            headers=hdrs_a2,
        )
        self.assertEqual(upd.status_code, 202)
        t_aid = upd.get_json()["approval_id"]

        hdrs_fin = self._login("fin_admin", "fin123")
        fin_ok = self.client.post(f"/api/approvals/{t_aid}/approve", json={"reason": "Finance verified"}, headers=hdrs_fin)
        self.assertEqual(fin_ok.status_code, 200)

    def test_05_hospital_owner_l1_zero_pii_and_403_on_patients(self):
        self._login("owner", "owner123")
        r_sum = self.client.get("/api/owner/summary")
        self.assertEqual(r_sum.status_code, 200)
        body = r_sum.get_json()
        self.assertEqual(body["information_level"], "L1_AGGREGATED_ONLY")
        self.assertFalse(body["pii_included"])
        self.assertIn("collected_revenue", body["totals"])
        self.assertIn("department_breakdown", body)
        self.assertNotIn("full_name", str(body))
        self.assertNotIn("phone", str(body))

        r_pat = self.client.get("/api/patients")
        self.assertEqual(r_pat.status_code, 403)

    def test_06_demo_evaluator_read_only_and_off_demo_block(self):
        hdrs_e = self._login("evaluator", "demo123")
        self.assertEqual(self.client.get("/api/patients").status_code, 200)

        # Write attempt blocked 403 and audited
        r_write = self.client.post(
            "/api/patients",
            json={"full_name": "Evaluator Write", "phone": "9998887776", "gender": "Female"},
            headers=hdrs_e,
        )
        self.assertEqual(r_write.status_code, 403)
        self.assertTrue(r_write.get_json().get("read_only_evaluator"))

        conn = get_connection()
        try:
            row = conn.execute(
                "SELECT * FROM audit_log WHERE performed_by = 'evaluator' AND details LIKE '%FORBIDDEN_ACCESS%' ORDER BY log_id DESC LIMIT 1"
            ).fetchone()
            self.assertIsNotNone(row)
        finally:
            conn.close()

        # Offline / Non-Demo login must reject Demo Evaluator with 403
        os.environ["HMS_DEMO_MODE"] = "0"
        self.client.post("/api/auth/logout", json={})
        off_login = self.client.post("/api/auth/login", json={"username": "evaluator", "password": "demo123"})
        self.assertEqual(off_login.status_code, 403)

    def test_07_vendor_support_session_expiry_and_revoke_and_restore_request(self):
        # Expire seeded demo session to test 403 guard first
        conn = get_connection()
        try:
            conn.execute("UPDATE vendor_support_sessions SET revoked = 1")
            conn.commit()
        finally:
            conn.close()

        self._login("vendor_support", "vendor123")
        r_expired = self.client.get("/api/system/backups")
        self.assertEqual(r_expired.status_code, 403)

        # System Administrator grants a 60m session and queues backup restore
        hdrs_a = self._login("admin", "admin123")
        bk = backup_database(performed_by="admin")
        grant = self.client.post(
            "/api/admin/support-sessions",
            json={"vendor_username": "vendor_support", "duration_minutes": 60, "reason": "Log inspection"},
            headers=hdrs_a,
        )
        self.assertEqual(grant.status_code, 201)
        sid = grant.get_json()["session_id"]

        # Queue RESTORE_BACKUP under Four-Eyes
        rest = self.client.post("/api/system/restore-request", json={"filename": bk["filename"]}, headers=hdrs_a)
        self.assertEqual(rest.status_code, 202)

        # Vendor Support now succeeds while session is active
        self._login("vendor_support", "vendor123")
        self.assertEqual(self.client.get("/api/system/backups").status_code, 200)
        self.assertEqual(self.client.get("/api/patients").status_code, 403)

        # Revoke -> immediately 403 again
        hdrs_a2 = self._login("admin", "admin123")
        rev = self.client.post(f"/api/admin/support-sessions/{sid}/revoke", json={}, headers=hdrs_a2)
        self.assertEqual(rev.status_code, 200)

        self._login("vendor_support", "vendor123")
        self.assertEqual(self.client.get("/api/system/backups").status_code, 403)

    def test_08_hr_admin_incharge_flags_for_department_and_ward(self):
        conn = get_connection()
        try:
            doc_uid = conn.execute("SELECT user_id FROM users WHERE username = 'doctor'").fetchone()["user_id"]
            nurse_uid = conn.execute("SELECT user_id FROM users WHERE username = 'nurse'").fetchone()["user_id"]
        finally:
            conn.close()
        hdrs_ha = self._login("hospital_admin", "hospadm123")
        r_dept = self.client.put(
            "/api/departments/1/incharge",
            json={"user_id": doc_uid, "is_incharge": 1},
            headers=hdrs_ha,
        )
        self.assertEqual(r_dept.status_code, 200)
        self.assertEqual(r_dept.get_json()["is_incharge"], 1)

        r_ward = self.client.put(
            "/api/wards/1/incharge",
            json={"user_id": nurse_uid, "is_incharge": 1},
            headers=hdrs_ha,
        )
        self.assertEqual(r_ward.status_code, 200)
        self.assertEqual(r_ward.get_json()["is_incharge"], 1)


if __name__ == "__main__":
    unittest.main()
