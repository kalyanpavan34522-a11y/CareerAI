from flask import request, jsonify, session
import sqlite3
from encodings.aliases import aliases
import os
import importlib
import json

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

    conn.execute("""
        CREATE TABLE IF NOT EXISTS feedback (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            category TEXT NOT NULL,
            rating INTEGER NOT NULL CHECK(rating BETWEEN 1 AND 5),
            review TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (student_id) REFERENCES students(id)
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS interview_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            category TEXT NOT NULL,
            difficulty TEXT NOT NULL,
            total_questions INTEGER NOT NULL,
            overall_score INTEGER NOT NULL,
            answers_json TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (student_id) REFERENCES students(id)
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
            session["student_email"] = user["email"]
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

        # Validate uploaded file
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

            # Read PDF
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

            # Normalize common technical skill names
            def canonicalize_text(text):

                replacements = {
                    r"\bjs\b": "javascript",
                    r"\bpy\b": "python",
                    r"\bml\b": "machinelearning",
                    r"\bmachine learning\b": "machinelearning",
                    r"\bai\b": "artificialintelligence",
                    r"\bartificial intelligence\b": "artificialintelligence"
                }

                text = text.lower()

                for pattern, replacement in replacements.items():
                    text = re.sub(
                        pattern,
                        replacement,
                        text
                    )

                return text

            # Extract keywords
            def get_keywords(text):

                words = re.findall(
                    r"\b[a-zA-Z][a-zA-Z0-9+#.-]*\b",
                    text
                )

                stop_words = {
                    "the", "and", "for", "with", "you",
                    "your", "are", "our", "this", "that",
                    "from", "will", "have", "has", "who",
                    "what", "all", "can", "job", "work",
                    "years", "year", "ability", "using",
                    "about", "their", "they", "them",
                    "which", "when", "where", "while"
                }

                return {
                    word for word in words
                    if len(word) > 2 and word not in stop_words
                }

            # Prepare keywords
            resume_keywords = get_keywords(
                canonicalize_text(resume_text)
            )

            job_keywords = get_keywords(
                canonicalize_text(job_description)
            )

            # Compare keywords
            matched_keywords = sorted(
                resume_keywords.intersection(job_keywords)
            )

            missing_keywords = sorted(
                job_keywords - resume_keywords
            )

            match_score = round(
                len(matched_keywords) / len(job_keywords) * 100
            ) if job_keywords else 0

            # Resume improvement suggestions
            suggestions = []

            resume_lower = resume_text.lower()

            section_checks = {
                "Education": [
                    "education", "academic", "degree"
                ],
                "Technical Skills": [
                    "skills", "technologies", "programming"
                ],
                "Projects": [
                    "projects", "project"
                ],
                "Experience": [
                    "experience", "internship", "employment"
                ],
                "Professional Summary": [
                    "professional summary",
                    "career objective",
                    "profile summary"
                ]
            }

            for section, keywords in section_checks.items():

                if not any(
                    word in resume_lower
                    for word in keywords
                ):
                    suggestions.append(
                        f"Consider adding a clear {section} section "
                        "if it is relevant to your background."
                    )

            if missing_keywords:
                suggestions.append(
                    "Review the missing job-description keywords. "
                    "Include relevant ones only when they accurately "
                    "describe your skills or experience."
                )

            if len(resume_text.split()) < 100:
                suggestions.append(
                    "Your resume contains limited text. "
                    "Consider adding relevant education, projects, "
                    "skills and achievements."
                )

            # Resume quality checks
            quality_checks = {

                "Email Address": bool(
                    re.search(
                        r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b",
                        resume_text
                    )
                ),

                "Phone Number": bool(
                    re.search(
                        r"\+?\d[\d\s()-]{7,}\d",
                        resume_text
                    )
                ),

                "Education": any(
                    word in resume_lower
                    for word in [
                        "education", "academic",
                        "degree", "college"
                    ]
                ),

                "Technical Skills": any(
                    word in resume_lower
                    for word in [
                        "skills", "technologies",
                        "programming"
                    ]
                ),

                "Projects": "project" in resume_lower,

                "Experience": any(
                    word in resume_lower
                    for word in [
                        "experience", "internship",
                        "employment"
                    ]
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
                    for word in [
                        "achievements", "awards",
                        "certifications"
                    ]
                )
            }

            # Calculate resume quality score
            quality_score = round(
                sum(quality_checks.values())
                / len(quality_checks) * 100
            )

            if not suggestions:
                suggestions.append(
                    "Your resume contains the main sections checked. "
                    "Review formatting and tailor it to each job."
                )

            # Display analysis results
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
            flash(
                "Unable to read this PDF. "
                "Please try another file."
            )

            return redirect(url_for("resume_analyzer"))

    return render_template(
        "resume_analyzer.html",
        student_name=session["student_name"],
        analysis_done=False
    )

@app.route("/feedback", methods=["GET", "POST"])
def feedback():

    if "student_id" not in session:
        flash("Please log in first.")
        return redirect(url_for("home"))

    if request.method == "POST":

        category = request.form.get("category", "").strip()
        rating = request.form.get("rating", "").strip()
        review = request.form.get("review", "").strip()

        allowed_categories = [
            "Resume Builder",
            "Resume Analyzer",
            "Mock Interview",
            "Skill Gap Analyzer",
            "Overall Experience"
        ]

        if category not in allowed_categories:
            flash("Please select a valid category.")
            return redirect(url_for("feedback"))

        if not rating.isdigit() or not 1 <= int(rating) <= 5:
            flash("Please select a valid star rating.")
            return redirect(url_for("feedback"))

        if not review or len(review) > 1000:
            flash("Please enter a review (maximum 1000 characters).")
            return redirect(url_for("feedback"))

        conn = sqlite3.connect(DATABASE)

        conn.execute("""
            INSERT INTO feedback
            (student_id, category, rating, review)
            VALUES (?, ?, ?, ?)
        """, (
            session["student_id"],
            category,
            int(rating),
            review
        ))

        conn.commit()
        conn.close()

        flash("Thank you! Your feedback was submitted successfully.")
        return redirect(url_for("feedback"))

    return render_template("feedback.html")


@app.route("/feedback-reviews")
def feedback_reviews():

    if "student_id" not in session:
        flash("Please log in first.")
        return redirect(url_for("home"))

    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row

    reviews = conn.execute("""
        SELECT
            feedback.category,
            feedback.rating,
            feedback.review,
            feedback.created_at,
            students.fullname
        FROM feedback
        JOIN students
        ON feedback.student_id = students.id
        ORDER BY feedback.created_at DESC
    """).fetchall()

    conn.close()

    total_reviews = len(reviews)

    average_rating = (
        round(sum(row["rating"] for row in reviews) / total_reviews, 1)
        if total_reviews else 0
    )

    return render_template(
        "feedback_reviews.html",
        reviews=reviews,
        total_reviews=total_reviews,
        average_rating=average_rating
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


@app.route("/mock-interview")
def mock_interview():

    if "student_id" not in session:
        flash("Please log in first.")
        return redirect(url_for("home"))

    return render_template(
        "mock_interview.html",
        student_name=session["student_name"]
    )


@app.route("/save-interview", methods=["POST"])
def save_interview():

    if "student_id" not in session:
        return jsonify({
            "success": False,
            "message": "Please log in first."
        }), 401

    data = request.get_json(silent=True) or {}

    category = data.get("category")
    difficulty = data.get("difficulty")
    answers = data.get("answers")
    overall_score = data.get("overall_score")

    if category not in ["HR", "Technical", "Communication"]:
        return jsonify({
            "success": False,
            "message": "Invalid interview category."
        }), 400

    if difficulty not in ["Beginner", "Intermediate", "Advanced"]:
        return jsonify({
            "success": False,
            "message": "Invalid difficulty level."
        }), 400

    if not isinstance(answers, list) or not 1 <= len(answers) <= 10:
        return jsonify({
            "success": False,
            "message": "Invalid interview answers."
        }), 400

    if (
        not isinstance(overall_score, int)
        or isinstance(overall_score, bool)
        or not 0 <= overall_score <= 100
    ):
        return jsonify({
            "success": False,
            "message": "Invalid interview score."
        }), 400

    try:
        conn = sqlite3.connect(DATABASE)

        conn.execute("""
            INSERT INTO interview_history (
                student_id,
                category,
                difficulty,
                total_questions,
                overall_score,
                answers_json
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            session["student_id"],
            category,
            difficulty,
            len(answers),
            overall_score,
            json.dumps(answers)
        ))

        conn.commit()
        conn.close()

        return jsonify({
            "success": True,
            "message": "Interview saved successfully!"
        })

    except sqlite3.Error:
        return jsonify({
            "success": False,
            "message": "Could not save interview."
        }), 500


@app.route("/get-interview-history", methods=["GET"])
def get_interview_history():

    if "student_id" not in session:
        return jsonify({
            "success": False,
            "message": "Please log in first."
        }), 401

    try:
        conn = sqlite3.connect(DATABASE)
        conn.row_factory = sqlite3.Row

        records = conn.execute("""
            SELECT
                id,
                category,
                difficulty,
                total_questions,
                overall_score,
                answers_json,
                created_at
            FROM interview_history
            WHERE student_id = ?
            ORDER BY created_at DESC
        """, (session["student_id"],)).fetchall()

        history = []

        for record in records:
            history.append({
                "id": record["id"],
                "category": record["category"],
                "difficulty": record["difficulty"],
                "total_questions": record["total_questions"],
                "overall_score": record["overall_score"],
                "answers": json.loads(record["answers_json"]),
                "created_at": record["created_at"]
            })

        conn.close()

        return jsonify({
            "success": True,
            "history": history
        })

    except (sqlite3.Error, ValueError, TypeError):
        return jsonify({
            "success": False,
            "message": "Could not load interview history."
        }), 500

@app.route("/get-interview-analytics", methods=["GET"])
def get_interview_analytics():

    if "student_id" not in session:
        return jsonify({
            "success": False,
            "message": "Please log in first."
        }), 401

    conn = None

    try:
        conn = sqlite3.connect(DATABASE)
        conn.row_factory = sqlite3.Row

        records = conn.execute("""
            SELECT category, overall_score, created_at
            FROM interview_history
            WHERE student_id = ?
            ORDER BY created_at ASC
        """, (session["student_id"],)).fetchall()

        total = len(records)

        scores = []
        category_data = {}
        score_history = []

        for record in records:

            score = float(record["overall_score"] or 0)
            category = record["category"]

            scores.append(score)

            if category not in category_data:
                category_data[category] = []

            category_data[category].append(score)

            score_history.append({
                "category": category,
                "date": record["created_at"],
                "score": round(score, 2)
            })

        average_score = (
            round(sum(scores) / total, 2) if total else 0
        )

        best_score = max(scores) if scores else 0

        categories = []

        for category, values in category_data.items():
            categories.append({
                "category": category,
                "average_score": round(
                    sum(values) / len(values), 2
                )
            })

        return jsonify({
            "success": True,
            "summary": {
                "total_interviews": total,
                "average_score": average_score,
                "best_score": round(best_score, 2)
            },
            "categories": categories,
            "score_history": score_history
        })

    except (sqlite3.Error, ValueError, TypeError) as error:
        return jsonify({
            "success": False,
            "message": "Could not load analytics."
        }), 500

    finally:
        if conn:
            conn.close()


# Initialize database when the application starts
create_database()

if __name__ == "__main__":
    app.run(debug=True)