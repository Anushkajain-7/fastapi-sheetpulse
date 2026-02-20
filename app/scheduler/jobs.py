"""APScheduler-based job scheduler with overlap prevention."""

from __future__ import annotations

import json
import threading
from datetime import datetime, timedelta
from typing import Any

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger
from sqlalchemy.orm import Session

from app.core.settings import get_settings
from app.core.logging import get_logger
from app.db.session import get_session_factory
from app.db.models import Location, RawWeather, WeatherPoint, Aggregate, Anomaly
from app.ingest.open_meteo_client import fetch_weather
from app.transform.feature_engineering import normalize_to_weather_points
from app.analytics.stats import compute_aggregates
from app.analytics.anomalies import detect_anomalies
from app.charts.generator import generate_all_charts
from app.sheets.sync_writer import run_full_sync, sync_ingestion_log

log = get_logger("scheduler.jobs")

_scheduler: BackgroundScheduler | None = None
_lock = threading.Lock()
_last_run: datetime | None = None
_last_sync: datetime | None = None
_is_running = False


def get_scheduler_status() -> dict[str, Any]:
    return {
        "running": _scheduler is not None and _scheduler.running if _scheduler else False,
        "last_run": _last_run.isoformat() if _last_run else None,
        "last_sync": _last_sync.isoformat() if _last_sync else None,
        "is_pipeline_running": _is_running,
    }


def run_pipeline() -> dict[str, Any]:
    """
    Full pipeline: ingest → store → analytics → charts → sync.
    Thread-safe with lock.
    """
    global _last_run, _last_sync, _is_running

    if not _lock.acquire(blocking=False):
        log.warning("Pipeline already running — skipping.")
        return {"status": "skipped", "reason": "already running"}

    _is_running = True
    try:
        factory = get_session_factory()
        db: Session = factory()
        settings = get_settings()
        ingestion_logs: list[dict] = []

        try:
            locations = db.query(Location).filter(Location.enabled == True).all()
            log.info("Pipeline started for %d locations.", len(locations))

            # ── 1. Ingest ─────────────────────────────────────
            for loc in locations:
                try:
                    raw_data = fetch_weather(
                        lat=loc.lat, lon=loc.lon,
                        timezone=loc.timezone,
                        past_days=3, forecast_days=1,
                    )

                    # Store raw JSON
                    raw_row = RawWeather(
                        location_id=loc.id,
                        fetched_at=datetime.utcnow(),
                        raw_json=json.dumps(raw_data),
                    )
                    db.add(raw_row)

                    # ── 2. Transform ──────────────────────────
                    points = normalize_to_weather_points(raw_data, loc.id)

                    for p in points:
                        existing = (
                            db.query(WeatherPoint)
                            .filter(
                                WeatherPoint.location_id == p["location_id"],
                                WeatherPoint.timestamp == p["timestamp"],
                            )
                            .first()
                        )
                        if not existing:
                            db.add(WeatherPoint(**p))

                    db.commit()
                    ingestion_logs.append({
                        "fetched_at": datetime.utcnow().isoformat(),
                        "city_name": loc.name,
                        "status": "ok",
                        "message": f"{len(points)} points",
                    })
                    log.info("Ingested %d points for %s.", len(points), loc.name)

                except Exception as exc:
                    log.error("Ingestion failed for %s: %s", loc.name, exc)
                    ingestion_logs.append({
                        "fetched_at": datetime.utcnow().isoformat(),
                        "city_name": loc.name,
                        "status": "error",
                        "message": str(exc),
                    })

            # ── 3. Analytics ──────────────────────────────────
            _run_analytics(db)

            # ── 4. Charts ────────────────────────────────────
            generate_all_charts(db, window_hours=24)
            generate_all_charts(db, window_hours=168)  # 7 days

            # ── 5. Sync to Sheets ────────────────────────────
            if settings.sheets_enabled:
                sync_ingestion_log(ingestion_logs)
                run_full_sync(db)
                _last_sync = datetime.utcnow()

            _last_run = datetime.utcnow()
            log.info("Pipeline completed successfully.")
            return {"status": "ok", "locations_processed": len(locations)}

        finally:
            db.close()

    finally:
        _is_running = False
        _lock.release()


def _run_analytics(db: Session) -> None:
    """Compute aggregates + anomalies for all enabled locations."""
    locations = db.query(Location).filter(Location.enabled == True).all()

    for loc in locations:
        # 24-hour window
        now = datetime.utcnow()
        cutoff_24h = now - timedelta(hours=24)

        points_24h = (
            db.query(WeatherPoint)
            .filter(WeatherPoint.location_id == loc.id, WeatherPoint.timestamp >= cutoff_24h)
            .order_by(WeatherPoint.timestamp)
            .all()
        )

        if not points_24h:
            continue

        point_dicts = [
            {
                "timestamp": p.timestamp,
                "temperature": p.temperature,
                "humidity": p.humidity,
                "precipitation": p.precipitation,
                "windspeed": p.windspeed,
            }
            for p in points_24h
        ]

        # Aggregates
        agg = compute_aggregates(point_dicts, cutoff_24h, now)
        if agg:
            # Remove old aggregate for same window
            db.query(Aggregate).filter(
                Aggregate.location_id == loc.id,
                Aggregate.window_start >= cutoff_24h,
            ).delete()

            db.add(Aggregate(location_id=loc.id, **agg))

        # Anomalies
        db.query(Anomaly).filter(
            Anomaly.location_id == loc.id,
            Anomaly.timestamp >= cutoff_24h,
        ).delete()

        anomalies = detect_anomalies(point_dicts, threshold=2.0)
        for a in anomalies:
            db.add(Anomaly(location_id=loc.id, **a))

        db.commit()
        log.info("Analytics done for %s: %d anomalies.", loc.name, len(anomalies))


def run_ingestion_only() -> dict[str, Any]:
    """Run only the ingestion step."""
    return run_pipeline()


def run_analytics_only() -> dict[str, Any]:
    """Run only analytics on existing data."""
    global _is_running
    if not _lock.acquire(blocking=False):
        return {"status": "skipped", "reason": "pipeline running"}
    _is_running = True
    try:
        factory = get_session_factory()
        db = factory()
        try:
            _run_analytics(db)
            return {"status": "ok"}
        finally:
            db.close()
    finally:
        _is_running = False
        _lock.release()


def run_charts_only() -> dict[str, Any]:
    """Run only chart generation."""
    global _is_running
    if not _lock.acquire(blocking=False):
        return {"status": "skipped", "reason": "pipeline running"}
    _is_running = True
    try:
        factory = get_session_factory()
        db = factory()
        try:
            n24 = generate_all_charts(db, window_hours=24)
            n7d = generate_all_charts(db, window_hours=168)
            return {"status": "ok", "charts_24h": n24, "charts_7d": n7d}
        finally:
            db.close()
    finally:
        _is_running = False
        _lock.release()


def run_sync_only() -> dict[str, Any]:
    """Run only Google Sheets sync."""
    factory = get_session_factory()
    db = factory()
    global _last_sync
    try:
        result = run_full_sync(db)
        if result.get("status") == "ok":
            _last_sync = datetime.utcnow()
        return result
    finally:
        db.close()


def start_scheduler() -> None:
    """Start the background scheduler."""
    global _scheduler
    if _scheduler and _scheduler.running:
        log.info("Scheduler already running.")
        return

    settings = get_settings()
    _scheduler = BackgroundScheduler(daemon=True)
    _scheduler.add_job(
        run_pipeline,
        trigger=IntervalTrigger(minutes=settings.REFRESH_MINUTES),
        id="weather_pipeline",
        name="Weather ingestion pipeline",
        replace_existing=True,
        max_instances=1,
    )
    _scheduler.start()
    log.info("Scheduler started — interval=%d minutes.", settings.REFRESH_MINUTES)


def stop_scheduler() -> None:
    """Stop the background scheduler."""
    global _scheduler
    if _scheduler and _scheduler.running:
        _scheduler.shutdown(wait=False)
        log.info("Scheduler stopped.")
    _scheduler = None
