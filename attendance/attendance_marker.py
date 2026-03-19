"""
attendance/attendance_marker.py
Core business logic for marking attendance:
  • Resolves RFID → student
  • Determines current period from system clock (or an explicit override)
  • Writes Present / Absent records to the database
  • Auto-marks Absent for students who did not scan before a period closes
"""

import os
import sys
from datetime import datetime, date, time as dtime, timedelta
from typing import Optional, List

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from config import PERIODS, TEACHING_PERIODS
from database.db_operations import (
    get_student_by_rfid,
    get_all_students,
    record_attendance,
    bulk_insert_attendance,
)


# ═══════════════════════════════════════════════════════════════════════════
# Period helpers
# ═══════════════════════════════════════════════════════════════════════════

def _parse_time(hhmm: str) -> dtime:
    """Convert 'HH:MM' string to datetime.time."""
    h, m = map(int, hhmm.split(":"))
    return dtime(h, m)


def get_current_period(at: Optional[datetime] = None) -> Optional[dict]:
    """Return the PERIODS entry that covers the given datetime, or None."""
    at = at or datetime.now()
    t  = at.time()
    for p in PERIODS:
        if _parse_time(p["start"]) <= t <= _parse_time(p["end"]):
            return p
    return None


def get_period_by_number(period_num: int) -> Optional[dict]:
    """Return a period dict by its integer period number."""
    for p in PERIODS:
        if p["period"] == period_num:
            return p
    return None


# ═══════════════════════════════════════════════════════════════════════════
# Mark Present on RFID scan
# ═══════════════════════════════════════════════════════════════════════════

def mark_present_from_rfid(rfid_id: str,
                            scan_time: Optional[datetime] = None) -> dict:
    """
    Called when an RFID card is scanned.
    Returns a result dict with keys: success, student, period, message.
    """
    scan_time = scan_time or datetime.now()
    result    = {"success": False, "student": None, "period": None, "message": ""}

    # 1. Resolve student
    student = get_student_by_rfid(rfid_id)
    if not student:
        result["message"] = f"Unknown RFID: {rfid_id}"
        return result

    result["student"] = dict(student)

    # 2. Resolve period
    period_info = get_current_period(scan_time)
    if not period_info:
        result["message"] = (
            f"No active period at {scan_time.strftime('%H:%M')} "
            f"for student {student['name']}"
        )
        return result

    if period_info["period"] not in TEACHING_PERIODS:
        result["message"] = f"Lunch break – no attendance required."
        return result

    result["period"] = period_info

    # 3. Record attendance
    record_attendance(
        student_id = student["student_id"],
        date       = scan_time.date().isoformat(),
        period     = period_info["period"],
        timestamp  = scan_time.isoformat(timespec="seconds"),
        status     = "Present",
    )

    result["success"] = True
    result["message"] = (
        f"✓ {student['name']} marked PRESENT – "
        f"{period_info['name']} on {scan_time.date()}"
    )
    return result


# ═══════════════════════════════════════════════════════════════════════════
# Auto-mark Absent for students who did not scan
# ═══════════════════════════════════════════════════════════════════════════

def auto_mark_absent_for_period(period_num: int,
                                 for_date: Optional[date] = None) -> int:
    """
    After a period ends, mark Absent for every student who has no Present
    record for that period on the given date.
    Returns the number of Absent records inserted.
    """
    for_date  = for_date or date.today()
    date_str  = for_date.isoformat()
    all_students = get_all_students()

    absent_rows = []
    for s in all_students:
        absent_rows.append((
            s["student_id"],
            date_str,
            period_num,
            None,          # no timestamp (did not scan)
            "Absent",
        ))

    # bulk_insert uses INSERT OR REPLACE; existing Present records are kept
    # because we need to avoid overwriting a Present with Absent.
    # Use a filtered insert instead:
    from database.db_setup import get_connection
    conn = get_connection()
    count = 0
    try:
        for row in absent_rows:
            sid, d, p, ts, status = row
            # Only insert if no record exists yet for this student/date/period
            existing = conn.execute(
                "SELECT 1 FROM attendance WHERE student_id=? AND date=? AND period=?",
                (sid, d, p)
            ).fetchone()
            if not existing:
                conn.execute(
                    """INSERT INTO attendance
                       (student_id, date, period, timestamp, status)
                       VALUES (?,?,?,?,?)""",
                    (sid, d, p, ts, status)
                )
                count += 1
        conn.commit()
    finally:
        conn.close()

    print(f"[AttendanceMarker] Auto-marked {count} absences – "
          f"Period {period_num} on {date_str}")
    return count


# ═══════════════════════════════════════════════════════════════════════════
# Bulk import (used by data generator)
# ═══════════════════════════════════════════════════════════════════════════

def bulk_load_attendance(rows: List[tuple]) -> None:
    """
    Direct bulk insert of attendance rows.
    rows: [(student_id, date_str, period, timestamp_str, status), ...]
    """
    bulk_insert_attendance(rows)
    print(f"[AttendanceMarker] Bulk loaded {len(rows)} attendance records.")
