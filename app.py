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

import math
import re
from io import BytesIO
from flask import (
    Flask, request, jsonify, session,
    render_template, redirect, url_for, flash, Response
)

import db
import ai_service
import storage_service
import resume_pdf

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

# Cap multipart request body to 16 MB and harden session cookies
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
if os.environ.get("RENDER"):
    app.config["SESSION_COOKIE_SECURE"] = True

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

        if user and user.get("password") and check_password_hash(user["password"], password):
            role = get_role(user["email"])
            db.update_user_role(user["id"], role)
            db.update_user_last_login(user["id"])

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
            db.update_user_last_login(user["id"])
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
                db.update_user_last_login(existing_user["id"])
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


def _serialize_file_record(file_rec):
    if not file_rec:
        return None
    fid = file_rec["id"]
    return {
        "id": fid,
        "file_kind": file_rec.get("file_kind"),
        "original_name": file_rec.get("original_name"),
        "mime_type": file_rec.get("mime_type"),
        "file_size": file_rec.get("file_size"),
        "storage_backend": file_rec.get("storage_backend"),
        "preview_url": url_for("serve_resume_file", file_id=fid),
        "download_url": url_for("serve_resume_file", file_id=fid, download=1),
        "created_at": file_rec.get("created_at"),
    }


def _enrich_resume_payload(resume, student_id):
    if not resume:
        return None
    photo_file_id = resume.get("photo_file_id")
    photo_url = None
    if photo_file_id:
        photo_rec = db.get_resume_file_by_id(photo_file_id, student_id)
        if photo_rec:
            photo_url = url_for("serve_resume_file", file_id=photo_rec["id"])
        else:
            photo_file_id = None

    data = resume.get("data") or {}
    certs = data.get("certifications")
    if isinstance(certs, list):
        for cert in certs:
            if isinstance(cert, dict) and cert.get("file_id"):
                f_rec = db.get_resume_file_by_id(cert["file_id"], student_id)
                if f_rec:
                    cert["file_name"] = f_rec.get("original_name")
                    cert["file_mime"] = f_rec.get("mime_type")
                    cert["file_size"] = f_rec.get("file_size")
                    cert["preview_url"] = url_for("serve_resume_file", file_id=f_rec["id"])
                    cert["download_url"] = url_for("serve_resume_file", file_id=f_rec["id"], download=1)
                else:
                    cert["file_id"] = None
                    cert["preview_url"] = None
                    cert["download_url"] = None

    return {
        "id": resume["id"],
        "title": resume.get("title") or "My Resume",
        "template": resume.get("template") or "classic",
        "is_draft": bool(resume.get("is_draft")),
        "photo_file_id": photo_file_id,
        "photo_url": photo_url,
        "data": data,
        "created_at": resume.get("created_at"),
        "updated_at": resume.get("updated_at"),
    }


def _sanitize_resume_data(raw_data, student_id):
    if not isinstance(raw_data, dict):
        return {}
    # Verify any referenced certificate file_ids actually belong to this student
    certs = raw_data.get("certifications")
    if isinstance(certs, list):
        cleaned_certs = []
        for cert in certs:
            if not isinstance(cert, dict):
                continue
            item = dict(cert)
            fid = item.get("file_id")
            if fid:
                try:
                    fid_int = int(fid)
                    rec = db.get_resume_file_by_id(fid_int, student_id)
                    if rec and rec.get("file_kind") == "certificate":
                        item["file_id"] = fid_int
                        item["file_name"] = rec.get("original_name")
                        item["file_mime"] = rec.get("mime_type")
                        item["file_size"] = rec.get("file_size")
                    else:
                        item["file_id"] = None
                except (TypeError, ValueError):
                    item["file_id"] = None
            cleaned_certs.append(item)
        raw_data["certifications"] = cleaned_certs
    return raw_data


def _safe_pdf_filename(resume_data, resume_title="CareerAI_Resume"):
    pi = (resume_data or {}).get("personal_info") or {}
    base = (pi.get("full_name") or resume_title or "CareerAI_Resume").strip()
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "_", base).strip("_")
    if not cleaned:
        cleaned = "CareerAI_Resume"
    return f"{cleaned[:60]}_Resume.pdf"


def _get_certificate_attachments_for_student(resume_data, student_id):
    """Resolve certificate file IDs to bytes after enforcing student ownership."""
    attachments = []
    seen_file_ids = set()
    certifications = (resume_data or {}).get("certifications") or []
    if not isinstance(certifications, list):
        return attachments

    for cert in certifications:
        if not isinstance(cert, dict) or not cert.get("file_id"):
            continue
        try:
            file_id = int(cert.get("file_id"))
        except (TypeError, ValueError):
            continue
        if file_id in seen_file_ids:
            continue
        seen_file_ids.add(file_id)

        # The student-scoped query is the authorization boundary. Never trust
        # a file ID or storage path supplied by the browser.
        file_record = db.get_resume_file_by_id(file_id, student_id)
        if not file_record or file_record.get("file_kind") != "certificate":
            continue

        raw_bytes = storage_service.read_file_bytes(file_record)
        if not raw_bytes:
            raise storage_service.StorageServiceError(
                f"The uploaded certificate '{file_record.get('original_name') or 'document'}' could not be found in storage. Please upload it again."
            )

        attachments.append(
            {
                "filename": file_record.get("original_name") or cert.get("file_name") or "certificate",
                "mime_type": file_record.get("mime_type") or cert.get("file_mime") or "",
                "bytes": raw_bytes,
            }
        )
    return attachments


def _generate_resume_pdf_for_student(resume_data, student_id, template="classic", photo_bytes=None):
    """Generate the resume and append its authorized uploaded certificate files."""
    pdf_bytes = resume_pdf.generate_resume_pdf(
        resume_data,
        template=template,
        photo_bytes=photo_bytes,
    )
    attachments = _get_certificate_attachments_for_student(resume_data, student_id)
    return resume_pdf.append_certificate_documents(pdf_bytes, attachments)


@app.route("/resume-builder")
def resume_builder():
    if "student_id" not in session:
        flash("Please log in first.")
        return redirect(url_for("home"))

    student_id = session["student_id"]
    resumes = [
        _enrich_resume_payload(r, student_id)
        for r in db.get_resumes_by_student(student_id)
    ]

    return render_template(
        "resume_builder.html",
        student_name=session.get("student_name", "Student"),
        student_email=session.get("student_email", ""),
        initial_resumes=resumes,
        storage_backend="supabase" if storage_service.is_supabase_storage_configured() else "local",
    )


@app.route("/api/resumes", methods=["GET"])
def api_list_resumes():
    if "student_id" not in session:
        return jsonify({"success": False, "message": "Please log in first."}), 401
    student_id = session["student_id"]
    resumes = [_enrich_resume_payload(r, student_id) for r in db.get_resumes_by_student(student_id)]
    return jsonify({"success": True, "resumes": resumes})


@app.route("/api/resumes", methods=["POST"])
def api_create_resume():
    if "student_id" not in session:
        return jsonify({"success": False, "message": "Please log in first."}), 401
    student_id = session["student_id"]
    payload = request.get_json(silent=True) or {}

    title = str(payload.get("title") or "My Resume").strip()[:120] or "My Resume"
    template = str(payload.get("template") or "classic").strip().lower()
    if template not in resume_pdf.VALID_TEMPLATES:
        template = "classic"
    is_draft = bool(payload.get("is_draft", True))
    data = _sanitize_resume_data(payload.get("data") or {}, student_id)

    photo_file_id = payload.get("photo_file_id")
    if photo_file_id is not None:
        try:
            photo_file_id = int(photo_file_id)
            rec = db.get_resume_file_by_id(photo_file_id, student_id)
            if not rec or rec.get("file_kind") != "photo":
                photo_file_id = None
        except (TypeError, ValueError):
            photo_file_id = None

    created = db.create_resume(
        student_id=student_id,
        title=title,
        template=template,
        is_draft=is_draft,
        data=data,
        photo_file_id=photo_file_id,
    )
    if not created:
        return jsonify({"success": False, "message": "Could not create resume."}), 500

    # Link any uploaded files to this resume
    if photo_file_id:
        db.attach_file_to_resume(photo_file_id, created["id"], student_id)
    for cert in (data.get("certifications") or []):
        if isinstance(cert, dict) and cert.get("file_id"):
            db.attach_file_to_resume(cert["file_id"], created["id"], student_id)

    return jsonify({"success": True, "resume": _enrich_resume_payload(created, student_id)}), 201


@app.route("/api/resumes/<int:resume_id>", methods=["GET"])
def api_get_resume(resume_id):
    if "student_id" not in session:
        return jsonify({"success": False, "message": "Please log in first."}), 401
    student_id = session["student_id"]
    resume = db.get_resume_by_id(resume_id, student_id)
    if not resume:
        return jsonify({"success": False, "message": "Resume not found."}), 404
    return jsonify({"success": True, "resume": _enrich_resume_payload(resume, student_id)})


@app.route("/api/resumes/<int:resume_id>", methods=["PUT"])
def api_update_resume(resume_id):
    if "student_id" not in session:
        return jsonify({"success": False, "message": "Please log in first."}), 401
    student_id = session["student_id"]
    existing = db.get_resume_by_id(resume_id, student_id)
    if not existing:
        return jsonify({"success": False, "message": "Resume not found."}), 404

    payload = request.get_json(silent=True) or {}
    kwargs = {}
    if "title" in payload:
        kwargs["title"] = str(payload.get("title") or "My Resume").strip()[:120] or "My Resume"
    if "template" in payload:
        tmpl = str(payload.get("template") or "classic").strip().lower()
        kwargs["template"] = tmpl if tmpl in resume_pdf.VALID_TEMPLATES else "classic"
    if "is_draft" in payload:
        kwargs["is_draft"] = bool(payload.get("is_draft"))
    if "data" in payload:
        kwargs["data"] = _sanitize_resume_data(payload.get("data") or {}, student_id)
    if "photo_file_id" in payload:
        pid = payload.get("photo_file_id")
        if pid is None:
            kwargs["photo_file_id"] = None
        else:
            try:
                pid_int = int(pid)
                rec = db.get_resume_file_by_id(pid_int, student_id)
                if rec and rec.get("file_kind") == "photo":
                    kwargs["photo_file_id"] = pid_int
            except (TypeError, ValueError):
                pass

    updated = db.update_resume(resume_id, student_id, **kwargs)
    if not updated:
        return jsonify({"success": False, "message": "Could not update resume."}), 500

    # Attach any newly added file IDs to this resume
    if updated.get("photo_file_id"):
        db.attach_file_to_resume(updated["photo_file_id"], resume_id, student_id)
    for cert in ((updated.get("data") or {}).get("certifications") or []):
        if isinstance(cert, dict) and cert.get("file_id"):
            db.attach_file_to_resume(cert["file_id"], resume_id, student_id)

    return jsonify({"success": True, "resume": _enrich_resume_payload(updated, student_id)})


@app.route("/api/resumes/<int:resume_id>", methods=["DELETE"])
def api_delete_resume(resume_id):
    if "student_id" not in session:
        return jsonify({"success": False, "message": "Please log in first."}), 401
    student_id = session["student_id"]
    existing = db.get_resume_by_id(resume_id, student_id)
    if not existing:
        return jsonify({"success": False, "message": "Resume not found."}), 404

    files = db.get_resume_files_by_resume(resume_id, student_id)
    deleted = db.delete_resume(resume_id, student_id)
    if not deleted:
        return jsonify({"success": False, "message": "Could not delete resume."}), 500
    for f_rec in files:
        storage_service.delete_file_completely(f_rec["id"], student_id)
    return jsonify({"success": True, "message": "Resume deleted."})


@app.route("/api/resume/photo", methods=["POST"])
def api_upload_resume_photo():
    if "student_id" not in session:
        return jsonify({"success": False, "message": "Please log in first."}), 401
    student_id = session["student_id"]
    file_obj = request.files.get("photo")
    resume_id_raw = request.form.get("resume_id")
    resume_id = None
    existing_resume = None
    if resume_id_raw:
        try:
            resume_id = int(resume_id_raw)
            existing_resume = db.get_resume_by_id(resume_id, student_id)
            if not existing_resume:
                return jsonify({"success": False, "message": "Resume not found."}), 404
        except (TypeError, ValueError):
            resume_id = None

    try:
        record = storage_service.store_file(student_id, resume_id, "photo", file_obj)
    except storage_service.FileValidationError as exc:
        return jsonify({"success": False, "message": str(exc)}), 400
    except storage_service.StorageServiceError as exc:
        return jsonify({"success": False, "message": str(exc)}), 500

    # Only update resume & remove old photo after new upload succeeds
    if existing_resume:
        old_photo_id = existing_resume.get("photo_file_id")
        db.update_resume(resume_id, student_id, photo_file_id=record["id"])
        if old_photo_id and old_photo_id != record["id"]:
            storage_service.delete_file_completely(old_photo_id, student_id)

    return jsonify({"success": True, "file": _serialize_file_record(record)}), 201


@app.route("/api/resume/certificates", methods=["POST"])
def api_upload_resume_certificate():
    if "student_id" not in session:
        return jsonify({"success": False, "message": "Please log in first."}), 401
    student_id = session["student_id"]
    file_obj = request.files.get("certificate")
    resume_id_raw = request.form.get("resume_id")
    replace_file_id_raw = request.form.get("replace_file_id")

    resume_id = None
    if resume_id_raw:
        try:
            resume_id = int(resume_id_raw)
            if not db.get_resume_by_id(resume_id, student_id):
                return jsonify({"success": False, "message": "Resume not found."}), 404
        except (TypeError, ValueError):
            resume_id = None

    try:
        record = storage_service.store_file(student_id, resume_id, "certificate", file_obj)
    except storage_service.FileValidationError as exc:
        return jsonify({"success": False, "message": str(exc)}), 400
    except storage_service.StorageServiceError as exc:
        return jsonify({"success": False, "message": str(exc)}), 500

    if replace_file_id_raw:
        try:
            old_fid = int(replace_file_id_raw)
            if old_fid != record["id"]:
                storage_service.delete_file_completely(old_fid, student_id)
        except (TypeError, ValueError):
            pass

    return jsonify({"success": True, "file": _serialize_file_record(record)}), 201


@app.route("/api/resume/files/<int:file_id>", methods=["GET"])
def serve_resume_file(file_id):
    if "student_id" not in session:
        return jsonify({"success": False, "message": "Please log in first."}), 401
    student_id = session["student_id"]
    file_rec = db.get_resume_file_by_id(file_id, student_id)
    if not file_rec:
        return jsonify({"success": False, "message": "File not found or access denied."}), 404

    try:
        raw_bytes = storage_service.read_file_bytes(file_rec)
    except storage_service.StorageServiceError as exc:
        return jsonify({"success": False, "message": str(exc)}), 500

    if raw_bytes is None:
        return jsonify({"success": False, "message": "Stored file is missing."}), 404

    as_download = request.args.get("download") in ("1", "true", "yes")
    disp = "attachment" if as_download else "inline"
    filename = storage_service.sanitize_display_filename(file_rec.get("original_name"), "document")
    resp = Response(raw_bytes, mimetype=file_rec.get("mime_type") or "application/octet-stream")
    resp.headers["Content-Disposition"] = f'{disp}; filename="{filename}"'
    resp.headers["Cache-Control"] = "private, no-store"
    resp.headers["X-Content-Type-Options"] = "nosniff"
    return resp


@app.route("/api/resume/files/<int:file_id>", methods=["DELETE"])
def api_delete_resume_file(file_id):
    if "student_id" not in session:
        return jsonify({"success": False, "message": "Please log in first."}), 401
    student_id = session["student_id"]
    file_rec = db.get_resume_file_by_id(file_id, student_id)
    if not file_rec:
        return jsonify({"success": False, "message": "File not found or access denied."}), 404

    if file_rec.get("file_kind") == "photo" and file_rec.get("resume_id"):
        res = db.get_resume_by_id(file_rec["resume_id"], student_id)
        if res and res.get("photo_file_id") == file_id:
            db.update_resume(res["id"], student_id, photo_file_id=None)

    storage_service.delete_file_completely(file_id, student_id)
    return jsonify({"success": True, "message": "File deleted."})


@app.route("/api/resume/pdf", methods=["POST"])
def api_generate_resume_pdf():
    if "student_id" not in session:
        return jsonify({"success": False, "message": "Please log in first."}), 401
    student_id = session["student_id"]
    payload = request.get_json(silent=True) or {}
    data = _sanitize_resume_data(payload.get("data") or {}, student_id)
    template = str(payload.get("template") or "classic").strip().lower()
    title = str(payload.get("title") or "CareerAI_Resume").strip()

    photo_bytes = None
    photo_file_id = payload.get("photo_file_id")
    if photo_file_id:
        try:
            pid = int(photo_file_id)
            rec = db.get_resume_file_by_id(pid, student_id)
            if rec and rec.get("file_kind") == "photo":
                photo_bytes = storage_service.read_file_bytes(rec)
        except Exception:
            photo_bytes = None

    try:
        pdf_bytes = _generate_resume_pdf_for_student(
            data,
            student_id,
            template=template,
            photo_bytes=photo_bytes,
        )
    except (storage_service.StorageServiceError, resume_pdf.CertificateAttachmentError) as exc:
        return jsonify({"success": False, "message": str(exc)}), 400
    filename = _safe_pdf_filename(data, title)
    resp = Response(pdf_bytes, mimetype="application/pdf")
    resp.headers["Content-Disposition"] = f'attachment; filename="{filename}"'
    resp.headers["Cache-Control"] = "private, no-store"
    return resp


@app.route("/api/resumes/<int:resume_id>/pdf", methods=["GET"])
def api_download_saved_resume_pdf(resume_id):
    if "student_id" not in session:
        return jsonify({"success": False, "message": "Please log in first."}), 401
    student_id = session["student_id"]
    resume = db.get_resume_by_id(resume_id, student_id)
    if not resume:
        return jsonify({"success": False, "message": "Resume not found."}), 404

    photo_bytes = None
    if resume.get("photo_file_id"):
        rec = db.get_resume_file_by_id(resume["photo_file_id"], student_id)
        if rec and rec.get("file_kind") == "photo":
            photo_bytes = storage_service.read_file_bytes(rec)

    enriched_resume = _enrich_resume_payload(resume, student_id) or {}
    resume_data = enriched_resume.get("data") or resume.get("data") or {}
    resume_data = _sanitize_resume_data(resume_data, student_id)
    try:
        pdf_bytes = _generate_resume_pdf_for_student(
            resume_data,
            student_id,
            template=resume.get("template") or "classic",
            photo_bytes=photo_bytes,
        )
    except (storage_service.StorageServiceError, resume_pdf.CertificateAttachmentError) as exc:
        return jsonify({"success": False, "message": str(exc)}), 400
    filename = _safe_pdf_filename(resume_data, resume.get("title") or "CareerAI_Resume")
    resp = Response(pdf_bytes, mimetype="application/pdf")
    resp.headers["Content-Disposition"] = f'attachment; filename="{filename}"'
    resp.headers["Cache-Control"] = "private, no-store"
    return resp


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

            try:
                db.save_resume_analysis(
                    session["student_id"],
                    resume_file.filename,
                    match_score,
                    quality_score,
                    matched_keywords,
                    missing_keywords,
                    report_data={
                        "job_description": job_description[:12000],
                        "suggestions": suggestions,
                        "quality_checks": quality_checks,
                    },
                )
            except Exception:
                app.logger.warning("Could not persist resume analyzer history.")

            analysis_history = db.get_resume_analysis_history(session["student_id"])

            return render_template(
                "resume_analyzer.html",
                student_name=session["student_name"],
                match_score=match_score,
                matched_keywords=matched_keywords,
                missing_keywords=missing_keywords,
                suggestions=suggestions,
                quality_checks=quality_checks,
                quality_score=quality_score,
                analysis_done=True,
                analysis_history=analysis_history,
            )

        except Exception:
            flash("Unable to read this PDF. Please try another file.")
            return redirect(url_for("resume_analyzer"))

    analysis_history = db.get_resume_analysis_history(session["student_id"])
    return render_template(
        "resume_analyzer.html",
        student_name=session["student_name"],
        analysis_done=False,
        analysis_history=analysis_history,
    )


@app.route("/resume-analyzer/history/<int:analysis_id>")
def resume_analysis_history_detail(analysis_id):
    if "student_id" not in session:
        flash("Please log in first.")
        return redirect(url_for("home"))

    record = db.get_resume_analysis_record(session["student_id"], analysis_id)
    if not record:
        flash("That saved resume analysis could not be found.")
        return redirect(url_for("resume_analyzer"))

    report_data = record.get("report_data") or {}
    quality_checks = report_data.get("quality_checks") or {}
    suggestions = report_data.get("suggestions") or [
        "This is an older saved analysis. Run a new analysis to see detailed improvement suggestions."
    ]
    return render_template(
        "resume_analyzer.html",
        student_name=session["student_name"],
        match_score=record.get("match_score", 0),
        matched_keywords=record.get("matched_keywords", []),
        missing_keywords=record.get("missing_keywords", []),
        suggestions=suggestions,
        quality_checks=quality_checks,
        quality_score=record.get("quality_score", 0),
        analysis_done=True,
        analysis_history=db.get_resume_analysis_history(session["student_id"]),
        saved_report=record,
        report_data=report_data,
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

    admin_stats = db.get_admin_student_stats() if admin_required() else {
        "total_students": 0,
        "new_today": 0,
        "active_accounts": 0,
    }

    return render_template(
        "dashboard.html",
        student_name=session.get("student_name", "Student"),
        is_admin=admin_required(),
        total_students=admin_stats["total_students"],
        new_today_students=admin_stats["new_today"],
        active_students=admin_stats["active_accounts"],
        user=user
    )


@app.route("/admin/students")
def admin_students():
    if not admin_required():
        flash("You are not authorized to access this page.")
        return redirect(url_for("dashboard"))

    search_query = request.args.get("q", "").strip()
    try:
        page = max(1, int(request.args.get("page", 1)))
    except (TypeError, ValueError):
        page = 1
    try:
        per_page = min(200, max(10, int(request.args.get("per_page", 50))))
    except (TypeError, ValueError):
        per_page = 50

    stats = db.get_admin_student_stats()
    filtered_students = db.get_all_students(search=search_query)
    total_filtered = len(filtered_students)
    total_pages = max(1, math.ceil(total_filtered / per_page))
    if page > total_pages:
        page = total_pages
    start = (page - 1) * per_page
    paginated_students = filtered_students[start:start + per_page]

    return render_template(
        "admin_students.html",
        students=paginated_students,
        student_name=session["student_name"],
        stats=stats,
        search_query=search_query,
        page=page,
        per_page=per_page,
        total_filtered=total_filtered,
        total_pages=total_pages,
    )


@app.route("/api/admin/students", methods=["GET"])
def api_admin_students():
    if "student_id" not in session:
        return jsonify({"success": False, "message": "Please log in first."}), 401
    if not admin_required():
        return jsonify({"success": False, "message": "Administrator access required."}), 403

    search_query = request.args.get("q", "").strip()
    page_arg = request.args.get("page")
    per_page_arg = request.args.get("per_page")

    stats = db.get_admin_student_stats()
    all_filtered = db.get_all_students(search=search_query)
    total_filtered = len(all_filtered)

    if page_arg is not None:
        try:
            page = max(1, int(page_arg))
            per_page = min(500, max(1, int(per_page_arg or 50)))
        except (TypeError, ValueError):
            page, per_page = 1, 50
        start = (page - 1) * per_page
        items = all_filtered[start:start + per_page]
    else:
        page = 1
        per_page = total_filtered or 1
        items = all_filtered

    return jsonify({
        "success": True,
        "stats": stats,
        "total_filtered": total_filtered,
        "page": page,
        "per_page": per_page,
        "students": items,
    })


@app.route("/api/skill-gap", methods=["GET", "POST"])
def api_skill_gap():
    if "student_id" not in session:
        return jsonify({"success": False, "message": "Please log in first."}), 401
    student_id = session["student_id"]

    if request.method == "POST":
        payload = request.get_json(silent=True) or {}
        target_role = str(payload.get("target_role") or "").strip()
        if not target_role:
            return jsonify({"success": False, "message": "Target role is required."}), 400
        current_skills = payload.get("current_skills") or []
        matched_skills = payload.get("matched_skills") or []
        missing_skills = payload.get("missing_skills") or []
        try:
            match_percentage = int(payload.get("match_percentage") or 0)
        except (TypeError, ValueError):
            match_percentage = 0
        report_data = payload.get("report_data") or {}
        record = db.save_skill_gap_analysis(
            student_id, target_role, current_skills, matched_skills, missing_skills,
            match_percentage, report_data=report_data
        )
        return jsonify({"success": True, "record": record}), 201

    history = db.get_skill_gap_history(student_id)
    return jsonify({"success": True, "history": history})


@app.route("/api/skill-gap/<int:record_id>", methods=["GET"])
def api_skill_gap_detail(record_id):
    if "student_id" not in session:
        return jsonify({"success": False, "message": "Please log in first."}), 401
    record = db.get_skill_gap_record(session["student_id"], record_id)
    if not record:
        return jsonify({"success": False, "message": "Saved skill gap report not found."}), 404
    return jsonify({"success": True, "record": record})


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
