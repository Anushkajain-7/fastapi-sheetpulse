"""Open-Meteo weather API client with retries and backoff."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from app.core.logging import get_logger

log = get_logger("ingest.open_meteo")

BASE_URL = "https://api.open-meteo.com/v1/forecast"

# Open-Meteo renamed windspeed_10m → wind_speed_10m in recent API versions.
METRIC_MAP = {
    "temperature_2m": "temperature_2m",
    "relative_humidity_2m": "relative_humidity_2m",
    "precipitation": "precipitation",
    "windspeed_10m": "wind_speed_10m",
    "wind_speed_10m": "wind_speed_10m",
}

DEFAULT_METRICS = ["temperature_2m", "relative_humidity_2m", "precipitation", "wind_speed_10m"]


def _map_metrics(metrics: list[str] | None = None) -> list[str]:
    """Map user-facing metric names to Open-Meteo API parameter names."""
    if not metrics:
        metrics = DEFAULT_METRICS
    return list({METRIC_MAP.get(m, m) for m in metrics})


@retry(
    stop=stop_after_attempt(4),
    wait=wait_exponential(multiplier=1, min=2, max=30),
    retry=retry_if_exception_type((httpx.HTTPStatusError, httpx.ConnectError, httpx.TimeoutException)),
    reraise=True,
)
def fetch_weather(
    lat: float,
    lon: float,
    metrics: list[str] | None = None,
    timezone: str = "Asia/Kolkata",
    past_days: int = 3,
    forecast_days: int = 1,
) -> dict[str, Any]:
    """
    Fetch hourly weather data from Open-Meteo.

    Returns the full JSON response dict.
    """
    api_metrics = _map_metrics(metrics)
    params = {
        "latitude": lat,
        "longitude": lon,
        "hourly": ",".join(api_metrics),
        "timezone": timezone,
        "past_days": past_days,
        "forecast_days": forecast_days,
    }
    log.info("Fetching Open-Meteo for (%.4f, %.4f) metrics=%s", lat, lon, api_metrics)
    with httpx.Client(timeout=30) as client:
        resp = client.get(BASE_URL, params=params)
        resp.raise_for_status()
    data = resp.json()
    log.info("Received %d hourly records.", len(data.get("hourly", {}).get("time", [])))
    return data
