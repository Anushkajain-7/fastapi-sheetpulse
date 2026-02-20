"""Data validation and cleaning for weather responses."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from app.core.logging import get_logger

log = get_logger("clean.validators")


def validate_response(data: dict[str, Any]) -> bool:
    """Check that the Open-Meteo response has the expected structure."""
    if not isinstance(data, dict):
        log.error("Response is not a dict.")
        return False
    hourly = data.get("hourly")
    if not hourly or "time" not in hourly:
        log.error("Missing 'hourly.time' in response.")
        return False
    return True


def clean_hourly_records(data: dict[str, Any]) -> list[dict[str, Any]]:
    """
    Convert Open-Meteo hourly JSON into a list of clean records.

    Handles missing values by replacing None with 0.0 for precipitation
    and leaving None for others (NaN-flagged).
    """
    hourly = data.get("hourly", {})
    times = hourly.get("time", [])
    temps = hourly.get("temperature_2m", [])
    humidity = hourly.get("relative_humidity_2m", [])
    precip = hourly.get("precipitation", [])
    wind = hourly.get("wind_speed_10m", [])

    records = []
    for i, ts_str in enumerate(times):
        try:
            ts = datetime.fromisoformat(ts_str)
        except (ValueError, TypeError):
            log.warning("Skipping invalid timestamp: %s", ts_str)
            continue

        record = {
            "timestamp": ts,
            "temperature": _safe_float(temps, i),
            "humidity": _safe_float(humidity, i),
            "precipitation": _safe_float(precip, i, default=0.0),
            "windspeed": _safe_float(wind, i),
        }
        records.append(record)

    dropped = len(times) - len(records)
    if dropped:
        log.info("Dropped %d records with invalid timestamps.", dropped)

    return records


def _safe_float(arr: list, idx: int, default: float | None = None) -> float | None:
    """Safely extract a float from an array position."""
    try:
        val = arr[idx]
        return float(val) if val is not None else default
    except (IndexError, TypeError, ValueError):
        return default
