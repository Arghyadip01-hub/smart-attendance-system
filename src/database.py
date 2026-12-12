"""SQLite data access for the Smart Attendance System."""
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
import sqlite3
import struct
from typing import Iterator

ROOT = Path(__file__).resolve().parents[1]
DB_DIR = ROOT / "database"
DB_PATH = DB_DIR / "attendance.db"


@contextmanager
def get_connection() -> Iterator[sqlite3.Connection]:
    DB_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=10)
    try:
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        with conn:
            yield conn
    finally:
        conn.close()


def init_db():
    with get_connection() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL COLLATE NOCASE UNIQUE,
            registered_on TEXT NOT NULL,
            student_code TEXT,
            photo_path TEXT,
            face_encoding BLOB
        )""")
        student_columns = {row["name"] for row in conn.execute("PRAGMA table_info(students)")}
        for column, definition in (
            ("student_code", "TEXT"),
            ("photo_path", "TEXT"),
            ("face_encoding", "BLOB"),
        ):
            if column not in student_columns:
                conn.execute(f"ALTER TABLE students ADD COLUMN {column} {definition}")
        conn.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_students_student_code "
            "ON students(student_code) WHERE student_code IS NOT NULL"
        )
        conn.execute("""CREATE TABLE IF NOT EXISTS attendance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            date TEXT NOT NULL,
            time TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Present',
            UNIQUE(student_id, date),
            FOREIGN KEY(student_id) REFERENCES students(id) ON DELETE CASCADE
        )""")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_attendance_date ON attendance(date)")


def add_student(
    name: str,
    student_code: str | None = None,
    photo_path: str | None = None,
    face_encoding: list[float] | None = None,
) -> bool:
    name = " ".join(name.strip().split())
    if not name:
        raise ValueError("Student name cannot be empty.")
    if student_code is not None:
        student_code = student_code.strip().upper()
    encoding_blob = None
    if face_encoding is not None:
        if len(face_encoding) != 128:
            raise ValueError("Face encoding must contain 128 values.")
        encoding_blob = struct.pack("128d", *face_encoding)
    with get_connection() as conn:
        cur = conn.execute(
            "INSERT OR IGNORE INTO students"
            "(name, registered_on, student_code, photo_path, face_encoding) "
            "VALUES (?, ?, ?, ?, ?)",
            (name, datetime.now().strftime("%Y-%m-%d"), student_code, photo_path, encoding_blob),
        )
        return cur.rowcount == 1


def get_student_by_name(name: str):
    with get_connection() as conn:
        row = conn.execute(
            "SELECT id, name, student_code, photo_path, face_encoding "
            "FROM students WHERE name = ? COLLATE NOCASE",
            (name.strip(),),
        ).fetchone()
        return dict(row) if row else None


def decode_face_encoding(encoding_blob: bytes) -> list[float]:
    if len(encoding_blob) != struct.calcsize("128d"):
        raise ValueError("Stored face encoding is invalid.")
    return list(struct.unpack("128d", encoding_blob))


def mark_student_attendance(student_id: int) -> bool:
    now = datetime.now()
    with get_connection() as conn:
        student = conn.execute("SELECT id, name FROM students WHERE id = ?", (student_id,)).fetchone()
        if student is None:
            return False
        cur = conn.execute(
            "INSERT OR IGNORE INTO attendance(student_id, name, date, time, status) "
            "VALUES (?, ?, ?, ?, 'Present')",
            (student["id"], student["name"], now.strftime("%Y-%m-%d"), now.strftime("%H:%M:%S")),
        )
        return cur.rowcount == 1


def mark_attendance(name: str) -> bool:
    """Mark once per student per day. Returns False if already marked/not registered."""
    now = datetime.now()
    with get_connection() as conn:
        student = conn.execute("SELECT id, name FROM students WHERE name = ? COLLATE NOCASE", (name,)).fetchone()
        if student is None:
            return False
        cur = conn.execute(
            "INSERT OR IGNORE INTO attendance(student_id, name, date, time, status) VALUES (?, ?, ?, ?, 'Present')",
            (student["id"], student["name"], now.strftime("%Y-%m-%d"), now.strftime("%H:%M:%S")),
        )
        return cur.rowcount == 1


def get_all_attendance():
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT a.name, s.student_code, a.date, a.time, a.status, s.photo_path "
            "FROM attendance a JOIN students s ON s.id = a.student_id "
            "ORDER BY a.date DESC, a.time DESC"
        ).fetchall()
        return [dict(row) for row in rows]


def get_attendance_by_date(date_str: str):
    # Validate date rather than passing malformed input into the query.
    datetime.strptime(date_str, "%Y-%m-%d")
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT a.name, s.student_code, a.date, a.time, a.status, s.photo_path "
            "FROM attendance a JOIN students s ON s.id = a.student_id "
            "WHERE a.date = ? ORDER BY a.time DESC",
            (date_str,),
        ).fetchall()
        return [dict(row) for row in rows]


def get_all_students():
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT name, student_code, registered_on, photo_path FROM students ORDER BY name"
        ).fetchall()
        return [dict(row) for row in rows]


def get_absent_students(date_str: str):
    datetime.strptime(date_str, "%Y-%m-%d")
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT s.name, s.student_code, ? AS date, '--' AS time, "
            "'Absent' AS status, s.photo_path "
            "FROM students s LEFT JOIN attendance a "
            "ON a.student_id = s.id AND a.date = ? "
            "WHERE s.registered_on <= ? AND a.id IS NULL "
            "ORDER BY s.name",
            (date_str, date_str, date_str),
        ).fetchall()
        return [dict(row) for row in rows]


def get_today_count():
    today = datetime.now().strftime("%Y-%m-%d")
    with get_connection() as conn:
        return conn.execute(
            "SELECT COUNT(*) FROM attendance WHERE date = ? AND status = 'Present'", (today,)
        ).fetchone()[0]
