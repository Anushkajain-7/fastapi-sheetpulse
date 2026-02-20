"""Transform raw weather data into normalised WeatherPoint records."""

from __future__ import annotations

import json
from typing import Any

from app.core.logging import get_logger
from app.clean.validators import validate_response, clean_hourly_records

log = get_logger("transform.feature_engineering")


def normalize_to_weather_points(
    raw_json: str | dict,
    location_id: int,
) -> list[dict[str, Any]]:
    """
    Parse raw Open-Meteo JSON and return a list of dicts
    ready to be inserted as WeatherPoint rows.

    Each dict has keys:
        location_id, timestamp, temperature, humidity, precipitation, windspeed
    """
    data = raw_json if isinstance(raw_json, dict) else json.loads(raw_json)

    if not validate_response(data):
        log.warning("Invalid response for location_id=%d — returning empty.", location_id)
        return []

    clean = clean_hourly_records(data)

    points = []
    for rec in clean:
        points.append({
            "location_id": location_id,
            "timestamp": rec["timestamp"],
            "temperature": rec["temperature"],
            "humidity": rec["humidity"],
            "precipitation": rec["precipitation"],
            "windspeed": rec["windspeed"],
        })

    log.info("Normalised %d weather points for location_id=%d.", len(points), location_id)
    return points
