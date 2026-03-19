"""
database/db_operations.py
CRUD helpers for all database tables.
"""

import sqlite3
import os
import sys
from typing import List, Dict, Optional

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from database.db_setup import get_connection


# ═══════════════════════════════════════════════════════════════════════════
# STUDENTS
# ═══════════════════════════════════════════════════════════════════════════

def insert_student(student_id: str, name: str, rfid_id: str,
                   department: str, cls: str) -> None:
    conn = get_connection()
    try:
        conn.execute(
            "INSERT OR IGNORE INTO students VALUES (?,?,?,?,?)",
            (student_id, name, rfid_id, department, cls)
        )
        conn.commit()
    finally:
        conn.close()


def bulk_insert_students(rows: List[tuple]) -> None:
    """rows: list of (student_id, name, rfid_id, department, class)"""
    conn = get_connection()
    try:
        conn.executemany(
            "INSERT OR IGNORE INTO students VALUES (?,?,?,?,?)", rows
        )
        conn.commit()
    finally:
        conn.close()


def get_student_by_rfid(rfid_id: str) -> Optional[sqlite3.Row]:
    conn = get_connection()
    try:
        return conn.execute(
            "SELECT * FROM students WHERE rfid_id = ?", (rfid_id,)
        ).fetchone()
    finally:
        conn.close()


def get_all_students() -> List[sqlite3.Row]:
    conn = get_connection()
    try:
        return conn.execute("SELECT * FROM students").fetchall()
    finally:
        conn.close()


# ═══════════════════════════════════════════════════════════════════════════
# ATTENDANCE
# ═══════════════════════════════════════════════════════════════════════════

def record_attendance(student_id: str, date: str, period: int,
                      timestamp: str, status: str) -> None:
    conn = get_connection()
    try:
        conn.execute(
            """INSERT OR REPLACE INTO attendance
               (student_id, date, period, timestamp, status)
               VALUES (?,?,?,?,?)""",
            (student_id, date, period, timestamp, status)
        )
        conn.commit()
    finally:
        conn.close()


def bulk_insert_attendance(rows: List[tuple]) -> None:
    """rows: list of (student_id, date, period, timestamp, status)"""
    conn = get_connection()
    try:
        conn.executemany(
            """INSERT OR REPLACE INTO attendance
               (student_id, date, period, timestamp, status)
               VALUES (?,?,?,?,?)""",
            rows
        )
        conn.commit()
    finally:
        conn.close()


def get_attendance_dataframe():
    """Returns all attendance joined with student data as a pandas DataFrame."""
    import pandas as pd
    conn = get_connection()
    try:
        df = pd.read_sql_query(
            """SELECT a.*, s.name, s.department, s.class
               FROM attendance a
               JOIN students s USING(student_id)""",
            conn
        )
    finally:
        conn.close()
    return df


def get_student_attendance_summary(student_id: str) -> Dict:
    conn = get_connection()
    try:
        # Only count classes that actually happened (have at least one student present)
        # Total = number of (date, period) combinations that were conducted
        conducted = conn.execute(
            """
            SELECT COUNT(DISTINCT date || '-' || period) 
            FROM attendance 
            WHERE date || '-' || period IN (
                SELECT DISTINCT date || '-' || period 
                FROM attendance 
                WHERE status = 'Present'
            )
            """
        ).fetchone()[0]

        # How many of those conducted classes did THIS student attend
        attended = conn.execute(
            """
            SELECT COUNT(*) FROM attendance 
            WHERE student_id = ? AND status = 'Present'
            """,
            (student_id,)
        ).fetchone()[0]

        missed  = conducted - attended
        pct     = (attended / conducted * 100) if conducted > 0 else 0.0

        return {
            "student_id":           student_id,
            "total_classes":        conducted,
            "attended_classes":     attended,
            "missed_classes":       missed,
            "attendance_percentage": round(pct, 2),
        }
    finally:
        conn.close()

    total    = len(rows)
    attended = sum(1 for r in rows if r["status"] == "Present")
    missed   = total - attended
    pct      = (attended / total * 100) if total > 0 else 0.0
    return {
        "student_id": student_id,
        "total_classes": total,
        "attended_classes": attended,
        "missed_classes": missed,
        "attendance_percentage": round(pct, 2),
    }


# ═══════════════════════════════════════════════════════════════════════════
# WEATHER
# ═══════════════════════════════════════════════════════════════════════════

def insert_weather(date: str, period: int, temperature: float,
                   humidity: float, condition: str) -> None:
    conn = get_connection()
    try:
        conn.execute(
            """INSERT OR REPLACE INTO weather
               (date, period, temperature, humidity, weather_condition)
               VALUES (?,?,?,?,?)""",
            (date, period, temperature, humidity, condition)
        )
        conn.commit()
    finally:
        conn.close()


def bulk_insert_weather(rows: List[tuple]) -> None:
    """rows: list of (date, period, temperature, humidity, weather_condition)"""
    conn = get_connection()
    try:
        conn.executemany(
            """INSERT OR REPLACE INTO weather
               (date, period, temperature, humidity, weather_condition)
               VALUES (?,?,?,?,?)""",
            rows
        )
        conn.commit()
    finally:
        conn.close()


def get_weather_dataframe():
    import pandas as pd
    conn = get_connection()
    try:
        df = pd.read_sql_query("SELECT * FROM weather", conn)
    finally:
        conn.close()
    return df


# ═══════════════════════════════════════════════════════════════════════════
# PREDICTIONS
# ═══════════════════════════════════════════════════════════════════════════

def insert_prediction(student_id: str, probability: float,
                      weather_condition: str, period: int) -> None:
    conn = get_connection()
    try:
        conn.execute(
            """INSERT INTO predictions
               (student_id, predicted_attendance_probability,
                weather_condition, period)
               VALUES (?,?,?,?)""",
            (student_id, probability, weather_condition, period)
        )
        conn.commit()
    finally:
        conn.close()


# ═══════════════════════════════════════════════════════════════════════════
# REPORTS
# ═══════════════════════════════════════════════════════════════════════════

def insert_report(student_id: str, pct: float, total: int, attended: int,
                  missed: int, required: int) -> None:
    conn = get_connection()
    try:
        conn.execute(
            """INSERT INTO reports
               (student_id, attendance_percentage, total_classes,
                attended_classes, missed_classes,
                required_classes_to_reach_75pct)
               VALUES (?,?,?,?,?,?)""",
            (student_id, pct, total, attended, missed, required)
        )
        conn.commit()
    finally:
        conn.close()


def get_reports_dataframe():
    import pandas as pd
    conn = get_connection()
    try:
        df = pd.read_sql_query(
            """SELECT r.*, s.name, s.department, s.class
               FROM reports r JOIN students s USING(student_id)
               ORDER BY r.attendance_percentage ASC""",
            conn
        )
    finally:
        conn.close()
    return df
