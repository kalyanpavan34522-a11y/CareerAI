"""
Comprehensive Automated Test Suite for CareerAI Upgraded Resume Builder.
Covers all 15 sections, file validation, photo & certificate uploads, IDOR protection,
all 4 A4 pure-white PDF templates, multi-page pagination, and existing app routes.
"""
import io
import os
import shutil
import tempfile
import unittest

from PIL import Image
from pypdf import PdfReader, PdfWriter
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from werkzeug.security import generate_password_hash

# Isolated test DB & upload directory (restored cleanly in tearDownClass)
TEST_DB = "test_resume_builder.db"
TEST_UPLOAD_DIR = tempfile.mkdtemp(prefix="careerai_test_uploads_")

import app
import db
import resume_pdf


def _make_image_bytes(fmt="PNG", size=(240, 320), color=(45, 90, 180)):
    buf = io.BytesIO()
    img = Image.new("RGB", size, color=color)
    img.save(buf, format=fmt)
    return buf.getvalue()


def _make_valid_pdf_bytes(text_marker="Certificate"):
    buf = io.BytesIO()
    pdf = canvas.Canvas(buf, pagesize=A4)
    pdf.setFont("Helvetica-Bold", 16)
    pdf.drawString(60, 780, f"TEST CERTIFICATE: {text_marker}")
    pdf.showPage()
    pdf.save()
    return buf.getvalue()


def _full_15_section_payload():
    return {
        "personal_info": {
            "full_name": "Aarav Mehta & Co",
            "job_title": "B.Tech CSE Student & Full-Stack Intern",
            "phone": "+91 98765 43210",
            "email": "aarav.mehta@example.com",
            "city": "Bengaluru",
            "state": "Karnataka",
            "country": "India",
            "linkedin_url": "https://linkedin.com/in/aaravmehta",
            "github_url": "https://github.com/aaravmehta",
            "portfolio_url": "https://aaravmehta.dev",
        },
        "career_objective": "Seeking an entry-level Software Engineering role to build scalable web applications.",
        "professional_summary": "Final-year Computer Science undergraduate with strong foundations in Python, Flask, SQL, and modern frontend development.",
        "education": [
            {
                "category": "B.E. / B.Tech",
                "qualification": "B.E. in Computer Science",
                "institution": "National Institute of Engineering",
                "board_university": "VTU",
                "specialization": "Computer Science & Engineering",
                "year_of_study": "2023 - 2027",
                "year_of_passing": "",
                "expected_graduation_year": "2027",
                "score": "9.1 CGPA",
            },
            {
                "category": "PUC / 12th Standard",
                "qualification": "Pre-University (PCMC)",
                "institution": "Samruddhi PU College",
                "board_university": "Karnataka PU Board",
                "specialization": "Science",
                "year_of_study": "2021 - 2023",
                "year_of_passing": "2023",
                "expected_graduation_year": "",
                "score": "93.4%",
            },
            {
                "category": "SSLC / 10th Standard",
                "qualification": "SSLC / 10th",
                "institution": "Millennium Public School",
                "board_university": "CBSE",
                "specialization": "General",
                "year_of_study": "2021",
                "year_of_passing": "2021",
                "expected_graduation_year": "",
                "score": "95%",
            },
        ],
        "technical_skills": {
            "programming_languages": ["C", "Python", "Java"],
            "programming_other": "TypeScript",
            "web_technologies": ["HTML", "CSS", "JavaScript", "Flask"],
            "web_other": "REST APIs",
            "database_technologies": ["SQLite", "PostgreSQL"],
            "database_other": "",
            "developer_tools": ["Visual Studio Code", "Git", "GitHub", "Postman"],
            "tools_other": "",
            "other_skills": ["Data Structures and Algorithms", "Problem Solving"],
            "other_custom": "Unit Testing",
        },
        "projects": [
            {
                "name": "CareerAI Resume Platform",
                "role": "Lead Student Developer",
                "technologies": "Python, Flask, ReportLab, SQLite, JavaScript",
                "description": "Built a multi-template A4 resume builder with live preview and private certificate storage.",
                "key_features": "15 structured sections\nPure white A4 PDF export\nPrivate certificate vault",
                "outcome": "Helped 120+ classmates generate ATS-friendly resumes.",
                "github_url": "https://github.com/aaravmehta/careerai",
                "live_demo_url": "https://careerai-demo.onrender.com",
            },
            {
                "name": "Smart Campus Bus Tracker",
                "role": "Backend Developer",
                "technologies": "Flask, PostgreSQL, Leaflet",
                "description": "Real-time campus shuttle ETA tracker for college commuters.",
                "key_features": "Live route updates\nMobile-first responsive UI",
                "outcome": "Reduced wait times by 30% during peak hours.",
                "github_url": "https://github.com/aaravmehta/shuttle",
                "live_demo_url": "",
            },
        ],
        "experience": [
            {
                "organization": "CloudBridge Labs",
                "position": "Backend Engineering Intern",
                "employment_type": "Internship",
                "start_date": "May 2026",
                "end_date": "Jul 2026",
                "description": "Worked on Python REST APIs and automated test pipelines.",
                "responsibilities": "Implemented secure file validation\nImproved SQL query latency by 25%",
            }
        ],
        "certifications": [
            {
                "name": "Python Web Development Specialization",
                "organization": "Coursera & University of Michigan",
                "completion_date": "Aug 2026",
                "certificate_id": "COURSERA-88412",
                "verification_url": "https://coursera.org/verify/88412",
            },
            {
                "name": "AWS Cloud Foundations",
                "organization": "AWS Academy",
                "completion_date": "Oct 2026",
                "certificate_id": "AWS-99102",
                "verification_url": "",
            },
        ],
        "achievements": [
            {
                "title": "Smart India Hackathon Finalist",
                "category": "Hackathon",
                "year": "2026",
                "description": "Top 5 finalist out of 180 teams in Student Innovation track.",
            }
        ],
        "soft_skills": {
            "selected": ["Communication", "Teamwork", "Problem-Solving", "Leadership"],
            "custom": "Mentoring",
        },
        "hobbies": {
            "technical": ["Coding Challenges", "Open Source Contribution"],
            "creative": ["Photography"],
            "personal": ["Chess", "Reading"],
            "custom": ["Badminton"],
        },
        "languages": [
            {"language": "English", "proficiency": "Fluent"},
            {"language": "Kannada", "proficiency": "Native"},
            {"language": "Hindi", "proficiency": "Intermediate"},
        ],
        "extracurricular": [
            {
                "category": "Technical Fests",
                "title": "CodeFest Coordinator",
                "organization": "IEEE Student Branch",
                "year": "2025 - 2026",
                "description": "Organized inter-college coding marathon for 300 participants.",
            }
        ],
        "personal_details": {
            "nationality": "Indian",
            "current_location": "Bengaluru, Karnataka",
            "additional_portfolio_url": "https://kaggle.com/aaravmehta",
        },
        "declaration": {
            "text": "I hereby declare that all the details furnished above are true to the best of my knowledge.",
            "place": "Bengaluru",
            "date": "11 Dec 2026",
            "signature_name": "Aarav Mehta",
        },
        "section_visibility": {
            "experience": True,
            "personal_details": True,
            "declaration": True,
        },
    }


class TestResumeBuilderUpgrade(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._orig_env = dict(os.environ)
        os.environ["CAREERAI_DATABASE"] = TEST_DB
        os.environ["CAREERAI_SECRET_KEY"] = "test-secret-key-resume-builder"
        os.environ["CAREERAI_ADMIN_EMAILS"] = "admin@careerai.test"
        os.environ["CAREERAI_UPLOAD_DIR"] = TEST_UPLOAD_DIR
        os.environ["SUPABASE_URL"] = ""
        os.environ["SUPABASE_KEY"] = ""
        os.environ["SUPABASE_SERVICE_ROLE_KEY"] = ""
        app.app.config["TESTING"] = True
        db.DATABASE = TEST_DB
        db.SUPABASE_URL = ""
        db.SUPABASE_KEY = ""

    def setUp(self):
        db.DATABASE = TEST_DB
        db.init_db()
        conn = db._get_sqlite_conn()
        for table in ("resume_files", "resumes", "feedback", "interview_history", "students"):
            conn.execute(f"DELETE FROM {table}")
        conn.commit()
        conn.close()

        db.create_user("Student One", "student1@test.edu", generate_password_hash("Pass1234!"), "student")
        db.create_user("Student Two", "student2@test.edu", generate_password_hash("Pass1234!"), "student")
        db.create_user("Admin User", "admin@careerai.test", generate_password_hash("Pass1234!"), "admin")

        self.u1 = db.get_user_by_email("student1@test.edu")
        self.u2 = db.get_user_by_email("student2@test.edu")
        self.admin = db.get_user_by_email("admin@careerai.test")

        self.client1 = app.app.test_client()
        self.client2 = app.app.test_client()
        self.anon = app.app.test_client()

        with self.client1.session_transaction() as s:
            s["student_id"] = self.u1["id"]
            s["student_name"] = self.u1["fullname"]
            s["student_email"] = self.u1["email"]
            s["role"] = "student"

        with self.client2.session_transaction() as s:
            s["student_id"] = self.u2["id"]
            s["student_name"] = self.u2["fullname"]
            s["student_email"] = self.u2["email"]
            s["role"] = "student"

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

    # ---------- A. Auth & Route Access ----------

    def test_01_unauthenticated_blocked(self):
        self.assertEqual(self.anon.get("/resume-builder").status_code, 302)
        self.assertEqual(self.anon.get("/api/resumes").status_code, 401)
        self.assertEqual(self.anon.post("/api/resumes", json={}).status_code, 401)
        self.assertEqual(self.anon.post("/api/resume/photo").status_code, 401)
        self.assertEqual(self.anon.post("/api/resume/certificates").status_code, 401)
        self.assertEqual(self.anon.post("/api/resume/pdf", json={}).status_code, 401)

    def test_02_resume_builder_page_renders_all_15_sections(self):
        resp = self.client1.get("/resume-builder")
        self.assertEqual(resp.status_code, 200)
        html = resp.data.decode("utf-8")
        for marker in [
            "Personal Information",
            "Career Objective",
            "Professional Summary",
            "Educational Qualifications",
            "Technical Skills",
            "Projects",
            "Internships / Work Experience",
            "Certifications",
            "Achievements",
            "Soft Skills",
            "Hobbies",
            "Languages Known",
            "Extracurricular Activities",
            "Personal Details",
            "Date of Birth",
            "Marital Status",
            "Include",
            "Declaration",
            "Classic Professional",
            "Modern Professional",
            "ATS-Friendly",
            "Minimal Student",
        ]:
            self.assertIn(marker, html)

    # ---------- B. Resume CRUD & 15 Sections Persistence ----------

    def test_03_create_draft_save_reopen_edit_delete_resume(self):
        payload = _full_15_section_payload()
        # 1. Create draft
        create_resp = self.client1.post(
            "/api/resumes",
            json={
                "title": "Software Engineer Draft",
                "template": "modern",
                "is_draft": True,
                "data": payload,
            },
        )
        self.assertEqual(create_resp.status_code, 201)
        created = create_resp.get_json()["resume"]
        rid = created["id"]
        self.assertTrue(created["is_draft"])
        self.assertEqual(created["template"], "modern")
        self.assertEqual(len(created["data"]["education"]), 3)
        self.assertEqual(len(created["data"]["projects"]), 2)

        # 2. Edit & finalize
        payload["career_objective"] = "Updated career objective for backend role."
        upd_resp = self.client1.put(
            f"/api/resumes/{rid}",
            json={"title": "Final Backend Resume", "is_draft": False, "data": payload},
        )
        self.assertEqual(upd_resp.status_code, 200)
        updated = upd_resp.get_json()["resume"]
        self.assertFalse(updated["is_draft"])
        self.assertEqual(updated["title"], "Final Backend Resume")

        # 3. Reopen saved resume
        get_resp = self.client1.get(f"/api/resumes/{rid}")
        self.assertEqual(get_resp.status_code, 200)
        reopened = get_resp.get_json()["resume"]
        self.assertEqual(reopened["data"]["career_objective"], "Updated career objective for backend role.")
        self.assertEqual(reopened["data"]["technical_skills"]["programming_languages"], ["C", "Python", "Java"])

        # 4. Student 2 cannot read/update/delete Student 1's resume
        self.assertEqual(self.client2.get(f"/api/resumes/{rid}").status_code, 404)
        self.assertEqual(self.client2.put(f"/api/resumes/{rid}", json={"title": "Hacked"}).status_code, 404)
        self.assertEqual(self.client2.delete(f"/api/resumes/{rid}").status_code, 404)

        # 5. Student 1 deletes
        self.assertEqual(self.client1.delete(f"/api/resumes/{rid}").status_code, 200)
        self.assertEqual(self.client1.get(f"/api/resumes/{rid}").status_code, 404)

    # ---------- C. Profile Photo Upload, Validation & Isolation ----------

    def test_04_photo_upload_validation_replace_remove_and_idor(self):
        r = self.client1.post("/api/resumes", json={"title": "Photo Test", "data": _full_15_section_payload()}).get_json()["resume"]
        rid = r["id"]

        # Reject fake image content (.jpg extension with text body)
        bad_img = self.client1.post(
            "/api/resume/photo",
            data={"photo": (io.BytesIO(b"not-an-image"), "fake.jpg"), "resume_id": str(rid)},
            content_type="multipart/form-data",
        )
        self.assertEqual(bad_img.status_code, 400)

        # Reject oversized (> 2 MB)
        big_bytes = b"\x89PNG\r\n\x1a\n" + (b"0" * (2 * 1024 * 1024 + 100))
        too_big = self.client1.post(
            "/api/resume/photo",
            data={"photo": (io.BytesIO(big_bytes), "big.png"), "resume_id": str(rid)},
            content_type="multipart/form-data",
        )
        self.assertEqual(too_big.status_code, 400)

        # Upload valid PNG photo
        png_bytes = _make_image_bytes("PNG", (300, 360))
        ok_up = self.client1.post(
            "/api/resume/photo",
            data={"photo": (io.BytesIO(png_bytes), "avatar.png"), "resume_id": str(rid)},
            content_type="multipart/form-data",
        )
        self.assertEqual(ok_up.status_code, 201)
        f1 = ok_up.get_json()["file"]
        f1_id = f1["id"]

        # Student 1 can view photo
        self.assertEqual(self.client1.get(f"/api/resume/files/{f1_id}").status_code, 200)
        # Student 2 CANNOT view or delete Student 1's photo
        self.assertEqual(self.client2.get(f"/api/resume/files/{f1_id}").status_code, 404)
        self.assertEqual(self.client2.delete(f"/api/resume/files/{f1_id}").status_code, 404)

        # Failed replacement must preserve existing photo on resume!
        bad_replace = self.client1.post(
            "/api/resume/photo",
            data={"photo": (io.BytesIO(b"corrupt"), "bad.png"), "resume_id": str(rid)},
            content_type="multipart/form-data",
        )
        self.assertEqual(bad_replace.status_code, 400)
        check_res = self.client1.get(f"/api/resumes/{rid}").get_json()["resume"]
        self.assertEqual(check_res["photo_file_id"], f1_id)

        # Valid replacement with JPEG updates photo_file_id & cleans old file
        jpg_bytes = _make_image_bytes("JPEG", (250, 250))
        ok_rep = self.client1.post(
            "/api/resume/photo",
            data={"photo": (io.BytesIO(jpg_bytes), "new_avatar.jpg"), "resume_id": str(rid)},
            content_type="multipart/form-data",
        )
        self.assertEqual(ok_rep.status_code, 201)
        f2_id = ok_rep.get_json()["file"]["id"]
        self.assertNotEqual(f1_id, f2_id)
        self.assertEqual(self.client1.get(f"/api/resume/files/{f1_id}").status_code, 404)

        # Editing unrelated fields preserves photo_file_id
        self.client1.put(f"/api/resumes/{rid}", json={"title": "Edited Title Only"})
        check_res2 = self.client1.get(f"/api/resumes/{rid}").get_json()["resume"]
        self.assertEqual(check_res2["photo_file_id"], f2_id)

        # Remove photo
        del_resp = self.client1.delete(f"/api/resume/files/{f2_id}")
        self.assertEqual(del_resp.status_code, 200)
        check_res3 = self.client1.get(f"/api/resumes/{rid}").get_json()["resume"]
        self.assertIsNone(check_res3["photo_file_id"])

    # ---------- D. Certificate Upload, Validation, Preview, Download, Replace, Remove ----------

    def test_05_certificate_upload_preview_download_replace_remove_and_idor(self):
        r = self.client1.post("/api/resumes", json={"title": "Cert Test", "data": _full_15_section_payload()}).get_json()["resume"]
        rid = r["id"]

        # Reject fake PDF
        bad_pdf = self.client1.post(
            "/api/resume/certificates",
            data={"certificate": (io.BytesIO(b"<html>fake</html>"), "cert.pdf"), "resume_id": str(rid)},
            content_type="multipart/form-data",
        )
        self.assertEqual(bad_pdf.status_code, 400)

        # Reject disallowed extension
        bad_ext = self.client1.post(
            "/api/resume/certificates",
            data={"certificate": (io.BytesIO(b"abc"), "script.html"), "resume_id": str(rid)},
            content_type="multipart/form-data",
        )
        self.assertEqual(bad_ext.status_code, 400)

        # Upload valid PDF certificate
        pdf_bytes = _make_valid_pdf_bytes("Python Completion")
        c1_resp = self.client1.post(
            "/api/resume/certificates",
            data={"certificate": (io.BytesIO(pdf_bytes), "python_cert.pdf"), "resume_id": str(rid)},
            content_type="multipart/form-data",
        )
        self.assertEqual(c1_resp.status_code, 201)
        c1 = c1_resp.get_json()["file"]
        c1_id = c1["id"]

        # An uploaded PDF certificate must be appended after the resume, not
        # merely listed by filename in the certifications section.
        file_only_pdf = self.client1.post(
            "/api/resume/pdf",
            json={
                "template": "classic",
                "data": {"personal_info": {"full_name": "Certificate Owner"}, "certifications": [{"file_id": c1_id}]},
            },
        )
        self.assertEqual(file_only_pdf.status_code, 200)
        file_only_reader = PdfReader(io.BytesIO(file_only_pdf.data))
        file_only_text = "\n".join(page.extract_text() or "" for page in file_only_reader.pages)
        self.assertEqual(len(file_only_reader.pages), 3)  # resume + attachment index + uploaded PDF
        self.assertIn("Certificate Attachments", file_only_text)
        self.assertIn("python cert", file_only_text.lower())
        self.assertIn("python_cert.pdf", file_only_text)
        self.assertIn("TEST CERTIFICATE: Python Completion", file_only_text)

        # Upload second valid JPG certificate
        jpg_cert = _make_image_bytes("JPEG", (600, 420))
        c2_resp = self.client1.post(
            "/api/resume/certificates",
            data={"certificate": (io.BytesIO(jpg_cert), "aws_cert.jpg"), "resume_id": str(rid)},
            content_type="multipart/form-data",
        )
        self.assertEqual(c2_resp.status_code, 201)
        c2_id = c2_resp.get_json()["file"]["id"]

        # Both an uploaded PDF and an image certificate must be appended.
        both_files_payload = {
            "personal_info": {"full_name": "Certificate Owner"},
            "certifications": [
                {"name": "Python", "file_id": c1_id},
                {"name": "AWS", "file_id": c2_id},
            ],
        }
        both_files_pdf = self.client1.post(
            "/api/resume/pdf",
            json={"template": "classic", "data": both_files_payload},
        )
        self.assertEqual(both_files_pdf.status_code, 200)
        both_reader = PdfReader(io.BytesIO(both_files_pdf.data))
        both_text = "\n".join(page.extract_text() or "" for page in both_reader.pages)
        self.assertEqual(len(both_reader.pages), 4)  # resume + index + PDF + converted image
        self.assertIn("python_cert.pdf", both_text)
        self.assertIn("aws_cert.jpg", both_text)

        # The saved-resume download route must use the same attachment pipeline.
        saved_payload = _full_15_section_payload()
        saved_payload["certifications"] = [
            {"name": "Python Completion", "file_id": c1_id},
            {"name": "AWS Certificate", "file_id": c2_id},
        ]
        save_resp = self.client1.put(f"/api/resumes/{rid}", json={"data": saved_payload})
        self.assertEqual(save_resp.status_code, 200)
        saved_pdf_resp = self.client1.get(f"/api/resumes/{rid}/pdf")
        self.assertEqual(saved_pdf_resp.status_code, 200)
        saved_reader = PdfReader(io.BytesIO(saved_pdf_resp.data))
        saved_text = "\n".join(page.extract_text() or "" for page in saved_reader.pages)
        self.assertGreaterEqual(len(saved_reader.pages), 4)
        self.assertIn("Certificate Attachments", saved_text)
        self.assertIn("python_cert.pdf", saved_text)
        self.assertIn("aws_cert.jpg", saved_text)

        # A different student cannot make the PDF route append another user's file.
        foreign_pdf = self.client2.post(
            "/api/resume/pdf",
            json={
                "template": "classic",
                "data": {"personal_info": {"full_name": "Other Student"}, "certifications": [{"file_id": c1_id}]},
            },
        )
        self.assertEqual(foreign_pdf.status_code, 200)
        self.assertEqual(len(PdfReader(io.BytesIO(foreign_pdf.data)).pages), 1)

        # Preview (inline) & Download (attachment)
        prev_resp = self.client1.get(f"/api/resume/files/{c1_id}")
        self.assertEqual(prev_resp.status_code, 200)
        self.assertIn("inline", prev_resp.headers.get("Content-Disposition", ""))

        dl_resp = self.client1.get(f"/api/resume/files/{c1_id}?download=1")
        self.assertEqual(dl_resp.status_code, 200)
        self.assertIn("attachment", dl_resp.headers.get("Content-Disposition", ""))

        # Student 2 blocked from viewing/downloading/deleting
        self.assertEqual(self.client2.get(f"/api/resume/files/{c1_id}").status_code, 404)
        self.assertEqual(self.client2.get(f"/api/resume/files/{c1_id}?download=1").status_code, 404)
        self.assertEqual(self.client2.delete(f"/api/resume/files/{c1_id}").status_code, 404)

        # Replace c1 with PNG certificate
        png_cert = _make_image_bytes("PNG", (500, 350))
        rep_resp = self.client1.post(
            "/api/resume/certificates",
            data={
                "certificate": (io.BytesIO(png_cert), "updated_cert.png"),
                "resume_id": str(rid),
                "replace_file_id": str(c1_id),
            },
            content_type="multipart/form-data",
        )
        self.assertEqual(rep_resp.status_code, 201)
        c3_id = rep_resp.get_json()["file"]["id"]
        self.assertEqual(self.client1.get(f"/api/resume/files/{c1_id}").status_code, 404)
        self.assertEqual(self.client1.get(f"/api/resume/files/{c3_id}").status_code, 200)

        # Remove c2
        self.assertEqual(self.client1.delete(f"/api/resume/files/{c2_id}").status_code, 200)
        self.assertEqual(self.client1.get(f"/api/resume/files/{c2_id}").status_code, 404)

    # ---------- E. All 4 Templates, A4 Dimensions, White Background, Pagination, Text ----------

    def test_06_all_four_templates_generate_a4_white_selectable_pdfs(self):
        photo_bytes = _make_image_bytes("JPEG", (240, 300))
        up = self.client1.post(
            "/api/resume/photo",
            data={"photo": (io.BytesIO(photo_bytes), "profile.jpg")},
            content_type="multipart/form-data",
        ).get_json()["file"]

        payload = _full_15_section_payload()
        # Add extra projects & experience to verify multi-page natural pagination
        for i in range(1, 5):
            payload["projects"].append({
                "name": f"Extended Academic Project {i}",
                "role": "Developer",
                "technologies": "Python, Flask, PostgreSQL, Docker",
                "description": f"Comprehensive engineering project {i} demonstrating full-stack architecture and testing.",
                "key_features": f"Feature A{i}\nFeature B{i}\nFeature C{i}",
                "outcome": "Deployed successfully in college lab.",
                "github_url": f"https://github.com/aaravmehta/proj-{i}",
                "live_demo_url": "",
            })

        for tmpl in ["classic", "modern", "ats", "minimal"]:
            resp = self.client1.post(
                "/api/resume/pdf",
                json={
                    "title": f"Test_{tmpl}",
                    "template": tmpl,
                    "photo_file_id": up["id"],
                    "data": payload,
                },
            )
            self.assertEqual(resp.status_code, 200)
            self.assertEqual(resp.mimetype, "application/pdf")
            pdf_bytes = resp.data
            self.assertTrue(pdf_bytes.startswith(b"%PDF-"))

            reader = PdfReader(io.BytesIO(pdf_bytes))
            self.assertGreaterEqual(len(reader.pages), 2, f"Expected multi-page PDF for {tmpl}")

            all_text = ""
            for page in reader.pages:
                # Exact A4 dimensions: 595.27 x 841.89 pt (210 x 297 mm)
                w = float(page.mediabox.width)
                h = float(page.mediabox.height)
                self.assertAlmostEqual(w, 595.27, delta=1.0, msg=f"{tmpl} page width not A4")
                self.assertAlmostEqual(h, 841.89, delta=1.0, msg=f"{tmpl} page height not A4")
                # Pure white background check in PDF content stream (1 1 1 rg)
                content_stream = page.get_contents().get_data().decode("latin1", errors="ignore")
                self.assertIn("1 1 1 rg", content_stream)
                all_text += "\n" + (page.extract_text() or "")

            # Selectable text assertions
            self.assertIn("Aarav Mehta & Co", all_text)
            self.assertIn("Python Web Development Specialization", all_text)
            self.assertIn("Coursera & University of Michigan", all_text)
            self.assertIn("Smart India Hackathon Finalist", all_text)

    def test_07_single_page_and_hidden_optional_sections_omitted(self):
        minimal_payload = {
            "personal_info": {
                "full_name": "Priya Nair",
                "job_title": "First Year CS Student",
                "email": "priya@example.com",
            },
            "career_objective": "Looking to learn software engineering fundamentals.",
            "education": [
                {
                    "category": "B.E. / B.Tech",
                    "qualification": "B.Tech CSE",
                    "institution": "ABC Institute of Technology",
                    "expected_graduation_year": "2029",
                    "score": "8.8 CGPA",
                }
            ],
            "experience": [
                {"organization": "Hidden Org", "position": "Secret Intern", "description": "Should not appear"}
            ],
            "personal_details": {"nationality": "HiddenNationality"},
            "declaration": {"text": "HiddenDeclarationText", "signature_name": "HiddenSig"},
            "section_visibility": {
                "experience": False,
                "personal_details": False,
                "declaration": False,
            },
        }
        resp = self.client1.post("/api/resume/pdf", json={"template": "classic", "data": minimal_payload})
        self.assertEqual(resp.status_code, 200)
        reader = PdfReader(io.BytesIO(resp.data))
        self.assertEqual(len(reader.pages), 1)
        text = reader.pages[0].extract_text()
        self.assertIn("Priya Nair", text)
        self.assertIn("ABC Institute of Technology", text)
        # Hidden sections & empty sections must not appear
        self.assertNotIn("Hidden Org", text)
        self.assertNotIn("HiddenNationality", text)
        self.assertNotIn("HiddenDeclarationText", text)
        self.assertNotIn("TECHNICAL SKILLS", text)

    def test_08_optional_personal_fields_visibility_and_uploaded_certificate_listing(self):
        payload = {
            "personal_info": {"full_name": "Test Student", "email": "student1@test.edu"},
            "personal_details": {
                "date_of_birth": "2008-02-23",
                "gender": "Female",
                "marital_status": "Single",
                "nationality": "HiddenNationality",
                "current_location": "Bengaluru",
            },
            "personal_detail_visibility": {
                "date_of_birth": True,
                "gender": False,
                "marital_status": True,
                "nationality": False,
                "current_location": True,
            },
            # A file-only certificate entry must still appear by its uploaded filename.
            "certifications": [
                {"file_id": 123, "file_name": "python_completion_certificate.pdf"}
            ],
        }
        resp = self.client1.post("/api/resume/pdf", json={"template": "classic", "data": payload})
        self.assertEqual(resp.status_code, 200)
        text = "\n".join((page.extract_text() or "") for page in PdfReader(io.BytesIO(resp.data)).pages)
        self.assertIn("23/02/2008", text)
        self.assertIn("Single", text)
        self.assertNotIn("Female", text)
        self.assertNotIn("HiddenNationality", text)
        self.assertIn("python completion certificate", text.lower())
        self.assertIn("python_completion_certificate.pdf", text)

    def test_09_profile_photo_is_circularly_masked_for_pdf(self):
        source = _make_image_bytes("JPEG", (240, 320))
        circular_bytes = resume_pdf._make_circular_photo_bytes(source)
        self.assertIsNotNone(circular_bytes)
        with Image.open(io.BytesIO(circular_bytes)) as circular:
            self.assertEqual(circular.mode, "RGBA")
            self.assertEqual(circular.size, (600, 600))
            self.assertEqual(circular.getpixel((0, 0))[3], 0)
            self.assertEqual(circular.getpixel((300, 300))[3], 255)

    # ---------- H. Existing CareerAI Routes Preserved ----------

    def test_10_existing_careerai_routes_still_work(self):
        self.assertEqual(self.anon.get("/").status_code, 200)
        self.assertEqual(self.anon.get("/register").status_code, 200)
        self.assertEqual(self.anon.get("/forgot-password").status_code, 200)
        self.assertEqual(self.client1.get("/dashboard").status_code, 200)
        self.assertEqual(self.client1.get("/resume-analyzer").status_code, 200)
        self.assertEqual(self.client1.get("/mock-interview").status_code, 200)
        self.assertEqual(self.client1.get("/feedback").status_code, 200)
        self.assertEqual(self.client1.get("/feedback-reviews").status_code, 200)

        # Admin route works for admin
        admin_client = app.app.test_client()
        with admin_client.session_transaction() as s:
            s["student_id"] = self.admin["id"]
            s["student_name"] = self.admin["fullname"]
            s["student_email"] = self.admin["email"]
            s["role"] = "admin"
        self.assertEqual(admin_client.get("/admin/students").status_code, 200)


if __name__ == "__main__":
    unittest.main()
