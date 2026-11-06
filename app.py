
import os
import sqlite3
import importlib

from flask import (
    Flask, render_template, request,
    redirect, url_for, flash, session
)

from werkzeug.security import (
    generate_password_hash, check_password_hash
)

app = Flask(__name__)

app.secret_key = os.environ.get(
    "CAREERAI_SECRET_KEY",
    "careerai-development-key-change-before-deployment"
)

DATABASE = "careerai.db"


# Only approved creator emails can receive admin access.
ADMIN_EMAILS = {
    email.strip().lower()
    for email in os.environ.get("CAREERAI_ADMIN_EMAILS", "").split(",")
    if email.strip()
}


def get_role(email):
    if email.lower() in ADMIN_EMAILS:
        return "admin"
    return "student"


# Create database and safely update existing tables.
def create_database():
    conn = sqlite3.connect(DATABASE)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fullname TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'student'
        )
    """)

    # Migration for existing databases.
    columns = [
        row[1] for row in conn.execute(
            "PRAGMA table_info(students)"
        ).fetchall()
    ]

    if "role" not in columns:
        conn.execute("""
            ALTER TABLE students
            ADD COLUMN role TEXT NOT NULL DEFAULT 'student'
        """)

    conn.commit()
    conn.close()


@app.route("/", methods=["GET", "POST"])
def home():
    if request.method == "POST":

        email = request.form.get(
            "email", ""
        ).strip().lower()

        password = request.form.get("password", "")

        conn = sqlite3.connect(DATABASE)
        conn.row_factory = sqlite3.Row

        user = conn.execute(
            "SELECT * FROM students WHERE email = ?",
            (email,)
        ).fetchone()

        if user and check_password_hash(user["password"], password):

            role = get_role(user["email"])

            # Keep database role synchronized with approved creators.
            conn.execute(
                "UPDATE students SET role = ? WHERE id = ?",
                (role, user["id"])
            )
            conn.commit()

            session.clear()
            session["student_id"] = user["id"]
            session["student_name"] = user["fullname"]
            session["role"] = role

            conn.close()

            return redirect(url_for("dashboard"))

        conn.close()

        flash("Invalid email or password. Please try again.")
        return redirect(url_for("home"))

    return render_template("login.html")


@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        fullname = request.form.get(
            "fullname", ""
        ).strip()

        email = request.form.get(
            "email", ""
        ).strip().lower()

        password = request.form.get("password", "")

        confirm_password = request.form.get(
            "confirmPassword", ""
        )

        if not fullname or not email or not password:
            flash("Please fill in all fields.")
            return redirect(url_for("register"))

        if len(password) < 8:
            flash("Password must contain at least 8 characters.")
            return redirect(url_for("register"))

        if password != confirm_password:
            flash("Passwords do not match.")
            return redirect(url_for("register"))

        hashed_password = generate_password_hash(password)

        # Role is decided by the server, never by the registration form.
        role = get_role(email)

        try:
            conn = sqlite3.connect(DATABASE)

            conn.execute("""
                INSERT INTO students
                (fullname, email, password, role)
                VALUES (?, ?, ?, ?)
            """, (fullname, email, hashed_password, role))

            conn.commit()
            conn.close()

            flash("Account created successfully! Please log in.")
            return redirect(url_for("home"))

        except sqlite3.IntegrityError:
            flash("This email is already registered.")

        except sqlite3.Error:
            flash("Database error. Please try again.")

        return redirect(url_for("register"))

    return render_template("register.html")


# Administrator-only protection.
def admin_required():
    return (
        "student_id" in session
        and session.get("role") == "admin"
    )


@app.route("/resume-builder")
def resume_builder():

    if "student_id" not in session:
        flash("Please log in first.")
        return redirect(url_for("home"))

    return render_template(
        "resume_builder.html",
        student_name=session["student_name"]
    )


@app.route("/resume-analyzer", methods=["GET", "POST"])
def resume_analyzer():

    if "student_id" not in session:
        flash("Please log in first.")
        return redirect(url_for("home"))

    if request.method == "POST":

        resume_file = request.files.get("resume")
        job_description = request.form.get(
            "job_description", ""
        ).strip()

        if not resume_file or not resume_file.filename:
            flash("Please upload your resume.")
            return redirect(url_for("resume_analyzer"))

        if not resume_file.filename.lower().endswith(".pdf"):
            flash("Please upload a PDF file.")
            return redirect(url_for("resume_analyzer"))

        if not job_description:
            flash("Please enter a job description.")
            return redirect(url_for("resume_analyzer"))

        try:
            from pypdf import PdfReader
            from io import BytesIO
            import re

            pdf_data = resume_file.read()

            if len(pdf_data) > 5 * 1024 * 1024:
                flash("Please upload a PDF smaller than 5 MB.")
                return redirect(url_for("resume_analyzer"))

            reader = PdfReader(BytesIO(pdf_data))

            if reader.is_encrypted:
                flash("Please upload an unlocked PDF.")
                return redirect(url_for("resume_analyzer"))

            resume_text = " ".join(
                page.extract_text() or ""
                for page in reader.pages
            )

            if not resume_text.strip():
                flash("No readable text found in this PDF.")
                return redirect(url_for("resume_analyzer"))

            def get_keywords(text):
                words = re.findall(
                    r"\b[a-zA-Z][a-zA-Z+#.]*\b",
                    text.lower()
                )

                stop_words = {
                    "the", "and", "for", "with", "you",
                    "your", "are", "our", "this", "that",
                    "from", "will", "have", "has", "who",
                    "what", "all", "can", "job", "work",
                    "years", "year", "ability", "using"
                }

                return {
                    word for word in words
                    if len(word) > 2 and word not in stop_words
                }

            resume_keywords = get_keywords(resume_text)
            job_keywords = get_keywords(job_description)

            matched_keywords = sorted(
                resume_keywords.intersection(job_keywords)
            )

            missing_keywords = sorted(
                job_keywords - resume_keywords
            )

            match_score = round(
                len(matched_keywords) / len(job_keywords) * 100
            ) if job_keywords else 0

            
            # Generate resume improvement suggestions
            suggestions = []

            resume_lower = resume_text.lower()

            # Check important resume sections
            section_checks = {
                "Education": ["education", "academic"],
                "Technical Skills": ["skills", "technologies"],
                "Projects": ["projects", "project"],
                "Experience": ["experience", "internship"],
                "Professional Summary": [
                    "professional summary",
                    "career objective",
                    "profile summary"
                ]
            }

            for section, keywords in section_checks.items():
                if not any(word in resume_lower for word in keywords):
                    suggestions.append(
                        f"Consider adding a clear {section} section "
                        "if it is relevant to your background."
                    )

            # Suggest reviewing missing job keywords
            if missing_keywords:
                suggestions.append(
                    "Review the missing job-description keywords. "
                    "Include relevant ones only when they accurately "
                    "describe your skills or experience."
                )

            # Check resume length
            if len(resume_text.split()) < 100:
                suggestions.append(
                    "Your resume contains limited text. "
                    "Consider adding relevant education, projects, "
                    "skills and achievements."
                )

                
            # Resume Quality Analysis
            import re

            quality_checks = {
                "Email Address": bool(
                    re.search(
                        r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b",
                        resume_text
                    )
                ),

                "Phone Number": bool(
                    re.search(
                        r"(\+?\d[\d\s()-]{8,}\d)",
                        resume_text
                    )
                ),

                "Education": any(
                    word in resume_lower
                    for word in ["education", "academic", "degree", "college"]
                ),

                "Technical Skills": any(
                    word in resume_lower
                    for word in ["skills", "technologies", "programming"]
                ),

                "Projects": "project" in resume_lower,

                "Experience": any(
                    word in resume_lower
                    for word in ["experience", "internship", "employment"]
                ),

                "Professional Summary": any(
                    word in resume_lower
                    for word in [
                        "professional summary",
                        "career objective",
                        "profile summary"
                    ]
                ),

                "Achievements": any(
                    word in resume_lower
                    for word in ["achievements", "awards", "certifications"]
                )
            }

            quality_score = round(
                sum(quality_checks.values())
                / len(quality_checks) * 100
            )


            if not suggestions:
                suggestions.append(
                    "Your resume contains the main sections checked. "
                    "Review formatting and tailor it to each job."
                )


            return render_template(
                "resume_analyzer.html",
                student_name=session["student_name"],
                match_score=match_score,
                matched_keywords=matched_keywords,
                missing_keywords=missing_keywords,
                suggestions=suggestions,
                quality_checks=quality_checks,
                quality_score=quality_score,
                analysis_done=True
            )

        except Exception:
            flash("Unable to read this PDF. Please try another file.")
            return redirect(url_for("resume_analyzer"))

    return render_template(
        "resume_analyzer.html",
        student_name=session["student_name"],
        analysis_done=False
    )


@app.route("/dashboard")
def dashboard():

    if "student_id" not in session:
        flash("Please log in first.")
        return redirect(url_for("home"))

    total_students = 0

    if admin_required():
        conn = sqlite3.connect(DATABASE)

        total_students = conn.execute(
            "SELECT COUNT(*) FROM students"
        ).fetchone()[0]

        conn.close()

    return render_template(
        "dashboard.html",
        student_name=session["student_name"],
        is_admin=admin_required(),
        total_students=total_students
    )

@app.route("/admin/students")
def admin_students():
    if not admin_required():
        flash("You are not authorized to access this page.")
        return redirect(url_for("dashboard"))

    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row

    students = conn.execute(
        "SELECT id, fullname, email, role FROM students ORDER BY id DESC"
    ).fetchall()

    conn.close()

    return render_template(
        "admin_students.html",
        students=students,
        student_name=session["student_name"]
    )

@app.route("/logout")
def logout():
    session.clear()
    flash("You have logged out successfully.")
    return redirect(url_for("home"))


if __name__ == "__main__":
    create_database()
    app.run(debug=True)
