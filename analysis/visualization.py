"""
analysis/visualization.py
Generates and saves charts for all attendance analyses.
All charts are saved as PNG files to the CHART_DIR.
"""

import os
import sys
import pandas as pd
import matplotlib
matplotlib.use("Agg")          # non-interactive backend – no GUI required
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import seaborn as sns

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from config import CHART_DIR

os.makedirs(CHART_DIR, exist_ok=True)
sns.set_theme(style="whitegrid", palette="muted")

CHART_SIZE_WIDE = (12, 6)
CHART_SIZE_SQ   = (10, 8)


def _save(fig: plt.Figure, filename: str) -> str:
    path = os.path.join(CHART_DIR, filename)
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"[Viz] Saved → {path}")
    return path


# ═══════════════════════════════════════════════════════════════════════════
# 1. Attendance by Weather Condition – Bar chart
# ═══════════════════════════════════════════════════════════════════════════

def plot_attendance_by_weather(df_weather: pd.DataFrame) -> str:
    fig, ax = plt.subplots(figsize=CHART_SIZE_WIDE)
    colors = sns.color_palette("coolwarm", len(df_weather))
    bars = ax.bar(
        df_weather["weather_condition"],
        df_weather["attendance_pct"],
        color=colors, edgecolor="white", linewidth=0.8,
    )
    ax.bar_label(bars, fmt="%.1f%%", padding=3, fontsize=10)
    ax.set_title("Attendance % by Weather Condition", fontsize=16, fontweight="bold")
    ax.set_xlabel("Weather Condition", fontsize=12)
    ax.set_ylabel("Attendance %", fontsize=12)
    ax.yaxis.set_major_formatter(mticker.PercentFormatter())
    ax.set_ylim(0, 110)
    return _save(fig, "attendance_by_weather.png")


# ═══════════════════════════════════════════════════════════════════════════
# 2. Attendance by Period – Bar chart
# ═══════════════════════════════════════════════════════════════════════════

def plot_attendance_by_period(df_period: pd.DataFrame) -> str:
    fig, ax = plt.subplots(figsize=CHART_SIZE_WIDE)
    palette = sns.color_palette("viridis", len(df_period))
    bars = ax.bar(
        df_period["period"].astype(str),
        df_period["attendance_pct"],
        color=palette, edgecolor="white",
    )
    ax.bar_label(bars, fmt="%.1f%%", padding=3, fontsize=10)
    ax.set_title("Attendance % by Class Period", fontsize=16, fontweight="bold")
    ax.set_xlabel("Period", fontsize=12)
    ax.set_ylabel("Attendance %", fontsize=12)
    ax.yaxis.set_major_formatter(mticker.PercentFormatter())
    ax.set_ylim(0, 115)
    return _save(fig, "attendance_by_period.png")


# ═══════════════════════════════════════════════════════════════════════════
# 3. Attendance by Temperature Band – Horizontal bar
# ═══════════════════════════════════════════════════════════════════════════

def plot_attendance_by_temperature(df_temp: pd.DataFrame) -> str:
    fig, ax = plt.subplots(figsize=(10, 5))
    colors = sns.color_palette("Spectral", len(df_temp))
    bars = ax.barh(
        df_temp["temp_band"].astype(str),
        df_temp["attendance_pct"],
        color=colors, edgecolor="white",
    )
    ax.bar_label(bars, fmt="%.1f%%", padding=3, fontsize=10)
    ax.set_title("Attendance % by Temperature Band", fontsize=16, fontweight="bold")
    ax.set_xlabel("Attendance %", fontsize=12)
    ax.set_ylabel("Temperature Range", fontsize=12)
    ax.xaxis.set_major_formatter(mticker.PercentFormatter())
    ax.set_xlim(0, 115)
    return _save(fig, "attendance_by_temperature.png")


# ═══════════════════════════════════════════════════════════════════════════
# 4. Attendance Heatmap – Student × Period
# ═══════════════════════════════════════════════════════════════════════════

def plot_heatmap_student_period(raw_df: pd.DataFrame,
                                 max_students: int = 30) -> str:
    """
    Pivot: rows = students (top N by attendance %), cols = periods.
    """
    pivot = (
        raw_df.groupby(["name", "period"])["present"]
        .mean()
        .unstack("period")
        .fillna(0)
        * 100
    )
    # Limit to first max_students for readability
    pivot = pivot.head(max_students)

    fig, ax = plt.subplots(figsize=(14, max(6, len(pivot) * 0.35)))
    sns.heatmap(
        pivot, annot=True, fmt=".0f", linewidths=0.5,
        cmap="RdYlGn", vmin=0, vmax=100,
        cbar_kws={"label": "Attendance %"},
        ax=ax,
    )
    ax.set_title(f"Attendance Heatmap – Top {max_students} Students × Period",
                 fontsize=14, fontweight="bold")
    ax.set_xlabel("Period", fontsize=11)
    ax.set_ylabel("Student", fontsize=11)
    return _save(fig, "heatmap_student_period.png")


# ═══════════════════════════════════════════════════════════════════════════
# 5. Monthly Attendance Trend – Line chart
# ═══════════════════════════════════════════════════════════════════════════

def plot_monthly_trend(raw_df: pd.DataFrame) -> str:
    df = raw_df.copy()
    df["month"] = df["date"].dt.to_period("M")
    trend = (
        df.groupby("month")["present"]
        .mean()
        .reset_index()
    )
    trend["month_str"] = trend["month"].astype(str)
    trend["pct"]       = trend["present"] * 100

    fig, ax = plt.subplots(figsize=CHART_SIZE_WIDE)
    ax.plot(trend["month_str"], trend["pct"],
            marker="o", linewidth=2.5, markersize=8,
            color=sns.color_palette("deep")[0])
    ax.fill_between(trend["month_str"], trend["pct"], alpha=0.15)
    ax.set_title("Monthly Attendance Trend", fontsize=16, fontweight="bold")
    ax.set_xlabel("Month", fontsize=12)
    ax.set_ylabel("Attendance %", fontsize=12)
    ax.yaxis.set_major_formatter(mticker.PercentFormatter())
    ax.axhline(75, color="red", linestyle="--", linewidth=1.5, label="75% threshold")
    ax.legend(fontsize=10)
    plt.xticks(rotation=30)
    return _save(fig, "monthly_trend.png")


# ═══════════════════════════════════════════════════════════════════════════
# 6. Department-level Attendance – Grouped bar
# ═══════════════════════════════════════════════════════════════════════════

def plot_attendance_by_department(raw_df: pd.DataFrame) -> str:
    dept = (
        raw_df.groupby("department")["present"]
        .mean()
        .reset_index()
    )
    dept["pct"] = dept["present"] * 100

    fig, ax = plt.subplots(figsize=CHART_SIZE_WIDE)
    palette = sns.color_palette("Set2", len(dept))
    bars = ax.bar(dept["department"], dept["pct"], color=palette, edgecolor="white")
    ax.bar_label(bars, fmt="%.1f%%", padding=3, fontsize=10)
    ax.set_title("Attendance % by Department", fontsize=16, fontweight="bold")
    ax.set_xlabel("Department", fontsize=12)
    ax.set_ylabel("Attendance %", fontsize=12)
    ax.yaxis.set_major_formatter(mticker.PercentFormatter())
    ax.set_ylim(0, 115)
    plt.xticks(rotation=20)
    return _save(fig, "attendance_by_department.png")


# ═══════════════════════════════════════════════════════════════════════════
# 7. Low-attendance pie chart
# ═══════════════════════════════════════════════════════════════════════════

def plot_low_attendance_pie(by_student_df: pd.DataFrame,
                             threshold: float = 75.0) -> str:
    n_low  = (by_student_df["attendance_pct"] < threshold).sum()
    n_ok   = len(by_student_df) - n_low
    labels = [f"Below {threshold}%\n({n_low})", f"Above {threshold}%\n({n_ok})"]
    sizes  = [n_low, n_ok]
    colors = ["#e74c3c", "#2ecc71"]
    explode = [0.05, 0]

    fig, ax = plt.subplots(figsize=(8, 8))
    ax.pie(sizes, labels=labels, autopct="%1.1f%%",
           colors=colors, explode=explode,
           startangle=140, shadow=True)
    ax.set_title("Students Below 75% Attendance Threshold",
                 fontsize=14, fontweight="bold")
    return _save(fig, "low_attendance_pie.png")


# ═══════════════════════════════════════════════════════════════════════════
# 8. Correlation heatmap – weather features vs attendance
# ═══════════════════════════════════════════════════════════════════════════

def plot_correlation_heatmap(raw_df: pd.DataFrame) -> str:
    df = raw_df[["present", "temperature", "humidity", "period"]].dropna()
    corr = df.corr()

    fig, ax = plt.subplots(figsize=(7, 6))
    sns.heatmap(corr, annot=True, fmt=".3f", cmap="coolwarm",
                center=0, linewidths=0.5, ax=ax)
    ax.set_title("Correlation: Attendance vs Weather & Period",
                 fontsize=14, fontweight="bold")
    return _save(fig, "correlation_heatmap.png")


# ═══════════════════════════════════════════════════════════════════════════
# Master function
# ═══════════════════════════════════════════════════════════════════════════

def generate_all_charts(analysis_results: dict) -> list:
    """
    Generate all charts from the analysis_results dict returned by
    attendance_analysis.run_full_analysis().
    Returns list of file paths.
    """
    raw = analysis_results["raw"]
    paths = []
    paths.append(plot_attendance_by_weather(analysis_results["by_weather"]))
    paths.append(plot_attendance_by_period(analysis_results["by_period"]))
    paths.append(plot_attendance_by_temperature(analysis_results["by_temperature"]))
    paths.append(plot_heatmap_student_period(raw))
    paths.append(plot_monthly_trend(raw))
    paths.append(plot_attendance_by_department(raw))
    paths.append(plot_low_attendance_pie(analysis_results["by_student"]))
    paths.append(plot_correlation_heatmap(raw))
    print(f"\n[Viz] {len(paths)} charts generated in: {CHART_DIR}")
    return paths
