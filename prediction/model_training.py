"""
prediction/model_training.py
Trains Logistic Regression, Decision Tree, and Random Forest classifiers
to predict student attendance (Present/Absent) from:
  - weather_condition (one-hot encoded)
  - temperature
  - humidity
  - period
  - historical_attendance_pct (rolling 30-day per student)
Models are serialised to MODEL_DIR using joblib.
"""

import os
import sys
import numpy as np
import pandas as pd
import joblib

from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.preprocessing import LabelEncoder, StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    classification_report, accuracy_score, roc_auc_score
)
from sklearn.pipeline import Pipeline

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from config import MODEL_DIR
from database.db_operations import get_attendance_dataframe, get_weather_dataframe

os.makedirs(MODEL_DIR, exist_ok=True)


# ═══════════════════════════════════════════════════════════════════════════
# Feature engineering
# ═══════════════════════════════════════════════════════════════════════════

def build_feature_matrix() -> tuple:
    """
    Returns (X, y, feature_names) ready for sklearn.
    """
    att = get_attendance_dataframe()
    wth = get_weather_dataframe()

    if att.empty:
        raise ValueError("No attendance data. Run data generator first.")

    df = att.merge(wth, on=["date", "period"], how="left")
    df["present"]  = (df["status"] == "Present").astype(int)
    df["date_dt"]  = pd.to_datetime(df["date"])
    df.sort_values(["student_id", "date_dt", "period"], inplace=True)

    # ── Rolling 30-day attendance rate per student ────────────────────────
    df["hist_att_pct"] = (
    df.groupby("student_id")["present"]
    .transform(lambda s: s.shift(1).rolling(30, min_periods=1).mean())
    .fillna(0.5)
)
# Give historical attendance more importance by repeating it as extra features
    df["hist_att_pct2"] = df["hist_att_pct"] ** 2   # squared version
    df["hist_att_pct3"] = df["hist_att_pct"] * 3    # amplified version
    # ── One-hot encode weather condition ─────────────────────────────────
    df = df.dropna(subset=["weather_condition", "temperature", "humidity"])
    df = pd.get_dummies(df, columns=["weather_condition"], prefix="wc")

    feature_cols = (
    ["period", "temperature", "humidity", 
     "hist_att_pct", "hist_att_pct2", "hist_att_pct3"]
    + [c for c in df.columns if c.startswith("wc_")]
)

    X = df[feature_cols].fillna(0).values
    y = df["present"].values

    return X, y, feature_cols


# ═══════════════════════════════════════════════════════════════════════════
# Model definitions
# ═══════════════════════════════════════════════════════════════════════════

MODELS = {
    "logistic_regression": Pipeline([
        ("scaler", StandardScaler()),
        ("clf", LogisticRegression(max_iter=500, class_weight="balanced",
                                   random_state=42)),
    ]),
    "decision_tree": Pipeline([
        ("scaler", StandardScaler()),
        ("clf", DecisionTreeClassifier(max_depth=8, class_weight="balanced",
                                        random_state=42)),
    ]),
    "random_forest": Pipeline([
        ("scaler", StandardScaler()),
        ("clf", RandomForestClassifier(n_estimators=150, max_depth=10,
                                        class_weight="balanced",
                                        n_jobs=-1, random_state=42)),
    ]),
}


# ═══════════════════════════════════════════════════════════════════════════
# Training pipeline
# ═══════════════════════════════════════════════════════════════════════════

def train_all_models() -> dict:
    """
    Train all models, print evaluation metrics, save to MODEL_DIR.
    Returns dict of {model_name: trained_pipeline}.
    """
    print("[ModelTraining] Building feature matrix …")
    X, y, feature_cols = build_feature_matrix()

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    trained = {}
    results = {}

    for name, pipeline in MODELS.items():
        print(f"\n[ModelTraining] Training {name} …")
        pipeline.fit(X_train, y_train)

        y_pred  = pipeline.predict(X_test)
        y_prob  = pipeline.predict_proba(X_test)[:, 1]
        acc     = accuracy_score(y_test, y_pred)
        auc     = roc_auc_score(y_test, y_prob)
        cv_acc  = cross_val_score(pipeline, X, y, cv=5,
                                   scoring="accuracy").mean()

        print(f"  Accuracy  : {acc:.4f}")
        print(f"  AUC-ROC   : {auc:.4f}")
        print(f"  CV Acc    : {cv_acc:.4f}")
        print(classification_report(y_test, y_pred,
                                    target_names=["Absent", "Present"]))

        model_path = os.path.join(MODEL_DIR, f"{name}.pkl")
        joblib.dump(pipeline, model_path)
        print(f"  Saved     : {model_path}")

        trained[name]  = pipeline
        results[name]  = {"accuracy": acc, "auc": auc, "cv_accuracy": cv_acc}

    # Save feature column names for predictor
    meta_path = os.path.join(MODEL_DIR, "feature_cols.pkl")
    joblib.dump(feature_cols, meta_path)

    print("\n[ModelTraining] All models trained and saved.")
    return trained, results, feature_cols


if __name__ == "__main__":
    train_all_models()
