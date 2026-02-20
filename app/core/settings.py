"""SheetPulse core settings — loaded from .env via pydantic-settings."""

from __future__ import annotations

import os
from pathlib import Path
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent.parent   # repo root


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ── Database ──────────────────────────────────────────────
    DATABASE_URL: str = "sqlite:///./sheetpulse.db"

    # ── Google Sheets ─────────────────────────────────────────
    GOOGLE_SHEET_ID: str = ""
    GOOGLE_SHEETS_SA_JSON_PATH: str = "credentials/service_account.json"

    # ── Scheduler ─────────────────────────────────────────────
    REFRESH_MINUTES: int = 15

    # ── Paths ─────────────────────────────────────────────────
    DEFAULT_CONFIG_PATH: str = str(BASE_DIR / "default_config.yaml")
    CHARTS_DIR: str = str(BASE_DIR / "app" / "static" / "charts")

    # ── Derived ───────────────────────────────────────────────
    @property
    def sheets_enabled(self) -> bool:
        """True only when both sheet ID and a valid SA JSON file are present."""
        if not self.GOOGLE_SHEET_ID:
            return False
        sa_path = Path(self.GOOGLE_SHEETS_SA_JSON_PATH)
        if not sa_path.is_absolute():
            sa_path = BASE_DIR / sa_path
        return sa_path.is_file()

    @property
    def sa_json_abs_path(self) -> Path:
        p = Path(self.GOOGLE_SHEETS_SA_JSON_PATH)
        if not p.is_absolute():
            p = BASE_DIR / p
        return p


@lru_cache()
def get_settings() -> Settings:
    return Settings()
