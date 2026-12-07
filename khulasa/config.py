"""Configuration for the Khulasa AI upload dashboard.

All secrets come from environment variables. Nothing secret is hardcoded
here — the YouTube and Drive OAuth tokens are set by the operator in
Railway (or a local .env file) as full JSON contents.
"""
import json
import os
from datetime import datetime
from zoneinfo import ZoneInfo

# --- Channel / Drive (public identifiers, not secrets) -----------------------
CHANNEL_ID = os.environ.get("KHULASA_CHANNEL_ID", "UCfB-OZv307n6Gtm6mHPulZQ")
CHANNEL_HANDLE = "@AlKholasaAI"
CHANNEL_NAME = "الخلاصة AI"
DRIVE_ROOT_FOLDER_ID = os.environ.get(
    "KHULASA_DRIVE_FOLDER_ID", "1pHFn7Amhthc2-UjhlpPWokFdSFm8e5ot"
)
CONSOLIDATED_DOC_ID = os.environ.get(
    "KHULASA_DOC_ID", "1Pb2NE8zcbeH--sCVb23rE1rW9Dqn2E5XWh0EoUs1I8o"
)

# --- OAuth scopes -------------------------------------------------------------
YOUTUBE_SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
DRIVE_SCOPES = ["https://www.googleapis.com/auth/drive.readonly"]

# --- Daily publishing pattern (Cairo time) ------------------------------------
# slot -> (Arabic label, scheduled time). Order is chronological.
SLOTS = [
    {"slot": "short1", "label": "شورت 1", "time": "14:00"},
    {"slot": "short2", "label": "شورت 2", "time": "16:00"},
    {"slot": "short3", "label": "شورت 3", "time": "18:00"},
    {"slot": "main", "label": "الفيديو الرئيسي", "time": "20:00"},
]
SLOT_BY_ID = {s["slot"]: s for s in SLOTS}

CAIRO_TZ = ZoneInfo("Africa/Cairo")
YOUTUBE_CATEGORY_ID = "28"  # Science & Technology


def publish_iso(date_str: str, time_str: str) -> str:
    """Combine a YYYY-MM-DD date and HH:MM Cairo time into an RFC 3339 string
    with the Cairo UTC offset, as required by YouTube's publishAt."""
    dt = datetime.strptime(f"{date_str} {time_str}", "%Y-%m-%d %H:%M")
    return dt.replace(tzinfo=CAIRO_TZ).isoformat()


def get_env_json(name: str):
    """Parse an env var holding full JSON contents. Returns None when unset
    or unparseable (caller decides how to report it)."""
    raw = os.environ.get(name)
    if not raw:
        return None
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return None


def configured_status() -> dict:
    """Which credential env vars are present (booleans only — never values)."""
    return {
        "youtube_token": get_env_json("YT_TOKEN_JSON") is not None,
        "youtube_client_secret": get_env_json("YT_CLIENT_SECRET_JSON") is not None,
        "drive_token": get_env_json("DRIVE_TOKEN_JSON") is not None,
        "doc_file_fallback": bool(os.environ.get("KHULASA_DOC_FILE")),
    }
