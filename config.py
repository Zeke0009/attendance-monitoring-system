"""
config.py - Central configuration for the Attendance Monitoring System
"""

import os

# ─── Paths ───────────────────────────────────────────────────────────────────
BASE_DIR    = os.path.dirname(os.path.abspath(__file__))
DB_PATH     = os.path.join(BASE_DIR, "data", "attendance.db")
DATA_DIR    = os.path.join(BASE_DIR, "data")
OUTPUT_DIR  = os.path.join(BASE_DIR, "outputs")
REPORT_DIR  = os.path.join(OUTPUT_DIR, "reports")
CHART_DIR   = os.path.join(OUTPUT_DIR, "charts")
MODEL_DIR   = os.path.join(OUTPUT_DIR, "models")

# ─── Attendance Rules ────────────────────────────────────────────────────────
MIN_ATTENDANCE_PCT = 75.0          # Below this triggers a low-attendance report

# ─── School Periods ──────────────────────────────────────────────────────────
PERIODS = [
    {"period": 1, "name": "Period 1",      "start": "08:00", "end": "08:50"},
    {"period": 2, "name": "Period 2",      "start": "08:55", "end": "09:45"},
    {"period": 3, "name": "Period 3",      "start": "09:50", "end": "10:40"},
    {"period": 4, "name": "Period 4",      "start": "10:45", "end": "11:35"},
    {"period": 5, "name": "Lunch Break",   "start": "11:35", "end": "12:15"},
    {"period": 6, "name": "Period 5",      "start": "12:20", "end": "13:10"},
    {"period": 7, "name": "Period 6",      "start": "13:15", "end": "14:05"},
    {"period": 8, "name": "Period 7",      "start": "14:10", "end": "15:00"},
]

TEACHING_PERIODS = [p["period"] for p in PERIODS if "Lunch" not in p["name"]]

# ─── Weather ─────────────────────────────────────────────────────────────────
WEATHER_CONDITIONS = ["Sunny", "Cloudy", "Rainy", "Hot", "Cold", "Windy"]

# ─── Departments / Classes ───────────────────────────────────────────────────
DEPARTMENTS = ["Computer Science", "Electronics", "Mechanical", "Civil", "Information Technology"]
CLASSES     = ["CS-A", "CS-B", "EC-A", "ME-A", "CE-A", "IT-A", "IT-B"]

# ─── Simulation ──────────────────────────────────────────────────────────────
NUM_STUDENTS          = 100
SIMULATION_MONTHS     = 9           # months of historical data
RFID_SCAN_INTERVAL_S  = 0.05        # seconds between simulated scans (demo speed)
