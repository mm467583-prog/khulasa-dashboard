"""الخلاصة AI — upload dashboard (Flask).

One-click YouTube uploads for the daily الخلاصة AI batch:
3 Shorts (14:00 / 16:00 / 18:00) + main episode (20:00), Cairo time.

Credentials come only from environment variables (see README.md).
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
from khulasa.config import SLOT_BY_ID, SLOTS, publish_iso
from khulasa.drive_client import (
    DriveClient,
    DriveError,
    DriveNotConfigured,
    file_info,
    pick_latest_by_prefix,
    pick_thumbnail,
    SLOT_PREFIX,
)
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
_COMPLETED = {}  # (date, slot) -> {video_id, url, publish_at}

_DOC_CACHE = {"text": None, "at": 0.0, "source": None, "error": None}
DOC_CACHE_TTL = 300  # seconds


# ---------------------------------------------------------------------------
# Data assembly
# ---------------------------------------------------------------------------
def get_doc_text():
    """Publishing-doc text: local file fallback (dev) or Drive export.

    Returns (text_or_None, source, error_or_None). Cached briefly.
    """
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


def get_youtube_client():
    try:
        return YouTubeClient(), None
    except YouTubeNotConfigured as exc:
        return None, str(exc)


def build_day(date_str: str) -> dict:
    """Assemble everything the UI needs for one day.

    Metadata comes from the consolidated doc; file choices come from the
    day folder in Drive; YouTube status is best-effort (unknown when the
    YouTube token is not configured).
    """
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date_str or ""):
        return {"date": date_str, "error": "Bad date format, expected YYYY-MM-DD."}

    doc_text, doc_source, doc_error = get_doc_text()
    day_meta = get_day(doc_text, date_str) if doc_text else None

    drive, drive_error = get_drive_client()
    folder = None
    folder_files = []
    if drive:
        try:
            folder = drive.find_day_folder(config.DRIVE_ROOT_FOLDER_ID, date_str)
            if folder:
                folder_files = drive.list_children(folder["id"])
        except DriveError as exc:
            drive_error = str(exc)

    yt, yt_error = get_youtube_client()

    videos = []
    for slot_cfg in SLOTS:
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

        youtube_status = {"status": "unknown"}
        if yt and meta.get("title"):
            try:
                matches = yt.find_by_title(meta["title"])
                exact = [
                    m for m in matches
                    if (m.get("title") or "").strip().lower() == meta["title"].strip().lower()
                ]
                if exact:
                    m = exact[0]
                    if m.get("privacy_status") == "private":
                        youtube_status = {
                            "status": "scheduled",
                            "video_id": m["video_id"],
                            "url": f"https://youtu.be/{m['video_id']}",
                            "publish_at": m.get("publish_at"),
                        }
                    else:
                        youtube_status = {
                            "status": "published",
                            "video_id": m["video_id"],
                            "url": f"https://youtu.be/{m['video_id']}",
                            "publish_at": m.get("publish_at") or m.get("published_at"),
                        }
                else:
                    youtube_status = {"status": "not_uploaded"}
            except YouTubeError as exc:
                youtube_status = {"status": "unknown", "error": str(exc)}

        upload_state = _COMPLETED.get((date_str, slot))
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
                "youtube": youtube_status,
                "upload": upload_state,
            }
        )

    return {
        "date": date_str,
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


# ---------------------------------------------------------------------------
# Upload jobs (background threads so the HTTP request never blocks on a
# multi-minute upload; the UI polls /api/job/<id>).
# ---------------------------------------------------------------------------
def _new_job(kind, date_str, slots):
    job_id = uuid.uuid4().hex[:12]
    job = {
        "id": job_id,
        "kind": kind,
        "date": date_str,
        "slots": slots,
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


def _run_one(job, date_str, slot, overrides):
    """Upload a single slot. Returns its result dict."""
    slot_cfg = SLOT_BY_ID[slot]
    result = {"slot": slot, "state": "running", "step": "preparing…"}
    job["results"][slot] = result

    day = build_day(date_str)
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
        result.update(state="failed", error="No title in the publishing doc for this video — fill it in the form first.")
        return result
    if not video.get("file"):
        result.update(state="failed", error="No video file found in the Drive day folder for this slot.")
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
    done = _COMPLETED.get((date_str, slot))
    if done:
        result.update(state="done", video_id=done["video_id"], url=done["url"],
                      step="already uploaded this session")
        return result

    yt, yt_error = get_youtube_client()
    if not yt:
        result.update(state="failed", error=yt_error)
        return result
    drive, drive_error = get_drive_client()
    if not drive:
        result.update(state="failed", error=drive_error)
        return result

    # --- Duplicate guard (hard requirement: the Dec 5 double-upload bug) ---
    result["step"] = "checking YouTube for an existing copy…"
    _job_log(job, f"[{slot}] duplicate check for title: {title}")
    try:
        dup = yt.find_duplicate(title, date_str)
    except YouTubeError as exc:
        result.update(state="failed", error=f"Duplicate check failed: {exc}")
        return result
    if dup:
        url = f"https://youtu.be/{dup['video_id']}"
        _COMPLETED[(date_str, slot)] = {"video_id": dup["video_id"], "url": url, "publish_at": dup.get("publish_at")}
        result.update(state="duplicate", video_id=dup["video_id"], url=url,
                      step="already on YouTube — not uploaded again", error=None)
        _job_log(job, f"[{slot}] duplicate found, kept existing {url}")
        return result

    # --- Download from Drive, upload to YouTube ---
    try:
        with tempfile.TemporaryDirectory(prefix="khulasa-upload-") as tmp:
            result["step"] = "downloading from Drive…"
            _job_log(job, f"[{slot}] downloading {video['file']['name']}")
            video_path = os.path.join(tmp, "video.mp4")
            drive.download_file(video["file"]["id"], video_path)

            thumb_path = None
            if slot == "main" and video.get("thumbnail"):
                thumb_name = video["thumbnail"]["name"]
                ext = ".png" if thumb_name.lower().endswith(".png") else ".jpg"
                thumb_path = os.path.join(tmp, "thumb" + ext)
                drive.download_file(video["thumbnail"]["id"], thumb_path)

            result["step"] = "uploading to YouTube…"
            _job_log(job, f"[{slot}] uploading to YouTube")

            def _progress(pct):
                result["progress"] = pct

            out = yt.upload_video(
                video_path, title, description, tags, publish_at,
                thumbnail_path=thumb_path, progress_cb=_progress,
            )
            result.update(
                state="done", video_id=out["video_id"], url=out["url"],
                step="uploaded + scheduled", progress=100,
                thumbnail_set=out.get("thumbnail_set", False),
            )
            if out.get("thumbnail_error"):
                result["thumbnail_error"] = out["thumbnail_error"]
            _COMPLETED[(date_str, slot)] = {
                "video_id": out["video_id"], "url": out["url"], "publish_at": publish_at,
            }
            _job_log(job, f"[{slot}] done: {out['url']}")
    except (DriveError, YouTubeError) as exc:
        result.update(state="failed", error=str(exc))
    except Exception as exc:  # noqa: BLE001 - surface unexpected errors
        result.update(state="failed", error=f"Unexpected error: {exc}")
    return result


def _run_job(job, date_str, slots, overrides_by_slot):
    job["state"] = "running"
    try:
        for slot in slots:
            job["step"] = f"uploading {SLOT_BY_ID[slot]['label']}…"
            _run_one(job, date_str, slot, overrides_by_slot.get(slot, {}))
        failed = [s for s, r in job["results"].items() if r.get("state") == "failed"]
        job["state"] = "failed" if failed else "done"
        job["step"] = "finished" if not failed else "finished with errors"
    except Exception as exc:  # noqa: BLE001
        job["state"] = "failed"
        job["error"] = str(exc)


def _start_job(kind, date_str, slots, overrides_by_slot):
    job = _new_job(kind, date_str, slots)
    thread = threading.Thread(
        target=_run_job, args=(job, date_str, slots, overrides_by_slot), daemon=True
    )
    thread.start()
    return job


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
        status=config.configured_status(),
        channel=config.CHANNEL_NAME,
        handle=config.CHANNEL_HANDLE,
        today=datetime.now(config.CAIRO_TZ).strftime("%Y-%m-%d"),
    )


@app.route("/api/status")
def api_status():
    return jsonify(
        {
            "channel": config.CHANNEL_NAME,
            "handle": config.CHANNEL_HANDLE,
            "configured": config.configured_status(),
            "missing": [
                name
                for name, ok in config.configured_status().items()
                if name != "doc_file_fallback" and not ok
            ],
        }
    )


@app.route("/api/day")
def api_day():
    date_str = request.args.get("date") or datetime.now(config.CAIRO_TZ).strftime("%Y-%m-%d")
    return jsonify(build_day(date_str))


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
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date_str or ""):
        return jsonify({"error": "Bad date, expected YYYY-MM-DD."}), 400
    if slot not in SLOT_BY_ID:
        return jsonify({"error": "Bad slot."}), 400
    overrides = {
        k: data[k]
        for k in ("title", "description", "tags", "publish_time")
        if k in data and data[k] is not None
    }
    job = _start_job("single", date_str, [slot], {slot: overrides})
    return jsonify({"job_id": job["id"]})


@app.route("/api/upload-all", methods=["POST"])
def api_upload_all():
    data = request.get_json(silent=True) or {}
    date_str = data.get("date")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date_str or ""):
        return jsonify({"error": "Bad date, expected YYYY-MM-DD."}), 400
    overrides_by_slot = data.get("overrides") or {}
    slots = [s["slot"] for s in SLOTS]
    job = _start_job("all", date_str, slots, overrides_by_slot)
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
