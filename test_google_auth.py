"""
Automated Test Suite for CareerAI Google Authentication & Database Integration.
Tests all 12 scenarios required by the specification.
"""
import os
import sqlite3
import unittest
from unittest.mock import patch, MagicMock

# Set test environment
os.environ["CAREERAI_DATABASE"] = "test_careerai.db"
os.environ["CAREERAI_SECRET_KEY"] = "test-secret-key"
os.environ["GOOGLE_CLIENT_ID"] = "mock-google-client-id"
os.environ["GOOGLE_CLIENT_SECRET"] = "mock-google-client-secret"
os.environ["CAREERAI_ADMIN_EMAILS"] = "admin@careerai.com"
os.environ["AUTHLIB_INSECURE_TRANSPORT"] = "1"

import app
import db
from werkzeug.security import generate_password_hash, check_password_hash


class TestCareerAIGoogleAuth(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app.app.config["TESTING"] = True
        app.app.config["WTF_CSRF_ENABLED"] = False
        app.app.secret_key = "test-secret-key-12345"

    def setUp(self):
        db.DATABASE = "test_careerai.db"
        db.init_db()
        conn = db._get_sqlite_conn()
        conn.execute("DELETE FROM feedback")
        conn.execute("DELETE FROM interview_history")
        conn.execute("DELETE FROM students")
        conn.commit()
        conn.close()
        self.client = app.app.test_client()

    def tearDown(self):
        pass

    @classmethod
    def tearDownClass(cls):
        db.DATABASE = "careerai.db"
        if os.path.exists("test_careerai.db"):
            try:
                os.remove("test_careerai.db")
            except Exception:
                pass

    def test_01_and_02_new_user_google_login_saved_in_sqlite(self):
        """Scenario 1 & 2: New user logs in with Google; details saved in SQLite."""
        mock_token = {
            "access_token": "mock-access-token-123",
            "id_token": "mock-id-token-123",
            "userinfo": {
                "sub": "google-sub-1001",
                "name": "Jane Doe",
                "email": "jane.doe@example.com",
                "email_verified": True,
                "picture": "https://lh3.googleusercontent.com/a/mock-pic-1"
            }
        }

        with patch.object(app, "get_google_oauth_client") as mock_get_client:
            mock_client_instance = MagicMock()
            mock_client_instance.authorize_access_token.return_value = mock_token
            mock_get_client.return_value = mock_client_instance

            response = self.client.get("/google-callback", follow_redirects=True)
            self.assertEqual(response.status_code, 200)

            # Check session
            with self.client.session_transaction() as sess:
                self.assertIn("student_id", sess)
                self.assertEqual(sess["student_name"], "Jane Doe")
                self.assertEqual(sess["student_email"], "jane.doe@example.com")
                self.assertEqual(sess["role"], "student")
                self.assertEqual(sess["profile_picture"], "https://lh3.googleusercontent.com/a/mock-pic-1")

        # Verify record in SQLite database
        user = db.get_user_by_google_sub("google-sub-1001")
        self.assertIsNotNone(user)
        self.assertEqual(user["fullname"], "Jane Doe")
        self.assertEqual(user["email"], "jane.doe@example.com")
        self.assertEqual(user["role"], "student")
        self.assertEqual(user["profile_picture"], "https://lh3.googleusercontent.com/a/mock-pic-1")
        self.assertEqual(user["google_sub"], "google-sub-1001")
        # Ensure password is not empty and is unusable random hash
        self.assertTrue(user["password"].startswith("scrypt:") or user["password"].startswith("pbkdf2:"))

    def test_03_existing_google_user_logs_in_again(self):
        """Scenario 3: Existing Google user logs in again without duplicate record."""
        # Pre-create Google user
        unusable_pw = generate_password_hash("random-token-1")
        success, _ = db.create_google_user(
            fullname="John Smith",
            email="john.smith@example.com",
            hashed_password=unusable_pw,
            role="student",
            google_sub="google-sub-2002",
            profile_picture="https://pic.test/old.jpg"
        )
        self.assertTrue(success)
        initial_count = db.get_student_count()

        mock_token = {
            "access_token": "mock-token-2002",
            "userinfo": {
                "sub": "google-sub-2002",
                "name": "John Smith",
                "email": "john.smith@example.com",
                "email_verified": True,
                "picture": "https://pic.test/new.jpg"
            }
        }

        with patch.object(app, "get_google_oauth_client") as mock_get_client:
            mock_client_instance = MagicMock()
            mock_client_instance.authorize_access_token.return_value = mock_token
            mock_get_client.return_value = mock_client_instance

            response = self.client.get("/google-callback", follow_redirects=True)
            self.assertEqual(response.status_code, 200)

            with self.client.session_transaction() as sess:
                self.assertEqual(sess["student_name"], "John Smith")
                self.assertEqual(sess["student_email"], "john.smith@example.com")

        # Student count must remain the same (no duplicate)
        self.assertEqual(db.get_student_count(), initial_count)
        # Profile picture updated
        user = db.get_user_by_google_sub("google-sub-2002")
        self.assertEqual(user["profile_picture"], "https://pic.test/new.jpg")

    def test_04_and_05_link_existing_password_account_and_password_still_works(self):
        """Scenario 4 & 5: Existing password user links Google account and password login still works."""
        raw_password = "SecretPassword123!"
        hashed_password = generate_password_hash(raw_password)
        success, _ = db.create_user(
            fullname="Alice Walker",
            email="alice@example.com",
            hashed_password=hashed_password,
            role="student"
        )
        self.assertTrue(success)

        # Alice logs in with Google using same verified email
        mock_token = {
            "access_token": "mock-alice-token",
            "userinfo": {
                "sub": "google-sub-alice",
                "name": "Alice Walker",
                "email": "alice@example.com",
                "email_verified": True,
                "picture": "https://pic.test/alice.png"
            }
        }

        with patch.object(app, "get_google_oauth_client") as mock_get_client:
            mock_client_instance = MagicMock()
            mock_client_instance.authorize_access_token.return_value = mock_token
            mock_get_client.return_value = mock_client_instance

            response = self.client.get("/google-callback", follow_redirects=True)
            self.assertEqual(response.status_code, 200)

        # Check DB: google_sub linked, password preserved
        user = db.get_user_by_email("alice@example.com")
        self.assertEqual(user["google_sub"], "google-sub-alice")
        self.assertEqual(user["profile_picture"], "https://pic.test/alice.png")
        self.assertTrue(check_password_hash(user["password"], raw_password))

        # Scenario 5: Alice logs in with original password via standard login form
        login_resp = self.client.post("/", data={
            "email": "alice@example.com",
            "password": raw_password
        }, follow_redirects=True)
        self.assertEqual(login_resp.status_code, 200)

        with self.client.session_transaction() as sess:
            self.assertEqual(sess["student_email"], "alice@example.com")
            self.assertEqual(sess["student_name"], "Alice Walker")

    def test_06_new_user_receives_student_role(self):
        """Scenario 6: New normal Google user receives student role."""
        mock_token = {
            "access_token": "token-regular",
            "userinfo": {
                "sub": "google-sub-regular",
                "name": "Regular Student",
                "email": "regular.student@example.com",
                "email_verified": True
            }
        }

        with patch.object(app, "get_google_oauth_client") as mock_get_client:
            mock_client_instance = MagicMock()
            mock_client_instance.authorize_access_token.return_value = mock_token
            mock_get_client.return_value = mock_client_instance

            self.client.get("/google-callback", follow_redirects=True)

            with self.client.session_transaction() as sess:
                self.assertEqual(sess["role"], "student")

        user = db.get_user_by_email("regular.student@example.com")
        self.assertEqual(user["role"], "student")

    def test_07_approved_administrator_receives_admin_role(self):
        """Scenario 7: Approved administrator receives the admin role."""
        mock_token = {
            "access_token": "token-admin",
            "userinfo": {
                "sub": "google-sub-admin-999",
                "name": "Admin Boss",
                "email": "admin@careerai.com",
                "email_verified": True,
                "picture": "https://pic.test/admin.png"
            }
        }

        with patch.object(app, "get_google_oauth_client") as mock_get_client:
            mock_client_instance = MagicMock()
            mock_client_instance.authorize_access_token.return_value = mock_token
            mock_get_client.return_value = mock_client_instance

            self.client.get("/google-callback", follow_redirects=True)

            with self.client.session_transaction() as sess:
                self.assertEqual(sess["role"], "admin")
                self.assertEqual(sess["student_email"], "admin@careerai.com")

        user = db.get_user_by_email("admin@careerai.com")
        self.assertEqual(user["role"], "admin")

    def test_08_unverified_email_is_rejected(self):
        """Scenario 8: Unverified email is rejected."""
        mock_token = {
            "access_token": "token-unverified",
            "userinfo": {
                "sub": "google-sub-unverified",
                "name": "Unverified User",
                "email": "unverified@example.com",
                "email_verified": False
            }
        }

        with patch.object(app, "get_google_oauth_client") as mock_get_client:
            mock_client_instance = MagicMock()
            mock_client_instance.authorize_access_token.return_value = mock_token
            mock_get_client.return_value = mock_client_instance

            response = self.client.get("/google-callback", follow_redirects=True)
            self.assertEqual(response.status_code, 200)
            self.assertIn(b"not verified", response.data.lower())

            # Session should NOT be created
            with self.client.session_transaction() as sess:
                self.assertNotIn("student_id", sess)

        # Database should NOT have this user
        user = db.get_user_by_email("unverified@example.com")
        self.assertIsNone(user)

    def test_09_cancelled_google_login(self):
        """Scenario 9: Cancelled Google login is handled gracefully."""
        response = self.client.get("/google-callback?error=access_denied", follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"cancelled", response.data.lower())

        with self.client.session_transaction() as sess:
            self.assertNotIn("student_id", sess)

    def test_10_missing_google_credentials(self):
        """Scenario 10: Missing Google credentials produce friendly error rather than crashing."""
        with patch.dict(os.environ, {"GOOGLE_CLIENT_ID": "", "GOOGLE_CLIENT_SECRET": ""}):
            response = self.client.get("/google-login", follow_redirects=True)
            self.assertEqual(response.status_code, 200)
            self.assertIn(b"not configured", response.data.lower())

    def test_11_duplicate_google_sub_prevented(self):
        """Scenario 11: Prevent duplicate Google account records in SQLite."""
        unusable_pw = generate_password_hash("random-token-x")
        success1, err1 = db.create_google_user(
            "User A", "user.a@example.com", unusable_pw, "student", "sub-unique-123"
        )
        self.assertTrue(success1)

        # Attempt to create another user with same google_sub
        success2, err2 = db.create_google_user(
            "User B", "user.b@example.com", unusable_pw, "student", "sub-unique-123"
        )
        self.assertFalse(success2)
        self.assertIsNotNone(err2)

    def test_12_dashboard_and_features_accessible(self):
        """Scenario 12: Existing dashboard and features continue working."""
        # Log in a user into session
        success, _ = db.create_user(
            fullname="Dashboard Tester",
            email="dashboard.test@example.com",
            hashed_password=generate_password_hash("password123"),
            role="student"
        )
        user = db.get_user_by_email("dashboard.test@example.com")

        with self.client.session_transaction() as sess:
            sess["student_id"] = user["id"]
            sess["student_name"] = user["fullname"]
            sess["student_email"] = user["email"]
            sess["role"] = user["role"]

        # Check dashboard route
        dash_resp = self.client.get("/dashboard")
        self.assertEqual(dash_resp.status_code, 200)
        self.assertIn(b"Dashboard Tester", dash_resp.data)

        # Check resume builder route
        rb_resp = self.client.get("/resume-builder")
        self.assertEqual(rb_resp.status_code, 200)

        # Check resume analyzer route
        ra_resp = self.client.get("/resume-analyzer")
        self.assertEqual(ra_resp.status_code, 200)

        # Check mock interview route
        mi_resp = self.client.get("/mock-interview")
        self.assertEqual(mi_resp.status_code, 200)

    def test_13_google_login_redirect_url_and_alias(self):
        """Verify /google-login and /login/google initiate OAuth authorization redirect."""
        with patch.object(app, "get_google_oauth_client") as mock_get_client:
            mock_client_instance = MagicMock()
            from flask import redirect
            mock_client_instance.authorize_redirect.return_value = redirect("https://accounts.google.com/o/oauth2/v2/auth?client_id=mock")
            mock_get_client.return_value = mock_client_instance

            # Test primary route
            resp1 = self.client.get("/google-login")
            self.assertEqual(resp1.status_code, 302)
            self.assertIn("accounts.google.com", resp1.headers["Location"])

            # Test alias route
            resp2 = self.client.get("/login/google")
            self.assertEqual(resp2.status_code, 302)
            self.assertIn("accounts.google.com", resp2.headers["Location"])


if __name__ == "__main__":
    unittest.main()
