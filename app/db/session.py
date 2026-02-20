"""Database engine, session factory, and initialisation helpers."""

from __future__ import annotations

import json
from pathlib import Path

import yaml
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import sessionmaker, Session

from app.core.settings import get_settings
from app.core.logging import get_logger
from app.db.models import Base, Location

log = get_logger("db.session")

_engine = None
_SessionLocal = None


def _get_engine():
    global _engine
    if _engine is None:
        settings = get_settings()
        url = settings.DATABASE_URL
        connect_args = {}
        if url.startswith("sqlite"):
            connect_args["check_same_thread"] = False
        _engine = create_engine(url, connect_args=connect_args, echo=False)
    return _engine


def get_session_factory() -> sessionmaker:
    global _SessionLocal
    if _SessionLocal is None:
        _SessionLocal = sessionmaker(bind=_get_engine(), autoflush=False, expire_on_commit=False)
    return _SessionLocal


def get_db():
    """FastAPI dependency that yields a DB session."""
    factory = get_session_factory()
    db: Session = factory()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Create tables and seed default locations if the table is empty."""
    engine = _get_engine()
    Base.metadata.create_all(bind=engine)
    log.info("Database tables ensured.")

    factory = get_session_factory()
    db = factory()
    try:
        count = db.query(Location).count()
        if count == 0:
            _seed_locations(db)
        else:
            log.info("Locations already seeded (%d rows).", count)
    finally:
        db.close()


def _seed_locations(db: Session) -> None:
    """Load default cities from YAML config."""
    settings = get_settings()
    cfg_path = Path(settings.DEFAULT_CONFIG_PATH)
    if not cfg_path.exists():
        log.warning("Default config not found at %s — skipping seed.", cfg_path)
        return

    with open(cfg_path) as f:
        cfg = yaml.safe_load(f)

    tz = cfg.get("timezone", "Asia/Kolkata")
    for city in cfg.get("cities", []):
        loc = Location(
            name=city["name"],
            lat=city["lat"],
            lon=city["lon"],
            timezone=tz,
            enabled=city.get("enabled", True),
        )
        db.add(loc)
    db.commit()
    log.info("Seeded %d default locations.", len(cfg.get("cities", [])))
