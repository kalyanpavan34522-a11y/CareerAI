import unittest
import os
import sqlite3
from werkzeug.security import generate_password_hash

# Set testing environment before importing app
os.environ["CAREERAI_SECRET_KEY"] = "test-secret-key-for-profile"
os.environ["CAREERAI_ADMIN_EMAILS"] = "admin@careerai.test"
os.environ["CAREERAI_DATABASE"] = "test_profile.db"

import app
import db

class TestProfilePage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app.app.config["TESTING"] = True
        app.DATABASE = "test_profile.db"
        db.DATABASE = "test_profile.db"

    def setUp(self):
        # Create fresh tables
        db.init_db()
        conn = sqlite3.connect("test_profile.db")
        conn.execute("DELETE FROM students")
        conn.commit()
        conn.close()
        self.client = app.app.test_client()

    @classmethod
    def tearDownClass(cls):
        if os.path.exists("test_profile.db"):
            try:
                os.remove("test_profile.db")
            except Exception:
                pass

    def test_student_profile_without_picture(self):
        """Test student profile rendering with default avatar and dynamic details."""
        success, err = db.create_user(
            fullname="Alex Morgan",
            email="alex@university.edu",
            hashed_password=generate_password_hash("password123"),
            role="student"
        )
        self.assertTrue(success)
        user = db.get_user_by_email("alex@university.edu")

        # Log in
        with self.client.session_transaction() as sess:
            sess["student_id"] = user["id"]
            sess["student_name"] = user["fullname"]
            sess["student_email"] = user["email"]
            sess["role"] = user["role"]

        response = self.client.get("/dashboard")
        self.assertEqual(response.status_code, 200)
        html = response.data.decode("utf-8")

        # Check that profileView exists
        self.assertIn('id="profileView"', html)
        self.assertIn("Personal Information", html)

        # Check cards exist
        self.assertIn("Full Name", html)
        self.assertIn("Alex Morgan", html)
        self.assertIn("Email Address", html)
        self.assertIn("alex@university.edu", html)
        self.assertIn("Account Role", html)
        self.assertIn("Student", html)
        self.assertIn("Student ID", html)
        self.assertIn(f"#{user['id']}", html)

        # Check default avatar placeholder is rendered
        self.assertIn("profile-header-avatar-placeholder", html)

        # Check student role badge
        self.assertIn("profile-role-badge-student", html)

        # Check sidebar preserved
        self.assertIn("🎓", html)
        self.assertIn("CareerAI", html)
        self.assertIn("Resume Builder", html)
        self.assertIn("My Profile", html)
        self.assertIn("Logout", html)

    def test_student_profile_with_google_picture(self):
        """Test student profile rendering with Google profile picture."""
        pic_url = "https://lh3.googleusercontent.com/a/test-profile-photo-123"
        success, err = db.create_google_user(
            fullname="Sarah Connor",
            email="sarah@tech.org",
            hashed_password=generate_password_hash("securepass"),
            role="student",
            google_sub="google-sub-998877",
            profile_picture=pic_url
        )
        self.assertTrue(success)
        user = db.get_user_by_email("sarah@tech.org")

        with self.client.session_transaction() as sess:
            sess["student_id"] = user["id"]
            sess["student_name"] = user["fullname"]
            sess["student_email"] = user["email"]
            sess["role"] = user["role"]
            sess["profile_picture"] = pic_url

        response = self.client.get("/dashboard")
        self.assertEqual(response.status_code, 200)
        html = response.data.decode("utf-8")

        # Check picture is present in profile header
        self.assertIn(pic_url, html)
        self.assertIn("Sarah Connor", html)
        self.assertIn("sarah@tech.org", html)
        self.assertIn(f"#{user['id']}", html)
        self.assertIn("profile-cards-grid", html)
        self.assertIn("profile-info-card", html)

    def test_admin_profile_rendering(self):
        """Test admin profile rendering with Administrator badge and privileges text."""
        success, err = db.create_user(
            fullname="Root Administrator",
            email="admin@careerai.test",
            hashed_password=generate_password_hash("adminpass123"),
            role="admin"
        )
        self.assertTrue(success)
        user = db.get_user_by_email("admin@careerai.test")

        with self.client.session_transaction() as sess:
            sess["student_id"] = user["id"]
            sess["student_name"] = user["fullname"]
            sess["student_email"] = user["email"]
            sess["role"] = "admin"

        response = self.client.get("/dashboard")
        self.assertEqual(response.status_code, 200)
        html = response.data.decode("utf-8")

        # Check admin role badge
        self.assertIn("profile-role-badge-admin", html)
        self.assertIn("Administrator", html)
        self.assertIn("admin@careerai.test", html)
        self.assertIn("Root Administrator", html)

    def test_no_invented_fields(self):
        """Ensure no fake created_at or account joined date was invented."""
        user = {
            "id": 1,
            "fullname": "John Doe",
            "email": "john@example.com",
            "role": "student"
        }
        with self.client.session_transaction() as sess:
            sess["student_id"] = user["id"]
            sess["student_name"] = user["fullname"]
            sess["student_email"] = user["email"]
            sess["role"] = user["role"]

        response = self.client.get("/dashboard")
        html = response.data.decode("utf-8")
        # Ensure we didn't add invented fields like Joined Date or Created At in profileView
        self.assertNotIn("Joined Date", html)
        self.assertNotIn("Member Since", html)

if __name__ == "__main__":
    unittest.main()
