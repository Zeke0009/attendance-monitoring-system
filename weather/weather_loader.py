"""
weather/weather_loader.py
Loads weather data into the database.
Supports:
  A) OpenWeatherMap API (requires API key in env: OWM_API_KEY)
  B) Simulated / CSV weather dataset (default – no external dependency)
"""

import os
import sys
import csv
import random
from datetime import date, timedelta
from typing import List, Optional

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from config import WEATHER_CONDITIONS, TEACHING_PERIODS, DATA_DIR
from database.db_operations import bulk_insert_weather, get_weather_dataframe


# ═══════════════════════════════════════════════════════════════════════════
# A) OpenWeatherMap (optional – only if API key is set)
# ═══════════════════════════════════════════════════════════════════════════

def fetch_from_owm(city: str = "Chennai", date_str: Optional[str] = None) -> dict:
    """
    Fetches current weather from OpenWeatherMap.
    Returns a dict with temperature, humidity, condition.
    Raises RuntimeError if API key is not configured.
    """
    api_key = os.getenv("OWM_API_KEY", "")
    if not api_key:
        raise RuntimeError(
            "OWM_API_KEY environment variable not set. "
            "Use simulated weather instead."
        )
    try:
        import urllib.request
        import json
        url = (
            f"http://api.openweathermap.org/data/2.5/weather"
            f"?q={city}&appid={api_key}&units=metric"
        )
        with urllib.request.urlopen(url, timeout=5) as resp:
            data = json.loads(resp.read())

        return {
            "temperature": data["main"]["temp"],
            "humidity":    data["main"]["humidity"],
            "condition":   data["weather"][0]["main"],  # e.g. Rain, Clear …
        }
    except Exception as exc:
        raise RuntimeError(f"OWM fetch failed: {exc}")


# ═══════════════════════════════════════════════════════════════════════════
# B) Simulated weather generator
# ═══════════════════════════════════════════════════════════════════════════

# Realistic probability weights per condition
_CONDITION_WEIGHTS = {
    "Sunny":  0.35,
    "Cloudy": 0.25,
    "Rainy":  0.20,
    "Hot":    0.10,
    "Cold":   0.05,
    "Windy":  0.05,
}

# Approximate temp ranges (°C) per condition
_TEMP_RANGES = {
    "Sunny":  (28, 36),
    "Cloudy": (22, 30),
    "Rainy":  (18, 26),
    "Hot":    (34, 42),
    "Cold":   (10, 18),
    "Windy":  (20, 28),
}

# Humidity ranges (%)
_HUMIDITY_RANGES = {
    "Sunny":  (40, 65),
    "Cloudy": (55, 75),
    "Rainy":  (70, 95),
    "Hot":    (30, 55),
    "Cold":   (45, 70),
    "Windy":  (35, 60),
}


def _random_condition() -> str:
    conditions = list(_CONDITION_WEIGHTS.keys())
    weights    = list(_CONDITION_WEIGHTS.values())
    return random.choices(conditions, weights=weights, k=1)[0]


def simulate_weather_for_date(date_str: str) -> List[tuple]:
    """
    Generate weather records for every teaching period on a given date.
    Returns list of (date, period, temperature, humidity, condition) tuples.
    """
    # Same condition for the whole day (with slight temp variation per period)
    condition = _random_condition()
    t_lo, t_hi = _TEMP_RANGES[condition]
    h_lo, h_hi = _HUMIDITY_RANGES[condition]

    rows = []
    for period in TEACHING_PERIODS:
        temp     = round(random.uniform(t_lo, t_hi) + random.uniform(-1.5, 1.5), 1)
        humidity = round(random.uniform(h_lo, h_hi), 1)
        rows.append((date_str, period, temp, humidity, condition))
    return rows


def simulate_weather_for_date_range(start: date, end: date) -> List[tuple]:
    """
    Generate simulated weather for all weekdays between start and end (inclusive).
    """
    all_rows = []
    current  = start
    while current <= end:
        if current.weekday() < 5:   # Monday–Friday only
            all_rows.extend(simulate_weather_for_date(current.isoformat()))
        current += timedelta(days=1)
    return all_rows


# ═══════════════════════════════════════════════════════════════════════════
# C) CSV file loader
# ═══════════════════════════════════════════════════════════════════════════

def load_weather_from_csv(csv_path: str) -> int:
    """
    Load weather data from a CSV file into the database.
    Expected columns: date, period, temperature, humidity, weather_condition
    Returns number of rows inserted.
    """
    if not os.path.exists(csv_path):
        raise FileNotFoundError(f"Weather CSV not found: {csv_path}")

    rows = []
    with open(csv_path, newline="") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            rows.append((
                row["date"].strip(),
                int(row["period"]),
                float(row["temperature"]),
                float(row["humidity"]),
                row["weather_condition"].strip(),
            ))

    bulk_insert_weather(rows)
    print(f"[WeatherLoader] Loaded {len(rows)} weather records from {csv_path}")
    return len(rows)


# ═══════════════════════════════════════════════════════════════════════════
# High-level entry point
# ═══════════════════════════════════════════════════════════════════════════

def load_weather(mode: str = "simulate",
                 start: Optional[date] = None,
                 end:   Optional[date] = None,
                 csv_path: Optional[str] = None) -> None:
    """
    mode: 'simulate' | 'csv' | 'api'
    """
    if mode == "simulate":
        if not start or not end:
            raise ValueError("start and end dates required for simulate mode")
        rows = simulate_weather_for_date_range(start, end)
        bulk_insert_weather(rows)
        print(f"[WeatherLoader] Simulated {len(rows)} weather records "
              f"({start} → {end})")

    elif mode == "csv":
        path = csv_path or os.path.join(DATA_DIR, "sample_weather.csv")
        load_weather_from_csv(path)

    elif mode == "api":
        weather = fetch_from_owm()
        date_str = (start or date.today()).isoformat()
        rows = [(date_str, p,
                 weather["temperature"], weather["humidity"],
                 weather["condition"])
                for p in TEACHING_PERIODS]
        bulk_insert_weather(rows)
        print(f"[WeatherLoader] API: {len(rows)} period records saved for {date_str}")

    else:
        raise ValueError(f"Unknown weather mode: {mode}")
