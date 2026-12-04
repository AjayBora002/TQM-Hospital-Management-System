"""
test_demo_login_task1.py -- Automated tests for Task 1: One-click Demo Login Page
Verifies:
- Cards built dynamically from db_manager.SEEDED_DEMO_USERS + permissions.ALL_ROLES + config.ROLE_LANDING
- Demo login succeeds for every seeded demo role/user and returns expected landing_route
- Demo login writes "DEMO LOGIN" entry to audit_log
- HMS_DEMO_MODE=0 gates /api/auth/demo-login (404), /api/auth/demo-accounts (404), and hides section on /login
- Demo login rejects non-demo users created later by an admin (403)
- Login page never pre-fills passwords
- CSRF protection enforced on /api/auth/demo-login
- Server-side RBAC remains strictly enforced after demo login (e.g. Receptionist POST /api/doctors -> 403)
"""
import os
import sys
import unittest
from werkzeug.security import generate_password_hash

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))

from web_app import app
from config import ROLE_LANDING, DEMO_ROLE_GROUPS, get_role_landing_route, get_role_landing_tab
from auth.permissions import ALL_ROLES
from database.db_manager import init_db, get_connection, SEEDED_DEMO_USERS
from api.auth import DEMO_PERSONAS, SEEDED_DEMO_USERNAMES, get_demo_cards_from_db


class TestDemoLoginTask1(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        init_db()
        cls.client = app.test_client()

    def setUp(self):
        self._orig_demo_mode = os.environ.get("HMS_DEMO_MODE")
        self._orig_demo = os.environ.get("HMS_DEMO")
        os.environ["HMS_DEMO_MODE"] = "1"
        self.client = app.test_client()

    def tearDown(self):
        if self._orig_demo_mode is None:
            os.environ.pop("HMS_DEMO_MODE", None)
        else:
            os.environ["HMS_DEMO_MODE"] = self._orig_demo_mode
        if self._orig_demo is None:
            os.environ.pop("HMS_DEMO", None)
        else:
            os.environ["HMS_DEMO"] = self._orig_demo

    def test_01_all_roles_covered_in_config_and_seed(self):
        """Every role in permissions.ALL_ROLES has a ROLE_LANDING mapping and at least one seeded user."""
        seeded_roles = {u[2] for u in SEEDED_DEMO_USERS}
        for role in ALL_ROLES:
            self.assertIn(role, ROLE_LANDING, f"Role {role!r} missing from config.ROLE_LANDING")
            self.assertIn(role, seeded_roles, f"Role {role!r} missing from db_manager.SEEDED_DEMO_USERS")

        # Both OPD Desk Attendant demo accounts present (ENT + General OPD fallback)
        desk_users = {u[0] for u in SEEDED_DEMO_USERS if u[2] == "OPD Desk Attendant"}
        self.assertEqual(desk_users, {"desk_ent", "desk_general"})

        # Cards built dynamically from DB match seeded count and exclude passwords
        cards = get_demo_cards_from_db()
        self.assertEqual(len(cards), len(SEEDED_DEMO_USERS))
        for card in cards:
            self.assertNotIn("password", card)
            self.assertIn(card["group"], DEMO_ROLE_GROUPS)
            self.assertTrue(len(card["description"]) > 5)

    def test_02_demo_login_every_seeded_role_and_landing_route(self):
        """POST /api/auth/demo-login works for all 31 seeded demo users and returns exact landing route."""
        for username, _pw, role, full_name, _email in SEEDED_DEMO_USERS:
            res = self.client.post("/api/auth/demo-login", json={"username": username})
            self.assertEqual(res.status_code, 200, f"Demo login failed for {username}: {res.get_data(as_text=True)}")
            data = res.get_json()
            self.assertTrue(data["success"])
            self.assertEqual(data["user"]["username"], username)
            self.assertEqual(data["user"]["role"], role)
            self.assertEqual(data["landing_tab"], get_role_landing_tab(role))
            self.assertEqual(data["landing_route"], get_role_landing_route(role))
            self.assertIn("csrf_token", data)
            self.assertTrue(len(data["csrf_token"]) >= 32)

    def test_03_demo_login_writes_audit_log(self):
        """Demo login writes a DEMO LOGIN audit entry in audit_log."""
        res = self.client.post("/api/auth/demo-login", json={"username": "doctor"})
        self.assertEqual(res.status_code, 200)
        conn = get_connection()
        try:
            row = conn.execute(
                "SELECT action, details, performed_by FROM audit_log "
                "WHERE table_name = 'users' AND performed_by = 'doctor' ORDER BY log_id DESC LIMIT 1"
            ).fetchone()
            self.assertIsNotNone(row)
            self.assertIn("DEMO LOGIN", row["details"])
        finally:
            conn.close()

    def test_04_negative_demo_mode_off_returns_404_and_hides_ui(self):
        """Negative test: When HMS_DEMO_MODE=0, endpoints return 404 and /login hides Demo Access & DEMO MODE banner."""
        os.environ["HMS_DEMO_MODE"] = "0"

        res = self.client.post("/api/auth/demo-login", json={"username": "admin"})
        self.assertEqual(res.status_code, 404)

        res_acc = self.client.get("/api/auth/demo-accounts")
        self.assertEqual(res_acc.status_code, 404)

        page_res = self.client.get("/login")
        self.assertEqual(page_res.status_code, 200)
        html = page_res.get_data(as_text=True)
        self.assertNotIn('id="demoAccessSection"', html)
        self.assertNotIn('id="demoModeBanner"', html)

    def test_05_negative_non_demo_user_rejected(self):
        """Negative test: Users created later by an admin cannot use /api/auth/demo-login."""
        custom_user = "custom_admin_created_doc"
        conn = get_connection()
        try:
            conn.execute("DELETE FROM users WHERE username = ?", (custom_user,))
            conn.execute(
                "INSERT INTO users (username, password_hash, role, full_name, email, created_at) "
                "VALUES (?, ?, 'Doctor', 'Created Later User', 'later@hospital.local', '2026-11-28T00:00:00')",
                (custom_user, generate_password_hash("LaterPass@123"))
            )
            conn.commit()
        finally:
            conn.close()

        try:
            # Excluded from DB card builder
            card_usernames = {c["username"] for c in get_demo_cards_from_db()}
            self.assertNotIn(custom_user, card_usernames)

            # Rejected by demo-login
            res = self.client.post("/api/auth/demo-login", json={"username": custom_user})
            self.assertEqual(res.status_code, 403)

            # Unknown user also rejected
            res_unk = self.client.post("/api/auth/demo-login", json={"username": "no_such_user"})
            self.assertEqual(res_unk.status_code, 403)
        finally:
            conn = get_connection()
            try:
                conn.execute("DELETE FROM users WHERE username = ?", (custom_user,))
                conn.commit()
            finally:
                conn.close()

    def test_06_rbac_enforced_after_demo_login(self):
        """RBAC remains enforced after demo login: Receptionist POST /api/doctors returns 403."""
        login_res = self.client.post("/api/auth/demo-login", json={"username": "receptionist"})
        self.assertEqual(login_res.status_code, 200)

        doc_res = self.client.post(
            "/api/doctors",
            json={"full_name": "Dr. Forbidden", "department": "Cardiology", "phone": "9876543210"}
        )
        self.assertEqual(doc_res.status_code, 403)

        # Patient demo login cannot view clinical EMR or patient directory
        pat_login = self.client.post("/api/auth/demo-login", json={"username": "patient"})
        self.assertEqual(pat_login.status_code, 200)
        pats_res = self.client.get("/api/patients")
        self.assertEqual(pats_res.status_code, 403)

    def test_07_login_page_no_prefilled_password_and_csrf_enforced(self):
        """Login page renders DEMO MODE banner, grouped cards, search filter, and never pre-fills passwords."""
        page_res = self.client.get("/login")
        self.assertEqual(page_res.status_code, 200)
        html = page_res.get_data(as_text=True)

        self.assertIn("DEMO MODE", html)
        self.assertIn('id="demoAccessSection"', html)
        self.assertIn('id="demoSearchInput"', html)
        for grp in DEMO_ROLE_GROUPS:
            self.assertIn(grp, html)
        # No prefilled passwords in HTML
        self.assertNotIn('value="admin123"', html)
        self.assertNotIn("fillCredentials(", html)

        # Strict CSRF check on demo-login
        res_no_csrf = self.client.post(
            "/api/auth/demo-login",
            json={"username": "admin"},
            headers={"X-Strict-CSRF": "1"}
        )
        self.assertEqual(res_no_csrf.status_code, 403)

        csrf_res = self.client.get("/api/auth/csrf-token")
        tok = csrf_res.get_json()["csrf_token"]
        res_with_csrf = self.client.post(
            "/api/auth/demo-login",
            json={"username": "admin"},
            headers={"X-Strict-CSRF": "1", "X-CSRF-Token": tok}
        )
        self.assertEqual(res_with_csrf.status_code, 200)

    def test_08_switch_role_button_present_when_authenticated(self):
        """App header renders Switch Role button when DEMO MODE is enabled."""
        self.client.post("/api/auth/demo-login", json={"username": "nurse"})
        idx_res = self.client.get("/")
        self.assertEqual(idx_res.status_code, 200)
        html = idx_res.get_data(as_text=True)
        self.assertIn('id="switchRoleBtn"', html)
        self.assertIn("Switch Role", html)
        self.assertIn("DEMO MODE", html)


if __name__ == "__main__":
    unittest.main()
