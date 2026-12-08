import os
import sqlite3
from werkzeug.security import generate_password_hash

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATABASE_PATH = os.environ.get("DATABASE_PATH", os.path.join(BASE_DIR, "hostel.db"))


def get_db_connection():
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def init_db():
    connection = get_db_connection()

    try:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT NOT NULL,
                matric_number TEXT UNIQUE,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'student',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS exit_requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id),
                destination TEXT NOT NULL,
                reason TEXT NOT NULL,
                departure TEXT NOT NULL,
                expected_return TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Pending',
                admin_reason TEXT,
                actual_departure TEXT,
                actual_return TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        connection.commit()

    finally:
        connection.close()


def ensure_admin():
    """Create the admin from environment variables. The name is refreshed on every start."""
    email = os.environ.get("ADMIN_EMAIL")
    password = os.environ.get("ADMIN_PASSWORD")
    name = os.environ.get("ADMIN_NAME", "Admin")

    if not email or not password:
        return

    connection = get_db_connection()

    try:
        connection.execute("""
            INSERT INTO users (full_name, email, password_hash, role)
            VALUES (?, ?, ?, 'admin')
            ON CONFLICT(email) DO UPDATE SET full_name = excluded.full_name
        """, (name, email.strip().lower(), generate_password_hash(password)))

        connection.commit()

    except sqlite3.IntegrityError:
        pass

    finally:
        connection.close()


def ensure_student():
    """Create the test student from environment variables. The name is refreshed on every start."""
    email = os.environ.get("STUDENT_EMAIL")
    password = os.environ.get("STUDENT_PASSWORD")
    name = os.environ.get("STUDENT_NAME", "Student")
    matric = os.environ.get("STUDENT_MATRIC", "STU0001")

    if not email or not password:
        return

    connection = get_db_connection()

    try:
        connection.execute("""
            INSERT INTO users (full_name, matric_number, email, password_hash, role)
            VALUES (?, ?, ?, ?, 'student')
            ON CONFLICT(email) DO UPDATE SET full_name = excluded.full_name
        """, (name, matric, email.strip().lower(), generate_password_hash(password)))

        connection.commit()

    except sqlite3.IntegrityError:
        pass

    finally:
        connection.close()
