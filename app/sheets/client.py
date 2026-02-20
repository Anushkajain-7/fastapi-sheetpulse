"""Google Sheets API client — auth + low-level helpers."""

from __future__ import annotations

from typing import Any

from app.core.settings import get_settings
from app.core.logging import get_logger

log = get_logger("sheets.client")

_service = None


def get_sheets_service():
    """
    Return an authenticated Google Sheets service object, or None if
    credentials are unavailable.
    """
    global _service
    settings = get_settings()

    if not settings.sheets_enabled:
        log.info("Google Sheets disabled (missing credentials or sheet ID).")
        return None

    if _service is not None:
        return _service

    try:
        from google.oauth2.service_account import Credentials
        from googleapiclient.discovery import build

        SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]
        creds = Credentials.from_service_account_file(
            str(settings.sa_json_abs_path), scopes=SCOPES
        )
        _service = build("sheets", "v4", credentials=creds, cache_discovery=False)
        log.info("Google Sheets service authenticated successfully.")
        return _service
    except Exception as exc:
        log.error("Failed to authenticate Google Sheets: %s", exc)
        return None


def ensure_headers(tab_name: str, headers: list[str]) -> bool:
    """
    Check if the first row of a tab already has headers.
    If not, write them. Returns True on success.
    """
    svc = get_sheets_service()
    if svc is None:
        return False

    settings = get_settings()
    sheet_id = settings.GOOGLE_SHEET_ID

    try:
        result = svc.spreadsheets().values().get(
            spreadsheetId=sheet_id,
            range=f"{tab_name}!A1:{_col_letter(len(headers))}1",
        ).execute()

        existing = result.get("values", [[]])[0] if result.get("values") else []

        if existing == headers:
            log.info("Headers already present in %s.", tab_name)
            return True

        if not existing or all(c.strip() == "" for c in existing):
            svc.spreadsheets().values().update(
                spreadsheetId=sheet_id,
                range=f"{tab_name}!A1",
                valueInputOption="RAW",
                body={"values": [headers]},
            ).execute()
            log.info("Wrote headers to %s.", tab_name)
            return True
        else:
            log.warning("Tab %s already has non-matching headers: %s", tab_name, existing)
            return True

    except Exception as exc:
        log.error("ensure_headers(%s) failed: %s", tab_name, exc)
        return False


def append_rows(tab_name: str, rows: list[list[Any]]) -> int:
    """Append rows to a tab. Returns number of rows appended."""
    svc = get_sheets_service()
    if svc is None or not rows:
        return 0

    settings = get_settings()
    try:
        result = svc.spreadsheets().values().append(
            spreadsheetId=settings.GOOGLE_SHEET_ID,
            range=f"{tab_name}!A:Z",
            valueInputOption="RAW",
            insertDataOption="INSERT_ROWS",
            body={"values": rows},
        ).execute()
        updated = result.get("updates", {}).get("updatedRows", len(rows))
        log.info("Appended %d rows to %s.", updated, tab_name)
        return updated
    except Exception as exc:
        log.error("append_rows(%s) failed: %s", tab_name, exc)
        return 0


def clear_and_write(tab_name: str, headers: list[str], rows: list[list[Any]]) -> int:
    """Clear all data in a tab (except row 1) and write fresh rows."""
    svc = get_sheets_service()
    if svc is None:
        return 0

    settings = get_settings()
    try:
        # Clear data rows (keep row 1 header)
        svc.spreadsheets().values().clear(
            spreadsheetId=settings.GOOGLE_SHEET_ID,
            range=f"{tab_name}!A2:Z10000",
            body={},
        ).execute()

        ensure_headers(tab_name, headers)

        if rows:
            svc.spreadsheets().values().update(
                spreadsheetId=settings.GOOGLE_SHEET_ID,
                range=f"{tab_name}!A2",
                valueInputOption="RAW",
                body={"values": rows},
            ).execute()

        log.info("Clear+write %d rows to %s.", len(rows), tab_name)
        return len(rows)
    except Exception as exc:
        log.error("clear_and_write(%s) failed: %s", tab_name, exc)
        return 0


def _col_letter(n: int) -> str:
    """Convert 1-based column number to letter (1→A, 26→Z, 27→AA)."""
    result = ""
    while n > 0:
        n -= 1
        result = chr(65 + n % 26) + result
        n //= 26
    return result
