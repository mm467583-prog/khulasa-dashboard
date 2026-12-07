"""Configuration for the multi-channel upload dashboard.

Three YouTube channels in one panel:
  - khulasa: الخلاصة AI (the original channel)
  - bambo:   مغامرات بامبو - Bambo Adventures
  - adam:    حدوتة مع آدم

All secrets come from environment variables. Nothing secret is hardcoded
here — each channel's YouTube OAuth token is set by the operator in
Railway as full JSON contents. YouTube tokens are tied to ONE channel
each (Google delegation chooser), so every channel needs its OWN token
env var; the Drive token is shared (same Google account owns all the
Drive folders).

Daily slots are Cairo times (see the Bambo/Adam master SOP "golden
schedule": Bambo Shorts 17:30 / episode 21:30, Adam Shorts 16:30 /
episode 20:30, الخلاصة Shorts 14:00/16:00/18:00 / main 20:00).
"""
import json
import os
from datetime import datetime
from zoneinfo import ZoneInfo

CAIRO_TZ = ZoneInfo("Africa/Cairo")

# --- OAuth scopes -------------------------------------------------------------
# youtube.readonly is needed by the duplicate guard (forMine search must
# see the channel's own private/scheduled videos); youtube.upload for
# uploads. The tokens in Railway were granted both scopes.
YOUTUBE_SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
]
DRIVE_SCOPES = ["https://www.googleapis.com/auth/drive.readonly"]

# --- Channels ------------------------------------------------------------------
# metadata_source:
#   "consolidated_doc" — one Google Doc with all days (الخلاصة AI), day
#       folders under the channel Drive root.
#   "episode_folder" — one numbered episode folder per video, each holding
#       its own youtube_metadata doc (Bambo / Adam). There are no day
#       folders; the operator picks the episode number per slot.
CHANNELS = {
    "khulasa": {
        "key": "khulasa",
        "name": "الخلاصة AI",
        "handle": "@AlKholasaAI",
        "channel_id": os.environ.get(
            "KHULASA_CHANNEL_ID", "UCfB-OZv307n6Gtm6mHPulZQ"
        ),
        "category_id": "28",  # Science & Technology
        "token_env": "YT_TOKEN_JSON",
        "metadata_source": "consolidated_doc",
        "drive_root_folder_id": os.environ.get(
            "KHULASA_DRIVE_FOLDER_ID", "1pHFn7Amhthc2-UjhlpPWokFdSFm8e5ot"
        ),
        "doc_id": os.environ.get(
            "KHULASA_DOC_ID", "1Pb2NE8zcbeH--sCVb23rE1rW9Dqn2E5XWh0EoUs1I8o"
        ),
        "slots": [
            {"slot": "short1", "label": "شورت 1", "time": "14:00"},
            {"slot": "short2", "label": "شورت 2", "time": "16:00"},
            {"slot": "short3", "label": "شورت 3", "time": "18:00"},
            {"slot": "main", "label": "الفيديو الرئيسي", "time": "20:00"},
        ],
    },
    "bambo": {
        "key": "bambo",
        "name": "مغامرات بامبو",
        "handle": "@bambo_adventures",
        "channel_id": "UCjG6yestMCjUaYxHScUexdw",
        "category_id": "24",  # Entertainment (SOP states no numeric
        # category; 24 is the dashboard's documented choice for cartoons)
        "token_env": "YT_TOKEN_BAMBO_JSON",
        "metadata_source": "episode_folder",
        "drive_root_folder_id": "1ImkwgXi_XWr9eJZ5MrdJ6pShSbBBM3Yx",
        "episodes_folder_id": "14RM7S8EtoDXOnr7tYnKasiyJxHoAVkYk",
        "shorts_folder_id": "1iBrjGYGaU7W7a0CsRxEmxDkyRlXKC1pq",
        "slots": [
            {"slot": "short", "label": "الشورتس", "time": "17:30"},
            {"slot": "main", "label": "الحلقة الكاملة", "time": "21:30"},
        ],
    },
    "adam": {
        "key": "adam",
        "name": "حدوتة مع آدم",
        "handle": "@HadoutaWithAdam",
        "channel_id": "UCnnBxAV2ypYFsrY7kT_LH1A",
        "category_id": "24",  # Entertainment (same documented choice as Bambo)
        "token_env": "YT_TOKEN_ADAM_JSON",
        "metadata_source": "episode_folder",
        "drive_root_folder_id": "1ImkwgXi_XWr9eJZ5MrdJ6pShSbBBM3Yx",
        "episodes_folder_id": "1CuAFI2pMK8IE5kCdEjRsYiUxdAdZauJ3",
        "shorts_folder_id": "1OfB8CaZ-okHPUp7LLmVcSC0lP7c8ngZh",
        "slots": [
            {"slot": "short", "label": "الشورتس", "time": "16:30"},
            {"slot": "main", "label": "الحلقة الكاملة", "time": "20:30"},
        ],
    },
}

CHANNEL_ORDER = ["khulasa", "bambo", "adam"]
DEFAULT_CHANNEL = "khulasa"

# --- Backward-compatible aliases for the original (الخلاصة) channel ----------
# Older code and the الخلاصة-only paths use these names; they now point at
# the khulasa entry of CHANNELS.
CHANNEL_ID = CHANNELS["khulasa"]["channel_id"]
CHANNEL_HANDLE = CHANNELS["khulasa"]["handle"]
CHANNEL_NAME = CHANNELS["khulasa"]["name"]
DRIVE_ROOT_FOLDER_ID = CHANNELS["khulasa"]["drive_root_folder_id"]
CONSOLIDATED_DOC_ID = CHANNELS["khulasa"]["doc_id"]
SLOTS = CHANNELS["khulasa"]["slots"]
SLOT_BY_ID = {s["slot"]: s for s in SLOTS}
YOUTUBE_CATEGORY_ID = CHANNELS["khulasa"]["category_id"]


def get_channel(key: str | None) -> dict:
    """Channel config for `key`; falls back to the default (khulasa) for
    unknown or missing keys, so old clients keep working."""
    if key in CHANNELS:
        return CHANNELS[key]
    return CHANNELS[DEFAULT_CHANNEL]


def channel_slots(key: str) -> list:
    return get_channel(key)["slots"]


def channel_slot_by_id(key: str) -> dict:
    return {s["slot"]: s for s in channel_slots(key)}


def channel_list() -> list:
    """Public channel info for the UI switcher (no secrets)."""
    return [
        {
            "key": ch["key"],
            "name": ch["name"],
            "handle": ch["handle"],
            "slots": ch["slots"],
        }
        for ch in (CHANNELS[k] for k in CHANNEL_ORDER)
    ]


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
    """Which credential env vars are present (booleans only — never values).

    Drive is shared across channels; each channel has its own YouTube
    token env var. Kept for the الخلاصة-only status endpoint; new code
    should use channel_status().
    """
    return {
        "youtube_token": get_env_json("YT_TOKEN_JSON") is not None,
        "youtube_client_secret": get_env_json("YT_CLIENT_SECRET_JSON") is not None,
        "drive_token": get_env_json("DRIVE_TOKEN_JSON") is not None,
        "doc_file_fallback": bool(os.environ.get("KHULASA_DOC_FILE")),
    }


def channel_status() -> dict:
    """Per-channel configuration state (booleans only — never values)."""
    drive_ok = get_env_json("DRIVE_TOKEN_JSON") is not None
    out = {}
    for key in CHANNEL_ORDER:
        ch = CHANNELS[key]
        out[key] = {
            "name": ch["name"],
            "handle": ch["handle"],
            "token_env": ch["token_env"],
            "youtube_token": get_env_json(ch["token_env"]) is not None,
            "drive_token": drive_ok,
        }
    return out
