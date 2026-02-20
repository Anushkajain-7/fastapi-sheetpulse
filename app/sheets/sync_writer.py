"""Write analytics outputs to Google Sheets tabs."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from app.core.settings import get_settings
from app.core.logging import get_logger
from app.db.models import Location, WeatherPoint, Aggregate, Anomaly, SyncLog
from app.sheets.client import ensure_headers, append_rows, clear_and_write, get_sheets_service

log = get_logger("sheets.sync_writer")

# ── Tab headers (must match exactly) ─────────────────────────
HEADERS = {
    "Config": ["city_name", "lat", "lon", "timezone", "enabled", "refresh_minutes", "metrics"],
    "IngestionLog": ["fetched_at", "city_name", "status", "message"],
    "LatestSnapshot": ["timestamp", "city_name", "temperature", "humidity", "precipitation", "windspeed"],
    "HourlyAggregates": ["window_start", "window_end", "city_name", "mean_temp", "median_temp",
                         "std_temp", "mean_wind", "total_precip", "mean_humidity"],
    "Anomalies": ["timestamp", "city_name", "metric", "value", "z_score"],
}


def ensure_all_headers() -> None:
    """Ensure all tabs have their required headers."""
    if get_sheets_service() is None:
        return
    for tab, hdrs in HEADERS.items():
        ensure_headers(tab, hdrs)


def sync_ingestion_log(entries: list[dict[str, Any]]) -> int:
    """Append ingestion log entries."""
    rows = []
    for e in entries:
        rows.append([
            e.get("fetched_at", datetime.utcnow().isoformat()),
            e.get("city_name", ""),
            e.get("status", "ok"),
            e.get("message", ""),
        ])
    return append_rows("IngestionLog", rows)


def sync_latest_snapshot(db: Session) -> int:
    """
    Write the latest weather point per city to LatestSnapshot tab.
    Clears existing data and writes fresh.
    """
    locations = db.query(Location).filter(Location.enabled == True).all()
    rows = []
    for loc in locations:
        point = (
            db.query(WeatherPoint)
            .filter(WeatherPoint.location_id == loc.id)
            .order_by(WeatherPoint.timestamp.desc())
            .first()
        )
        if point:
            rows.append([
                point.timestamp.isoformat(),
                loc.name,
                _fmt(point.temperature),
                _fmt(point.humidity),
                _fmt(point.precipitation),
                _fmt(point.windspeed),
            ])
    return clear_and_write("LatestSnapshot", HEADERS["LatestSnapshot"], rows)


def sync_hourly_aggregates(db: Session) -> int:
    """Write all aggregates to HourlyAggregates tab."""
    aggs = db.query(Aggregate).all()
    rows = []
    for a in aggs:
        loc = db.query(Location).get(a.location_id)
        rows.append([
            a.window_start.isoformat(),
            a.window_end.isoformat(),
            loc.name if loc else "",
            _fmt(a.mean_temp),
            _fmt(a.median_temp),
            _fmt(a.std_temp),
            _fmt(a.mean_wind),
            _fmt(a.total_precip),
            _fmt(a.mean_humidity),
        ])
    return clear_and_write("HourlyAggregates", HEADERS["HourlyAggregates"], rows)


def sync_anomalies(db: Session) -> int:
    """Write all anomalies to Anomalies tab."""
    anomalies = db.query(Anomaly).all()
    rows = []
    for a in anomalies:
        loc = db.query(Location).get(a.location_id)
        rows.append([
            a.timestamp.isoformat(),
            loc.name if loc else "",
            a.metric,
            _fmt(a.value),
            _fmt(a.z_score),
        ])
    return clear_and_write("Anomalies", HEADERS["Anomalies"], rows)


def run_full_sync(db: Session) -> dict[str, Any]:
    """Run all sync operations. Returns summary dict."""
    if get_sheets_service() is None:
        return {"status": "disabled", "message": "Google Sheets not configured."}

    total = 0
    try:
        total += sync_latest_snapshot(db)
        total += sync_hourly_aggregates(db)
        total += sync_anomalies(db)

        sync_log = SyncLog(
            ran_at=datetime.utcnow(),
            status="ok",
            rows_written=total,
        )
        db.add(sync_log)
        db.commit()
        log.info("Full sync complete: %d rows written.", total)
        return {"status": "ok", "rows_written": total}

    except Exception as exc:
        sync_log = SyncLog(
            ran_at=datetime.utcnow(),
            status="error",
            rows_written=total,
            error_message=str(exc),
        )
        db.add(sync_log)
        db.commit()
        log.error("Sync failed: %s", exc)
        return {"status": "error", "message": str(exc), "rows_written": total}


def _fmt(val: Any) -> str:
    """Format a value for Sheets (str)."""
    if val is None:
        return ""
    if isinstance(val, float):
        return str(round(val, 2))
    return str(val)
