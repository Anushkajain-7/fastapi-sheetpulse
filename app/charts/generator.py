"""Matplotlib PNG chart generation for weather dashboards."""

from __future__ import annotations

import os
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")  # Non-interactive backend
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import numpy as np

from sqlalchemy.orm import Session

from app.core.settings import get_settings
from app.core.logging import get_logger
from app.db.models import Location, WeatherPoint, Anomaly
from app.analytics.rolling import compute_rolling_averages

log = get_logger("charts.generator")

# ── Colour palette ───────────────────────────────────────────
COLORS = {
    "temperature": "#FF6B6B",
    "humidity": "#4ECDC4",
    "precipitation": "#45B7D1",
    "windspeed": "#96CEB4",
    "anomaly": "#FFE66D",
    "rolling": "#C9B1FF",
    "bg": "#1a1a2e",
    "card": "#16213e",
    "grid": "#2a2a4a",
    "text": "#e0e0e0",
}

STYLE_PARAMS = {
    "figure.facecolor": COLORS["bg"],
    "axes.facecolor": COLORS["card"],
    "axes.edgecolor": COLORS["grid"],
    "axes.labelcolor": COLORS["text"],
    "xtick.color": COLORS["text"],
    "ytick.color": COLORS["text"],
    "text.color": COLORS["text"],
    "grid.color": COLORS["grid"],
    "grid.alpha": 0.3,
}


def _ensure_dir() -> Path:
    charts_dir = Path(get_settings().CHARTS_DIR)
    charts_dir.mkdir(parents=True, exist_ok=True)
    return charts_dir


def _make_filename(city: str, metric: str, window: str = "24h") -> str:
    safe_city = city.lower().replace(" ", "_")
    return f"{safe_city}_{metric}_{window}.png"


def _plot_timeseries(
    times: list[datetime],
    values: list[float],
    title: str,
    ylabel: str,
    color: str,
    filepath: Path,
    anomaly_times: list[datetime] | None = None,
    anomaly_values: list[float] | None = None,
    rolling: list[float | None] | None = None,
) -> None:
    """Generate a styled time-series chart and save as PNG."""
    with plt.rc_context(STYLE_PARAMS):
        fig, ax = plt.subplots(figsize=(10, 4), dpi=100)

        ax.plot(times, values, color=color, linewidth=1.5, alpha=0.9, label="Observed")

        if rolling:
            valid_idx = [i for i, v in enumerate(rolling) if v is not None]
            if valid_idx:
                ax.plot(
                    [times[i] for i in valid_idx],
                    [rolling[i] for i in valid_idx],
                    color=COLORS["rolling"], linewidth=1.2, alpha=0.7,
                    linestyle="--", label="Rolling Avg",
                )

        if anomaly_times and anomaly_values:
            ax.scatter(
                anomaly_times, anomaly_values,
                color=COLORS["anomaly"], s=60, zorder=5,
                marker="^", edgecolors="white", linewidths=0.5,
                label="Anomaly",
            )

        ax.set_title(title, fontsize=13, fontweight="bold", pad=10)
        ax.set_ylabel(ylabel, fontsize=10)
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b %H:%M"))
        ax.xaxis.set_major_locator(mdates.AutoDateLocator())
        fig.autofmt_xdate(rotation=30)
        ax.grid(True, alpha=0.3)
        ax.legend(loc="upper right", fontsize=8, framealpha=0.5)

        plt.tight_layout()
        fig.savefig(filepath, bbox_inches="tight")
        plt.close(fig)


def generate_city_charts(
    db: Session,
    location: Location,
    window_hours: int = 24,
) -> list[str]:
    """Generate all metric charts for a single city. Returns list of file paths."""
    charts_dir = _ensure_dir()
    window_tag = f"{window_hours}h" if window_hours <= 48 else f"{window_hours // 24}d"
    cutoff = datetime.utcnow() - timedelta(hours=window_hours)

    points = (
        db.query(WeatherPoint)
        .filter(WeatherPoint.location_id == location.id, WeatherPoint.timestamp >= cutoff)
        .order_by(WeatherPoint.timestamp)
        .all()
    )

    if not points:
        log.warning("No data for %s in last %dh — skipping charts.", location.name, window_hours)
        return []

    times = [p.timestamp for p in points]
    generated: list[str] = []

    # Anomalies for this location in the window
    anom_rows = (
        db.query(Anomaly)
        .filter(Anomaly.location_id == location.id, Anomaly.timestamp >= cutoff)
        .all()
    )
    anom_by_metric: dict[str, list] = {}
    for a in anom_rows:
        anom_by_metric.setdefault(a.metric, []).append(a)

    metric_cfg = [
        ("temperature", [p.temperature for p in points], "Temperature (°C)", COLORS["temperature"]),
        ("precipitation", [p.precipitation for p in points], "Precipitation (mm)", COLORS["precipitation"]),
        ("windspeed", [p.windspeed for p in points], "Wind Speed (km/h)", COLORS["windspeed"]),
        ("humidity", [p.humidity for p in points], "Humidity (%)", COLORS["humidity"]),
    ]

    for metric_key, values, ylabel, color in metric_cfg:
        clean_vals = [v if v is not None else 0.0 for v in values]
        rolling = compute_rolling_averages(clean_vals, window_size=6)

        anomalies = anom_by_metric.get(metric_key, [])
        at = [a.timestamp for a in anomalies]
        av = [a.value for a in anomalies]

        fname = _make_filename(location.name, metric_key, window_tag)
        fpath = charts_dir / fname

        _plot_timeseries(
            times=times,
            values=clean_vals,
            title=f"{location.name} — {ylabel} (last {window_tag})",
            ylabel=ylabel,
            color=color,
            filepath=fpath,
            anomaly_times=at,
            anomaly_values=av,
            rolling=rolling,
        )
        generated.append(fname)

    # ── Anomaly-specific chart ────────────────────────────────
    if anom_rows:
        fname = _make_filename(location.name, "anomalies", window_tag)
        fpath = charts_dir / fname

        with plt.rc_context(STYLE_PARAMS):
            fig, ax = plt.subplots(figsize=(10, 4), dpi=100)
            for metric_key, vals, ylabel, color in metric_cfg:
                clean = [v if v is not None else 0.0 for v in vals]
                ax.plot(times, clean, color=color, linewidth=1, alpha=0.4, label=metric_key)

            for a in anom_rows:
                ax.scatter(
                    [a.timestamp], [a.value],
                    color=COLORS["anomaly"], s=80, zorder=5,
                    marker="^", edgecolors="white", linewidths=0.8,
                )
            ax.set_title(f"{location.name} — Anomalies (last {window_tag})", fontsize=13, fontweight="bold", pad=10)
            ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b %H:%M"))
            fig.autofmt_xdate(rotation=30)
            ax.grid(True, alpha=0.3)
            ax.legend(loc="upper right", fontsize=8, framealpha=0.5)
            plt.tight_layout()
            fig.savefig(fpath, bbox_inches="tight")
            plt.close(fig)

        generated.append(fname)

    log.info("Generated %d charts for %s.", len(generated), location.name)
    return generated


def generate_all_charts(db: Session, window_hours: int = 24) -> int:
    """Generate charts for every enabled location. Returns total chart count."""
    locations = db.query(Location).filter(Location.enabled == True).all()
    total = 0
    for loc in locations:
        charts = generate_city_charts(db, loc, window_hours)
        total += len(charts)
    log.info("Total charts generated: %d", total)
    return total
