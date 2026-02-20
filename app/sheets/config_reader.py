"""Read Config tab from Google Sheets as the source-of-truth for cities."""

from __future__ import annotations

from typing import Any

from app.core.settings import get_settings
from app.core.logging import get_logger
from app.sheets.client import get_sheets_service

log = get_logger("sheets.config_reader")


def read_config_from_sheet() -> list[dict[str, Any]] | None:
    """
    Read the Config tab and return a list of city config dicts.
    Returns None if Sheets is disabled or the tab is empty.

    Expected headers:
        city_name, lat, lon, timezone, enabled, refresh_minutes, metrics
    """
    svc = get_sheets_service()
    if svc is None:
        return None

    settings = get_settings()
    try:
        result = svc.spreadsheets().values().get(
            spreadsheetId=settings.GOOGLE_SHEET_ID,
            range="Config!A:G",
        ).execute()

        rows = result.get("values", [])
        if len(rows) < 2:
            log.info("Config tab is empty or has only headers.")
            return None

        headers = [h.strip().lower() for h in rows[0]]
        cities = []
        for row in rows[1:]:
            # Pad row to match header length
            padded = row + [""] * (len(headers) - len(row))
            entry = dict(zip(headers, padded))

            city = {
                "name": entry.get("city_name", "").strip(),
                "lat": _safe_float(entry.get("lat", "")),
                "lon": _safe_float(entry.get("lon", "")),
                "timezone": entry.get("timezone", "Asia/Kolkata").strip(),
                "enabled": entry.get("enabled", "true").strip().lower() in ("true", "1", "yes"),
                "refresh_minutes": int(entry.get("refresh_minutes", "15") or "15"),
                "metrics": [m.strip() for m in entry.get("metrics", "").split(",") if m.strip()],
            }
            if city["name"] and city["lat"] is not None and city["lon"] is not None:
                cities.append(city)

        log.info("Read %d cities from Config tab.", len(cities))
        return cities if cities else None

    except Exception as exc:
        log.error("Failed to read Config tab: %s", exc)
        return None


def _safe_float(val: str) -> float | None:
    try:
        return float(val)
    except (ValueError, TypeError):
        return None
