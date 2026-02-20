"""SheetPulse — FastAPI application factory."""

from __future__ import annotations

import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.core.settings import get_settings
from app.core.logging import setup_logging, get_logger
from app.db.session import init_db
from app.sheets.sync_writer import ensure_all_headers
from app.scheduler.jobs import start_scheduler, stop_scheduler, run_pipeline

log = get_logger("main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup / shutdown lifecycle."""
    setup_logging()
    log.info("🚀 SheetPulse starting up…")

    settings = get_settings()

    # Ensure directories
    Path(settings.CHARTS_DIR).mkdir(parents=True, exist_ok=True)

    # Init DB + seed
    init_db()

    # Ensure Google Sheets headers
    if settings.sheets_enabled:
        log.info("Google Sheets enabled — ensuring tab headers.")
        ensure_all_headers()
    else:
        log.info("Google Sheets disabled — sync features inactive.")

    # Start scheduler
    start_scheduler()

    # Run initial pipeline in background thread
    t = threading.Thread(target=run_pipeline, daemon=True)
    t.start()
    log.info("Initial pipeline triggered in background.")

    yield

    # Shutdown
    stop_scheduler()
    log.info("SheetPulse shut down.")


def create_app() -> FastAPI:
    app = FastAPI(
        title="SheetPulse",
        description="Weather analytics dashboard with Google Sheets sync",
        version="1.0.0",
        lifespan=lifespan,
    )

    # Static files
    static_dir = Path(__file__).resolve().parent / "static"
    static_dir.mkdir(parents=True, exist_ok=True)
    (static_dir / "charts").mkdir(parents=True, exist_ok=True)
    (static_dir / "css").mkdir(parents=True, exist_ok=True)
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

    # Routes
    from app.routes.pages import router as pages_router
    from app.routes.api import router as api_router
    app.include_router(pages_router)
    app.include_router(api_router)

    return app


app = create_app()
