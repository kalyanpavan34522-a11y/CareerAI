import os
import sqlite3
import json
import secrets
import urllib.parse
import smtplib

from email.message import EmailMessage
try:
    from dotenv import load_dotenv
    # Load .env from the same folder as app.py
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    load_dotenv(os.path.join(BASE_DIR, ".env"))
except ImportError:
    pass
from itsdangerous import (
    URLSafeTimedSerializer,
    SignatureExpired,
    BadSignature
)

from flask import (
    Flask, request, jsonify, session,
    render_template, redirect, url_for, flash
)

import db
import ai_service

try:
    from authlib.integrations.flask_client import OAuth
    from authlib.common.errors import AuthlibBaseError
    AUTHLIB_AVAILABLE = True
except ImportError:
    AUTHLIB_AVAILABLE = False

    class AuthlibBaseError(Exception):
        """Fallback used when Authlib is not installed."""

    class OAuth:
        """Graceful fallback for environments without Authlib."""

        def __init__(self, app=None):
            self.app = app
            self.google = None

        def register(self, *args, **kwargs):
            return None

from werkzeug.middleware.proxy_fix import ProxyFix

from werkzeug.security import (
    generate_password_hash, check_password_hash
)

app = Flask(__name__)

# Apply ProxyFix for correct scheme/host resolution behind reverse proxies (e.g. Render)
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)

app.secret_key = os.environ.get(
    "CAREERAI_SECRET_KEY",
    "careerai-development-key-change-before-deployment"
)

# For local development with Authlib over HTTP
if os.environ.get("RENDER") is None:
    os.environ.setdefault("AUTHLIB_INSECURE_TRANSPORT", "1")

DATABASE = "careerai.db"

# Password Reset Configuration
RESET_TOKEN_MAX_AGE = 900  # 15 minutes

def generate_reset_token(email):
    serializer = URLSafeTimedSerializer(app.secret_key)
    return serializer.dumps(email, salt="password-reset-salt")


def verify_reset_token(token):
    serializer = URLSafeTimedSerializer(app.secret_key)
    try:
        email = serializer.loads(
            token,
            salt="password-reset-salt",
            max_age=RESET_TOKEN_MAX_AGE
        )
        return email
    except (SignatureExpired, BadSignature):
        return None


def send_reset_email(email, reset_link):
    smtp_server = os.environ.get("MAIL_SERVER")
    smtp_port = int(os.environ.get("MAIL_PORT", "587"))
    smtp_email = os.environ.get("MAIL_USERNAME")
    smtp_password = os.environ.get("MAIL_PASSWORD")
    sender_email = os.environ.get("MAIL_DEFAULT_SENDER") or smtp_email

    if not all([smtp_server, smtp_email, smtp_password, sender_email]):
        raise RuntimeError("Email service is not configured.")

    message = EmailMessage()
    message["Subject"] = "CareerAI Password Reset"
    message["From"] = sender_email
    message["To"] = email

    message.set_content(f"""
Hello!

We received a request to reset your CareerAI password.

Use this link to create a new password:

{reset_link}

This link expires in 15 minutes.

If you did not request this, you can ignore this email.

CareerAI Team
""")

    with smtplib.SMTP(smtp_server, smtp_port) as server:
        server.starttls()
        server.login(smtp_email, smtp_password)
        server.send_message(message)


# Only approved creator emails can receive admin access.
ADMIN_EMAILS = {
    email.strip().lower()
    for email in os.environ.get("CAREERAI_ADMIN_EMAILS", "").split(",")
    if email.strip()
}


def get_role(email):
    if not email:
        return "student"
    normalized = email.strip().lower()
    env_admins = {
        e.strip().lower()
        for e in os.environ.get("CAREERAI_ADMIN_EMAILS", "").split(",")
        if e.strip()
    }
    if normalized in ADMIN_EMAILS or normalized in env_admins:
        return "admin"
    return "student"


def create_database():
    db.init_db()


# ----------------- Authentication Routes -----------------

@app.route("/", methods=["GET", "POST"])
def home():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        user = db.get_user_by_email(email)

        if user and check_password_hash(user["password"], password):
            role = get_role(user["email"])
            db.update_user_role(user["id"], role)

            session.clear()
            session["student_id"] = user["id"]
            session["student_name"] = user["fullname"]
            session["student_email"] = user["email"]
            session["role"] = role
            if user.get("profile_picture"):
                session["profile_picture"] = user["profile_picture"]

            return redirect(url_for("dashboard"))

        flash("Invalid email or password. Please try again.")
        return redirect(url_for("home"))

    return render_template("login.html")


# ----------------- Google Sign-In (Authlib OAuth 2.0 / OpenID Connect) -----------------

GOOGLE_CONF_URL = "https://accounts.google.com/.well-known/openid-configuration"

oauth = OAuth(app)
oauth.register(
    name="google",
    client_id=os.environ.get("GOOGLE_CLIENT_ID", "").strip() or None,
    client_secret=os.environ.get("GOOGLE_CLIENT_SECRET", "").strip() or None,
    server_metadata_url=GOOGLE_CONF_URL,
    client_kwargs={
        "scope": "openid email profile"
    }
)


def get_google_oauth_client():
    client_id = os.environ.get("GOOGLE_CLIENT_ID", "").strip()
    client_secret = os.environ.get("GOOGLE_CLIENT_SECRET", "").strip()
    if not client_id or not client_secret:
        return None
    client = oauth.google
    client.client_id = client_id
    client.client_secret = client_secret
    return client


@app.route("/google-login")
@app.route("/login/google")
def google_login():
    client = get_google_oauth_client()
    if not client:
        flash("Google Sign-In is not configured. Please set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET in the environment.")
        return redirect(url_for("home"))

    redirect_uri = url_for("google_callback", _external=True)
    if request.headers.get("X-Forwarded-Proto") == "https" or request.is_secure:
        if redirect_uri.startswith("http://"):
            redirect_uri = "https://" + redirect_uri[len("http://"):]

    return client.authorize_redirect(redirect_uri, prompt="select_account")


@app.route("/google-callback")
@app.route("/login/google/callback")
def google_callback():
    error = request.args.get("error")
    if error:
        if error == "access_denied":
            flash("Google sign-in was cancelled.")
        else:
            flash(f"Google sign-in failed: {error}")
        return redirect(url_for("home"))

    client = get_google_oauth_client()
    if not client:
        flash("Google Sign-In is not configured.")
        return redirect(url_for("home"))

    try:
        token = client.authorize_access_token()
    except AuthlibBaseError as e:
        app.logger.warning("Authlib error during Google callback: %s", getattr(e, "description", str(e)))
        flash("Authentication failed or session expired. Please try again.")
        return redirect(url_for("home"))
    except Exception as e:
        app.logger.error("OAuth token exchange error: %s", type(e).__name__)
        flash("Could not exchange authentication token with Google. Please try again.")
        return redirect(url_for("home"))

    if not token:
        flash("No authentication token received from Google.")
        return redirect(url_for("home"))

    user_info = token.get("userinfo")
    if not user_info and "id_token" in token:
        try:
            user_info = client.parse_id_token(token)
        except Exception as e:
            app.logger.warning("Failed to parse Google ID token: %s", type(e).__name__)

    if not user_info:
        try:
            user_info = client.userinfo(token=token)
        except Exception as e:
            app.logger.warning("Failed to fetch userinfo from Google: %s", type(e).__name__)

    if not user_info:
        flash("Failed to retrieve user information from Google.")
        return redirect(url_for("home"))

    google_sub = user_info.get("sub")
    email = (user_info.get("email") or "").strip().lower()
    email_verified = user_info.get("email_verified")
    name = (user_info.get("name") or "").strip() or email.split("@")[0]
    picture = user_info.get("picture")

    if not google_sub or not email:
        flash("Google account did not provide required account identification.")
        return redirect(url_for("home"))

    if not email_verified:
        flash("Your Google email address is not verified. Please verify your email with Google.")
        return redirect(url_for("home"))

    try:
        # 1. Check whether user already exists with this google_sub
        user = db.get_user_by_google_sub(google_sub)

        if user:
            role = get_role(user["email"])
            db.update_user_role(user["id"], role)
            if picture and picture != user.get("profile_picture"):
                db.update_user_profile_picture(user["id"], picture)
            user = db.get_user_by_google_sub(google_sub)
        else:
            # 2. Check if an account already exists with the same verified email
            existing_user = db.get_user_by_email(email)
            if existing_user:
                if existing_user.get("google_sub") and existing_user["google_sub"] != google_sub:
                    flash("This email address is already associated with another Google account.")
                    return redirect(url_for("home"))

                success, err = db.link_google_account(
                    existing_user["id"],
                    google_sub,
                    picture,
                    name if not existing_user.get("fullname") else None
                )
                if not success:
                    app.logger.error("Database error linking Google account: %s", err)
                    flash("Failed to link Google account to existing user.")
                    return redirect(url_for("home"))

                role = get_role(email)
                db.update_user_role(existing_user["id"], role)
                user = db.get_user_by_email(email)
            else:
                # 3. Create new user with Google account info
                role = get_role(email)
                unusable_password = generate_password_hash(secrets.token_urlsafe(32))
                success, err = db.create_google_user(
                    name, email, unusable_password, role, google_sub, picture
                )
                if not success:
                    app.logger.error("Database error creating Google user: %s", err)
                    flash(err or "Failed to create account with Google.")
                    return redirect(url_for("home"))
                user = db.get_user_by_google_sub(google_sub)

        if not user:
            flash("Unable to complete sign-in. Please try again.")
            return redirect(url_for("home"))

        session.clear()
        session["student_id"] = user["id"]
        session["student_name"] = user["fullname"]
        session["student_email"] = user["email"]
        session["role"] = user["role"]
        if user.get("profile_picture"):
            session["profile_picture"] = user["profile_picture"]

        flash(f"Welcome back, {user['fullname']}!")
        return redirect(url_for("dashboard"))

    except Exception as e:
        app.logger.error("Database error during Google sign-in: %s", type(e).__name__)
        flash("A database error occurred during sign in. Please try again.")
        return redirect(url_for("home"))


@app.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        user = db.get_user_id_by_email(email)

        if user:
            try:
                token = generate_reset_token(email)
                reset_link = url_for("reset_password", token=token, _external=True)
                send_reset_email(email, reset_link)
            except Exception:
                app.logger.exception("Password reset email could not be sent.")

        flash("If an account exists with that email, a password reset link will be sent.")
        return redirect(url_for("forgot_password"))

    return render_template("forgot_password.html")


@app.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token):
    email = verify_reset_token(token)

    if not email:
        flash("This password reset link is invalid or expired.")
        return redirect(url_for("forgot_password"))

    if request.method == "POST":
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if len(password) < 8:
            flash("Password must contain at least 8 characters.")
            return render_template("reset_password.html", token=token)

        if password != confirm_password:
            flash("Passwords do not match.")
            return render_template("reset_password.html", token=token)

        db.update_user_password(email, generate_password_hash(password))

        flash("Password updated successfully. Please log in.")
        return redirect(url_for("home"))

    return render_template("reset_password.html", token=token)


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        fullname = request.form.get("fullname", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirmPassword", "")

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
        role = get_role(email)

        success, error_msg = db.create_user(fullname, email, hashed_password, role)
        if not success:
            flash(error_msg or "Could not create account.")
            return redirect(url_for("register"))

        flash("Account created successfully! Please log in.")
        return redirect(url_for("home"))

    return render_template("register.html")


def admin_required():
    return "student_id" in session and session.get("role") == "admin"


@app.route("/resume-builder")
def resume_builder():
    if "student_id" not in session:
        flash("Please log in first.")
        return redirect(url_for("home"))

    return render_template("resume_builder.html", student_name=session["student_name"])


@app.route("/resume-analyzer", methods=["GET", "POST"])
def resume_analyzer():
    if "student_id" not in session:
        flash("Please log in first.")
        return redirect(url_for("home"))

    if request.method == "POST":
        resume_file = request.files.get("resume")
        job_description = request.form.get("job_description", "").strip()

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

            resume_text = " ".join(page.extract_text() or "" for page in reader.pages)

            if not resume_text.strip():
                flash("No readable text found in this PDF.")
                return redirect(url_for("resume_analyzer"))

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
                    text = re.sub(pattern, replacement, text)
                return text

            def get_keywords(text):
                words = re.findall(r"\b[a-zA-Z][a-zA-Z0-9+#.-]*\b", text)
                stop_words = {
                    "the", "and", "for", "with", "you",
                    "your", "are", "our", "this", "that",
                    "from", "will", "have", "has", "who",
                    "what", "all", "can", "job", "work",
                    "years", "year", "ability", "using",
                    "about", "their", "they", "them",
                    "which", "when", "where", "while"
                }
                return {word for word in words if len(word) > 2 and word not in stop_words}

            resume_keywords = get_keywords(canonicalize_text(resume_text))
            job_keywords = get_keywords(canonicalize_text(job_description))

            matched_keywords = sorted(resume_keywords.intersection(job_keywords))
            missing_keywords = sorted(job_keywords - resume_keywords)

            match_score = round(len(matched_keywords) / len(job_keywords) * 100) if job_keywords else 0

            suggestions = []
            resume_lower = resume_text.lower()

            section_checks = {
                "Education": ["education", "academic", "degree"],
                "Technical Skills": ["skills", "technologies", "programming"],
                "Projects": ["projects", "project"],
                "Experience": ["experience", "internship", "employment"],
                "Professional Summary": ["professional summary", "career objective", "profile summary"]
            }

            for section, keywords in section_checks.items():
                if not any(word in resume_lower for word in keywords):
                    suggestions.append(f"Consider adding a clear {section} section if it is relevant to your background.")

            if missing_keywords:
                suggestions.append("Review the missing job-description keywords. Include relevant ones only when they accurately describe your skills or experience.")

            if len(resume_text.split()) < 100:
                suggestions.append("Your resume contains limited text. Consider adding relevant education, projects, skills and achievements.")

            quality_checks = {
                "Email Address": bool(re.search(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b", resume_text)),
                "Phone Number": bool(re.search(r"\+?\d[\d\s()-]{7,}\d", resume_text)),
                "Education": any(word in resume_lower for word in ["education", "academic", "degree", "college"]),
                "Technical Skills": any(word in resume_lower for word in ["skills", "technologies", "programming"]),
                "Projects": "project" in resume_lower,
                "Experience": any(word in resume_lower for word in ["experience", "internship", "employment"]),
                "Professional Summary": any(word in resume_lower for word in ["professional summary", "career objective", "profile summary"]),
                "Achievements": any(word in resume_lower for word in ["achievements", "awards", "certifications"])
            }

            quality_score = round(sum(quality_checks.values()) / len(quality_checks) * 100)

            if not suggestions:
                suggestions.append("Your resume contains the main sections checked. Review formatting and tailor it to each job.")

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

    return render_template("resume_analyzer.html", student_name=session["student_name"], analysis_done=False)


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

        db.create_feedback(session["student_id"], category, int(rating), review)

        flash("Thank you! Your feedback was submitted successfully.")
        return redirect(url_for("feedback"))

    return render_template("feedback.html")


@app.route("/feedback-reviews")
def feedback_reviews():
    if "student_id" not in session:
        flash("Please log in first.")
        return redirect(url_for("home"))

    reviews = db.get_all_feedback()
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

    user = None
    if session.get("student_email"):
        user = db.get_user_by_email(session["student_email"])
    elif session.get("student_id"):
        user = db.get_user_by_id(session["student_id"])

    if user and user.get("profile_picture") and not session.get("profile_picture"):
        session["profile_picture"] = user["profile_picture"]

    total_students = db.get_student_count() if admin_required() else 0

    return render_template(
        "dashboard.html",
        student_name=session.get("student_name", "Student"),
        is_admin=admin_required(),
        total_students=total_students,
        user=user
    )


@app.route("/admin/students")
def admin_students():
    if not admin_required():
        flash("You are not authorized to access this page.")
        return redirect(url_for("dashboard"))

    students = db.get_all_students()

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

    return render_template("mock_interview.html", student_name=session["student_name"])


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
        return jsonify({"success": False, "message": "Invalid interview category."}), 400

    if difficulty not in ["Beginner", "Intermediate", "Advanced"]:
        return jsonify({"success": False, "message": "Invalid difficulty level."}), 400

    if not isinstance(answers, list) or not 1 <= len(answers) <= 10:
        return jsonify({"success": False, "message": "Invalid interview answers."}), 400

    if (
        not isinstance(overall_score, int)
        or isinstance(overall_score, bool)
        or not 0 <= overall_score <= 100
    ):
        return jsonify({"success": False, "message": "Invalid interview score."}), 400

    try:
        db.save_interview(
            session["student_id"],
            category,
            difficulty,
            len(answers),
            overall_score,
            answers
        )
        return jsonify({"success": True, "message": "Interview saved successfully!"})
    except Exception:
        return jsonify({"success": False, "message": "Could not save interview."}), 500


@app.route("/get-interview-history", methods=["GET"])
def get_interview_history():
    if "student_id" not in session:
        return jsonify({"success": False, "message": "Please log in first."}), 401

    try:
        history = db.get_interview_history(session["student_id"])
        return jsonify({"success": True, "history": history})
    except Exception:
        return jsonify({"success": False, "message": "Could not load interview history."}), 500


@app.route("/get-interview-analytics", methods=["GET"])
def get_interview_analytics():
    if "student_id" not in session:
        return jsonify({"success": False, "message": "Please log in first."}), 401

    try:
        records = db.get_interview_analytics(session["student_id"])
        total = len(records)
        scores = []
        category_data = {}
        score_history = []

        for record in records:
            score = float(record.get("overall_score") or 0)
            category = record.get("category")
            scores.append(score)

            if category not in category_data:
                category_data[category] = []
            category_data[category].append(score)

            score_history.append({
                "category": category,
                "date": record.get("created_at"),
                "score": round(score, 2)
            })

        average_score = round(sum(scores) / total, 2) if total else 0
        best_score = max(scores) if scores else 0

        categories = []
        for category, values in category_data.items():
            categories.append({
                "category": category,
                "average_score": round(sum(values) / len(values), 2)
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
    except Exception:
        return jsonify({"success": False, "message": "Could not load analytics."}), 500


# ----------------- ChatGPT AI Endpoints -----------------

@app.route("/api/chat", methods=["POST"])
def chat():
    if "student_id" not in session:
        return jsonify({"success": False, "message": "Please log in first."}), 401

    data = request.get_json(silent=True) or {}
    message = data.get("message", "").strip()
    history = data.get("history", [])

    if not message:
        return jsonify({"success": False, "message": "Message cannot be empty."}), 400

    reply = ai_service.ask_career_assistant(message, history)

    return jsonify({
        "success": True,
        "reply": reply,
        "is_live_chatgpt": ai_service.is_chatgpt_enabled()
    })


@app.route("/api/generate-questions", methods=["POST"])
def generate_questions():
    if "student_id" not in session:
        return jsonify({"success": False, "message": "Please log in first."}), 401

    data = request.get_json(silent=True) or {}
    category = data.get("category", "Technical")
    difficulty = data.get("difficulty", "Beginner")
    count = int(data.get("count", 5))

    questions = ai_service.generate_interview_questions(category, difficulty, count)

    return jsonify({
        "success": True,
        "questions": questions,
        "is_live_chatgpt": ai_service.is_chatgpt_enabled()
    })


@app.route("/api/evaluate-answer", methods=["POST"])
def evaluate_answer():
    if "student_id" not in session:
        return jsonify({"success": False, "message": "Please log in first."}), 401

    data = request.get_json(silent=True) or {}
    question = data.get("question", "")
    answer = data.get("answer", "")
    category = data.get("category", "Technical")
    difficulty = data.get("difficulty", "Beginner")

    result = ai_service.evaluate_interview_answer(question, answer, category, difficulty)

    return jsonify({
        "success": True,
        "evaluation": result,
        "is_live_chatgpt": ai_service.is_chatgpt_enabled()
    })


# Initialize database when the application starts
create_database()

if __name__ == "__main__":
    app.run(debug=True)
