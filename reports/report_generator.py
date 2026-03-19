"""
reports/report_generator.py
Generates:
  1. Per-student low-attendance reports  (TXT + CSV)
  2. Full class report CSV
  3. Optional PDF summary
Saves all files to REPORT_DIR.
"""

import os
import sys
import csv
from datetime import datetime

import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from config import REPORT_DIR, MIN_ATTENDANCE_PCT
from database.db_operations import (
    get_all_students,
    get_student_attendance_summary,
    insert_report,
)
from analysis.attendance_analysis import (
    attendance_by_student,
    classes_needed_to_reach_75,
    load_merged_data,
)

os.makedirs(REPORT_DIR, exist_ok=True)


# ═══════════════════════════════════════════════════════════════════════════
# Individual student TXT report
# ═══════════════════════════════════════════════════════════════════════════

def _student_txt_report(student: dict, summary: dict, needed: int) -> str:
    pct     = summary["attendance_percentage"]
    status  = "⚠  BELOW THRESHOLD" if pct < MIN_ATTENDANCE_PCT else "✓  SATISFACTORY"
    ts      = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    lines = [
        "=" * 62,
        "   AUTOMATED ATTENDANCE MONITORING SYSTEM",
        "   Individual Student Attendance Report",
        "=" * 62,
        f"   Report Generated : {ts}",
        "-" * 62,
        f"   Student ID        : {student['student_id']}",
        f"   Student Name      : {student['name']}",
        f"   Department        : {student['department']}",
        f"   Class             : {student['class']}",
        "-" * 62,
        f"   Total Classes     : {summary['total_classes']}",
        f"   Attended          : {summary['attended_classes']}",
        f"   Missed            : {summary['missed_classes']}",
        f"   Attendance %      : {pct:.2f}%",
        f"   Status            : {status}",
        "-" * 62,
    ]

    if pct < MIN_ATTENDANCE_PCT:
        lines += [
            f"   RECOVERY PLAN",
            f"   To reach {MIN_ATTENDANCE_PCT:.0f}%, you must attend the next",
            f"   {needed} consecutive classes without any absence.",
            f"",
            f"   Formula:",
            f"   (0.75 × (total + x) – attended) = x",
            f"   x = ({MIN_ATTENDANCE_PCT/100:.2f} × {summary['total_classes']} "
            f"– {summary['attended_classes']}) / (1 – {MIN_ATTENDANCE_PCT/100:.2f})",
            f"   x ≈ {needed}",
    ]
    else:
        lines.append(
            f"   No action required – attendance meets the "
            f"{MIN_ATTENDANCE_PCT:.0f}% minimum."
        )

    lines.append("=" * 62)
    return "\n".join(lines)


def generate_student_report(student_id: str) -> str:
    """
    Generate a TXT report for one student.
    Returns the file path.
    """
    students = {s["student_id"]: dict(s) for s in get_all_students()}
    if student_id not in students:
        raise ValueError(f"Student {student_id} not found.")

    student = students[student_id]
    summary = get_student_attendance_summary(student_id)
    needed  = classes_needed_to_reach_75(
        summary["attended_classes"], summary["total_classes"]
    )

    # Persist to DB
    insert_report(
        student_id = student_id,
        pct        = summary["attendance_percentage"],
        total      = summary["total_classes"],
        attended   = summary["attended_classes"],
        missed     = summary["missed_classes"],
        required   = needed,
    )

    content   = _student_txt_report(student, summary, needed)
    safe_name = student["name"].replace(" ", "_")
    filename  = f"report_{student_id}_{safe_name}.txt"
    path      = os.path.join(REPORT_DIR, filename)

    with open(path, "w") as fh:
        fh.write(content)

    return path


# ═══════════════════════════════════════════════════════════════════════════
# Bulk low-attendance reports
# ═══════════════════════════════════════════════════════════════════════════

def generate_low_attendance_reports() -> list:
    """
    Find all students below MIN_ATTENDANCE_PCT and generate
    individual TXT reports + one combined CSV.
    Returns list of generated file paths.
    """
    print("[Reports] Scanning for students below attendance threshold …")
    df    = load_merged_data()
    by_s  = attendance_by_student(df)
    low   = by_s[by_s["attendance_pct"] < MIN_ATTENDANCE_PCT]

    if low.empty:
        print("[Reports] No students below threshold – no reports generated.")
        return []

    students_map = {s["student_id"]: dict(s) for s in get_all_students()}
    paths = []

    for _, row in low.iterrows():
        sid     = row["student_id"]
        student = students_map.get(sid, {})
        summary = {
            "attendance_percentage": row["attendance_pct"],
            "total_classes":        int(row["total_classes"]),
            "attended_classes":     int(row["attended_classes"]),
            "missed_classes":       int(row["missed_classes"]),
        }
        needed = classes_needed_to_reach_75(
            summary["attended_classes"], summary["total_classes"]
        )
        insert_report(
            student_id = sid,
            pct        = summary["attendance_percentage"],
            total      = summary["total_classes"],
            attended   = summary["attended_classes"],
            missed     = summary["missed_classes"],
            required   = needed,
        )

        content   = _student_txt_report(student, summary, needed)
        safe_name = student.get("name", sid).replace(" ", "_")
        filename  = f"low_report_{sid}_{safe_name}.txt"
        path      = os.path.join(REPORT_DIR, filename)
        with open(path, "w") as fh:
            fh.write(content)
        paths.append(path)

    print(f"[Reports] Generated {len(paths)} low-attendance TXT reports.")

    # ── Combined CSV ──────────────────────────────────────────────────────
    csv_path = generate_full_csv_report(by_s)
    paths.append(csv_path)
    return paths


# ═══════════════════════════════════════════════════════════════════════════
# Full CSV report
# ═══════════════════════════════════════════════════════════════════════════

def generate_full_csv_report(by_student_df: pd.DataFrame = None) -> str:
    """
    Write a CSV with full attendance summary for every student.
    """
    if by_student_df is None:
        df = load_merged_data()
        by_student_df = attendance_by_student(df)

    by_student_df = by_student_df.copy()
    by_student_df["classes_needed_for_75pct"] = by_student_df.apply(
        lambda r: classes_needed_to_reach_75(
            int(r["attended_classes"]), int(r["total_classes"])
        ),
        axis=1,
    )
    by_student_df["below_threshold"] = (
        by_student_df["attendance_pct"] < MIN_ATTENDANCE_PCT
    )

    ts       = datetime.now().strftime("%Y%m%d_%H%M%S")
    csv_path = os.path.join(REPORT_DIR, f"full_attendance_report_{ts}.csv")
    by_student_df.to_csv(csv_path, index=False)
    print(f"[Reports] Full CSV saved → {csv_path}")
    return csv_path


# ═══════════════════════════════════════════════════════════════════════════
# Optional PDF summary (requires reportlab)
# ═══════════════════════════════════════════════════════════════════════════

def generate_pdf_summary(by_student_df: pd.DataFrame = None) -> str:
    """
    Generate a PDF summary report using reportlab.
    Falls back gracefully if reportlab is not installed.
    """
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.lib import colors
        from reportlab.platypus import (
            SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
        )
        from reportlab.lib.styles import getSampleStyleSheet
    except ImportError:
        print("[Reports] reportlab not installed – skipping PDF generation.")
        print("          pip install reportlab  to enable PDF output.")
        return ""

    if by_student_df is None:
        df = load_merged_data()
        by_student_df = attendance_by_student(df)

    ts       = datetime.now().strftime("%Y%m%d_%H%M%S")
    pdf_path = os.path.join(REPORT_DIR, f"attendance_summary_{ts}.pdf")

    doc    = SimpleDocTemplate(pdf_path, pagesize=A4)
    styles = getSampleStyleSheet()
    story  = []

    story.append(Paragraph("Automated Attendance Monitoring System", styles["Title"]))
    story.append(Paragraph(
        f"Attendance Summary Report – Generated {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        styles["Normal"]
    ))
    story.append(Spacer(1, 20))

    low = by_student_df[by_student_df["attendance_pct"] < MIN_ATTENDANCE_PCT]
    story.append(Paragraph(
        f"Students below {MIN_ATTENDANCE_PCT:.0f}% threshold: {len(low)} / {len(by_student_df)}",
        styles["Heading2"]
    ))
    story.append(Spacer(1, 10))

    # Table header
    headers   = ["Student ID", "Name", "Dept", "Class",
                  "Total", "Attended", "Missed", "Att %"]
    table_data = [headers]
    for _, r in by_student_df.head(50).iterrows():   # PDF: top 50
        table_data.append([
            r["student_id"], r["name"], r["department"], r["class"],
            int(r["total_classes"]), int(r["attended_classes"]),
            int(r["missed_classes"]), f"{r['attendance_pct']:.1f}%"
        ])

    tbl = Table(table_data, repeatRows=1)
    tbl.setStyle(TableStyle([
        ("BACKGROUND",  (0, 0), (-1, 0),  colors.HexColor("#2c3e50")),
        ("TEXTCOLOR",   (0, 0), (-1, 0),  colors.white),
        ("FONTNAME",    (0, 0), (-1, 0),  "Helvetica-Bold"),
        ("FONTSIZE",    (0, 0), (-1, -1), 8),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#ecf0f1")]),
        ("GRID",        (0, 0), (-1, -1), 0.5, colors.grey),
        ("ALIGN",       (4, 1), (-1, -1), "CENTER"),
    ]))
    story.append(tbl)
    doc.build(story)
    print(f"[Reports] PDF saved → {pdf_path}")
    return pdf_path
