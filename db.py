import os
import json
import sqlite3
from datetime import datetime

DATABASE = os.environ.get("CAREERAI_DATABASE", "careerai.db")
SUPABASE_URL = os.environ.get("SUPABASE_URL", "").strip()
SUPABASE_KEY = os.environ.get("SUPABASE_KEY", os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")).strip()

_supabase_client = None

def get_supabase_client():
    global _supabase_client
    if _supabase_client is not None:
        return _supabase_client

    if SUPABASE_URL and SUPABASE_KEY:
        try:
            from supabase import create_client
            _supabase_client = create_client(SUPABASE_URL, SUPABASE_KEY)
            return _supabase_client
        except Exception as e:
            print(f"[Supabase] Connection error: {e}")
            return None
    return None

def is_supabase_enabled():
    return bool(SUPABASE_URL and SUPABASE_KEY and get_supabase_client())

def _get_sqlite_conn():
    conn = sqlite3.connect(DATABASE, timeout=10.0)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    if is_supabase_enabled():
        print("[CareerAI] Connected to Supabase backend.")
        return

    print("[CareerAI] Using local SQLite database.")
    conn = _get_sqlite_conn()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fullname TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'student',
            google_sub TEXT,
            profile_picture TEXT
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

    conn.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS idx_students_google_sub
        ON students(google_sub) WHERE google_sub IS NOT NULL
    """)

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
    user = conn.execute("SELECT * FROM students WHERE email = ?", (email,)).fetchone()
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
    user = conn.execute("SELECT id FROM students WHERE email = ?", (email,)).fetchone()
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

def create_user(fullname, email, hashed_password, role):
    email = email.strip().lower()
    if is_supabase_enabled():
        client = get_supabase_client()
        existing = client.table("students").select("id").ilike("email", email).execute()
        if existing.data:
            return False, "This email is already registered."
        try:
            client.table("students").insert({
                "fullname": fullname,
                "email": email,
                "password": hashed_password,
                "role": role
            }).execute()
            return True, None
        except Exception as e:
            return False, f"Supabase error: {str(e)}"

    conn = _get_sqlite_conn()
    try:
        conn.execute("""
            INSERT INTO students (fullname, email, password, role)
            VALUES (?, ?, ?, ?)
        """, (fullname, email, hashed_password, role))
        conn.commit()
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
            client.table("students").insert({
                "fullname": fullname,
                "email": email,
                "password": hashed_password,
                "role": role,
                "google_sub": google_sub,
                "profile_picture": profile_picture
            }).execute()
            return True, None
        except Exception as e:
            return False, f"Database error: {str(e)}"

    conn = _get_sqlite_conn()
    try:
        conn.execute("""
            INSERT INTO students (fullname, email, password, role, google_sub, profile_picture)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (fullname, email, hashed_password, role, google_sub, profile_picture))
        conn.commit()
        return True, None
    except sqlite3.IntegrityError as e:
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
        return res.count or 0

    conn = _get_sqlite_conn()
    count = conn.execute("SELECT COUNT(*) FROM students").fetchone()[0]
    conn.close()
    return count

def get_all_students():
    if is_supabase_enabled():
        client = get_supabase_client()
        res = client.table("students").select("id, fullname, email, role, google_sub, profile_picture").order("id", desc=True).execute()
        return res.data or []

    conn = _get_sqlite_conn()
    students = conn.execute("SELECT id, fullname, email, role, google_sub, profile_picture FROM students ORDER BY id DESC").fetchall()
    conn.close()
    return [dict(s) for s in students]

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
