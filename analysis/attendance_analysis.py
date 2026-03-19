"""
analysis/attendance_analysis.py
Performs statistical analysis of attendance patterns against weather,
time periods, and student/class breakdowns.
"""

import os
import sys
import pandas as pd
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from database.db_operations import get_attendance_dataframe, get_weather_dataframe
from config import MIN_ATTENDANCE_PCT


# ═══════════════════════════════════════════════════════════════════════════
# Data loader – merge attendance with weather
# ═══════════════════════════════════════════════════════════════════════════

def load_merged_data() -> pd.DataFrame:
    """
    Returns a merged DataFrame:
    attendance + weather joined on (date, period).
    Adds a binary 'present' column (1=Present, 0=Absent).
    """
    att = get_attendance_dataframe()
    wth = get_weather_dataframe()

    if att.empty:
        raise ValueError("No attendance data in database. Run data generator first.")

    merged = att.merge(wth, on=["date", "period"], how="left")
    merged["present"] = (merged["status"] == "Present").astype(int)
    merged["date"]    = pd.to_datetime(merged["date"])
    merged["weekday"] = merged["date"].dt.day_name()
    return merged


# ═══════════════════════════════════════════════════════════════════════════
# Analysis functions
# ═══════════════════════════════════════════════════════════════════════════

def attendance_by_weather(df: pd.DataFrame) -> pd.DataFrame:
    """
    Returns attendance percentage grouped by weather condition.
    """
    result = (
        df.groupby("weather_condition")["present"]
        .agg(["mean", "count"])
        .rename(columns={"mean": "attendance_pct", "count": "total_records"})
        .reset_index()
    )
    result["attendance_pct"] = (result["attendance_pct"] * 100).round(2)
    result.sort_values("attendance_pct", ascending=False, inplace=True)
    return result


def attendance_by_period(df: pd.DataFrame) -> pd.DataFrame:
    """
    Returns attendance percentage grouped by period number.
    """
    result = (
        df.groupby("period")["present"]
        .agg(["mean", "count"])
        .rename(columns={"mean": "attendance_pct", "count": "total_records"})
        .reset_index()
    )
    result["attendance_pct"] = (result["attendance_pct"] * 100).round(2)
    return result


def attendance_by_temperature_band(df: pd.DataFrame,
                                   bins: list = [0, 18, 26, 32, 45]) -> pd.DataFrame:
    """
    Bins temperature into ranges and reports attendance % per band.
    """
    df = df.dropna(subset=["temperature"])
    labels = [f"{bins[i]}–{bins[i+1]}°C" for i in range(len(bins)-1)]
    df["temp_band"] = pd.cut(df["temperature"], bins=bins, labels=labels)
    result = (
        df.groupby("temp_band", observed=True)["present"]
        .agg(["mean", "count"])
        .rename(columns={"mean": "attendance_pct", "count": "total_records"})
        .reset_index()
    )
    result["attendance_pct"] = (result["attendance_pct"] * 100).round(2)
    return result


def attendance_by_student(df: pd.DataFrame) -> pd.DataFrame:
    """
    Returns per-student attendance summary.
    Total classes = only classes that were actually conducted
    (i.e. at least one student was present that day/period).
    """
    # Step 1: Find all (date, period) combinations that were actually conducted
    conducted = (
        df[df["present"] == 1]
        .groupby(["date", "period"])
        .size()
        .reset_index()[["date", "period"]]
    )
    total_conducted = len(conducted)

    # Step 2: For each student, count how many of those they attended
    result = (
        df[df["present"] == 1]
        .groupby(["student_id", "name", "department", "class"])
        .size()
        .reset_index(name="attended_classes")
    )

    result["total_classes"]  = total_conducted
    result["missed_classes"] = result["total_classes"] - result["attended_classes"]
    result["attendance_pct"] = (
        result["attended_classes"] / result["total_classes"] * 100
    ).round(2)

    result.sort_values("attendance_pct", ascending=True, inplace=True)
    return result


def attendance_by_class(df: pd.DataFrame) -> pd.DataFrame:
    """
    Returns per-class attendance percentage.
    """
    result = (
        df.groupby("class")["present"]
        .agg(["mean", "count"])
        .rename(columns={"mean": "attendance_pct", "count": "total_records"})
        .reset_index()
    )
    result["attendance_pct"] = (result["attendance_pct"] * 100).round(2)
    result.sort_values("attendance_pct", ascending=False, inplace=True)
    return result


def post_lunch_analysis(df: pd.DataFrame, lunch_period: int = 5) -> dict:
    """
    Compares attendance before and after the lunch break period.
    """
    pre  = df[df["period"] < lunch_period]
    post = df[df["period"] > lunch_period]
    return {
        "pre_lunch_attendance_pct":  round(pre["present"].mean() * 100, 2),
        "post_lunch_attendance_pct": round(post["present"].mean() * 100, 2),
        "drop_pct": round(
            (pre["present"].mean() - post["present"].mean()) * 100, 2
        ),
    }


def low_attendance_students(df: pd.DataFrame,
                             threshold: float = MIN_ATTENDANCE_PCT) -> pd.DataFrame:
    """
    Returns students whose overall attendance is below threshold.
    """
    by_student = attendance_by_student(df)
    return by_student[by_student["attendance_pct"] < threshold].copy()


def classes_needed_to_reach_75(attended: int, total: int,
                                target: float = 0.75) -> int:
    """
    Calculate how many consecutive future classes a student must attend
    to reach the target attendance percentage.
    Formula: (target * (total + x) - attended) = x
             x = (target * total - attended) / (1 - target)
    Returns 0 if already at or above target.
    """
    current_pct = attended / total if total > 0 else 0
    if current_pct >= target:
        return 0
    x = (target * total - attended) / (1 - target)
    return max(0, int(np.ceil(x)))


def run_full_analysis() -> dict:
    """
    Run all analyses and return results as a dictionary.
    """
    print("[Analysis] Loading and merging data …")
    df = load_merged_data()

    print("[Analysis] Computing attendance breakdowns …")
    results = {
        "by_weather":     attendance_by_weather(df),
        "by_period":      attendance_by_period(df),
        "by_temperature": attendance_by_temperature_band(df),
        "by_student":     attendance_by_student(df),
        "by_class":       attendance_by_class(df),
        "post_lunch":     post_lunch_analysis(df),
        "low_attendance": low_attendance_students(df),
        "raw":            df,
    }

    # Print key insights
    pl = results["post_lunch"]
    print(f"\n[Analysis] Post-lunch attendance drop: "
          f"{pl['pre_lunch_attendance_pct']}% → "
          f"{pl['post_lunch_attendance_pct']}% "
          f"(−{pl['drop_pct']}%)")

    print("\n[Analysis] Attendance by weather condition:")
    print(results["by_weather"].to_string(index=False))

    print(f"\n[Analysis] Students below {MIN_ATTENDANCE_PCT}% threshold: "
          f"{len(results['low_attendance'])}")
    return results
