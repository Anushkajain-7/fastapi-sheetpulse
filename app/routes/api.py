"""REST API endpoints for SheetPulse."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, Query, BackgroundTasks
from sqlalchemy.orm import Session

from app.core.settings import get_settings
from app.db.session import get_db
from app.db.models import Location, WeatherPoint, Anomaly
from app.scheduler.jobs import (
    run_pipeline, run_analytics_only, run_charts_only,
    run_sync_only, get_scheduler_status,
)

router = APIRouter(prefix="/api", tags=["api"])


@router.get("/health")
def health():
    settings = get_settings()
    return {
        "status": "ok",
        "sheets_enabled": settings.sheets_enabled,
        "scheduler": get_scheduler_status(),
    }


@router.get("/latest")
def latest(
    location_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
):
    query = db.query(WeatherPoint)
    if location_id:
        query = query.filter(WeatherPoint.location_id == location_id)

    locations = db.query(Location).filter(Location.enabled == True).all()
    results = []
    target = [location_id] if location_id else [l.id for l in locations]

    for lid in target:
        point = (
            db.query(WeatherPoint)
            .filter(WeatherPoint.location_id == lid)
            .order_by(WeatherPoint.timestamp.desc())
            .first()
        )
        loc = db.query(Location).get(lid)
        if point and loc:
            results.append({
                "location_id": lid,
                "city_name": loc.name,
                "timestamp": point.timestamp.isoformat(),
                "temperature": point.temperature,
                "humidity": point.humidity,
                "precipitation": point.precipitation,
                "windspeed": point.windspeed,
            })

    return {"data": results}


@router.get("/timeseries")
def timeseries(
    location_id: int = Query(...),
    metric: str = Query("temperature"),
    from_dt: Optional[str] = Query(None, alias="from"),
    to_dt: Optional[str] = Query(None, alias="to"),
    db: Session = Depends(get_db),
):
    query = db.query(WeatherPoint).filter(WeatherPoint.location_id == location_id)

    if from_dt:
        query = query.filter(WeatherPoint.timestamp >= datetime.fromisoformat(from_dt))
    if to_dt:
        query = query.filter(WeatherPoint.timestamp <= datetime.fromisoformat(to_dt))

    points = query.order_by(WeatherPoint.timestamp).all()

    metric_map = {
        "temperature": lambda p: p.temperature,
        "humidity": lambda p: p.humidity,
        "precipitation": lambda p: p.precipitation,
        "windspeed": lambda p: p.windspeed,
    }
    getter = metric_map.get(metric, metric_map["temperature"])

    return {
        "location_id": location_id,
        "metric": metric,
        "data": [
            {"timestamp": p.timestamp.isoformat(), "value": getter(p)}
            for p in points
        ],
    }


@router.post("/run-ingestion")
def trigger_ingestion(background_tasks: BackgroundTasks):
    background_tasks.add_task(run_pipeline)
    return {"status": "started", "message": "Ingestion pipeline triggered in background."}


@router.post("/run-analytics")
def trigger_analytics(background_tasks: BackgroundTasks):
    background_tasks.add_task(run_analytics_only)
    return {"status": "started", "message": "Analytics triggered in background."}


@router.post("/run-charts")
def trigger_charts(background_tasks: BackgroundTasks):
    background_tasks.add_task(run_charts_only)
    return {"status": "started", "message": "Chart generation triggered in background."}


@router.post("/run-sync")
def trigger_sync(background_tasks: BackgroundTasks):
    background_tasks.add_task(run_sync_only)
    return {"status": "started", "message": "Sheets sync triggered in background."}


@router.get("/config")
def get_config(db: Session = Depends(get_db)):
    settings = get_settings()
    locations = db.query(Location).all()
    return {
        "sheets_enabled": settings.sheets_enabled,
        "refresh_minutes": settings.REFRESH_MINUTES,
        "locations": [
            {
                "id": l.id,
                "name": l.name,
                "lat": l.lat,
                "lon": l.lon,
                "timezone": l.timezone,
                "enabled": l.enabled,
            }
            for l in locations
        ],
    }


@router.post("/config")
def update_config(
    payload: dict,
    db: Session = Depends(get_db),
):
    """Update a location's enabled status (only when not sheet-controlled)."""
    settings = get_settings()
    if settings.sheets_enabled:
        return {"status": "error", "message": "Config is controlled by Google Sheets. Edit the Config tab."}

    loc_id = payload.get("location_id")
    if not loc_id:
        return {"status": "error", "message": "location_id required."}

    loc = db.query(Location).get(loc_id)
    if not loc:
        return {"status": "error", "message": "Location not found."}

    if "enabled" in payload:
        loc.enabled = bool(payload["enabled"])
    if "name" in payload:
        loc.name = payload["name"]

    db.commit()
    return {"status": "ok", "location": {"id": loc.id, "name": loc.name, "enabled": loc.enabled}}
