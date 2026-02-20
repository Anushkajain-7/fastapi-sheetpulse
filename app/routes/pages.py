"""Page routes — serve Jinja2 HTML templates."""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

from fastapi import APIRouter, Request, Depends
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.core.settings import get_settings
from app.db.session import get_db
from app.db.models import Location, WeatherPoint, Aggregate, Anomaly, SyncLog
from app.scheduler.jobs import get_scheduler_status

router = APIRouter()
templates = Jinja2Templates(directory=str(Path(__file__).resolve().parent.parent / "templates"))


@router.get("/")
def home(request: Request, db: Session = Depends(get_db)):
    settings = get_settings()
    locations = db.query(Location).all()
    enabled = [l for l in locations if l.enabled]
    total_points = db.query(WeatherPoint).count()
    total_anomalies = db.query(Anomaly).count()
    last_sync = db.query(SyncLog).order_by(SyncLog.ran_at.desc()).first()

    sched = get_scheduler_status()
    return templates.TemplateResponse("home.html", {
        "request": request,
        "settings": settings,
        "locations": locations,
        "enabled_count": len(enabled),
        "total_points": total_points,
        "total_anomalies": total_anomalies,
        "last_sync": last_sync,
        "scheduler": sched,
        "page": "home",
    })


@router.get("/live")
def live_data(request: Request, db: Session = Depends(get_db)):
    settings = get_settings()
    locations = db.query(Location).filter(Location.enabled == True).all()
    snapshots = []
    for loc in locations:
        point = (
            db.query(WeatherPoint)
            .filter(WeatherPoint.location_id == loc.id)
            .order_by(WeatherPoint.timestamp.desc())
            .first()
        )
        snapshots.append({"location": loc, "point": point})

    return templates.TemplateResponse("live.html", {
        "request": request,
        "settings": settings,
        "snapshots": snapshots,
        "page": "live",
    })


@router.get("/trends")
def trends(request: Request, db: Session = Depends(get_db)):
    settings = get_settings()
    locations = db.query(Location).filter(Location.enabled == True).all()

    # Check which chart files exist
    charts_dir = Path(settings.CHARTS_DIR)
    city_charts: dict = {}
    for loc in locations:
        safe = loc.name.lower().replace(" ", "_")
        charts = {}
        for window in ["24h", "7d"]:
            for metric in ["temperature", "precipitation", "windspeed", "humidity", "anomalies"]:
                fname = f"{safe}_{metric}_{window}.png"
                if (charts_dir / fname).exists():
                    charts[f"{metric}_{window}"] = fname
        city_charts[loc.name] = charts

    return templates.TemplateResponse("trends.html", {
        "request": request,
        "settings": settings,
        "locations": locations,
        "city_charts": city_charts,
        "page": "trends",
    })


@router.get("/analytics")
def analytics(request: Request, db: Session = Depends(get_db)):
    settings = get_settings()
    locations = db.query(Location).filter(Location.enabled == True).all()

    aggregates = []
    for loc in locations:
        agg = (
            db.query(Aggregate)
            .filter(Aggregate.location_id == loc.id)
            .order_by(Aggregate.window_end.desc())
            .first()
        )
        if agg:
            aggregates.append({"location": loc, "aggregate": agg})

    anomalies = (
        db.query(Anomaly)
        .order_by(Anomaly.timestamp.desc())
        .limit(100)
        .all()
    )
    # Attach location names
    loc_map = {l.id: l.name for l in db.query(Location).all()}
    anomaly_list = [
        {
            "timestamp": a.timestamp,
            "city_name": loc_map.get(a.location_id, "?"),
            "metric": a.metric,
            "value": a.value,
            "z_score": a.z_score,
        }
        for a in anomalies
    ]

    return templates.TemplateResponse("analytics.html", {
        "request": request,
        "settings": settings,
        "aggregates": aggregates,
        "anomalies": anomaly_list,
        "page": "analytics",
    })


@router.get("/sheets")
def sheets_page(request: Request, db: Session = Depends(get_db)):
    settings = get_settings()
    syncs = db.query(SyncLog).order_by(SyncLog.ran_at.desc()).limit(10).all()

    return templates.TemplateResponse("sheets.html", {
        "request": request,
        "settings": settings,
        "syncs": syncs,
        "page": "sheets",
    })


@router.get("/admin")
def admin_page(request: Request, db: Session = Depends(get_db)):
    settings = get_settings()
    locations = db.query(Location).all()
    sched = get_scheduler_status()

    return templates.TemplateResponse("admin.html", {
        "request": request,
        "settings": settings,
        "locations": locations,
        "scheduler": sched,
        "page": "admin",
    })
