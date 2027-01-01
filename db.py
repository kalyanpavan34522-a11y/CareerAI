import os
import json
import base64
import sqlite3
from datetime import datetime, timezone

DATABASE = os.environ.get("CAREERAI_DATABASE", "careerai.db")
SUPABASE_URL = os.environ.get("SUPABASE_URL", "").strip()
SUPABASE_KEY = (
    os.environ.get("SUPABASE_SECRET_KEY", "").strip()
    or os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    or os.environ.get("SUPABASE_KEY", "").strip()
)

_supabase_client = None


class DatabaseConfigurationError(RuntimeError):
    """Raised when production database configuration is invalid or unreachable."""


def _utc_iso_now():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _sqlite_utc_now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def get_database_backend():
    """Determine configured database backend ('supabase', 'sqlite', or 'auto')."""
    backend = os.environ.get("CAREERAI_DATABASE_BACKEND", "").strip().lower()
    if backend in ("supabase", "sqlite"):
        return backend
    # On Render production, default to requiring Supabase unless explicitly overridden
    if os.environ.get("RENDER"):
        return "supabase"
    return "auto"


def _resolve_supabase_credentials():
    url = SUPABASE_URL or os.environ.get("SUPABASE_URL", "").strip()
    key = (
        SUPABASE_KEY
        or os.environ.get("SUPABASE_SECRET_KEY", "").strip()
        or os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "").strip()
        or os.environ.get("SUPABASE_KEY", "").strip()
    )
    return url, key


def _is_publishable_supabase_key(key):
    if not key:
        return False
    if key.startswith("sb_publishable_"):
        return True
    parts = key.split(".")
    if len(parts) == 3:
        try:
            padded = parts[1] + "=" * (-len(parts[1]) % 4)
            payload = json.loads(base64.urlsafe_b64decode(padded).decode("utf-8"))
            if isinstance(payload, dict) and payload.get("role") == "anon":
                return True
        except Exception:
            pass
    return False


def get_supabase_client():
    global _supabase_client
    if _supabase_client is not None:
        return _supabase_client

    url, key = _resolve_supabase_credentials()
    if url and key:
        if _is_publishable_supabase_key(key):
            raise DatabaseConfigurationError(
                "Invalid Supabase credential: a publishable/anon key cannot be used on the server. "
                "Set SUPABASE_SECRET_KEY (or SUPABASE_SERVICE_ROLE_KEY)."
            )
        try:
            from supabase import ClientOptions, create_client
            options = ClientOptions(
                auto_refresh_token=False,
                persist_session=False,
            )
            _supabase_client = create_client(url, key, options=options)
            return _supabase_client
        except Exception as e:
            if get_database_backend() == "supabase":
                raise DatabaseConfigurationError(f"Failed to initialize Supabase client: {e}") from e
            print(f"[Supabase] Connection error: {e}")
            return None
    return None


def is_supabase_enabled():
    backend = get_database_backend()
    if backend == "sqlite":
        return False
    url, key = _resolve_supabase_credentials()
    if backend == "supabase":
        if not url or not key:
            raise DatabaseConfigurationError(
                "CAREERAI_DATABASE_BACKEND=supabase requires SUPABASE_URL and SUPABASE_SECRET_KEY."
            )
        client = get_supabase_client()
        if not client:
            raise DatabaseConfigurationError("Supabase client could not be created.")
        return True
    return bool(url and key and get_supabase_client())


def _get_sqlite_conn():
    if get_database_backend() == "supabase":
        raise DatabaseConfigurationError(
            "SQLite access blocked while CAREERAI_DATABASE_BACKEND=supabase is active."
        )
    conn = sqlite3.connect(DATABASE, timeout=10.0)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    if is_supabase_enabled():
        client = get_supabase_client()
        try:
            client.table("students").select("id").limit(1).execute()
        except Exception as exc:
            raise DatabaseConfigurationError(
                f"Connected to Supabase, but required schema check failed: {exc}. "
                "Run supabase_schema.sql in the Supabase SQL Editor."
            ) from exc
        print("[CareerAI] Connected to Supabase PostgreSQL backend.")
        return

    print("[CareerAI] Using local SQLite database.")
    conn = _get_sqlite_conn()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fullname TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password TEXT,
            role TEXT NOT NULL DEFAULT 'student',
            google_sub TEXT,
            profile_picture TEXT,
            account_status TEXT NOT NULL DEFAULT 'active',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            last_login_at TIMESTAMP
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

    columns = [
        row[1] for row in conn.execute("PRAGMA table_info(students)").fetchall()
    ]
    if "role" not in columns:
        conn.execute("ALTER TABLE students ADD COLUMN role TEXT NOT NULL DEFAULT 'student'")
    if "google_sub" not in columns:
        conn.execute("ALTER TABLE students ADD COLUMN google_sub TEXT")
    if "profile_picture" not in columns:
        conn.execute("ALTER TABLE students ADD COLUMN profile_picture TEXT")
    if "account_status" not in columns:
        conn.execute("ALTER TABLE students ADD COLUMN account_status TEXT NOT NULL DEFAULT 'active'")
    if "created_at" not in columns:
        conn.execute("ALTER TABLE students ADD COLUMN created_at TIMESTAMP")
        conn.execute("UPDATE students SET created_at = CURRENT_TIMESTAMP WHERE created_at IS NULL")
    if "last_login_at" not in columns:
        conn.execute("ALTER TABLE students ADD COLUMN last_login_at TIMESTAMP")

    conn.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS idx_students_google_sub
        ON students(google_sub) WHERE google_sub IS NOT NULL
    """)
    conn.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS idx_students_email_lower
        ON students(LOWER(email))
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS resumes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            title TEXT NOT NULL DEFAULT 'My Resume',
            template TEXT NOT NULL DEFAULT 'classic',
            is_draft INTEGER NOT NULL DEFAULT 1,
            photo_file_id INTEGER,
            data_json TEXT NOT NULL DEFAULT '{}',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS resume_files (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            resume_id INTEGER,
            file_kind TEXT NOT NULL CHECK (file_kind IN ('photo', 'certificate')),
            original_name TEXT NOT NULL,
            stored_name TEXT NOT NULL,
            storage_backend TEXT NOT NULL DEFAULT 'local',
            bucket_name TEXT,
            object_path TEXT NOT NULL,
            mime_type TEXT NOT NULL,
            file_size INTEGER NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
            FOREIGN KEY (resume_id) REFERENCES resumes(id) ON DELETE SET NULL
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS resume_analyzer_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            filename TEXT NOT NULL,
            match_score INTEGER NOT NULL,
            quality_score INTEGER NOT NULL,
            matched_keywords_json TEXT NOT NULL DEFAULT '[]',
            missing_keywords_json TEXT NOT NULL DEFAULT '[]',
            report_json TEXT NOT NULL DEFAULT '{}',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS skill_gap_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            target_role TEXT NOT NULL,
            current_skills_json TEXT NOT NULL DEFAULT '[]',
            matched_skills_json TEXT NOT NULL DEFAULT '[]',
            missing_skills_json TEXT NOT NULL DEFAULT '[]',
            match_percentage INTEGER NOT NULL,
            report_json TEXT NOT NULL DEFAULT '{}',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
        )
    """)

    # Additive migration for databases created before report snapshots were introduced.
    for table_name in ("resume_analyzer_history", "skill_gap_history"):
        history_columns = [row[1] for row in conn.execute("PRAGMA table_info(" + table_name + ")").fetchall()]
        if "report_json" not in history_columns:
            conn.execute("ALTER TABLE " + table_name + " ADD COLUMN report_json TEXT NOT NULL DEFAULT '{}'")

    conn.execute("CREATE INDEX IF NOT EXISTS idx_resumes_student ON resumes(student_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_resume_files_student ON resume_files(student_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_resume_files_resume ON resume_files(resume_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_resume_analyzer_student ON resume_analyzer_history(student_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_skill_gap_student ON skill_gap_history(student_id)")

    conn.commit()
    conn.close()

# ----------------- User Authentication & Management -----------------

def get_user_by_email(email):
    email = email.strip().lower()
    if is_supabase_enabled():
        client = get_supabase_client()
        res = client.table("students").select("*").ilike("email", email).limit(1).execute()
        return res.data[0] if res.data else None

    conn = _get_sqlite_conn()
    user = conn.execute("SELECT * FROM students WHERE LOWER(email) = LOWER(?)", (email,)).fetchone()
    conn.close()
    return dict(user) if user else None

def get_user_by_google_sub(google_sub):
    if not google_sub:
        return None
    google_sub = str(google_sub).strip()
    if is_supabase_enabled():
        client = get_supabase_client()
        try:
            res = client.table("students").select("*").eq("google_sub", google_sub).limit(1).execute()
            return res.data[0] if res.data else None
        except Exception:
            return None

    conn = _get_sqlite_conn()
    user = conn.execute("SELECT * FROM students WHERE google_sub = ?", (google_sub,)).fetchone()
    conn.close()
    return dict(user) if user else None

def get_user_id_by_email(email):
    email = email.strip().lower()
    if is_supabase_enabled():
        client = get_supabase_client()
        res = client.table("students").select("id").ilike("email", email).limit(1).execute()
        return res.data[0] if res.data else None

    conn = _get_sqlite_conn()
    user = conn.execute("SELECT id FROM students WHERE LOWER(email) = LOWER(?)", (email,)).fetchone()
    conn.close()
    return dict(user) if user else None

def get_user_by_id(user_id):
    if not user_id:
        return None
    if is_supabase_enabled():
        client = get_supabase_client()
        try:
            res = client.table("students").select("*").eq("id", user_id).limit(1).execute()
            return res.data[0] if res.data else None
        except Exception:
            return None

    conn = _get_sqlite_conn()
    user = conn.execute("SELECT * FROM students WHERE id = ?", (user_id,)).fetchone()
    conn.close()
    return dict(user) if user else None

def update_user_role(user_id, role):
    if is_supabase_enabled():
        client = get_supabase_client()
        client.table("students").update({"role": role}).eq("id", user_id).execute()
        return

    conn = _get_sqlite_conn()
    conn.execute("UPDATE students SET role = ? WHERE id = ?", (role, user_id))
    conn.commit()
    conn.close()

def update_user_password(email, hashed_password):
    email = email.strip().lower()
    if is_supabase_enabled():
        client = get_supabase_client()
        client.table("students").update({"password": hashed_password}).ilike("email", email).execute()
        return

    conn = _get_sqlite_conn()
    conn.execute("UPDATE students SET password = ? WHERE email = ?", (hashed_password, email))
    conn.commit()
    conn.close()

def update_user_last_login(user_id):
    if not user_id:
        return
    if is_supabase_enabled():
        client = get_supabase_client()
        client.table("students").update({"last_login_at": _utc_iso_now()}).eq("id", user_id).execute()
        return

    conn = _get_sqlite_conn()
    conn.execute("UPDATE students SET last_login_at = ? WHERE id = ?", (_sqlite_utc_now(), user_id))
    conn.commit()
    conn.close()

def create_user(fullname, email, hashed_password, role):
    email = email.strip().lower()
    if is_supabase_enabled():
        client = get_supabase_client()
        existing = client.table("students").select("id").ilike("email", email).execute()
        if existing.data:
            return False, "This email is already registered."
        try:
            res = client.table("students").insert({
                "fullname": fullname,
                "email": email,
                "password": hashed_password,
                "role": role,
                "account_status": "active",
                "created_at": _utc_iso_now(),
                "last_login_at": None,
            }).execute()
            if not res.data:
                return False, "Database did not confirm student registration."
            return True, None
        except Exception as e:
            return False, f"Supabase error: {str(e)}"

    conn = _get_sqlite_conn()
    try:
        cur = conn.execute("""
            INSERT INTO students (fullname, email, password, role, account_status, created_at, last_login_at)
            VALUES (?, ?, ?, ?, 'active', ?, NULL)
        """, (fullname, email, hashed_password, role, _sqlite_utc_now()))
        conn.commit()
        if not cur.lastrowid:
            return False, "Database did not confirm student registration."
        return True, None
    except sqlite3.IntegrityError:
        return False, "This email is already registered."
    except sqlite3.Error:
        return False, "Database error. Please try again."
    finally:
        conn.close()

def create_google_user(fullname, email, hashed_password, role, google_sub, profile_picture=None):
    email = email.strip().lower()
    google_sub = str(google_sub).strip()
    if is_supabase_enabled():
        client = get_supabase_client()
        existing = client.table("students").select("id").ilike("email", email).execute()
        if existing.data:
            return False, "This email is already registered."
        try:
            res = client.table("students").insert({
                "fullname": fullname,
                "email": email,
                "password": hashed_password,
                "role": role,
                "google_sub": google_sub,
                "profile_picture": profile_picture,
                "account_status": "active",
                "created_at": _utc_iso_now(),
                "last_login_at": _utc_iso_now(),
            }).execute()
            if not res.data:
                return False, "Database did not confirm Google account registration."
            return True, None
        except Exception as e:
            return False, f"Database error: {str(e)}"

    conn = _get_sqlite_conn()
    try:
        now_s = _sqlite_utc_now()
        conn.execute("""
            INSERT INTO students (fullname, email, password, role, google_sub, profile_picture, account_status, created_at, last_login_at)
            VALUES (?, ?, ?, ?, ?, ?, 'active', ?, ?)
        """, (fullname, email, hashed_password, role, google_sub, profile_picture, now_s, now_s))
        conn.commit()
        return True, None
    except sqlite3.IntegrityError:
        return False, "Account creation failed: this account or email already exists."
    except sqlite3.Error as e:
        return False, f"Database error: {e}"
    finally:
        conn.close()

def link_google_account(user_id, google_sub, profile_picture=None, fullname=None):
    google_sub = str(google_sub).strip()
    if is_supabase_enabled():
        client = get_supabase_client()
        data = {"google_sub": google_sub}
        if profile_picture:
            data["profile_picture"] = profile_picture
        if fullname:
            data["fullname"] = fullname
        try:
            client.table("students").update(data).eq("id", user_id).execute()
            return True, None
        except Exception as e:
            return False, f"Database error: {e}"

    conn = _get_sqlite_conn()
    try:
        if profile_picture and fullname:
            conn.execute(
                "UPDATE students SET google_sub = ?, profile_picture = ?, fullname = ? WHERE id = ?",
                (google_sub, profile_picture, fullname, user_id)
            )
        elif profile_picture:
            conn.execute(
                "UPDATE students SET google_sub = ?, profile_picture = ? WHERE id = ?",
                (google_sub, profile_picture, user_id)
            )
        elif fullname:
            conn.execute(
                "UPDATE students SET google_sub = ?, fullname = ? WHERE id = ?",
                (google_sub, fullname, user_id)
            )
        else:
            conn.execute(
                "UPDATE students SET google_sub = ? WHERE id = ?",
                (google_sub, user_id)
            )
        conn.commit()
        return True, None
    except sqlite3.IntegrityError:
        return False, "This Google account is already linked to another user."
    except sqlite3.Error as e:
        return False, f"Database error: {e}"
    finally:
        conn.close()

def update_user_profile_picture(user_id, profile_picture):
    if not profile_picture:
        return
    if is_supabase_enabled():
        client = get_supabase_client()
        try:
            client.table("students").update({"profile_picture": profile_picture}).eq("id", user_id).execute()
        except Exception:
            pass
        return

    conn = _get_sqlite_conn()
    conn.execute("UPDATE students SET profile_picture = ? WHERE id = ?", (profile_picture, user_id))
    conn.commit()
    conn.close()

def get_student_count():
    if is_supabase_enabled():
        client = get_supabase_client()
        res = client.table("students").select("id", count="exact").execute()
        return res.count if res.count is not None else len(res.data or [])

    conn = _get_sqlite_conn()
    count = conn.execute("SELECT COUNT(*) FROM students").fetchone()[0]
    conn.close()
    return count


def _normalize_student_public_row(row):
    r = dict(row)
    r.pop("password", None)
    r.setdefault("google_sub", None)
    r.setdefault("profile_picture", None)
    r["account_status"] = (r.get("account_status") or "active")
    r.setdefault("created_at", None)
    r.setdefault("last_login_at", None)
    return r


def get_all_students(search=None, page=None, per_page=None):
    """
    Retrieve ALL registered students (never filtered by registration date or last_login_at,
    never omitting NULL last_login_at, and never exposing password hashes).
    Paginates Supabase requests in 1,000-row chunks so >1,000 students are never truncated.
    """
    safe_cols = "id, fullname, email, role, google_sub, profile_picture, account_status, created_at, last_login_at"
    search_term = (search or "").strip().lower()

    if is_supabase_enabled():
        client = get_supabase_client()
        rows = []
        batch_size = 1000
        offset = 0
        while True:
            query = client.table("students").select(safe_cols).order("id", desc=True)
            res = query.range(offset, offset + batch_size - 1).execute()
            batch = res.data or []
            rows.extend(_normalize_student_public_row(item) for item in batch)
            if len(batch) < batch_size:
                break
            offset += batch_size
    else:
        conn = _get_sqlite_conn()
        raw_rows = conn.execute(
            f"SELECT {safe_cols} FROM students ORDER BY id DESC"
        ).fetchall()
        conn.close()
        rows = [_normalize_student_public_row(r) for r in raw_rows]

    if search_term:
        rows = [
            s for s in rows
            if search_term in (s.get("fullname") or "").lower()
            or search_term in (s.get("email") or "").lower()
        ]

    if page is not None and per_page is not None and per_page > 0:
        start = max(0, (page - 1) * per_page)
        return rows[start:start + per_page]

    return rows


def get_admin_student_stats():
    """Return total registered students, new registrations today (UTC), and active accounts."""
    all_rows = get_all_students()
    today_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    new_today = 0
    active_accounts = 0
    for s in all_rows:
        created = str(s.get("created_at") or "")
        if created[:10] == today_utc:
            new_today += 1
        if (s.get("account_status") or "active").lower() == "active":
            active_accounts += 1
    return {
        "total_students": len(all_rows),
        "new_today": new_today,
        "active_accounts": active_accounts,
    }

# ----------------- Feedback -----------------

def create_feedback(student_id, category, rating, review):
    if is_supabase_enabled():
        client = get_supabase_client()
        client.table("feedback").insert({
            "student_id": student_id,
            "category": category,
            "rating": rating,
            "review": review
        }).execute()
        return

    conn = _get_sqlite_conn()
    conn.execute("""
        INSERT INTO feedback (student_id, category, rating, review)
        VALUES (?, ?, ?, ?)
    """, (student_id, category, rating, review))
    conn.commit()
    conn.close()

def get_all_feedback():
    if is_supabase_enabled():
        client = get_supabase_client()
        try:
            res = client.table("feedback").select("category, rating, review, created_at, student_id, students(fullname)").order("created_at", desc=True).execute()
            rows = []
            for r in (res.data or []):
                fullname = "Anonymous"
                if r.get("students") and isinstance(r["students"], dict):
                    fullname = r["students"].get("fullname", "Student")
                rows.append({
                    "category": r.get("category"),
                    "rating": r.get("rating"),
                    "review": r.get("review"),
                    "created_at": r.get("created_at"),
                    "fullname": fullname
                })
            return rows
        except Exception:
            res = client.table("feedback").select("category, rating, review, created_at, student_id").order("created_at", desc=True).execute()
            students = {s["id"]: s["fullname"] for s in get_all_students()}
            rows = []
            for r in (res.data or []):
                rows.append({
                    "category": r.get("category"),
                    "rating": r.get("rating"),
                    "review": r.get("review"),
                    "created_at": r.get("created_at"),
                    "fullname": students.get(r.get("student_id"), "Student")
                })
            return rows

    conn = _get_sqlite_conn()
    reviews = conn.execute("""
        SELECT
            feedback.category,
            feedback.rating,
            feedback.review,
            feedback.created_at,
            students.fullname
        FROM feedback
        JOIN students ON feedback.student_id = students.id
        ORDER BY feedback.created_at DESC
    """).fetchall()
    conn.close()
    return [dict(r) for r in reviews]

# ----------------- Mock Interview -----------------

def save_interview(student_id, category, difficulty, total_questions, overall_score, answers):
    answers_json = json.dumps(answers) if isinstance(answers, (list, dict)) else str(answers)
    if is_supabase_enabled():
        client = get_supabase_client()
        client.table("interview_history").insert({
            "student_id": student_id,
            "category": category,
            "difficulty": difficulty,
            "total_questions": total_questions,
            "overall_score": overall_score,
            "answers_json": answers_json
        }).execute()
        return

    conn = _get_sqlite_conn()
    conn.execute("""
        INSERT INTO interview_history (
            student_id, category, difficulty, total_questions, overall_score, answers_json
        )
        VALUES (?, ?, ?, ?, ?, ?)
    """, (student_id, category, difficulty, total_questions, overall_score, answers_json))
    conn.commit()
    conn.close()

def get_interview_history(student_id):
    if is_supabase_enabled():
        client = get_supabase_client()
        res = client.table("interview_history").select(
            "id, category, difficulty, total_questions, overall_score, answers_json, created_at"
        ).eq("student_id", student_id).order("created_at", desc=True).execute()

        history = []
        for r in (res.data or []):
            answers = []
            try:
                answers = json.loads(r.get("answers_json") or "[]")
            except Exception:
                pass
            history.append({
                "id": r["id"],
                "category": r["category"],
                "difficulty": r["difficulty"],
                "total_questions": r["total_questions"],
                "overall_score": r["overall_score"],
                "answers": answers,
                "created_at": r["created_at"]
            })
        return history

    conn = _get_sqlite_conn()
    records = conn.execute("""
        SELECT id, category, difficulty, total_questions, overall_score, answers_json, created_at
        FROM interview_history
        WHERE student_id = ?
        ORDER BY created_at DESC
    """, (student_id,)).fetchall()
    conn.close()

    history = []
    for r in records:
        history.append({
            "id": r["id"],
            "category": r["category"],
            "difficulty": r["difficulty"],
            "total_questions": r["total_questions"],
            "overall_score": r["overall_score"],
            "answers": json.loads(r["answers_json"]),
            "created_at": r["created_at"]
        })
    return history

def get_interview_analytics(student_id):
    if is_supabase_enabled():
        client = get_supabase_client()
        res = client.table("interview_history").select(
            "category, overall_score, created_at"
        ).eq("student_id", student_id).order("created_at", desc=False).execute()
        return res.data or []

    conn = _get_sqlite_conn()
    records = conn.execute("""
        SELECT category, overall_score, created_at
        FROM interview_history
        WHERE student_id = ?
        ORDER BY created_at ASC
    """, (student_id,)).fetchall()
    conn.close()
    return [dict(r) for r in records]


# ----------------- Resume Builder & File Storage -----------------

_UNSET = object()


def _parse_resume_row(row):
    if not row:
        return None
    record = dict(row)
    raw_json = record.get("data_json") or "{}"
    try:
        parsed = json.loads(raw_json) if isinstance(raw_json, str) else (raw_json or {})
    except Exception:
        parsed = {}
    if not isinstance(parsed, dict):
        parsed = {}
    record["data"] = parsed
    record["is_draft"] = bool(record.get("is_draft"))
    return record


def create_resume(student_id, title="My Resume", template="classic", is_draft=True, data=None, photo_file_id=None):
    data_json = json.dumps(data or {})
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

    if is_supabase_enabled():
        client = get_supabase_client()
        payload = {
            "student_id": student_id,
            "title": (title or "My Resume").strip()[:120],
            "template": template or "classic",
            "is_draft": bool(is_draft),
            "photo_file_id": photo_file_id,
            "data_json": data_json,
            "updated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        }
        res = client.table("resumes").insert(payload).execute()
        return _parse_resume_row(res.data[0]) if res.data else None

    conn = _get_sqlite_conn()
    try:
        cur = conn.execute(
            """
            INSERT INTO resumes (student_id, title, template, is_draft, photo_file_id, data_json, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                student_id,
                (title or "My Resume").strip()[:120],
                template or "classic",
                1 if is_draft else 0,
                photo_file_id,
                data_json,
                now_iso,
                now_iso,
            ),
        )
        resume_id = cur.lastrowid
        conn.commit()
        row = conn.execute("SELECT * FROM resumes WHERE id = ? AND student_id = ?", (resume_id, student_id)).fetchone()
        return _parse_resume_row(row)
    finally:
        conn.close()


def get_resume_by_id(resume_id, student_id):
    if not resume_id or not student_id:
        return None
    if is_supabase_enabled():
        client = get_supabase_client()
        try:
            res = (
                client.table("resumes")
                .select("*")
                .eq("id", resume_id)
                .eq("student_id", student_id)
                .limit(1)
                .execute()
            )
            return _parse_resume_row(res.data[0]) if res.data else None
        except Exception:
            return None

    conn = _get_sqlite_conn()
    try:
        row = conn.execute(
            "SELECT * FROM resumes WHERE id = ? AND student_id = ?",
            (resume_id, student_id),
        ).fetchone()
        return _parse_resume_row(row)
    finally:
        conn.close()


def get_resumes_by_student(student_id):
    if not student_id:
        return []
    if is_supabase_enabled():
        client = get_supabase_client()
        res = (
            client.table("resumes")
            .select("id, student_id, title, template, is_draft, photo_file_id, data_json, created_at, updated_at")
            .eq("student_id", student_id)
            .order("updated_at", desc=True)
            .execute()
        )
        return [_parse_resume_row(r) for r in (res.data or [])]

    conn = _get_sqlite_conn()
    try:
        rows = conn.execute(
            """
            SELECT id, student_id, title, template, is_draft, photo_file_id, data_json, created_at, updated_at
            FROM resumes
            WHERE student_id = ?
            ORDER BY updated_at DESC, id DESC
            """,
            (student_id,),
        ).fetchall()
        return [_parse_resume_row(r) for r in rows]
    finally:
        conn.close()


def update_resume(
    resume_id,
    student_id,
    title=_UNSET,
    template=_UNSET,
    is_draft=_UNSET,
    data=_UNSET,
    photo_file_id=_UNSET,
):
    if not resume_id or not student_id:
        return None

    updates = {}
    if title is not _UNSET:
        updates["title"] = (title or "My Resume").strip()[:120]
    if template is not _UNSET:
        updates["template"] = template or "classic"
    if is_draft is not _UNSET:
        updates["is_draft"] = bool(is_draft)
    if data is not _UNSET:
        updates["data_json"] = json.dumps(data or {})
    if photo_file_id is not _UNSET:
        updates["photo_file_id"] = photo_file_id

    if is_supabase_enabled():
        client = get_supabase_client()
        updates["updated_at"] = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        res = (
            client.table("resumes")
            .update(updates)
            .eq("id", resume_id)
            .eq("student_id", student_id)
            .execute()
        )
        return _parse_resume_row(res.data[0]) if res.data else get_resume_by_id(resume_id, student_id)

    conn = _get_sqlite_conn()
    try:
        fields = []
        values = []
        for col, val in updates.items():
            if col == "is_draft":
                val = 1 if val else 0
            fields.append(f"{col} = ?")
            values.append(val)
        fields.append("updated_at = ?")
        values.append(datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"))
        values.extend([resume_id, student_id])

        conn.execute(
            f"UPDATE resumes SET {', '.join(fields)} WHERE id = ? AND student_id = ?",
            tuple(values),
        )
        conn.commit()
        row = conn.execute(
            "SELECT * FROM resumes WHERE id = ? AND student_id = ?",
            (resume_id, student_id),
        ).fetchone()
        return _parse_resume_row(row)
    finally:
        conn.close()


def delete_resume(resume_id, student_id):
    if not resume_id or not student_id:
        return False
    if is_supabase_enabled():
        client = get_supabase_client()
        res = (
            client.table("resumes")
            .delete()
            .eq("id", resume_id)
            .eq("student_id", student_id)
            .execute()
        )
        return bool(res.data)

    conn = _get_sqlite_conn()
    try:
        cur = conn.execute(
            "DELETE FROM resumes WHERE id = ? AND student_id = ?",
            (resume_id, student_id),
        )
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def create_resume_file(
    student_id,
    resume_id,
    file_kind,
    original_name,
    stored_name,
    storage_backend,
    bucket_name,
    object_path,
    mime_type,
    file_size,
):
    if is_supabase_enabled():
        client = get_supabase_client()
        payload = {
            "student_id": student_id,
            "resume_id": resume_id,
            "file_kind": file_kind,
            "original_name": original_name,
            "stored_name": stored_name,
            "storage_backend": storage_backend,
            "bucket_name": bucket_name,
            "object_path": object_path,
            "mime_type": mime_type,
            "file_size": int(file_size),
        }
        res = client.table("resume_files").insert(payload).execute()
        return res.data[0] if res.data else None

    conn = _get_sqlite_conn()
    try:
        cur = conn.execute(
            """
            INSERT INTO resume_files (
                student_id, resume_id, file_kind, original_name, stored_name,
                storage_backend, bucket_name, object_path, mime_type, file_size
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                student_id,
                resume_id,
                file_kind,
                original_name,
                stored_name,
                storage_backend,
                bucket_name,
                object_path,
                mime_type,
                int(file_size),
            ),
        )
        file_id = cur.lastrowid
        conn.commit()
        row = conn.execute(
            "SELECT * FROM resume_files WHERE id = ? AND student_id = ?",
            (file_id, student_id),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def get_resume_file_by_id(file_id, student_id):
    if not file_id or not student_id:
        return None
    if is_supabase_enabled():
        client = get_supabase_client()
        try:
            res = (
                client.table("resume_files")
                .select("*")
                .eq("id", file_id)
                .eq("student_id", student_id)
                .limit(1)
                .execute()
            )
            return res.data[0] if res.data else None
        except Exception:
            return None

    conn = _get_sqlite_conn()
    try:
        row = conn.execute(
            "SELECT * FROM resume_files WHERE id = ? AND student_id = ?",
            (file_id, student_id),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def get_resume_files_by_resume(resume_id, student_id):
    if not resume_id or not student_id:
        return []
    if is_supabase_enabled():
        client = get_supabase_client()
        res = (
            client.table("resume_files")
            .select("*")
            .eq("resume_id", resume_id)
            .eq("student_id", student_id)
            .order("created_at", desc=True)
            .execute()
        )
        return res.data or []

    conn = _get_sqlite_conn()
    try:
        rows = conn.execute(
            "SELECT * FROM resume_files WHERE resume_id = ? AND student_id = ? ORDER BY created_at DESC, id DESC",
            (resume_id, student_id),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def attach_file_to_resume(file_id, resume_id, student_id):
    if not file_id or not resume_id or not student_id:
        return False
    if is_supabase_enabled():
        client = get_supabase_client()
        res = (
            client.table("resume_files")
            .update({"resume_id": resume_id})
            .eq("id", file_id)
            .eq("student_id", student_id)
            .execute()
        )
        return bool(res.data)

    conn = _get_sqlite_conn()
    try:
        cur = conn.execute(
            "UPDATE resume_files SET resume_id = ? WHERE id = ? AND student_id = ?",
            (resume_id, file_id, student_id),
        )
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def delete_resume_file(file_id, student_id):
    if not file_id or not student_id:
        return False
    if is_supabase_enabled():
        client = get_supabase_client()
        res = (
            client.table("resume_files")
            .delete()
            .eq("id", file_id)
            .eq("student_id", student_id)
            .execute()
        )
        return bool(res.data)

    conn = _get_sqlite_conn()
    try:
        cur = conn.execute(
            "DELETE FROM resume_files WHERE id = ? AND student_id = ?",
            (file_id, student_id),
        )
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


# ----------------- Resume Analyzer & Skill Gap History -----------------

def _decode_report_json(value):
    try:
        decoded = json.loads(value or "{}")
        return decoded if isinstance(decoded, dict) else {}
    except (TypeError, ValueError, json.JSONDecodeError):
        return {}


def save_resume_analysis(student_id, filename, match_score, quality_score, matched_keywords, missing_keywords, report_data=None):
    matched_json = json.dumps(list(matched_keywords or []))
    missing_json = json.dumps(list(missing_keywords or []))
    report_json = json.dumps(report_data or {}, ensure_ascii=False)
    if is_supabase_enabled():
        client = get_supabase_client()
        values = {
            "student_id": student_id,
            "filename": (filename or "resume.pdf")[:200],
            "match_score": int(match_score),
            "quality_score": int(quality_score),
            "matched_keywords_json": matched_json,
            "missing_keywords_json": missing_json,
            "report_json": report_json,
        }
        try:
            res = client.table("resume_analyzer_history").insert(values).execute()
        except Exception:
            # Keep history saving compatible until the optional Supabase migration is applied.
            values.pop("report_json", None)
            res = client.table("resume_analyzer_history").insert(values).execute()
        return res.data[0] if res.data else None

    conn = _get_sqlite_conn()
    try:
        cur = conn.execute(
            """
            INSERT INTO resume_analyzer_history (
                student_id, filename, match_score, quality_score, matched_keywords_json, missing_keywords_json, report_json
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (student_id, (filename or "resume.pdf")[:200], int(match_score), int(quality_score), matched_json, missing_json, report_json),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM resume_analyzer_history WHERE id = ?", (cur.lastrowid,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def get_resume_analysis_history(student_id, limit=20):
    if not student_id:
        return []
    if is_supabase_enabled():
        client = get_supabase_client()
        res = (
            client.table("resume_analyzer_history")
            .select("*")
            .eq("student_id", student_id)
            .order("created_at", desc=True)
            .limit(limit)
            .execute()
        )
        rows = res.data or []
    else:
        conn = _get_sqlite_conn()
        rows = [
            dict(r) for r in conn.execute(
                "SELECT * FROM resume_analyzer_history WHERE student_id = ? ORDER BY created_at DESC, id DESC LIMIT ?",
                (student_id, limit),
            ).fetchall()
        ]
        conn.close()

    out = []
    for r in rows:
        out.append({
            "id": r["id"],
            "filename": r.get("filename"),
            "match_score": r.get("match_score"),
            "quality_score": r.get("quality_score"),
            "matched_keywords": json.loads(r.get("matched_keywords_json") or "[]"),
            "missing_keywords": json.loads(r.get("missing_keywords_json") or "[]"),
            "report_data": _decode_report_json(r.get("report_json")),
            "created_at": r.get("created_at"),
        })
    return out

    
def get_resume_analysis_record(student_id, analysis_id):
    if not student_id:
        return None
    if is_supabase_enabled():
        client = get_supabase_client()
        res = (
            client.table("resume_analyzer_history")
            .select("*")
            .eq("student_id", student_id)
            .eq("id", analysis_id)
            .limit(1)
            .execute()
        )
        row = res.data[0] if res.data else None
    else:
        conn = _get_sqlite_conn()
        row_obj = conn.execute(
            "SELECT * FROM resume_analyzer_history WHERE student_id = ? AND id = ? LIMIT 1",
            (student_id, analysis_id),
        ).fetchone()
        conn.close()
        row = dict(row_obj) if row_obj else None
    if not row:
        return None
    row["matched_keywords"] = json.loads(row.get("matched_keywords_json") or "[]")
    row["missing_keywords"] = json.loads(row.get("missing_keywords_json") or "[]")
    row["report_data"] = _decode_report_json(row.get("report_json"))
    return row


def save_skill_gap_analysis(student_id, target_role, current_skills, matched_skills, missing_skills, match_percentage, report_data=None):
    cur_json = json.dumps(list(current_skills or []))
    mat_json = json.dumps(list(matched_skills or []))
    mis_json = json.dumps(list(missing_skills or []))
    report_json = json.dumps(report_data or {}, ensure_ascii=False)
    if is_supabase_enabled():
        client = get_supabase_client()
        values = {
            "student_id": student_id,
            "target_role": (target_role or "")[:200],
            "current_skills_json": cur_json,
            "matched_skills_json": mat_json,
            "missing_skills_json": mis_json,
            "match_percentage": int(match_percentage),
            "report_json": report_json,
        }
        try:
            res = client.table("skill_gap_history").insert(values).execute()
        except Exception:
            # Keep history saving compatible until the optional Supabase migration is applied.
            values.pop("report_json", None)
            res = client.table("skill_gap_history").insert(values).execute()
        return res.data[0] if res.data else None

    conn = _get_sqlite_conn()
    try:
        cur = conn.execute(
            """
            INSERT INTO skill_gap_history (
                student_id, target_role, current_skills_json, matched_skills_json, missing_skills_json, match_percentage, report_json
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (student_id, (target_role or "")[:200], cur_json, mat_json, mis_json, int(match_percentage), report_json),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM skill_gap_history WHERE id = ?", (cur.lastrowid,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()

    
def get_skill_gap_record(student_id, record_id):
    if not student_id:
        return None
    if is_supabase_enabled():
        client = get_supabase_client()
        res = (
            client.table("skill_gap_history")
            .select("*")
            .eq("student_id", student_id)
            .eq("id", record_id)
            .limit(1)
            .execute()
        )
        row = res.data[0] if res.data else None
    else:
        conn = _get_sqlite_conn()
        row_obj = conn.execute(
            "SELECT * FROM skill_gap_history WHERE student_id = ? AND id = ? LIMIT 1",
            (student_id, record_id),
        ).fetchone()
        conn.close()
        row = dict(row_obj) if row_obj else None
    if not row:
        return None
    row["current_skills"] = json.loads(row.get("current_skills_json") or "[]")
    row["matched_skills"] = json.loads(row.get("matched_skills_json") or "[]")
    row["missing_skills"] = json.loads(row.get("missing_skills_json") or "[]")
    row["report_data"] = _decode_report_json(row.get("report_json"))
    return row


def get_skill_gap_history(student_id, limit=20):
    if not student_id:
        return []
    if is_supabase_enabled():
        client = get_supabase_client()
        res = (
            client.table("skill_gap_history")
            .select("*")
            .eq("student_id", student_id)
            .order("created_at", desc=True)
            .limit(limit)
            .execute()
        )
        rows = res.data or []
    else:
        conn = _get_sqlite_conn()
        rows = [
            dict(r) for r in conn.execute(
                "SELECT * FROM skill_gap_history WHERE student_id = ? ORDER BY created_at DESC, id DESC LIMIT ?",
                (student_id, limit),
            ).fetchall()
        ]
        conn.close()

    out = []
    for r in rows:
        out.append({
            "id": r["id"],
            "target_role": r.get("target_role"),
            "current_skills": json.loads(r.get("current_skills_json") or "[]"),
            "matched_skills": json.loads(r.get("matched_skills_json") or "[]"),
            "missing_skills": json.loads(r.get("missing_skills_json") or "[]"),
            "match_percentage": r.get("match_percentage"),
            "report_data": _decode_report_json(r.get("report_json")),
            "created_at": r.get("created_at"),
        })
    return out
