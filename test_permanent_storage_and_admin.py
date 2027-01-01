"""
Automated Test Suite for CareerAI Permanent Storage Configuration,
Authentication Lifecycle, Admin Dashboard Completeness, >1000 Pagination,
and Feature Persistence.
"""
import base64
import io
import json
import os
import shutil
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from pypdf import PdfWriter
from werkzeug.security import check_password_hash, generate_password_hash

import app
import db
import resume_pdf
import storage_service

TEST_DB = "test_perm_storage.db"
TEST_UPLOAD_DIR = tempfile.mkdtemp(prefix="careerai_perm_test_")


def _make_fake_anon_jwt():
    header = base64.urlsafe_b64encode(b'{"alg":"HS256","typ":"JWT"}').decode().rstrip("=")
    payload = base64.urlsafe_b64encode(b'{"role":"anon","iss":"supabase"}').decode().rstrip("=")
    return f"{header}.{payload}.signature"


def _make_blank_pdf():
    return resume_pdf.generate_resume_pdf(
        {
            "personal_info": {"full_name": "Test Student", "email": "test@example.com"},
            "professional_summary": "Python Flask SQL developer with unit testing experience.",
        }
    )


class TestPermanentStorageAndAdmin(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._orig_env = dict(os.environ)
        os.environ["CAREERAI_DATABASE_BACKEND"] = "sqlite"
        os.environ["CAREERAI_DATABASE"] = TEST_DB
        os.environ["CAREERAI_SECRET_KEY"] = "test-secret-perm-storage"
        os.environ["CAREERAI_ADMIN_EMAILS"] = "admin.perm@careerai.test"
        os.environ["CAREERAI_UPLOAD_DIR"] = TEST_UPLOAD_DIR
        os.environ["SUPABASE_URL"] = ""
        os.environ["SUPABASE_KEY"] = ""
        os.environ["SUPABASE_SECRET_KEY"] = ""
        os.environ["SUPABASE_SERVICE_ROLE_KEY"] = ""
        app.app.config["TESTING"] = True
        db.DATABASE = TEST_DB
        db.SUPABASE_URL = ""
        db.SUPABASE_KEY = ""

    def setUp(self):
        db.DATABASE = TEST_DB
        os.environ["CAREERAI_DATABASE_BACKEND"] = "sqlite"
        db.init_db()
        conn = db._get_sqlite_conn()
        for t in (
            "skill_gap_history",
            "resume_analyzer_history",
            "resume_files",
            "resumes",
            "feedback",
            "interview_history",
            "students",
        ):
            conn.execute(f"DELETE FROM {t}")
        conn.commit()
        conn.close()
        self.client = app.app.test_client()

    @classmethod
    def tearDownClass(cls):
        os.environ.clear()
        os.environ.update(cls._orig_env)
        db.DATABASE = "careerai.db"
        if os.path.exists(TEST_DB):
            try:
                os.remove(TEST_DB)
            except Exception:
                pass
        shutil.rmtree(TEST_UPLOAD_DIR, ignore_errors=True)

    # 1. Production Fail-Closed Checks
    def test_01_supabase_production_mode_fails_closed_without_valid_secret_key(self):
        with patch.dict(
            os.environ,
            {
                "CAREERAI_DATABASE_BACKEND": "supabase",
                "SUPABASE_URL": "",
                "SUPABASE_SECRET_KEY": "",
                "SUPABASE_KEY": "",
            },
            clear=False,
        ):
            db._supabase_client = None
            db.SUPABASE_URL = ""
            db.SUPABASE_KEY = ""
            with self.assertRaises(db.DatabaseConfigurationError):
                db.is_supabase_enabled()

        # Reject publishable key prefix
        with patch.dict(
            os.environ,
            {
                "CAREERAI_DATABASE_BACKEND": "supabase",
                "SUPABASE_URL": "https://czvwhhpcmeemozcxjxld.supabase.co",
                "SUPABASE_SECRET_KEY": "sb_publishable_not_allowed",
            },
            clear=False,
        ):
            db._supabase_client = None
            with self.assertRaises(db.DatabaseConfigurationError):
                db.get_supabase_client()

        # Reject legacy anon JWT
        with patch.dict(
            os.environ,
            {
                "CAREERAI_DATABASE_BACKEND": "supabase",
                "SUPABASE_URL": "https://czvwhhpcmeemozcxjxld.supabase.co",
                "SUPABASE_SECRET_KEY": _make_fake_anon_jwt(),
            },
            clear=False,
        ):
            db._supabase_client = None
            with self.assertRaises(db.DatabaseConfigurationError):
                db.get_supabase_client()

        # Storage service must refuse local fallback when backend=supabase
        with patch.dict(
            os.environ,
            {
                "CAREERAI_DATABASE_BACKEND": "supabase",
                "SUPABASE_URL": "",
                "SUPABASE_SECRET_KEY": "",
            },
            clear=False,
        ):
            db._supabase_client = None
            with self.assertRaises(storage_service.StorageServiceError):
                from werkzeug.datastructures import FileStorage
                fs = FileStorage(stream=io.BytesIO(_make_blank_pdf()), filename="c.pdf")
                storage_service.store_file(1, None, "certificate", fs)

        # Verify server-side Supabase client disables session persistence/auto-refresh
        with patch.dict(
            os.environ,
            {
                "CAREERAI_DATABASE_BACKEND": "supabase",
                "SUPABASE_URL": "https://czvwhhpcmeemozcxjxld.supabase.co",
                "SUPABASE_SECRET_KEY": "sb_secret_server_only_test_key",
            },
            clear=False,
        ), patch("supabase.create_client") as mock_create:
            db._supabase_client = None
            mock_create.return_value = MagicMock()
            db.get_supabase_client()
            mock_create.assert_called_once()
            _, kwargs = mock_create.call_args
            opts = kwargs.get("options")
            self.assertIsNotNone(opts)
            self.assertFalse(opts.auto_refresh_token)
            self.assertFalse(opts.persist_session)

        db._supabase_client = None

    # 2. Registration, Role Protection, Login, NULL last_login & Re-login
    def test_02_registration_role_protection_login_and_null_last_login(self):
        # Attempt privilege escalation via forged role='admin' in form
        resp = self.client.post(
            "/register",
            data={
                "fullname": "Test Student A",
                "email": "Test.StudentA@Example.EDU",
                "password": "Password123!",
                "confirmPassword": "Password123!",
                "role": "admin",
            },
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)
        u = db.get_user_by_email("test.studenta@example.edu")
        self.assertIsNotNone(u)
        self.assertEqual(u["email"], "test.studenta@example.edu")
        self.assertEqual(u["role"], "student")  # Must NOT become admin
        self.assertIsNotNone(u["created_at"])
        self.assertIsNone(u["last_login_at"])  # Registered but not yet logged in

        # Duplicate registration prevented
        dup = self.client.post(
            "/register",
            data={
                "fullname": "Test Student A Dup",
                "email": "test.studenta@example.edu",
                "password": "Password123!",
                "confirmPassword": "Password123!",
            },
            follow_redirects=True,
        )
        self.assertIn(b"already registered", dup.data.lower())
        self.assertEqual(db.get_student_count(), 1)

        # Register a second student who NEVER logs in (last_login_at stays NULL)
        self.client.post(
            "/register",
            data={
                "fullname": "Never Logged In Student",
                "email": "never.login@example.edu",
                "password": "Password123!",
                "confirmPassword": "Password123!",
            },
        )

        # Student A logs in -> updates last_login_at, keeps same ID & role
        orig_id = u["id"]
        login_resp = self.client.post(
            "/",
            data={"email": "TEST.STUDENTA@example.edu", "password": "Password123!"},
            follow_redirects=True,
        )
        self.assertEqual(login_resp.status_code, 200)
        u_after = db.get_user_by_email("test.studenta@example.edu")
        self.assertEqual(u_after["id"], orig_id)
        self.assertIsNotNone(u_after["last_login_at"])

        # Student A cannot access admin dashboard
        self.assertEqual(self.client.get("/api/admin/students").status_code, 403)
        adm_redirect = self.client.get("/admin/students", follow_redirects=False)
        self.assertEqual(adm_redirect.status_code, 302)

        # Register & log in configured admin
        self.client.get("/logout")
        self.client.post(
            "/register",
            data={
                "fullname": "CareerAI Admin",
                "email": "admin.perm@careerai.test",
                "password": "AdminPass123!",
                "confirmPassword": "AdminPass123!",
            },
        )
        self.client.post("/", data={"email": "admin.perm@careerai.test", "password": "AdminPass123!"})

        # Admin page must include ALL 3 users (including Never Logged In Student with NULL last_login_at)
        admin_page = self.client.get("/admin/students")
        self.assertEqual(admin_page.status_code, 200)
        html = admin_page.data.decode("utf-8")
        self.assertIn("Test Student A", html)
        self.assertIn("Never Logged In Student", html)
        self.assertIn("Never logged in", html)
        self.assertIn("Total Registered Students", html)
        self.assertIn("New Registrations Today", html)
        self.assertIn("Active Accounts", html)

        # JSON API never exposes password hashes
        api_json = self.client.get("/api/admin/students").get_json()
        self.assertTrue(api_json["success"])
        self.assertEqual(api_json["stats"]["total_students"], 3)
        self.assertEqual(len(api_json["students"]), 3)
        for s in api_json["students"]:
            self.assertNotIn("password", s)

    # 3. Persistence across simulated app restart + Skill Gap & Resume Analyzer history
    def test_03_skill_gap_analyzer_and_restart_persistence(self):
        db.create_user("Persist Student", "persist@example.edu", generate_password_hash("Pass1234!"), "student")
        u = db.get_user_by_email("persist@example.edu")
        with self.client.session_transaction() as s:
            s["student_id"] = u["id"]
            s["student_name"] = u["fullname"]
            s["student_email"] = u["email"]
            s["role"] = "student"

        # Save Skill Gap Analysis
        sg_post = self.client.post(
            "/api/skill-gap",
            json={
                "target_role": "Python Developer",
                "current_skills": ["python", "sql"],
                "matched_skills": ["python", "sql"],
                "missing_skills": ["oops", "git", "flask", "api"],
                "match_percentage": 33,
                "report_data": {
                    "analysis_title": "Python Developer",
                    "analysis_basis": "Target-role analysis",
                    "degree_label": "Bachelor of Computer Applications (BCA)",
                    "degree_key": "BCA",
                    "required_skills": ["python", "sql", "git", "api"],
                    "phases": [{"title": "Build foundations", "skills": ["git", "api"]}],
                    "resources": [],
                },
            },
        )
        self.assertEqual(sg_post.status_code, 201)
        skill_record_id = sg_post.get_json()["record"]["id"]
        sg_detail = self.client.get(f"/api/skill-gap/{skill_record_id}")
        self.assertEqual(sg_detail.status_code, 200)
        self.assertEqual(
            sg_detail.get_json()["record"]["report_data"]["degree_label"],
            "Bachelor of Computer Applications (BCA)",
        )
        self.assertIn(
            b'"required_skills"',
            self.client.get("/api/skill-gap").data,
        )

        # Save Resume Analyzer History
        ra_post = self.client.post(
            "/resume-analyzer",
            data={
                "resume": (io.BytesIO(_make_blank_pdf()), "my_cv.pdf"),
                "job_description": "Looking for Python Flask SQL engineer",
            },
            content_type="multipart/form-data",
        )
        self.assertEqual(ra_post.status_code, 200)
        self.assertIn(b"my_cv.pdf", ra_post.data)

        # Save Interview History
        iv_post = self.client.post(
            "/save-interview",
            json={
                "category": "Technical",
                "difficulty": "Beginner",
                "answers": [{"question": "Q1", "answer": "A1"}],
                "overall_score": 85,
            },
        )
        self.assertEqual(iv_post.status_code, 200)

        # Simulate app restart by calling db.init_db() again
        db.init_db()
        sg_hist = self.client.get("/api/skill-gap").get_json()["history"]
        self.assertEqual(len(sg_hist), 1)
        self.assertEqual(sg_hist[0]["target_role"], "Python Developer")
        self.assertEqual(sg_hist[0]["match_percentage"], 33)

        iv_hist = self.client.get("/get-interview-history").get_json()["history"]
        self.assertEqual(len(iv_hist), 1)
        self.assertEqual(iv_hist[0]["overall_score"], 85)

        ra_get = self.client.get("/resume-analyzer")
        self.assertEqual(ra_get.status_code, 200)
        self.assertIn(b"my_cv.pdf", ra_get.data)
        self.assertIn(b"View report", ra_get.data)

        resume_history = db.get_resume_analysis_history(u["id"])
        self.assertEqual(len(resume_history), 1)
        self.assertEqual(
            resume_history[0]["report_data"]["job_description"],
            "Looking for Python Flask SQL engineer",
        )
        resume_detail = self.client.get(
            f"/resume-analyzer/history/{resume_history[0]['id']}"
        )
        self.assertEqual(resume_detail.status_code, 200)
        self.assertIn(b"Viewing saved analysis", resume_detail.data)

    # 4. Pagination Beyond 1,000 Students (both SQLite & Mocked Supabase >1000 rows)
    def test_04_pagination_beyond_1000_students(self):
        # A. Test Supabase .range() batching with 1,250 mock students
        total_mock = 1250
        mock_rows = [
            {
                "id": i,
                "fullname": f"Mock Student {i}",
                "email": f"mock{i}@test.edu",
                "role": "student",
                "google_sub": None,
                "profile_picture": None,
                "account_status": "active",
                "created_at": "2026-12-11T10:00:00Z",
                "last_login_at": None,
            }
            for i in range(total_mock, 0, -1)
        ]

        mock_client = MagicMock()

        def fake_table(name):
            tbl = MagicMock()
            tbl.select.return_value = tbl
            tbl.order.return_value = tbl

            def fake_range(start, end):
                q = MagicMock()
                resp = MagicMock()
                resp.data = mock_rows[start : end + 1]
                q.execute.return_value = resp
                return q

            tbl.range.side_effect = fake_range
            return tbl

        mock_client.table.side_effect = fake_table

        with patch.object(db, "is_supabase_enabled", return_value=True), patch.object(
            db, "get_supabase_client", return_value=mock_client
        ):
            fetched = db.get_all_students()
            self.assertEqual(len(fetched), 1250)
            self.assertEqual(fetched[0]["id"], 1250)
            self.assertEqual(fetched[-1]["id"], 1)

        # B. Test UI pagination in /admin/students with 1,050 SQLite students
        conn = db._get_sqlite_conn()
        bulk = [
            (f"Bulk Student {i}", f"bulk{i}@test.edu", "hash", "student", "active")
            for i in range(1, 1051)
        ]
        conn.executemany(
            "INSERT INTO students (fullname, email, password, role, account_status) VALUES (?, ?, ?, ?, ?)",
            bulk,
        )
        conn.commit()
        conn.close()

        db.create_user("Admin User", "admin.perm@careerai.test", generate_password_hash("Pass1234!"), "admin")
        adm = db.get_user_by_email("admin.perm@careerai.test")
        with self.client.session_transaction() as s:
            s["student_id"] = adm["id"]
            s["student_name"] = adm["fullname"]
            s["student_email"] = adm["email"]
            s["role"] = "admin"

        # Page 1 & Page 22 (1051 total / 50 per page = 22 pages)
        p1 = self.client.get("/admin/students?page=1&per_page=50")
        self.assertEqual(p1.status_code, 200)
        self.assertIn(b"1051", p1.data)
        p22 = self.client.get("/admin/students?page=22&per_page=50")
        self.assertEqual(p22.status_code, 200)
        self.assertIn(b"Bulk Student 1", p22.data)


if __name__ == "__main__":
    unittest.main()
