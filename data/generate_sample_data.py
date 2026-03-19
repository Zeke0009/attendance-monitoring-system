"""
data/generate_sample_data.py
Generates realistic fake data:
  - 100 students across departments and classes
  - 6 months of attendance (Jan–Jun 2025, weekdays only)
  - 7 teaching periods per day
  - Randomised attendance patterns correlated with weather
  - Exports students, attendance, weather CSVs and populates the DB
"""

import os
import sys
import csv
import random
import string
from datetime import date, timedelta, datetime

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from config import (
    NUM_STUDENTS, DEPARTMENTS, CLASSES, WEATHER_CONDITIONS,
    TEACHING_PERIODS, DATA_DIR, DB_PATH
)
from database.db_setup import create_tables
from database.db_operations import bulk_insert_students, bulk_insert_attendance, bulk_insert_weather
from weather.weather_loader import simulate_weather_for_date_range

os.makedirs(DATA_DIR, exist_ok=True)
# random.seed(42)
# np.random.seed(42)

# ─── Date range: 6 months ────────────────────────────────────────────────────
START_DATE = date(2025, 1, 6)
END_DATE   = date(2026, 2, 28)


# ─── Fake name pool ───────────────────────────────────────────────────────────
FIRST_NAMES = [
    "Aarav", "Ananya", "Arjun", "Ishaan", "Kiran", "Leela", "Meera",
    "Nisha", "Priya", "Rahul", "Riya", "Rohan", "Sana", "Siddharth",
    "Sneha", "Tanvi", "Varun", "Vikas", "Vikram", "Zara", "Aditya",
    "Akash", "Amrita", "Bhavna", "Chandan", "Deepa", "Divya", "Gaurav",
    "Harish", "Isha", "Jaya", "Karthik", "Kavya", "Lakshmi", "Madhav",
    "Manisha", "Mohan", "Nandita", "Naveen", "Neha", "Nikhil", "Pallavi",
    "Pankaj", "Pooja", "Prakash", "Preethi", "Pritam", "Rajesh", "Ramya",
    "Rashmit", "Rekha", "Rupesh", "Sachin", "Sadhana", "Sahil", "Samir",
    "Sandeep", "Sangita", "Sanjay", "Sapna", "Sarika", "Satish", "Seema",
    "Shailesh", "Shanthi", "Shivam", "Shruti", "Shubham", "Simran",
    "Soumya", "Sreekanth", "Subbulakshmi", "Subhash", "Sudhir", "Sumit",
    "Sunita", "Suresh", "Swetha", "Tarun", "Tejas", "Uday", "Uma",
    "Usha", "Vandana", "Venkat", "Vijay", "Vinay", "Vinitha", "Vivek",
    "Yamini", "Yogesh", "Yuvraj", "Aakash", "Akhilesh", "Alisha",
    "Amey", "Aniket", "Anjali", "Ankita", "Ankit",
]
LAST_NAMES = [
    "Sharma", "Verma", "Patel", "Singh", "Kumar", "Reddy", "Nair",
    "Menon", "Gupta", "Mishra", "Rao", "Joshi", "Iyer", "Pillai",
    "Chaudhari", "Das", "Mehta", "Shah", "Banerjee", "Chatterjee",
    "Sinha", "Pandey", "Tiwari", "Prasad", "Dubey", "Yadav", "Malhotra",
]


def _random_rfid() -> str:
    return "".join(random.choices(string.ascii_uppercase + string.digits, k=10))


def _random_student_id(idx: int) -> str:
    return f"STU{idx:04d}"


# ─── Weather-based attendance probability ─────────────────────────────────────
# Base probability per condition – mirrors real-world patterns
WEATHER_PROB = {
    "Sunny":  0.98,
    "Cloudy": 0.97,
    "Rainy":  0.85,
    "Hot":    0.90,
    "Cold":   0.93,
    "Windy":  0.92,
}

# Period-based multiplier (post-lunch dip)
PERIOD_MULT = {
    1: 1.00,
    2: 1.00,
    3: 0.99,
    4: 0.98,
    6: 0.95,
    7: 0.93,
    8: 0.90,
}


def _attendance_prob(weather: str, period: int, student_base: float) -> float:
    """Combine student baseline, weather probability, and period multiplier."""
    prob = student_base * WEATHER_PROB.get(weather, 0.80) * PERIOD_MULT.get(period, 0.90)
    return min(max(prob, 0.0), 1.0)


# ═══════════════════════════════════════════════════════════════════════════
# Generate students
# ═══════════════════════════════════════════════════════════════════════════

def generate_students(n: int = NUM_STUDENTS) -> list:
    used_rfids = set()
    students   = []
    names_pool = [
        f"{fn} {ln}"
        for fn in random.sample(FIRST_NAMES, min(len(FIRST_NAMES), n))
        for ln in LAST_NAMES
    ][:n]
    if len(names_pool) < n:
        # Fill if needed
        names_pool += [f"Student {i}" for i in range(n - len(names_pool))]

    dept_class_map = {
        "Computer Science":     ["CS-A", "CS-B"],
        "Electronics":          ["EC-A"],
        "Mechanical":           ["ME-A"],
        "Civil":                ["CE-A"],
        "Information Technology": ["IT-A", "IT-B"],
    }

    for i in range(n):
        sid  = _random_student_id(i + 1)
        name = names_pool[i]
        dept = random.choice(DEPARTMENTS)
        cls  = random.choice(dept_class_map[dept])

        rfid = _random_rfid()
        while rfid in used_rfids:
            rfid = _random_rfid()
        used_rfids.add(rfid)

        students.append({
            "student_id": sid,
            "name":       name,
            "rfid_id":    rfid,
            "department": dept,
            "class":      cls,
        })
    return students


# ═══════════════════════════════════════════════════════════════════════════
# Generate attendance + weather
# ═══════════════════════════════════════════════════════════════════════════

def generate_attendance_and_weather(students: list,
                                     start: date = START_DATE,
                                     end:   date = END_DATE) -> tuple:
    """
    Returns (attendance_rows, weather_rows)
    attendance_rows: (student_id, date, period, timestamp, status)
    weather_rows:   (date, period, temperature, humidity, condition)
    """
    # Pre-generate weather for entire date range
    print("[DataGen] Generating weather data …")
    weather_rows = simulate_weather_for_date_range(start, end)

    # Build lookup: {(date, period): condition}
    weather_lookup = {(r[0], r[1]): r[4] for r in weather_rows}

    # Each student has a personal attendance baseline (0.6–0.98)
    baselines = {}
    for s in students:
        if random.random() < 0.70:
            baselines[s["student_id"]] = random.uniform(0.80, 0.99)
        else:
            baselines[s["student_id"]] = random.uniform(0.45, 0.74)

    print("[DataGen] Generating attendance records …")
    att_rows = []
    current  = start
    while current <= end:
        if current.weekday() >= 5:      # skip weekends
            current += timedelta(days=1)
            continue

        date_str = current.isoformat()

        for period in TEACHING_PERIODS:
            weather = weather_lookup.get((date_str, period), "Sunny")

            for student in students:
                sid   = student["student_id"]
                prob  = _attendance_prob(weather, period, baselines[sid])
                present = random.random() < prob

                if present:
                    # Simulate a scan time within the period window
                    hour   = 8 + period
                    minute = random.randint(0, 45)
                    ts     = datetime(current.year, current.month, current.day,
                                      hour, minute).isoformat(timespec="seconds")
                    status = "Present"
                else:
                    ts     = None
                    status = "Absent"

                att_rows.append((sid, date_str, period, ts, status))

        current += timedelta(days=1)

    return att_rows, weather_rows


# ═══════════════════════════════════════════════════════════════════════════
# Export to CSV
# ═══════════════════════════════════════════════════════════════════════════

def export_students_csv(students: list) -> str:
    path = os.path.join(DATA_DIR, "sample_students.csv")
    with open(path, "w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=["student_id","name","rfid_id","department","class"])
        writer.writeheader()
        writer.writerows(students)
    print(f"[DataGen] Students CSV → {path}")
    return path


def export_attendance_csv(att_rows: list) -> str:
    path = os.path.join(DATA_DIR, "sample_attendance.csv")
    with open(path, "w", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["student_id", "date", "period", "timestamp", "status"])
        writer.writerows(att_rows)
    print(f"[DataGen] Attendance CSV → {path}")
    return path


def export_weather_csv(weather_rows: list) -> str:
    path = os.path.join(DATA_DIR, "sample_weather.csv")
    with open(path, "w", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["date","period","temperature","humidity","weather_condition"])
        writer.writerows(weather_rows)
    print(f"[DataGen] Weather CSV → {path}")
    return path


# ═══════════════════════════════════════════════════════════════════════════
# Main
# ═══════════════════════════════════════════════════════════════════════════

def run():
    print("=" * 55)
    import os
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)   # ← deletes old database before generating new data
    print("  SAMPLE DATA GENERATOR")
    print("=" * 55)

    # 1. Ensure DB schema exists
    create_tables()

    # 2. Generate students
    students = generate_students(NUM_STUDENTS)
    print(f"[DataGen] Generated {len(students)} students.")

    # 3. Generate attendance + weather
    att_rows, weather_rows = generate_attendance_and_weather(students)
    print(f"[DataGen] Generated {len(att_rows):,} attendance records.")
    print(f"[DataGen] Generated {len(weather_rows):,} weather records.")

    # 4. Load into DB
    print("[DataGen] Inserting into database …")
    student_tuples = [
        (s["student_id"], s["name"], s["rfid_id"], s["department"], s["class"])
        for s in students
    ]
    bulk_insert_students(student_tuples)
    bulk_insert_attendance(att_rows)
    bulk_insert_weather(weather_rows)

    # 5. Export CSVs
    export_students_csv(students)
    export_attendance_csv(att_rows)
    export_weather_csv(weather_rows)

    print("\n[DataGen] ✓ Data generation complete!")
    print(f"          Database: {os.path.join(DATA_DIR, 'attendance.db')}")


if __name__ == "__main__":
    run()
