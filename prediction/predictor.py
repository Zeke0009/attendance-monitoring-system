"""
prediction/predictor.py
Uses trained models to predict attendance probability for a given
student, weather condition, temperature, humidity, and period.
"""

import os
import sys
import numpy as np
import pandas as pd
import joblib

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from config import MODEL_DIR, WEATHER_CONDITIONS
from database.db_operations import (
    get_student_attendance_summary,
    get_all_students,
    insert_prediction,
)


# ═══════════════════════════════════════════════════════════════════════════
# Model loader (cached)
# ═══════════════════════════════════════════════════════════════════════════

_cache: dict = {}


def _load_model(model_name: str = "random_forest"):
    global _cache
    if model_name not in _cache:
        path = os.path.join(MODEL_DIR, f"{model_name}.pkl")
        if not os.path.exists(path):
            raise FileNotFoundError(
                f"Model not found: {path}\n"
                "Run prediction/model_training.py first."
            )
        _cache[model_name]  = joblib.load(path)
    if "feature_cols" not in _cache:
        meta_path = os.path.join(MODEL_DIR, "feature_cols.pkl")
        if os.path.exists(meta_path):
            _cache["feature_cols"] = joblib.load(meta_path)
        else:
            _cache["feature_cols"] = []
    return _cache[model_name], _cache["feature_cols"]


# ═══════════════════════════════════════════════════════════════════════════
# Prediction helpers
# ═══════════════════════════════════════════════════════════════════════════

def _build_input_row(period, temperature, humidity,
                     weather_condition, hist_att_pct, feature_cols):
    row = {
        "period":        period,
        "temperature":   temperature,
        "humidity":      humidity,
        "hist_att_pct":  hist_att_pct,
        "hist_att_pct2": hist_att_pct ** 2,
        "hist_att_pct3": hist_att_pct * 3,
    }
    # One-hot weather condition columns
    for cond in WEATHER_CONDITIONS:
        col = f"wc_{cond}"
        row[col] = 1.0 if cond == weather_condition else 0.0

    # Align with training feature order
    vector = [row.get(col, 0.0) for col in feature_cols]
    return np.array(vector).reshape(1, -1)


def predict_attendance(student_id: str,
                       period: int,
                       weather_condition: str,
                       temperature: float = 28.0,
                       humidity: float    = 60.0,
                       model_name: str    = "random_forest",
                       persist: bool      = True) -> dict:
    """
    Predict the probability that a student will attend a class.

    Parameters
    ----------
    student_id        : target student
    period            : class period number
    weather_condition : e.g. 'Rainy'
    temperature       : degrees Celsius
    humidity          : percentage
    model_name        : 'random_forest' | 'logistic_regression' | 'decision_tree'
    persist           : save prediction to DB

    Returns
    -------
    dict with student_id, probability, weather_condition, period, model_name
    """
    model, feature_cols = _load_model(model_name)

    # Historical attendance rate for this student
    summary     = get_student_attendance_summary(student_id)
    total       = summary["total_classes"]
    attended    = summary["attended_classes"]
    hist_pct    = (attended / total) if total > 0 else 0.5

    X = _build_input_row(
        period, temperature, humidity,
        weather_condition, hist_pct, feature_cols
    )

    probability = float(model.predict_proba(X)[0][1])  # P(Present)

    if persist:
        insert_prediction(student_id, probability, weather_condition, period)

    return {
        "student_id":        student_id,
        "period":            period,
        "weather_condition": weather_condition,
        "temperature":       temperature,
        "humidity":          humidity,
        "hist_attendance_pct": round(hist_pct * 100, 2),
        "predicted_probability": round(probability * 100, 2),
        "model_name":        model_name,
    }


def batch_predict(period: int,
                  weather_condition: str,
                  temperature: float = 28.0,
                  humidity: float    = 60.0,
                  model_name: str    = "random_forest") -> pd.DataFrame:
    """
    Run prediction for ALL students and return a sorted DataFrame.
    """
    students = get_all_students()
    rows = []
    for s in students:
        result = predict_attendance(
            s["student_id"], period, weather_condition,
            temperature, humidity, model_name, persist=False
        )
        result["name"]       = s["name"]
        result["department"] = s["department"]
        result["class"]      = s["class"]
        rows.append(result)

    df = pd.DataFrame(rows).sort_values("predicted_probability")
    return df


def print_prediction(student_id: str,
                     student_name: str,
                     period: int,
                     weather_condition: str,
                     temperature: float = 28.0,
                     humidity: float    = 60.0) -> None:
    """Human-readable prediction output."""
    result = predict_attendance(
        student_id, period, weather_condition, temperature, humidity
    )
    print(
        f"\n{'─'*50}\n"
        f"  Student    : {student_name}\n"
        f"  Period     : {period}\n"
        f"  Weather    : {weather_condition} | {temperature}°C | {humidity}% RH\n"
        f"  Hist. Att  : {result['hist_attendance_pct']}%\n"
        f"  Prediction : {result['predicted_probability']}% chance of attending\n"
        f"{'─'*50}"
    )
