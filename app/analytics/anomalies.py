"""Z-score anomaly detection for weather metrics."""

from __future__ import annotations

from datetime import datetime
from typing import Any

import numpy as np

from app.core.logging import get_logger

log = get_logger("analytics.anomalies")

METRICS = ["temperature", "humidity", "precipitation", "windspeed"]


def detect_anomalies(
    points: list[dict[str, Any]],
    threshold: float = 2.0,
) -> list[dict[str, Any]]:
    """
    Detect anomalies using z-score method across all weather metrics.

    Args:
        points: list of dicts with timestamp, temperature, humidity, precipitation, windspeed
        threshold: z-score threshold (default 2.0 = ~95%)

    Returns:
        list of anomaly dicts: {timestamp, metric, value, z_score}
    """
    if len(points) < 3:
        log.info("Too few points (%d) for anomaly detection.", len(points))
        return []

    anomalies: list[dict[str, Any]] = []

    for metric in METRICS:
        values = [(p, p.get(metric)) for p in points if p.get(metric) is not None]
        if len(values) < 3:
            continue

        arr = np.array([v for _, v in values])
        mean = np.mean(arr)
        std = np.std(arr, ddof=1)

        if std == 0:
            continue

        for point, val in values:
            z = (val - mean) / std
            if abs(z) >= threshold:
                anomalies.append({
                    "timestamp": point["timestamp"],
                    "metric": metric,
                    "value": round(float(val), 2),
                    "z_score": round(float(z), 2),
                })

    log.info("Detected %d anomalies (threshold=%.1f).", len(anomalies), threshold)
    return anomalies
