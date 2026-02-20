"""Statistical computations for weather aggregates."""

from __future__ import annotations

from datetime import datetime
from typing import Any

import numpy as np

from app.core.logging import get_logger

log = get_logger("analytics.stats")


def compute_aggregates(
    points: list[dict[str, Any]],
    window_start: datetime,
    window_end: datetime,
) -> dict[str, Any]:
    """
    Compute aggregate statistics over a list of weather point dicts.

    Returns a dict with:
        window_start, window_end,
        mean_temp, median_temp, std_temp,
        mean_wind, total_precip, mean_humidity
    """
    if not points:
        return {}

    temps = [p["temperature"] for p in points if p.get("temperature") is not None]
    winds = [p["windspeed"] for p in points if p.get("windspeed") is not None]
    precips = [p["precipitation"] for p in points if p.get("precipitation") is not None]
    humids = [p["humidity"] for p in points if p.get("humidity") is not None]

    result = {
        "window_start": window_start,
        "window_end": window_end,
        "mean_temp": round(float(np.mean(temps)), 2) if temps else None,
        "median_temp": round(float(np.median(temps)), 2) if temps else None,
        "std_temp": round(float(np.std(temps, ddof=1)), 2) if len(temps) > 1 else 0.0,
        "mean_wind": round(float(np.mean(winds)), 2) if winds else None,
        "total_precip": round(float(np.sum(precips)), 2) if precips else 0.0,
        "mean_humidity": round(float(np.mean(humids)), 2) if humids else None,
    }

    log.info(
        "Aggregates [%s → %s]: mean_temp=%.1f, total_precip=%.1f",
        window_start.isoformat(), window_end.isoformat(),
        result.get("mean_temp") or 0, result.get("total_precip") or 0,
    )
    return result
