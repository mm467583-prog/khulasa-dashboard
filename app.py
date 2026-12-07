"""Multi-channel upload dashboard (Flask).

One panel for three YouTube channels:
  - khulasa: الخلاصة AI — 3 Shorts (14:00/16:00/18:00) + main (20:00)
  - bambo:   مغامرات بامبو — Shorts 17:30 + full episode 21:30
  - adam:    حدوتة مع آدم — Shorts 16:30 + full episode 20:30

Credentials come only from environment variables (see README.md).
Each channel has its own YouTube token env var (tokens are bound to one
channel each by Google's delegation chooser); the Drive token is shared.
The page always renders, even when tokens are missing — the parts that
need a token report a clear "not configured" state instead of crashing.
"""
import os
import re
import tempfile
import threading
import time
import uuid
from datetime import datetime

from flask import Flask, jsonify, render_template, request, send_from_directory

from khulasa import config
from khulasa.config import (
    DEFAULT_CHANNEL,
    channel_list,
    channel_slot_by_id,
    channel_slots,
    get_channel,
    publish_iso,
)
from khulasa.drive_client import (
    DriveClient,
    DriveError,
    DriveNotConfigured,
    file_info,
    pick_latest_by_prefix,
    pick_thumbnail,
    SLOT_PREFIX,
)
from khulasa.episodes import load_episode
from khulasa.metadata import get_day, parse_doc_text
from khulasa.youtube_client import (
    YouTubeClient,
    YouTubeError,
    YouTubeNotConfigured,
)

app = Flask(__name__)
app.config["JSON_AS_ASCII"] = False

# ---------------------------------------------------------------------------
# In-memory state (per process). The YouTube channel itself is the source of
# truth for what is uploaded; this is only for this session's progress.
# ---------------------------------------------------------------------------
_JOBS = {}
_JOBS_LOCK = threading.Lock()
_COMPLETED = {}  # (channel, date, slot) -> {video_id, url, publish_at}

_DOC_CACHE = {"text": None, "at": 0.0, "source": None, "error": None}
DOC_CACHE_TTL = 300  # seconds


# ---------------------------------------------------------------------------
# Clients
# ---------------------------------------------------------------------------
def get_doc_text():
    """Publishing-doc text (الخلاصة only): local file fallback (dev) or
    Drive export. Returns (text_or_None, source, error_or_None). Cached."""
    now = time.time()
    if _DOC_CACHE["text"] and now - _DOC_CACHE["at"] < DOC_CACHE_TTL:
        return _DOC_CACHE["text"], _DOC_CACHE["source"], None

    local_path = os.environ.get("KHULASA_DOC_FILE")
    if local_path:
        try:
            with open(local_path, encoding="utf-8") as fh:
                text = fh.read()
            _DOC_CACHE.update(text=text, at=now, source="local file", error=None)
            return text, "local file", None
        except OSError as exc:
            return None, "local file", f"Could not read KHULASA_DOC_FILE: {exc}"

    try:
        client = DriveClient()
        text = client.export_doc_text(config.CONSOLIDATED_DOC_ID)
        _DOC_CACHE.update(text=text, at=now, source="Google Drive", error=None)
        return text, "Google Drive", None
    except DriveNotConfigured as exc:
        return None, None, str(exc)
    except DriveError as exc:
        return None, None, str(exc)


def get_drive_client():
    try:
        return DriveClient(), None
    except DriveNotConfigured as exc:
        return None, str(exc)


def get_youtube_client(channel_key):
    """YouTube client bound to one channel's token env var."""
    channel = get_channel(channel_key)
    try:
        return YouTubeClient(token_env=channel["token_env"]), None
    except YouTubeNotConfigured as exc:
        return None, str(exc)


# ---------------------------------------------------------------------------
# Data assembly
# ---------------------------------------------------------------------------
def _youtube_status_for(yt, title):
    """Exact-title lookup on the channel: scheduled / published /
    not_uploaded / unknown. Best-effort; never raises."""
    status = {"status": "unknown"}
    if not yt or not title:
        return status
    try:
        matches = yt.find_by_title(title)
        exact = [
            m for m in matches
            if (m.get("title") or "").strip().lower() == title.strip().lower()
        ]
        if exact:
            m = exact[0]
            if m.get("privacy_status") == "private":
                return {
                    "status": "scheduled",
                    "video_id": m["video_id"],
                    "url": f"https://youtu.be/{m['video_id']}",
                    "publish_at": m.get("publish_at"),
                }
            return {
                "status": "published",
                "video_id": m["video_id"],
                "url": f"https://youtu.be/{m['video_id']}",
                "publish_at": m.get("publish_at") or m.get("published_at"),
            }
        return {"status": "not_uploaded"}
    except YouTubeError as exc:
        return {"status": "unknown", "error": str(exc)}


def _channel_info(channel):
    return {
        "key": channel["key"],
        "name": channel["name"],
        "handle": channel["handle"],
        "token_env": channel["token_env"],
        "metadata_source": channel["metadata_source"],
    }


def _build_khulasa_day(channel, date_str):
    """Original الخلاصة flow: metadata from the consolidated doc, files
    from the day folder in Drive."""
    doc_text, doc_source, doc_error = get_doc_text()
    day_meta = get_day(doc_text, date_str) if doc_text else None

    drive, drive_error = get_drive_client()
    folder = None
    folder_files = []
    if drive:
        try:
            folder = drive.find_day_folder(channel["drive_root_folder_id"], date_str)
            if folder:
                folder_files = drive.list_children(folder["id"])
        except DriveError as exc:
            drive_error = str(exc)

    yt, yt_error = get_youtube_client(channel["key"])

    videos = []
    for slot_cfg in channel["slots"]:
        slot = slot_cfg["slot"]
        meta = (day_meta or {}).get("videos", {}).get(slot, {}) if day_meta else {}
        chosen = pick_latest_by_prefix(folder_files, SLOT_PREFIX[slot]) if folder_files else None
        alternatives = (
            [f["name"] for f in folder_files if f.get("name", "").startswith(SLOT_PREFIX[slot])]
            if folder_files
            else []
        )
        thumb = None
        if slot == "main":
            thumb = pick_thumbnail(folder_files, chosen) if folder_files else None

        upload_state = _COMPLETED.get((channel["key"], date_str, slot))
        videos.append(
            {
                "slot": slot,
                "label": slot_cfg["label"],
                "publish_time": slot_cfg["time"],
                "publish_at": publish_iso(date_str, slot_cfg["time"]),
                "title": meta.get("title"),
                "description": meta.get("description", ""),
                "tags": meta.get("tags", []),
                "doc_filename": meta.get("doc_filename"),
                "doc_thumbnail": meta.get("doc_thumbnail"),
                "file": file_info(chosen),
                "alternatives": alternatives,
                "thumbnail": file_info(thumb),
                "youtube": _youtube_status_for(yt, meta.get("title")),
                "upload": upload_state,
                "episode": None,
                "episodes": [],
                "captions": {},
            }
        )

    return {
        "date": date_str,
        "channel": _channel_info(channel),
        "doc_status": "ok" if doc_text else "unavailable",
        "doc_source": doc_source,
        "doc_error": doc_error,
        "doc_day_found": bool(day_meta),
        "doc_day_status": (day_meta or {}).get("status"),
        "raw_section": (day_meta or {}).get("raw_section"),
        "drive_status": "ok" if drive else "not_configured",
        "drive_error": drive_error,
        "folder": (
            {"id": folder["id"], "name": folder["name"]} if folder else None
        ),
        "youtube_status": "ok" if yt else "not_configured",
        "youtube_error": yt_error,
        "videos": videos,
    }


def _select_episode(options, wanted):
    """Pick one episode from a Drive list: the requested number, else the
    newest (highest-numbered) folder. Returns the option dict or None."""
    if not options:
        return None
    if wanted is not None:
        for opt in options:
            if opt["number"] == wanted:
                return opt
    return options[0]


def _build_episode_day(channel, date_str, main_ep, short_ep):
    """Bambo / Adam flow: one numbered episode folder per slot.

    There are no day folders here — the operator picks the episode number
    per slot (default: the newest folder). Metadata comes from each
    episode folder's own youtube_metadata doc; when a folder has none,
    title/description/tags are empty and the UI falls back to manual
    entry before upload.
    """
    drive, drive_error = get_drive_client()
    yt, yt_error = get_youtube_client(channel["key"])

    main_options = []
    short_options = []
    if drive:
        try:
            main_options = drive.list_episode_folders(channel["episodes_folder_id"])
        except DriveError as exc:
            drive_error = str(exc)
        try:
            short_options = drive.list_episode_folders(channel["shorts_folder_id"])
        except DriveError as exc:
            drive_error = str(exc)

    main_sel = _select_episode(main_options, main_ep)
    short_sel = _select_episode(short_options, short_ep)

    videos = []
    raw_sections = []
    found_meta = 0
    folder = None
    for slot_cfg in channel["slots"]:
        slot = slot_cfg["slot"]
        if slot == "main":
            options, selected = main_options, main_sel
        else:
            options, selected = short_options, short_sel

        ep = None
        if drive and selected:
            try:
                ep = load_episode(drive, selected["folder_id"])
            except DriveError as exc:
                drive_error = str(exc)
        meta = (ep or {}).get("metadata") or {}
        if meta:
            found_meta += 1
        if ep and ep.get("metadata_text"):
            raw_sections.append(
                f"=== {selected['name']} ===\n{ep['metadata_text']}"
            )
        if slot == "main" and selected:
            folder = {"id": selected["folder_id"], "name": selected["name"]}

        upload_state = _COMPLETED.get((channel["key"], date_str, slot))
        videos.append(
            {
                "slot": slot,
                "label": slot_cfg["label"],
                "publish_time": slot_cfg["time"],
                "publish_at": publish_iso(date_str, slot_cfg["time"]),
                "title": meta.get("title"),
                "description": meta.get("description", ""),
                "tags": meta.get("tags", []),
                "title_en": meta.get("title_en"),
                "description_en": meta.get("description_en", ""),
                "playlist": meta.get("playlist"),
                "pinned_comment": meta.get("pinned_comment"),
                "doc_filename": None,
                "doc_thumbnail": None,
                "file": (ep or {}).get("video"),
                "alternatives": [],
                "thumbnail": (ep or {}).get("thumbnail"),
                "youtube": _youtube_status_for(yt, meta.get("title")),
                "upload": upload_state,
                "episode": selected,
                "episodes": options,
                "captions": (ep or {}).get("captions", {}),
            }
        )

    return {
        "date": date_str,
        "channel": _channel_info(channel),
        "doc_status": "ok" if found_meta else "unavailable",
        "doc_source": "episode folder (youtube_metadata)",
        "doc_error": None,
        "doc_day_found": found_meta > 0,
        "doc_day_status": (
            f"{found_meta} من {len(channel['slots'])} حلقة لها بيانات نشر"
            if found_meta else None
        ),
        "raw_section": "\n\n".join(raw_sections) if raw_sections else None,
        "drive_status": "ok" if drive else "not_configured",
        "drive_error": drive_error,
        "folder": folder,
        "youtube_status": "ok" if yt else "not_configured",
        "youtube_error": yt_error,
        "videos": videos,
    }


def build_day(date_str: str, channel_key: str = DEFAULT_CHANNEL,
              main_ep=None, short_ep=None) -> dict:
    """Assemble everything the UI needs for one channel-day.

    Metadata comes from the channel's source (consolidated doc for
    الخلاصة, episode folders for Bambo/Adam); file choices come from
    Drive; YouTube status is best-effort (unknown when the channel's
    YouTube token is not configured).
    """
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date_str or ""):
        return {"date": date_str, "error": "Bad date format, expected YYYY-MM-DD."}
    channel = get_channel(channel_key)
    if channel["metadata_source"] == "episode_folder":
        return _build_episode_day(channel, date_str, main_ep, short_ep)
    return _build_khulasa_day(channel, date_str)


# ---------------------------------------------------------------------------
# Upload jobs (background threads so the HTTP request never blocks on a
# multi-minute upload; the UI polls /api/job/<id>).
# ---------------------------------------------------------------------------
def _new_job(kind, channel_key, date_str, slots, episodes):
    job_id = uuid.uuid4().hex[:12]
    job = {
        "id": job_id,
        "kind": kind,
        "channel": channel_key,
        "date": date_str,
        "slots": slots,
        "episodes": episodes,
        "state": "queued",
        "step": "starting…",
        "progress": 0,
        "log": [],
        "results": {},
        "error": None,
    }
    with _JOBS_LOCK:
        _JOBS[job_id] = job
    return job


def _job_log(job, message):
    job["log"].append(message)


def _run_one(job, channel_key, date_str, slot, overrides):
    """Upload a single slot. Returns its result dict."""
    channel = get_channel(channel_key)
    slot_cfg = channel_slot_by_id(channel_key)[slot]
    result = {"slot": slot, "state": "running", "step": "preparing…"}
    job["results"][slot] = result

    episodes = job.get("episodes") or {}
    day = build_day(date_str, channel_key,
                    main_ep=episodes.get("main"), short_ep=episodes.get("short"))
    video = next((v for v in day["videos"] if v["slot"] == slot), None)
    if video is None:
        result.update(state="failed", error=f"Unknown slot: {slot}")
        return result

    title = (overrides.get("title") or video.get("title") or "").strip()
    description = overrides.get("description", video.get("description") or "")
    tags = overrides.get("tags", video.get("tags") or [])
    if isinstance(tags, str):
        tags = [t.strip() for t in tags.split(",") if t.strip()]
    publish_time = overrides.get("publish_time") or slot_cfg["time"]
    publish_at = publish_iso(date_str, publish_time)

    if not title:
        result.update(state="failed", error="No title found for this video — fill it in the form first.")
        return result
    if not video.get("file"):
        result.update(state="failed", error="No video file found in Drive for this slot.")
        return result
    # YouTube rejects publishAt in the past; require a 10-minute margin.
    try:
        when = datetime.fromisoformat(publish_at)
        if when <= datetime.now(when.tzinfo):
            result.update(state="failed", error=f"Scheduled time {publish_time} has already passed for {date_str}. Pick a later time.")
            return result
    except ValueError:
        pass

    # Idempotency: already done this session.
    done = _COMPLETED.get((channel_key, date_str, slot))
    if done:
        result.update(state="done", video_id=done["video_id"], url=done["url"],
                      step="already uploaded this session")
        return result

    yt, yt_error = get_youtube_client(channel_key)
    if not yt:
        result.update(state="failed", error=yt_error)
        return result
    drive, drive_error = get_drive_client()
    if not drive:
        result.update(state="failed", error=drive_error)
        return result

    # --- Duplicate guard (hard requirement: the Dec 5 double-upload bug) ---
    result["step"] = "checking YouTube for an existing copy…"
    _job_log(job, f"[{channel_key}/{slot}] duplicate check for title: {title}")
    try:
        dup = yt.find_duplicate(title, date_str)
    except YouTubeError as exc:
        result.update(state="failed", error=f"Duplicate check failed: {exc}")
        return result
    if dup:
        url = f"https://youtu.be/{dup['video_id']}"
        _COMPLETED[(channel_key, date_str, slot)] = {"video_id": dup["video_id"], "url": url, "publish_at": dup.get("publish_at")}
        result.update(state="duplicate", video_id=dup["video_id"], url=url,
                      step="already on YouTube — not uploaded again", error=None)
        _job_log(job, f"[{channel_key}/{slot}] duplicate found, kept existing {url}")
        return result

    # --- Download from Drive, upload to YouTube ---
    try:
        with tempfile.TemporaryDirectory(prefix="khulasa-upload-") as tmp:
            result["step"] = "downloading from Drive…"
            _job_log(job, f"[{channel_key}/{slot}] downloading {video['file']['name']}")
            video_path = os.path.join(tmp, "video.mp4")
            drive.download_file(video["file"]["id"], video_path)

            thumb_path = None
            if slot == "main" and video.get("thumbnail"):
                thumb_name = video["thumbnail"]["name"]
                ext = ".png" if thumb_name.lower().endswith(".png") else ".jpg"
                thumb_path = os.path.join(tmp, "thumb" + ext)
                drive.download_file(video["thumbnail"]["id"], thumb_path)

            result["step"] = "uploading to YouTube…"
            _job_log(job, f"[{channel_key}/{slot}] uploading to YouTube")

            def _progress(pct):
                result["progress"] = pct

            out = yt.upload_video(
                video_path, title, description, tags, publish_at,
                thumbnail_path=thumb_path, progress_cb=_progress,
                category_id=channel["category_id"],
            )
            result.update(
                state="done", video_id=out["video_id"], url=out["url"],
                step="uploaded + scheduled", progress=100,
                thumbnail_set=out.get("thumbnail_set", False),
            )
            if out.get("thumbnail_error"):
                result["thumbnail_error"] = out["thumbnail_error"]
            _COMPLETED[(channel_key, date_str, slot)] = {
                "video_id": out["video_id"], "url": out["url"], "publish_at": publish_at,
            }
            _job_log(job, f"[{channel_key}/{slot}] done: {out['url']}")

            # --- Captions (Bambo/Adam SOP: ar+en CC). Best-effort: a
            # caption failure must not fail the upload itself. ---
            caption_files = video.get("captions") or {}
            if caption_files:
                result["step"] = "uploading subtitles…"
                captions_done = []
                caption_errors = []
                for lang, cap in sorted(caption_files.items()):
                    try:
                        content = drive.download_text(
                            {"id": cap["id"], "mimeType": cap.get("mimeType", "")}
                        ).encode("utf-8")
                        yt.upload_caption(
                            out["video_id"], content, lang,
                            "Arabic" if lang == "ar" else "English",
                        )
                        captions_done.append(lang)
                        _job_log(job, f"[{channel_key}/{slot}] {lang} captions uploaded")
                    except Exception as exc:  # noqa: BLE001
                        caption_errors.append(f"{lang}: {exc}")
                result["captions"] = captions_done
                if caption_errors:
                    result["caption_errors"] = caption_errors
    except (DriveError, YouTubeError) as exc:
        result.update(state="failed", error=str(exc))
    except Exception as exc:  # noqa: BLE001 - surface unexpected errors
        result.update(state="failed", error=f"Unexpected error: {exc}")
    return result


def _run_job(job, channel_key, date_str, slots, overrides_by_slot):
    job["state"] = "running"
    try:
        for slot in slots:
            job["step"] = f"uploading {channel_slot_by_id(channel_key)[slot]['label']}…"
            _run_one(job, channel_key, date_str, slot, overrides_by_slot.get(slot, {}))
        failed = [s for s, r in job["results"].items() if r.get("state") == "failed"]
        job["state"] = "failed" if failed else "done"
        job["step"] = "finished" if not failed else "finished with errors"
    except Exception as exc:  # noqa: BLE001
        job["state"] = "failed"
        job["error"] = str(exc)


def _start_job(kind, channel_key, date_str, slots, overrides_by_slot, episodes):
    job = _new_job(kind, channel_key, date_str, slots, episodes)
    thread = threading.Thread(
        target=_run_job, args=(job, channel_key, date_str, slots, overrides_by_slot), daemon=True
    )
    thread.start()
    return job


def _parse_episode_param(value):
    """Episode number from a query/body param, or None."""
    try:
        number = int(value)
    except (TypeError, ValueError):
        return None
    return number if number > 0 else None


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------
@app.route("/healthz")
def healthz():
    return jsonify({"ok": True})


@app.route("/")
def index():
    return render_template(
        "index.html",
        channels=channel_list(),
        default_channel=DEFAULT_CHANNEL,
        today=datetime.now(config.CAIRO_TZ).strftime("%Y-%m-%d"),
    )


@app.route("/api/status")
def api_status():
    return jsonify(
        {
            "channels": config.channel_status(),
            "channel_list": channel_list(),
            "drive_token": config.get_env_json("DRIVE_TOKEN_JSON") is not None,
        }
    )


@app.route("/api/day")
def api_day():
    date_str = request.args.get("date") or datetime.now(config.CAIRO_TZ).strftime("%Y-%m-%d")
    channel_key = request.args.get("channel") or DEFAULT_CHANNEL
    return jsonify(build_day(
        date_str, channel_key,
        main_ep=_parse_episode_param(request.args.get("main_ep")),
        short_ep=_parse_episode_param(request.args.get("short_ep")),
    ))


@app.route("/api/job/<job_id>")
def api_job(job_id):
    with _JOBS_LOCK:
        job = _JOBS.get(job_id)
    if not job:
        return jsonify({"error": "Unknown job."}), 404
    return jsonify(job)


@app.route("/api/upload", methods=["POST"])
def api_upload():
    data = request.get_json(silent=True) or {}
    date_str = data.get("date")
    slot = data.get("slot")
    channel_key = data.get("channel") or DEFAULT_CHANNEL
    channel = get_channel(channel_key)
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date_str or ""):
        return jsonify({"error": "Bad date, expected YYYY-MM-DD."}), 400
    if slot not in channel_slot_by_id(channel_key):
        return jsonify({"error": "Bad slot."}), 400
    overrides = {
        k: data[k]
        for k in ("title", "description", "tags", "publish_time")
        if k in data and data[k] is not None
    }
    episodes = {
        "main": _parse_episode_param(data.get("main_ep")),
        "short": _parse_episode_param(data.get("short_ep")),
    }
    job = _start_job("single", channel["key"], date_str, [slot], {slot: overrides}, episodes)
    return jsonify({"job_id": job["id"]})


@app.route("/api/upload-all", methods=["POST"])
def api_upload_all():
    data = request.get_json(silent=True) or {}
    date_str = data.get("date")
    channel_key = data.get("channel") or DEFAULT_CHANNEL
    channel = get_channel(channel_key)
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date_str or ""):
        return jsonify({"error": "Bad date, expected YYYY-MM-DD."}), 400
    overrides_by_slot = data.get("overrides") or {}
    slots = [s["slot"] for s in channel["slots"]]
    episodes = {
        "main": _parse_episode_param(data.get("main_ep")),
        "short": _parse_episode_param(data.get("short_ep")),
    }
    job = _start_job("all", channel["key"], date_str, slots, overrides_by_slot, episodes)
    return jsonify({"job_id": job["id"]})


# ---------------------------------------------------------------------------
# PWA: manifest + service worker (served from the root so the worker's
# scope covers the whole app). API responses are never cached.
# ---------------------------------------------------------------------------
@app.route("/manifest.json")
def manifest():
    return send_from_directory(
        os.path.join(app.root_path, "static"),
        "manifest.json",
        mimetype="application/manifest+json",
    )


@app.route("/sw.js")
def service_worker():
    return send_from_directory(
        os.path.join(app.root_path, "static"),
        "sw.js",
        mimetype="application/javascript",
    )


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=True)
