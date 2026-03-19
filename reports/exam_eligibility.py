"""
reports/exam_eligibility.py
Determines which students are eligible to sit the upcoming exam
based on their attendance percentage.

Rule:
    attendance >= 75%  →  ELIGIBLE
    attendance <  75%  →  NOT ELIGIBLE
"""

import os
import sys
from datetime import datetime

import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from config import REPORT_DIR, MIN_ATTENDANCE_PCT
from analysis.attendance_analysis import (
    load_merged_data,
    attendance_by_student,
    classes_needed_to_reach_75,
)

os.makedirs(REPORT_DIR, exist_ok=True)


# ═══════════════════════════════════════════════════════════════════════════
# Core eligibility logic
# ═══════════════════════════════════════════════════════════════════════════

def get_exam_eligibility(total_classes_in_year: int = 200) -> pd.DataFrame:
    """
    Returns a DataFrame with every student's exam eligibility status.
    Accurately calculates if a student can still reach 75% 
    from remaining classes.
    """
    df   = load_merged_data()
    by_s = attendance_by_student(df)

    # ── How many classes are left ─────────────────────────────────────────
    classes_done      = int(by_s["total_classes"].max())
    classes_remaining = max(0, total_classes_in_year - classes_done)

    # ── Current eligibility ───────────────────────────────────────────────
    by_s["eligible"] = by_s["attendance_pct"] >= MIN_ATTENDANCE_PCT
    by_s["status"]   = by_s["eligible"].map({
        True:  "✅ ELIGIBLE",
        False: "❌ NOT ELIGIBLE",
    })

    # ── Classes needed to reach 75% right now ────────────────────────────
    by_s["classes_needed"] = by_s.apply(
        lambda r: classes_needed_to_reach_75(
            int(r["attended_classes"]), int(r["total_classes"])
        ) if not r["eligible"] else 0,
        axis=1,
    )

    # ── What happens if they attend ALL remaining classes ─────────────────
    by_s["classes_remaining"]    = classes_remaining
    by_s["attended_if_perfect"]  = by_s["attended_classes"] + classes_remaining
    by_s["total_if_perfect"]     = by_s["total_classes"] + classes_remaining
    by_s["pct_if_perfect"]       = (
        by_s["attended_if_perfect"] / by_s["total_if_perfect"] * 100
    ).round(2)

    # ── Can they recover? ─────────────────────────────────────────────────
    # A student can recover if:
    # 1. They are currently below 75%  AND
    # 2. Attending all remaining classes would push them to 75% or above
    by_s["can_recover"] = (
        (~by_s["eligible"]) &
        (by_s["pct_if_perfect"] >= MIN_ATTENDANCE_PCT)
    )

    # ── How many of the remaining classes must they attend (minimum) ──────
    # Some students don't need to attend ALL remaining — just most of them
    def min_classes_to_attend(attended, total, remaining):
        """
        Find minimum remaining classes needed to reach 75%.
        Returns how many out of 'remaining' they must attend.
        """
        target = MIN_ATTENDANCE_PCT / 100
        for x in range(remaining + 1):
            new_att   = attended + x
            new_total = total + remaining
            if new_total > 0 and new_att / new_total >= target:
                return x
        return remaining + 1  # impossible

    by_s["min_remaining_to_attend"] = by_s.apply(
        lambda r: min_classes_to_attend(
            int(r["attended_classes"]),
            int(r["total_classes"]),
            classes_remaining,
        ) if not r["eligible"] else 0,
        axis=1,
    )

    # ── Recovery status label ─────────────────────────────────────────────
    by_s["recovery_status"] = by_s.apply(
        lambda r: (
            "✅ Already Eligible"   if r["eligible"]
            else "🟡 Can Reach 75%" if r["can_recover"]
            else "🔴 Cannot Reach 75%"
        ),
        axis=1,
    )

    return by_s.sort_values("attendance_pct", ascending=True)

def get_summary(df: pd.DataFrame) -> dict:
    """Returns summary counts."""
    total        = len(df)
    eligible     = int(df["eligible"].sum())
    can_recover  = int(df["can_recover"].sum()) if "can_recover" in df.columns else 0
    hopeless     = total - eligible - can_recover
    return {
        "total":        total,
        "eligible":     eligible,
        "not_eligible": total - eligible,
        "can_recover":  can_recover,
        "hopeless":     hopeless,
        "eligible_pct": round(eligible / total * 100, 1),
    }

# ═══════════════════════════════════════════════════════════════════════════
# TXT Report
# ═══════════════════════════════════════════════════════════════════════════

def generate_eligibility_txt(df: pd.DataFrame, exam_name: str = "Final Exam") -> str:
    summary  = get_summary(df)
    ts       = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    not_elig = df[~df["eligible"]]
    elig     = df[df["eligible"]]

    lines = [
        "=" * 70,
        "   AUTOMATED ATTENDANCE MONITORING SYSTEM",
        f"   EXAM ELIGIBILITY REPORT — {exam_name.upper()}",
        "=" * 70,
        f"   Generated On  : {ts}",
        f"   Threshold     : {MIN_ATTENDANCE_PCT:.0f}%",
        "-" * 70,
        f"   Total Students    : {summary['total']}",
        f"   ✅ Eligible        : {summary['eligible']} ({summary['eligible_pct']}%)",
        f"   ❌ Not Eligible    : {summary['not_eligible']} ({100 - summary['eligible_pct']}%)",
        "=" * 70,
        "",
        "❌ STUDENTS NOT ELIGIBLE FOR EXAM",
        "-" * 70,
        f"{'No.':<5} {'Student ID':<12} {'Name':<20} {'Dept':<22} {'Att%':<8} {'Classes Needed'}",
        "-" * 70,
    ]

    for i, (_, row) in enumerate(not_elig.iterrows(), 1):
        lines.append(
            f"{i:<5} {row['student_id']:<12} {row['name']:<20} "
            f"{row['department']:<22} {row['attendance_pct']:<8.1f} "
            f"{int(row['classes_needed'])} more classes needed"
        )

    lines += [
        "",
        "=" * 70,
        "✅ STUDENTS ELIGIBLE FOR EXAM",
        "-" * 70,
        f"{'No.':<5} {'Student ID':<12} {'Name':<20} {'Dept':<22} {'Att%'}",
        "-" * 70,
    ]

    for i, (_, row) in enumerate(elig.iterrows(), 1):
        lines.append(
            f"{i:<5} {row['student_id']:<12} {row['name']:<20} "
            f"{row['department']:<22} {row['attendance_pct']:.1f}%"
        )

    lines += ["", "=" * 70]

    content  = "\n".join(lines)
    filename = f"exam_eligibility_{exam_name.replace(' ', '_')}_{datetime.now().strftime('%Y%m%d')}.txt"
    path     = os.path.join(REPORT_DIR, filename)
    with open(path, "w") as fh:
        fh.write(content)

    print(f"[Eligibility] TXT report saved → {path}")
    return path


# ═══════════════════════════════════════════════════════════════════════════
# CSV Report
# ═══════════════════════════════════════════════════════════════════════════

def generate_eligibility_csv(df: pd.DataFrame, exam_name: str = "Final Exam") -> str:
    out = df[[
        "student_id", "name", "department", "class",
        "total_classes", "attended_classes", "missed_classes",
        "attendance_pct", "status", "classes_needed"
    ]].copy()

    filename = f"exam_eligibility_{exam_name.replace(' ', '_')}_{datetime.now().strftime('%Y%m%d')}.csv"
    path     = os.path.join(REPORT_DIR, filename)
    out.to_csv(path, index=False)
    print(f"[Eligibility] CSV report saved → {path}")
    return path


# ═══════════════════════════════════════════════════════════════════════════
# Entry point
# ═══════════════════════════════════════════════════════════════════════════

def run_eligibility_report(exam_name: str = "Final Exam") -> dict:
    print(f"\n[Eligibility] Generating exam eligibility report for: {exam_name}")
    df      = get_exam_eligibility()
    summary = get_summary(df)

    txt_path = generate_eligibility_txt(df, exam_name)
    csv_path = generate_eligibility_csv(df, exam_name)

    print(f"\n[Eligibility] ── SUMMARY ──────────────────────────")
    print(f"  Total Students  : {summary['total']}")
    print(f"  ✅ Eligible      : {summary['eligible']}")
    print(f"  ❌ Not Eligible  : {summary['not_eligible']}")
    print(f"────────────────────────────────────────────────────")

    return {
        "dataframe":    df,
        "summary":      summary,
        "txt_path":     txt_path,
        "csv_path":     csv_path,
    }


if __name__ == "__main__":
    run_eligibility_report()