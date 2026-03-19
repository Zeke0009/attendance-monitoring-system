# Automated Student Attendance Monitoring and Predictive Analysis System

A production-level, modular Python system for automating student attendance recording via RFID simulation, performing data analysis, predicting attendance using machine learning, and generating detailed reports.

---

## Project Structure

```
attendance_system/
│
├── main.py                        ← Entry point / pipeline orchestrator
├── dashboard.py                   ← Streamlit web dashboard (bonus)
├── config.py                      ← Central configuration
├── requirements.txt
│
├── database/
│   ├── db_setup.py                ← Schema creation
│   └── db_operations.py           ← CRUD helpers
│
├── rfid/
│   └── rfid_reader.py             ← RFID simulation (CSV / keyboard / auto)
│
├── attendance/
│   └── attendance_marker.py       ← Business logic (mark present/absent)
│
├── weather/
│   └── weather_loader.py          ← Simulated or real OpenWeatherMap data
│
├── analysis/
│   ├── attendance_analysis.py     ← Statistical analysis
│   └── visualization.py           ← Chart generation (8 chart types)
│
├── prediction/
│   ├── model_training.py          ← Train LR / DT / RF models
│   └── predictor.py               ← Predict attendance probability
│
├── reports/
│   └── report_generator.py        ← TXT + CSV + PDF reports
│
├── data/
│   ├── generate_sample_data.py    ← Generates 6 months of realistic data
│   ├── sample_students.csv        ← (auto-generated)
│   ├── sample_attendance.csv      ← (auto-generated)
│   └── sample_weather.csv         ← (auto-generated)
│
└── outputs/
    ├── charts/                    ← PNG chart files
    ├── reports/                   ← TXT / CSV / PDF reports
    └── models/                    ← Trained ML model files (.pkl)
```

---

## Setup

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Run the full pipeline

```bash
python main.py
```

This runs all 6 steps automatically:
1. Database initialisation
2. Sample data generation (100 students, 6 months)
3. Attendance analysis + 8 PNG charts
4. ML model training (Logistic Regression, Decision Tree, Random Forest)
5. Attendance predictions with weather scenarios
6. Reports for all low-attendance students (TXT + CSV + PDF)

---

## Usage Options

```bash
# Full pipeline (recommended first run)
python main.py

# Skip data generation (use existing database)
python main.py --skip-datagen

# Skip model training (use saved models)
python main.py --skip-training

# Regenerate reports only
python main.py --reports-only

# Simulate live RFID scanning
python main.py --demo-rfid

# Run predictions only
python main.py --predict

# Launch Streamlit dashboard
streamlit run dashboard.py
```

---

## Database Schema

### students
| Column      | Type | Description          |
|-------------|------|----------------------|
| student_id  | TEXT | Primary key          |
| name        | TEXT | Full name            |
| rfid_id     | TEXT | Unique RFID tag      |
| department  | TEXT | Department name      |
| class       | TEXT | Class section        |

### attendance
| Column        | Type    | Description                    |
|---------------|---------|--------------------------------|
| attendance_id | INTEGER | Auto-increment PK              |
| student_id    | TEXT    | FK → students                  |
| date          | TEXT    | YYYY-MM-DD                     |
| period        | INTEGER | Period number (1–8)            |
| timestamp     | TEXT    | ISO-8601 scan time             |
| status        | TEXT    | 'Present' or 'Absent'          |

### weather
| Column            | Type  | Description              |
|-------------------|-------|--------------------------|
| date              | TEXT  | YYYY-MM-DD (PK part)     |
| period            | INT   | Period number (PK part)  |
| temperature       | REAL  | Celsius                  |
| humidity          | REAL  | Percentage               |
| weather_condition | TEXT  | Sunny/Rainy/Cloudy etc.  |

### predictions
| Column                          | Type  | Description               |
|---------------------------------|-------|---------------------------|
| prediction_id                   | INT   | Auto-increment PK         |
| student_id                      | TEXT  | FK → students             |
| predicted_attendance_probability| REAL  | 0.0–1.0                   |
| weather_condition               | TEXT  | Condition used            |
| period                          | INT   | Period predicted for      |
| created_at                      | TEXT  | Timestamp                 |

### reports
| Column                         | Type  | Description                  |
|--------------------------------|-------|------------------------------|
| report_id                      | INT   | Auto-increment PK            |
| student_id                     | TEXT  | FK → students                |
| attendance_percentage          | REAL  | Calculated %                 |
| total_classes                  | INT   |                              |
| attended_classes               | INT   |                              |
| missed_classes                 | INT   |                              |
| required_classes_to_reach_75pct| INT   | Recovery plan value          |
| generated_at                   | TEXT  | Timestamp                    |

---

## Key Features

### RFID Simulation
Three input modes:
- **CSV stream** – replay recorded scan events
- **Keyboard** – operator types tag IDs interactively
- **Auto/demo** – programmatic list (used by data generator)

### Analysis Outputs (8 PNG charts)
1. Attendance % by weather condition
2. Attendance % by period
3. Attendance % by temperature band
4. Student × Period heatmap
5. Monthly attendance trend
6. Attendance % by department
7. Low-attendance pie chart
8. Correlation heatmap (weather features vs attendance)

### ML Models
All three models accept these features:
- Period number
- Temperature (°C)
- Humidity (%)
- Historical 30-day rolling attendance rate
- One-hot encoded weather condition

### Recovery Plan Formula
To reach 75% from a deficit:

```
x = (0.75 × total_classes − attended_classes) / (1 − 0.75)
```

Example: 60 attended out of 100 total → must attend next **60 consecutive classes**

### Weather Integration
- **Simulated** (default): Realistic random weather correlated with attendance
- **OpenWeatherMap API**: Set `OWM_API_KEY` environment variable to enable
- **CSV**: Load from `data/sample_weather.csv`

---

## Configuration (config.py)

```python
NUM_STUDENTS         = 100      # Students to generate
SIMULATION_MONTHS    = 6        # Months of historical data
MIN_ATTENDANCE_PCT   = 75.0     # Threshold for low-attendance reports
```

---

## Sample Output

```
Student    : John Kumar
Period     : 6
Weather    : Rainy | 22°C | 85% RH
Hist. Att  : 63%
Prediction : 34.9% chance of attending

══════════════════════════════════════════════════════════════
   ATTENDANCE REPORT
══════════════════════════════════════════════════════════════
   Student ID  : STU0042
   Name        : John Kumar
   Department  : Computer Science
   Class       : CS-A
   Total       : 700
   Attended    : 420
   Missed      : 280
   Attendance  : 60.00%
   Status      : ⚠  BELOW THRESHOLD

   RECOVERY PLAN
   To reach 75%, attend the next 420 consecutive classes.
══════════════════════════════════════════════════════════════
```

---

## Dependencies

| Package       | Purpose                        |
|---------------|--------------------------------|
| pandas        | Data manipulation              |
| numpy         | Numerical computation          |
| scikit-learn  | ML models                      |
| matplotlib    | Chart rendering                |
| seaborn       | Statistical visualisation      |
| joblib        | Model serialisation            |
| streamlit     | Web dashboard                  |
| plotly        | Interactive dashboard charts   |
| reportlab     | PDF report generation          |

---

## Academic Notes

This system demonstrates:
- **Software Engineering**: Modular architecture, separation of concerns, error handling
- **Database Design**: Normalised SQLite schema with foreign keys and unique constraints
- **Data Science**: Feature engineering, correlation analysis, visual analytics
- **Machine Learning**: Binary classification, cross-validation, AUC-ROC evaluation
- **Systems Integration**: IoT simulation (RFID), weather APIs, automated reporting
