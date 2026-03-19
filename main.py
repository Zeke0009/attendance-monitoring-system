"""
main.py
Entry point for the Automated Student Attendance Monitoring
and Predictive Analysis System.

Usage:
    python main.py                  # Full pipeline (setup → analysis → reports)
    python main.py --demo-rfid      # Run RFID scan simulation
    python main.py --predict        # Run attendance predictions
    python main.py --reports-only   # Regenerate reports from existing data
"""

import argparse
import os
import sys

# ─── Project root on PYTHONPATH ───────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)

from config import DB_PATH, MODEL_DIR, REPORT_DIR, CHART_DIR

# ─── Ensure output directories exist ─────────────────────────────────────────
for d in [REPORT_DIR, CHART_DIR, MODEL_DIR]:
    os.makedirs(d, exist_ok=True)


# ═══════════════════════════════════════════════════════════════════════════
# Pipeline steps
# ═══════════════════════════════════════════════════════════════════════════

def step_setup_database():
    print("\n" + "═" * 55)
    print("  STEP 1: Database Initialisation")
    print("═" * 55)
    from database.db_setup import create_tables
    create_tables()


def step_generate_data():
    print("\n" + "═" * 55)
    print("  STEP 2: Sample Data Generation")
    print("═" * 55)
    from data.generate_sample_data import run
    run()


def step_analysis_and_charts():
    print("\n" + "═" * 55)
    print("  STEP 3: Attendance Analysis & Visualisations")
    print("═" * 55)
    from analysis.attendance_analysis import run_full_analysis
    from analysis.visualization import generate_all_charts
    results = run_full_analysis()
    paths   = generate_all_charts(results)
    print(f"\n  {len(paths)} charts saved to: {CHART_DIR}")
    return results


def step_train_models():
    print("\n" + "═" * 55)
    print("  STEP 4: Machine Learning Model Training")
    print("═" * 55)
    from prediction.model_training import train_all_models
    trained, metrics, _ = train_all_models()
    print("\n  Model accuracy summary:")
    for name, m in metrics.items():
        print(f"    {name:<25s}  Acc={m['accuracy']:.4f}  AUC={m['auc']:.4f}")
    return trained


def step_generate_reports():
    print("\n" + "═" * 55)
    print("  STEP 5: Report Generation")
    print("═" * 55)
    from reports.report_generator import (
        generate_low_attendance_reports,
        generate_pdf_summary,
    )
    from reports.exam_eligibility import run_eligibility_report

    paths = generate_low_attendance_reports()
    pdf   = generate_pdf_summary()
    if pdf:
        paths.append(pdf)

    # ── Exam Eligibility Report ──────────────────────────
    result = run_eligibility_report(exam_name="Final Exam")
    paths.append(result["txt_path"])
    paths.append(result["csv_path"])

    print(f"\n  {len(paths)} report file(s) saved to: {REPORT_DIR}")
    return paths


def step_demo_predictions():
    print("\n" + "═" * 55)
    print("  STEP 6: Attendance Predictions (sample)")
    print("═" * 55)
    from database.db_operations import get_all_students
    from prediction.predictor import print_prediction

    students = get_all_students()[:5]
    test_scenarios = [
        (4, "Rainy",  22.0, 85.0),
        (7, "Sunny",  32.0, 50.0),
        (6, "Hot",    39.0, 40.0),
    ]
    for s in students[:3]:
        wc, temp, hum = test_scenarios[students.index(s) % len(test_scenarios)][1:]
        period = test_scenarios[students.index(s) % len(test_scenarios)][0]
        print_prediction(s["student_id"], s["name"], period, wc, temp, hum)


def step_demo_rfid():
    """Simulate real-time RFID scanning for today."""
    print("\n" + "═" * 55)
    print("  RFID SIMULATION")
    print("═" * 55)
    from rfid.rfid_reader import RFIDEvent, stream_from_list
    from attendance.attendance_marker import mark_present_from_rfid
    from database.db_operations import get_all_students
    from datetime import datetime
    import random

    students = get_all_students()
    if not students:
        print("  No students in database. Run main pipeline first.")
        return

    # Simulate 10 random scans for the current period
    sample = random.sample(list(students), min(10, len(students)))
    events = [
        RFIDEvent(s["rfid_id"], datetime.now())
        for s in sample
    ]
    print(f"  Simulating {len(events)} RFID scans …\n")
    for event in stream_from_list(events):
        result = mark_present_from_rfid(event.rfid_id, event.timestamp)
        print(f"  {result['message']}")


# ═══════════════════════════════════════════════════════════════════════════
# CLI
# ═══════════════════════════════════════════════════════════════════════════

def parse_args():
    parser = argparse.ArgumentParser(
        description="Automated Student Attendance Monitoring System"
    )
    parser.add_argument("--demo-rfid",    action="store_true",
                        help="Run RFID scan simulation only")
    parser.add_argument("--predict",      action="store_true",
                        help="Run predictions only (models must be trained)")
    parser.add_argument("--reports-only", action="store_true",
                        help="Regenerate reports from existing DB data")
    parser.add_argument("--skip-datagen", action="store_true",
                        help="Skip sample data generation (use existing DB)")
    parser.add_argument("--skip-training",action="store_true",
                        help="Skip model training (use saved models)")
    return parser.parse_args()


def main():
    args = parse_args()

    print("\n" + "╔" + "═" * 53 + "╗")
    print("║  AUTOMATED ATTENDANCE MONITORING &              ║")
    print("║  PREDICTIVE ANALYSIS SYSTEM                     ║")
    print("╚" + "═" * 53 + "╝\n")

    if args.demo_rfid:
        step_setup_database()
        step_demo_rfid()
        return

    if args.predict:
        step_demo_predictions()
        return

    if args.reports_only:
        step_generate_reports()
        return

    # ── Full pipeline ──────────────────────────────────────────────────────
    step_setup_database()

    if not args.skip_datagen:
        step_generate_data()

    step_analysis_and_charts()

    if not args.skip_training:
        step_train_models()

    step_generate_reports()
    step_demo_predictions()

    print("\n\n" + "╔" + "═" * 53 + "╗")
    print("║  ✓  PIPELINE COMPLETE                           ║")
    print("╠" + "═" * 53 + "╣")
    print(f"║  Database  : {DB_PATH[-40:]:<40} ║")
    print(f"║  Charts    : outputs/charts/                   ║")
    print(f"║  Reports   : outputs/reports/                  ║")
    print(f"║  Models    : outputs/models/                   ║")
    print("╚" + "═" * 53 + "╝\n")


if __name__ == "__main__":
    main()
