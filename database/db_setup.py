"""
database/db_setup.py
Creates and initialises the SQLite database schema.
"""

import sqlite3
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from config import DB_PATH, DATA_DIR


def get_connection() -> sqlite3.Connection:
    """Return a connection with foreign-key enforcement enabled."""
    os.makedirs(DATA_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.row_factory = sqlite3.Row
    return conn


def create_tables() -> None:
    """Create all database tables if they do not already exist."""
    conn = get_connection()
    cur  = conn.cursor()

    # ── Students ──────────────────────────────────────────────────────────
    cur.execute("""
        CREATE TABLE IF NOT EXISTS students (
            student_id   TEXT PRIMARY KEY,
            name         TEXT NOT NULL,
            rfid_id      TEXT UNIQUE NOT NULL,
            department   TEXT NOT NULL,
            class        TEXT NOT NULL
        );
    """)

    # ── Attendance ────────────────────────────────────────────────────────
    cur.execute("""
        CREATE TABLE IF NOT EXISTS attendance (
            attendance_id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id    TEXT    NOT NULL REFERENCES students(student_id),
            date          TEXT    NOT NULL,   -- YYYY-MM-DD
            period        INTEGER NOT NULL,
            timestamp     TEXT,               -- ISO-8601 datetime of scan
            status        TEXT    NOT NULL CHECK(status IN ('Present','Absent'))
        );
    """)
    cur.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS uq_att
        ON attendance(student_id, date, period);
    """)

    # ── Weather ───────────────────────────────────────────────────────────
    cur.execute("""
        CREATE TABLE IF NOT EXISTS weather (
            date              TEXT    NOT NULL,
            period            INTEGER NOT NULL,
            temperature       REAL    NOT NULL,
            humidity          REAL    NOT NULL,
            weather_condition TEXT    NOT NULL,
            PRIMARY KEY (date, period)
        );
    """)

    # ── Predictions ───────────────────────────────────────────────────────
    cur.execute("""
        CREATE TABLE IF NOT EXISTS predictions (
            prediction_id                INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id                   TEXT    NOT NULL REFERENCES students(student_id),
            predicted_attendance_probability REAL NOT NULL,
            weather_condition            TEXT    NOT NULL,
            period                       INTEGER NOT NULL,
            created_at                   TEXT    DEFAULT (datetime('now'))
        );
    """)

    # ── Reports ───────────────────────────────────────────────────────────
    cur.execute("""
        CREATE TABLE IF NOT EXISTS reports (
            report_id                        INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id                       TEXT    NOT NULL REFERENCES students(student_id),
            attendance_percentage            REAL    NOT NULL,
            total_classes                    INTEGER NOT NULL,
            attended_classes                 INTEGER NOT NULL,
            missed_classes                   INTEGER NOT NULL,
            required_classes_to_reach_75pct  INTEGER NOT NULL,
            generated_at                     TEXT    DEFAULT (datetime('now'))
        );
    """)

    conn.commit()
    conn.close()
    print("[db_setup] All tables created / verified.")


if __name__ == "__main__":
    create_tables()
