"""
rfid/rfid_reader.py
Simulates RFID card scanning via three modes:
  1. CSV stream   – replay pre-recorded scan events
  2. Keyboard     – operator types RFID tag IDs
  3. Auto-demo    – rapid programmatic scan for testing
"""

import csv
import os
import sys
import time
from datetime import datetime
from typing import Iterator, Optional

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from config import RFID_SCAN_INTERVAL_S


class RFIDEvent:
    """Represents a single RFID scan event."""

    def __init__(self, rfid_id: str, timestamp: Optional[datetime] = None):
        self.rfid_id   = rfid_id.strip().upper()
        self.timestamp = timestamp or datetime.now()

    def __repr__(self):
        return f"<RFIDEvent rfid_id={self.rfid_id} ts={self.timestamp}>"


# ═══════════════════════════════════════════════════════════════════════════
# 1. CSV Stream Reader
# ═══════════════════════════════════════════════════════════════════════════

def stream_from_csv(csv_path: str) -> Iterator[RFIDEvent]:
    """
    Yield RFIDEvent objects from a CSV file.
    Expected columns: rfid_id, timestamp (optional)
    """
    if not os.path.exists(csv_path):
        raise FileNotFoundError(f"RFID scan CSV not found: {csv_path}")

    with open(csv_path, newline="") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            rfid_id = row.get("rfid_id", "").strip()
            if not rfid_id:
                continue
            raw_ts = row.get("timestamp", "").strip()
            try:
                ts = datetime.fromisoformat(raw_ts) if raw_ts else datetime.now()
            except ValueError:
                ts = datetime.now()
            yield RFIDEvent(rfid_id, ts)
            time.sleep(RFID_SCAN_INTERVAL_S)   # simulate hardware latency


# ═══════════════════════════════════════════════════════════════════════════
# 2. Keyboard Input Reader (interactive / manual testing)
# ═══════════════════════════════════════════════════════════════════════════

def stream_from_keyboard() -> Iterator[RFIDEvent]:
    """
    Read RFID tags typed by the operator.
    Type 'q' or 'quit' to stop.
    """
    print("[RFID] Keyboard mode – type RFID tag and press Enter. (q to quit)")
    while True:
        raw = input("RFID > ").strip()
        if raw.lower() in ("q", "quit", "exit"):
            print("[RFID] Session ended.")
            break
        if raw:
            yield RFIDEvent(raw)


# ═══════════════════════════════════════════════════════════════════════════
# 3. Auto-demo Reader (programmatic, used by data generator / tests)
# ═══════════════════════════════════════════════════════════════════════════

def stream_from_list(rfid_events: list) -> Iterator[RFIDEvent]:
    """
    Yield pre-built RFIDEvent objects from an in-memory list.
    Used by the test data generator and unit tests.
    """
    for event in rfid_events:
        if isinstance(event, RFIDEvent):
            yield event
        else:
            # support plain (rfid_id, timestamp) tuples
            rfid_id, ts = event
            yield RFIDEvent(rfid_id, ts)


# ═══════════════════════════════════════════════════════════════════════════
# Factory
# ═══════════════════════════════════════════════════════════════════════════

def get_reader(mode: str = "csv", **kwargs):
    """
    mode: 'csv' | 'keyboard' | 'auto'
    kwargs:
      csv_path (for csv mode)
      events   (for auto mode – list of RFIDEvent or tuples)
    """
    mode = mode.lower()
    if mode == "csv":
        return stream_from_csv(kwargs["csv_path"])
    elif mode == "keyboard":
        return stream_from_keyboard()
    elif mode == "auto":
        return stream_from_list(kwargs.get("events", []))
    else:
        raise ValueError(f"Unknown RFID reader mode: {mode}")
