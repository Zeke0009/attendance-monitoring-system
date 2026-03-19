"""
dashboard.py
Streamlit dashboard for the Attendance Monitoring System.

Launch with:
    streamlit run dashboard.py
"""

import os
import sys
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import MIN_ATTENDANCE_PCT
from database.db_operations import (
    get_all_students,
    get_student_attendance_summary,
)
from analysis.attendance_analysis import (
    load_merged_data,
    attendance_by_student,
    attendance_by_weather,
    attendance_by_period,
    post_lunch_analysis,
    low_attendance_students,
    classes_needed_to_reach_75,
)

# ─── Page config ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Attendance Monitoring System",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
    .metric-card {
        background: #f0f2f6; border-radius: 10px;
        padding: 16px; text-align: center;
    }
    .red-metric { color: #e74c3c; }
    .green-metric { color: #2ecc71; }
</style>
""", unsafe_allow_html=True)


# ─── Data loader (cached) ──────────────────────────────────────────────────────
@st.cache_data(ttl=60)
def load_data():
    try:
        df  = load_merged_data()
        by_s = attendance_by_student(df)
        by_w = attendance_by_weather(df)
        by_p = attendance_by_period(df)
        pl   = post_lunch_analysis(df)
        low  = low_attendance_students(df)
        return df, by_s, by_w, by_p, pl, low
    except Exception as e:
        return None, None, None, None, None, None


# ═══════════════════════════════════════════════════════════════════════════
# Sidebar
# ═══════════════════════════════════════════════════════════════════════════

st.sidebar.title("🎓 Attendance Dashboard")
st.sidebar.markdown("---")
page = st.sidebar.radio(
    "Navigate",
    ["Overview", "Student Details", "Weather Analysis",
     "Period Analysis", "Low Attendance", "Predictions",
     "Exam Eligibility"]
)

df, by_s, by_w, by_p, pl, low = load_data()

if df is None:
    st.error("⚠️ No data found. Please run `python main.py` first to generate data.")
    st.stop()

# ═══════════════════════════════════════════════════════════════════════════
# PAGE: Overview
# ═══════════════════════════════════════════════════════════════════════════

if page == "Overview":
    st.title("📊 Attendance Monitoring System — Overview")
    st.markdown("---")

    total_students  = len(by_s)
    low_students    = (by_s["attendance_pct"] < MIN_ATTENDANCE_PCT).sum()
    avg_att         = by_s["attendance_pct"].mean()
    total_records   = len(df)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Students",        total_students)
    c2.metric("Avg Attendance",        f"{avg_att:.1f}%")
    c3.metric("Below 75% Threshold",   low_students,    delta=f"-{low_students}", delta_color="inverse")
    c4.metric("Total Attendance Records", f"{total_records:,}")

    st.markdown("---")
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Monthly Attendance Trend")
        trend = df.copy()
        trend["month"] = trend["date"].dt.to_period("M").astype(str)
        monthly = trend.groupby("month")["present"].mean().reset_index()
        monthly["pct"] = monthly["present"] * 100
        fig = px.line(monthly, x="month", y="pct",
                      markers=True, title="",
                      labels={"pct": "Attendance %", "month": "Month"})
        fig.add_hline(y=75, line_dash="dash", line_color="red",
                      annotation_text="75% threshold")
        fig.update_yaxes(range=[0, 105])
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        st.subheader("Attendance Distribution")
        fig = px.histogram(by_s, x="attendance_pct", nbins=20,
                           color_discrete_sequence=["#3498db"],
                           labels={"attendance_pct": "Attendance %"})
        fig.add_vline(x=75, line_dash="dash", line_color="red")
        st.plotly_chart(fig, use_container_width=True)

    st.subheader("Post-Lunch Analysis")
    c1, c2, c3 = st.columns(3)
    c1.metric("Pre-Lunch Attendance",  f"{pl['pre_lunch_attendance_pct']}%")
    c2.metric("Post-Lunch Attendance", f"{pl['post_lunch_attendance_pct']}%")
    c3.metric("Drop",                  f"-{pl['drop_pct']}%", delta_color="inverse")


# ═══════════════════════════════════════════════════════════════════════════
# PAGE: Student Details
# ═══════════════════════════════════════════════════════════════════════════

elif page == "Student Details":
    st.title("👤 Student Attendance Details")

    search = st.text_input("Search by name or student ID")
    filtered = by_s.copy()
    if search:
        mask = (
            by_s["name"].str.contains(search, case=False) |
            by_s["student_id"].str.contains(search, case=False)
        )
        filtered = by_s[mask]

    st.dataframe(
        filtered[["student_id","name","department","class",
                   "total_classes","attended_classes","missed_classes","attendance_pct"]]
        .style.background_gradient(subset=["attendance_pct"], cmap="RdYlGn"),
        use_container_width=True, height=500
    )

    # Drill-down
    st.markdown("---")
    st.subheader("Individual Student Deep Dive")
    sid = st.selectbox("Select student", by_s["student_id"].tolist())
    if sid:
        row = by_s[by_s["student_id"] == sid].iloc[0]
        needed = classes_needed_to_reach_75(
            int(row["attended_classes"]), int(row["total_classes"])
        )
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Total Classes",    int(row["total_classes"]))
        c2.metric("Attended",         int(row["attended_classes"]))
        c3.metric("Missed",           int(row["missed_classes"]))
        c4.metric("Attendance %",     f"{row['attendance_pct']:.1f}%")

        if row["attendance_pct"] < 75:
            st.warning(
                f"⚠️ **{row['name']}** must attend the next "
                f"**{needed} consecutive classes** to reach 75%."
            )
        else:
            st.success(f"✅ {row['name']} meets the 75% attendance requirement.")

        # Period breakdown for this student
        sdf = df[df["student_id"] == sid]
        period_agg = sdf.groupby("period")["present"].mean().reset_index()
        period_agg["pct"] = period_agg["present"] * 100
        fig = px.bar(period_agg, x="period", y="pct",
                     title=f"Attendance by Period – {row['name']}",
                     labels={"pct": "Attendance %", "period": "Period"})
        fig.add_hline(y=75, line_dash="dash", line_color="red")
        st.plotly_chart(fig, use_container_width=True)


# ═══════════════════════════════════════════════════════════════════════════
# PAGE: Weather Analysis
# ═══════════════════════════════════════════════════════════════════════════

elif page == "Weather Analysis":
    st.title("🌦️ Weather vs Attendance")
    col1, col2 = st.columns(2)

    with col1:
        fig = px.bar(by_w, x="weather_condition", y="attendance_pct",
                     color="attendance_pct", color_continuous_scale="RdYlGn",
                     title="Attendance % by Weather Condition",
                     labels={"attendance_pct": "Attendance %",
                              "weather_condition": "Weather"})
        fig.add_hline(y=75, line_dash="dash", line_color="red")
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        fig = px.scatter(df.dropna(subset=["temperature"]),
                         x="temperature", y="present",
                         color="weather_condition",
                         trendline="lowess",
                         title="Temperature vs Attendance",
                         labels={"present": "Attended (1=Yes)", "temperature": "Temp (°C)"})
        st.plotly_chart(fig, use_container_width=True)

    st.subheader("Weather Condition Summary")
    st.dataframe(by_w, use_container_width=True)


# ═══════════════════════════════════════════════════════════════════════════
# PAGE: Period Analysis
# ═══════════════════════════════════════════════════════════════════════════

elif page == "Period Analysis":
    st.title("⏱️ Period-wise Attendance Analysis")
    fig = px.bar(by_p, x="period", y="attendance_pct",
                 color="attendance_pct", color_continuous_scale="Blues",
                 title="Attendance % by Period",
                 labels={"attendance_pct": "Attendance %", "period": "Period"})
    fig.add_hline(y=75, line_dash="dash", line_color="red")
    st.plotly_chart(fig, use_container_width=True)

    st.subheader("Heatmap: Department × Period")
    heat = df.groupby(["department", "period"])["present"].mean().unstack("period") * 100
    fig2 = px.imshow(heat, color_continuous_scale="RdYlGn",
                     zmin=0, zmax=100,
                     labels={"color": "Attendance %"},
                     title="Dept × Period Heatmap")
    st.plotly_chart(fig2, use_container_width=True)


# ═══════════════════════════════════════════════════════════════════════════
# PAGE: Low Attendance
# ═══════════════════════════════════════════════════════════════════════════

elif page == "Low Attendance":
    st.title("⚠️ Low Attendance Students")
    st.markdown(f"Students below **{MIN_ATTENDANCE_PCT}%** attendance threshold")

    low2 = low.copy()
    low2["classes_needed"] = low2.apply(
        lambda r: classes_needed_to_reach_75(
            int(r["attended_classes"]), int(r["total_classes"])
        ), axis=1
    )

    st.metric("Students at Risk", len(low2))
    st.dataframe(
        low2[["student_id","name","department","class",
              "total_classes","attended_classes","missed_classes",
              "attendance_pct","classes_needed"]]
        .sort_values("attendance_pct"),
        use_container_width=True, height=450
    )


# ═══════════════════════════════════════════════════════════════════════════
# PAGE: Predictions
# ═══════════════════════════════════════════════════════════════════════════

elif page == "Predictions":
    st.title("🔮 Attendance Prediction")
    st.markdown("Predict whether a student will attend given weather and period.")

    model_exists = os.path.exists(
        os.path.join(os.path.dirname(__file__), "outputs", "models", "random_forest.pkl")
    )
    if not model_exists:
        st.warning("⚠️ Models not trained yet. Run `python main.py` first.")
        st.stop()

    from prediction.predictor import predict_attendance, batch_predict
    from config import WEATHER_CONDITIONS, TEACHING_PERIODS

    col1, col2 = st.columns(2)
    with col1:
        sid      = st.selectbox("Student", [s["student_id"] for s in get_all_students()])
        period   = st.selectbox("Period", TEACHING_PERIODS)
        weather  = st.selectbox("Weather Condition", WEATHER_CONDITIONS)
    with col2:
        temperature = st.slider("Temperature (°C)", 10, 45, 28)
        humidity    = st.slider("Humidity (%)", 20, 100, 60)
        model_name  = st.selectbox("Model", ["random_forest", "logistic_regression", "decision_tree"])

    if st.button("Predict", type="primary"):
        result = predict_attendance(sid, period, weather, temperature, humidity,
                                    model_name=model_name, persist=False)
        prob = result["predicted_probability"]
        colour = "green" if prob >= 70 else ("orange" if prob >= 50 else "red")
        st.markdown(
            f"<h2 style='text-align:center; color:{colour};'>"
            f"Predicted Attendance Probability: {prob:.1f}%"
            f"</h2>", unsafe_allow_html=True
        )
        c1, c2 = st.columns(2)
        c1.metric("Historical Attendance", f"{result['hist_attendance_pct']}%")
        c2.metric("Weather", weather)

    st.markdown("---")
    if st.button("Batch Predict – All Students"):
        with st.spinner("Running predictions …"):
            bdf = batch_predict(period, weather, temperature, humidity, model_name)
        st.dataframe(
            bdf[["student_id","name","department","class",
                  "hist_attendance_pct","predicted_probability"]]
            .sort_values("predicted_probability"),
            use_container_width=True
        )

# ═══════════════════════════════════════════════════════════════════════════
# PAGE: Exam Eligibility
# ═══════════════════════════════════════════════════════════════════════════

elif page == "Exam Eligibility":
    st.title("🎓 Exam Eligibility")
    st.markdown(f"Students need **{MIN_ATTENDANCE_PCT:.0f}%** attendance to sit the exam.")

    from reports.exam_eligibility import get_exam_eligibility, get_summary

    exam_name = st.text_input("Exam Name", value="Final Exam")

    # ── Input FIRST before any calculations ──────────────────────────────
    st.markdown("---")
    total_year_classes = st.number_input(
        "Total Classes in Academic Year",
        min_value=100,
        max_value=9999,
        value=200,
        step=10,
        help="Set the total number of classes planned for the full year"
    )

    # ── NOW calculate using the value entered above ───────────────────────
    elig_df = get_exam_eligibility(total_classes_in_year=int(total_year_classes))
    summary = get_summary(elig_df)
    classes_done      = int(elig_df["total_classes"].max())
    classes_remaining = max(0, int(total_year_classes) - classes_done)

    st.info(
        f"📅 Classes completed: **{classes_done}** | "
        f"Classes remaining: **{classes_remaining}** | "
        f"Total in year: **{int(total_year_classes)}**"
    )

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Students",     summary["total"])
    c2.metric("✅ Already Eligible", summary["eligible"])
    c3.metric("🟡 Can Still Reach 75%", summary["can_recover"])
    c4.metric("🔴 Cannot Reach 75%",   summary["hopeless"],
              delta=f"-{summary['hopeless']}", delta_color="inverse")

    # ── Pie chart ────────────────────────────────────────────────────────
    st.markdown("---")
    col1, col2 = st.columns(2)

    with col1:
        fig = px.pie(
            values=[summary["eligible"], summary["not_eligible"]],
            names=["✅ Eligible", "❌ Not Eligible"],
            color_discrete_sequence=["#2ecc71", "#e74c3c"],
            title="Exam Eligibility Breakdown",
            hole=0.4,
        )
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        # Bar chart by department
        dept_elig = (
            elig_df.groupby("department")["eligible"]
            .agg(["sum", "count"])
            .reset_index()
        )
        dept_elig.columns = ["department", "eligible", "total"]
        dept_elig["not_eligible"] = dept_elig["total"] - dept_elig["eligible"]
        dept_elig["eligible_pct"] = (dept_elig["eligible"] / dept_elig["total"] * 100).round(1)

        fig2 = px.bar(
            dept_elig,
            x="department",
            y=["eligible", "not_eligible"],
            title="Eligibility by Department",
            color_discrete_map={
                "eligible":     "#2ecc71",
                "not_eligible": "#e74c3c",
            },
            labels={"value": "Students", "variable": "Status"},
            barmode="stack",
        )
        st.plotly_chart(fig2, use_container_width=True)

    # ── Not Eligible Table ───────────────────────────────────────────────
    # ── Table 1: Already Eligible ────────────────────────────────────────
    st.markdown("---")
    st.subheader("✅ Already Eligible for Exam")
    already = elig_df[elig_df["eligible"]][[
        "student_id", "name", "department", "class",
        "total_classes", "attended_classes", "attendance_pct"
    ]]
    st.dataframe(
        already.style.background_gradient(
            subset=["attendance_pct"], cmap="Greens"
        ),
        use_container_width=True, height=300,
    )

    # ── Table 2: Can Still Recover ───────────────────────────────────────
    st.markdown("---")
    st.subheader("🟡 Below 75% BUT Can Still Reach It")

    can_recover = elig_df[elig_df["can_recover"]]

    if can_recover.empty:
        st.warning(
            f"⚠️ No students can recover with only "
            f"{classes_remaining} classes remaining. "
            f"Students need to be closer to 75% for recovery to be possible. "
            f"Try increasing the total year classes number above."
        )
    else:
        st.caption(
            f"These students can still reach 75% — "
            f"but must attend the minimum required remaining classes."
        )
        can_recover_display = can_recover[[
            "student_id", "name", "department", "class",
            "total_classes", "attended_classes", "attendance_pct",
            "classes_remaining", "min_remaining_to_attend", "pct_if_perfect"
        ]].rename(columns={
            "pct_if_perfect":          "att%_if_perfect",
            "classes_remaining":       "remaining_classes",
            "min_remaining_to_attend": "must_attend_minimum",
        })
        st.dataframe(
            can_recover_display.style.background_gradient(
                subset=["attendance_pct"], cmap="Oranges"
            ),
            use_container_width=True, height=300,
        )

    # ── Table 3: Cannot Recover ──────────────────────────────────────────
    st.markdown("---")
    st.subheader("🔴 Cannot Reach 75% Even If They Attend All Remaining Classes")
    st.caption(
        "These students are mathematically impossible to reach "
        "75% — even with perfect attendance for the rest of the year."
    )
    hopeless = elig_df[
        (~elig_df["eligible"]) & (~elig_df["can_recover"])
    ][[
        "student_id", "name", "department", "class",
        "total_classes", "attended_classes", "attendance_pct",
        "classes_remaining", "pct_if_perfect"
    ]].rename(columns={
        "pct_if_perfect":    "max_possible_attendance_%",
        "classes_remaining": "remaining_classes",
    })
    st.dataframe(
        hopeless.style.background_gradient(
            subset=["attendance_pct"], cmap="Reds_r"
        ),
        use_container_width=True, height=300,
    )

    # ── Download buttons ─────────────────────────────────────────────────
    st.markdown("---")
    st.subheader("📥 Download Reports")
    col1, col2, col3 = st.columns(3)

    with col1:
        st.download_button(
            label="⬇️ Download Full Report",
            data=elig_df.to_csv(index=False).encode("utf-8"),
            file_name="full_eligibility_report.csv",
            mime="text/csv",
        )
    with col2:
        can_recover_data = can_recover_display.to_csv(index=False).encode("utf-8") if not can_recover.empty else "No data".encode("utf-8")
        st.download_button(
            label="⬇️ Can Recover List",
            data=can_recover_data,
            file_name="can_recover_students.csv",
            mime="text/csv",
        )
    with col3:
        st.download_button(
            label="⬇️ Cannot Recover List",
            data=hopeless.to_csv(index=False).encode("utf-8"),
            file_name="cannot_recover_students.csv",
            mime="text/csv",
        )