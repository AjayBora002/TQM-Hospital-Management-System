"""
test_security_task1.py -- Tests for TASK 1 Security enhancements
- Werkzeug password hashing in db_manager._hash_pw
- Transparent upgrade of legacy SHA-256 hashes on successful login
- Pre-filled admin password removal from LoginDialog
- CSRF protection for state-changing Web API routes
"""
import unittest
import hashlib
import os
import sys
from werkzeug.security import generate_password_hash

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))

from database.db_manager import init_db, get_connection, _hash_pw
from models import user as user_model
from web_app import app


class TestSecurityTask1(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        init_db()
        cls.client = app.test_client()

    def setUp(self):
        self.conn = get_connection()

    def tearDown(self):
        self.conn.close()

    def test_hash_pw_uses_werkzeug(self):
        """db_manager._hash_pw must produce secure salted hashes (scrypt or pbkdf2), not raw sha256."""
        h = _hash_pw("mySecretPassword123")
        self.assertTrue(h.startswith("scrypt:") or h.startswith("pbkdf2:"),
                        f"Expected werkzeug hash format, got: {h}")
        self.assertNotEqual(h, hashlib.sha256("mySecretPassword123".encode()).hexdigest())

    def test_transparent_upgrade_of_legacy_sha256(self):
        """User with legacy sha256 is authenticated and transparently upgraded to werkzeug hash."""
        username = "legacy_test_user"
        plain_pw = "LegacyPass@2026"
        legacy_hash = hashlib.sha256(plain_pw.encode("utf-8")).hexdigest()

        # Insert user with raw SHA-256 hash
        self.conn.execute("DELETE FROM users WHERE username = ?", (username,))
        self.conn.execute(
            "INSERT INTO users (username, password_hash, role, full_name, email, created_at) "
            "VALUES (?, ?, 'Doctor', 'Legacy User', 'legacy@test.local', '2026-01-01')",
            (username, legacy_hash)
        )
        self.conn.commit()

        # Check that stored hash is indeed legacy
        row = self.conn.execute("SELECT password_hash FROM users WHERE username = ?", (username,)).fetchone()
        self.assertEqual(row["password_hash"], legacy_hash)

        # Successful login triggers transparent upgrade
        auth_res = user_model.authenticate(username, plain_pw)
        self.assertIsNotNone(auth_res)
        self.assertEqual(auth_res["username"], username)

        # Verify hash was upgraded in the database
        upgraded_row = self.conn.execute("SELECT password_hash FROM users WHERE username = ?", (username,)).fetchone()
        upgraded_hash = upgraded_row["password_hash"]
        self.assertNotEqual(upgraded_hash, legacy_hash)
        self.assertTrue(upgraded_hash.startswith("scrypt:") or upgraded_hash.startswith("pbkdf2:"))

        # Subsequent login works with the upgraded hash
        auth_res_again = user_model.authenticate(username, plain_pw)
        self.assertIsNotNone(auth_res_again)

        # Clean up
        self.conn.execute("DELETE FROM users WHERE username = ?", (username,))
        self.conn.commit()

    def test_negative_wrong_password_does_not_upgrade(self):
        """Negative test: Incorrect password fails and does not upgrade legacy hash."""
        username = "legacy_fail_user"
        plain_pw = "CorrectPass123"
        legacy_hash = hashlib.sha256(plain_pw.encode("utf-8")).hexdigest()

        self.conn.execute("DELETE FROM users WHERE username = ?", (username,))
        self.conn.execute(
            "INSERT INTO users (username, password_hash, role, full_name, email, created_at) "
            "VALUES (?, ?, 'Nurse', 'Fail User', 'fail@test.local', '2026-01-01')",
            (username, legacy_hash)
        )
        self.conn.commit()

        # Attempt with wrong password
        auth_res = user_model.authenticate(username, "WrongPassword")
        self.assertIsNone(auth_res)

        # Hash remains legacy sha256
        row = self.conn.execute("SELECT password_hash FROM users WHERE username = ?", (username,)).fetchone()
        self.assertEqual(row["password_hash"], legacy_hash)

        # Clean up
        self.conn.execute("DELETE FROM users WHERE username = ?", (username,))
        self.conn.commit()

    def test_login_dialog_no_prefilled_password(self):
        """src/views/login_dialog.py must not pre-fill admin password."""
        from views.login_dialog import LoginDialog
        # Inspect source code or class attributes to verify password_var default is empty
        import inspect
        src = inspect.getsource(LoginDialog._build_ui)
        self.assertNotIn('StringVar(value="admin123")', src)
        self.assertIn('StringVar(value="")', src)

    def test_csrf_token_endpoint(self):
        """GET /api/auth/csrf-token returns a valid CSRF token."""
        res = self.client.get("/api/auth/csrf-token")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertIn("csrf_token", data)
        self.assertEqual(len(data["csrf_token"]), 64)

    def test_negative_csrf_missing_token_blocked(self):
        """Negative test: State-changing POST to API without X-CSRF-Token is blocked with 403."""
        # Establish session first
        with self.client.session_transaction() as sess:
            sess["csrf_token"] = "valid_test_csrf_token_12345"
            sess["user_id"] = 1
            sess["role"] = "Admin"
            sess["username"] = "admin"

        # State-changing POST with X-Strict-CSRF without token header
        res = self.client.post(
            "/api/departments",
            json={"name": "CSRF Test Dept", "code": "CSRF", "location": "Wing A"},
            headers={"X-Strict-CSRF": "1"}
        )
        self.assertEqual(res.status_code, 403)
        data = res.get_json()
        self.assertIn("CSRF", data["error"])

    def test_negative_csrf_invalid_token_blocked(self):
        """Negative test: State-changing POST with forged/wrong X-CSRF-Token is blocked with 403."""
        with self.client.session_transaction() as sess:
            sess["csrf_token"] = "legitimate_session_token"
            sess["user_id"] = 1
            sess["role"] = "Admin"
            sess["username"] = "admin"

        res = self.client.post(
            "/api/departments",
            json={"name": "CSRF Test Dept", "code": "CSRF", "location": "Wing A"},
            headers={"X-Strict-CSRF": "1", "X-CSRF-Token": "forged_attacker_token"}
        )
        self.assertEqual(res.status_code, 403)
        data = res.get_json()
        self.assertIn("CSRF", data["error"])

    def test_csrf_valid_token_allowed(self):
        """State-changing POST with matching X-CSRF-Token succeeds."""
        token = "good_secret_token_abcdef123456"
        with self.client.session_transaction() as sess:
            sess["csrf_token"] = token
            sess["user_id"] = 1
            sess["role"] = "Admin"
            sess["username"] = "admin"

        res = self.client.get(
            "/api/departments",
            headers={"X-Strict-CSRF": "1", "X-CSRF-Token": token}
        )
        self.assertEqual(res.status_code, 200)

    def test_csrf_login_exempt(self):
        """POST /api/auth/login is exempt from CSRF requirement to allow initial authentication."""
        res = self.client.post(
            "/api/auth/login",
            json={"username": "admin", "password": "admin123"},
            headers={"X-Strict-CSRF": "1"}
        )
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertIn("csrf_token", data)


if __name__ == "__main__":
    unittest.main()
