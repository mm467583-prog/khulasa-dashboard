"""Google Drive read access for the dashboard.

Credentials come from the DRIVE_TOKEN_JSON environment variable (full JSON
contents of an OAuth authorized-user token with the drive.readonly scope,
or a service-account JSON). Nothing is hardcoded.

If the token is not set, DriveClient raises DriveNotConfigured with a
message naming the missing env var, and the app keeps serving the page
with Drive-dependent parts marked unavailable instead of crashing.
"""
import io
import json
import os
import re

from google.oauth2 import service_account
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload

from .config import DRIVE_SCOPES

FOLDER_MIME = "application/vnd.google-apps.folder"


class DriveNotConfigured(Exception):
    pass


class DriveError(Exception):
    pass


def _credentials_from_dict(data: dict):
    if not isinstance(data, dict):
        raise DriveNotConfigured("DRIVE_TOKEN_JSON is set but is not a JSON object.")
    if data.get("type") == "service_account":
        return service_account.Credentials.from_service_account_info(
            data, scopes=DRIVE_SCOPES
        )
    return Credentials.from_authorized_user_info(data, scopes=DRIVE_SCOPES)


def credentials_from_env():
    """Build Drive credentials from DRIVE_TOKEN_JSON, or raise a clear error."""
    raw = os.environ.get("DRIVE_TOKEN_JSON")
    if not raw:
        raise DriveNotConfigured(
            "Drive is not configured: set the DRIVE_TOKEN_JSON environment "
            "variable to the full JSON contents of an OAuth token with the "
            "drive.readonly scope."
        )
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise DriveNotConfigured(f"DRIVE_TOKEN_JSON is not valid JSON: {exc}")
    try:
        return _credentials_from_dict(data)
    except Exception as exc:  # noqa: BLE001 - surface as config error
        raise DriveNotConfigured(f"DRIVE_TOKEN_JSON could not be used: {exc}")


def day_folder_matches(name: str, date_str: str) -> bool:
    """Does a Drive folder name refer to this YYYY-MM-DD day?

    Folder names are inconsistent in practice ("2026-12-08 | ..." and
    "09_Dec_2026 - ..."), so several patterns are tried.
    """
    try:
        year, month, day = date_str.split("-")
    except ValueError:
        return False
    month_names = [
        "Jan", "Feb", "Mar", "Apr", "May", "Jun",
        "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
    ]
    mon_en = month_names[int(month) - 1]
    patterns = [
        re.compile(rf"^{year}-{month}-{day}\b"),
        re.compile(rf"^{day}_{mon_en}_{year}\b"),
        re.compile(rf"^{int(day)}_{mon_en}_{year}\b"),
        re.compile(rf"^{year}-{month}-{day}"),
        re.compile(rf"{day}_{mon_en}_{year}"),
    ]
    return any(p.search(name) for p in patterns)


class DriveClient:
    """Minimal read-only Drive wrapper used by the dashboard."""

    def __init__(self, credentials=None):
        self._creds = credentials or credentials_from_env()
        self._service = None

    @property
    def service(self):
        if self._service is None:
            self._service = build("drive", "v3", credentials=self._creds)
        return self._service

    # -- generic listing -----------------------------------------------------
    def list_children(self, folder_id: str) -> list:
        """All non-trashed children of a folder (files + subfolders)."""
        try:
            files = []
            page_token = None
            while True:
                resp = (
                    self.service.files()
                    .list(
                        q=f"'{folder_id}' in parents and trashed=false",
                        fields=(
                            "nextPageToken, files(id,name,mimeType,size,"
                            "createdTime,modifiedTime,videoMediaMetadata)"
                        ),
                        pageSize=100,
                        pageToken=page_token,
                        supportsAllDrives=True,
                        includeItemsFromAllDrives=True,
                    )
                    .execute()
                )
                files.extend(resp.get("files", []))
                page_token = resp.get("nextPageToken")
                if not page_token:
                    return files
        except Exception as exc:  # noqa: BLE001
            raise DriveError(f"Drive listing failed: {exc}")

    def get_file(self, file_id: str) -> dict:
        try:
            return (
                self.service.files()
                .get(
                    fileId=file_id,
                    fields=(
                        "id,name,mimeType,size,createdTime,modifiedTime,"
                        "videoMediaMetadata"
                    ),
                    supportsAllDrives=True,
                )
                .execute()
            )
        except Exception as exc:  # noqa: BLE001
            raise DriveError(f"Drive file lookup failed: {exc}")

    # -- day-folder discovery --------------------------------------------------
    def find_day_folder(self, root_folder_id: str, date_str: str):
        """Find the day folder for YYYY-MM-DD inside the channel root folder.

        Returns the folder dict or None. See day_folder_matches() for the
        name patterns (folder naming is inconsistent across days).
        """
        for child in self.list_children(root_folder_id):
            if child.get("mimeType") != FOLDER_MIME:
                continue
            if day_folder_matches(child.get("name", ""), date_str):
                return child
        return None

    # -- doc export / file download -------------------------------------------
    def export_doc_text(self, doc_id: str) -> str:
        """Export a Google Doc as plain text."""
        try:
            data = (
                self.service.files()
                .export(fileId=doc_id, mimeType="text/plain")
                .execute()
            )
            if isinstance(data, bytes):
                return data.decode("utf-8", errors="replace")
            return str(data)
        except Exception as exc:  # noqa: BLE001
            raise DriveError(f"Could not export the publishing doc: {exc}")

    def download_file(self, file_id: str, dest_path: str) -> str:
        """Download a binary file to dest_path. Returns dest_path."""
        try:
            request = self.service.files().get_media(
                fileId=file_id, supportsAllDrives=True
            )
            with open(dest_path, "wb") as fh:
                downloader = MediaIoBaseDownload(fh, request)
                done = False
                while not done:
                    _, done = downloader.next_chunk()
            return dest_path
        except Exception as exc:  # noqa: BLE001
            raise DriveError(f"Drive download failed: {exc}")

    def download_text(self, file_meta: dict) -> str:
        """Text contents of a small file.

        Google Docs (e.g. a youtube_metadata doc, or an .srt that was
        uploaded as a Doc) are exported as plain text; anything else is
        downloaded as bytes and decoded as UTF-8.
        """
        mime = file_meta.get("mimeType", "")
        file_id = file_meta["id"]
        try:
            if mime == "application/vnd.google-apps.document":
                data = (
                    self.service.files()
                    .export(fileId=file_id, mimeType="text/plain")
                    .execute()
                )
                if isinstance(data, bytes):
                    return data.decode("utf-8", errors="replace")
                return str(data)
            request = self.service.files().get_media(
                fileId=file_id, supportsAllDrives=True
            )
            buf = io.BytesIO()
            downloader = MediaIoBaseDownload(buf, request)
            done = False
            while not done:
                _, done = downloader.next_chunk()
            return buf.getvalue().decode("utf-8", errors="replace")
        except Exception as exc:  # noqa: BLE001
            raise DriveError(f"Drive text download failed: {exc}")

    # -- episode folders (Bambo / Adam) -----------------------------------------
    def list_episode_folders(self, parent_folder_id: str) -> list:
        """Numbered episode folders inside a parent folder.

        Episode folders are named like "63 - الباندا بامبو ورسالة النهر"
        or "76 - آدم ولعبة التلات حاجات الحلوة". Returns
        [{number, name, folder_id}] sorted by number, newest first.
        Non-numbered subfolders (e.g. a nested "Shorts" folder) are skipped.
        """
        out = []
        for child in self.list_children(parent_folder_id):
            if child.get("mimeType") != FOLDER_MIME:
                continue
            number = episode_number(child.get("name", ""))
            if number is None:
                continue
            out.append(
                {"number": number, "name": child["name"], "folder_id": child["id"]}
            )
        out.sort(key=lambda e: e["number"], reverse=True)
        return out

    def find_episode_folder(self, parent_folder_id: str, number: int):
        """The episode folder for `number`, or None."""
        for ep in self.list_episode_folders(parent_folder_id):
            if ep["number"] == number:
                return ep
        return None


EPISODE_NUMBER_RE = re.compile(r"^\s*(\d+)\s*[-–—]")


def episode_number(folder_name: str):
    """Episode number from a folder name like "63 - ...", or None."""
    m = EPISODE_NUMBER_RE.match(folder_name or "")
    return int(m.group(1)) if m else None


# -- file selection inside an episode folder -------------------------------------

def pick_metadata_doc(files: list):
    """The youtube_metadata doc inside an episode folder (Google Doc or
    .md/.txt file named youtube_metadata*), or None."""
    for f in files:
        name = f.get("name", "")
        if name == "youtube_metadata" or name.startswith("youtube_metadata_"):
            return f
    return None


def pick_video_file(files: list):
    """The (single) video file inside an episode folder — the largest
    video/mp4 file. Episode folders hold exactly one video; if several
    exist, the largest is the episode, not a preview."""
    videos = [f for f in files if f.get("mimeType") == "video/mp4"]
    if not videos:
        videos = [
            f for f in files if f.get("mimeType", "").startswith("video/")
        ]
    if not videos:
        return None
    videos.sort(key=lambda f: int(f.get("size") or 0), reverse=True)
    return videos[0]


def pick_caption_files(files: list) -> dict:
    """Subtitle files in an episode folder, by language: {"ar": file,
    "en": file}. Names are subtitles_ar.srt / subtitles_en.srt (some are
    Google Docs with an .srt name — download_text handles both)."""
    out = {}
    for f in files:
        name = f.get("name", "")
        if name == "subtitles_ar.srt":
            out["ar"] = f
        elif name == "subtitles_en.srt":
            out["en"] = f
    return out


# -- file selection inside a day folder ----------------------------------------

SLOT_PREFIX = {"main": "00_", "short1": "01_", "short2": "02_", "short3": "03_"}


def pick_latest_by_prefix(files: list, prefix: str):
    """Newest-created file whose name starts with `prefix`.

    Day folders hold several versions of the same video (ExactStyle,
    Dec5Style, v2, Synced...). The standing rule is to use the most
    recently uploaded one, so the pick is by createdTime.
    """
    candidates = [f for f in files if f.get("name", "").startswith(prefix)]
    if not candidates:
        return None
    candidates.sort(key=lambda f: f.get("createdTime", ""), reverse=True)
    return candidates[0]


def pick_thumbnail(files: list, main_file: dict | None):
    """Best thumbnail image in the folder for the main episode.

    Prefers an image whose name shares the main file's style token
    (e.g. the Dec5Style PNG when the main file is the Dec5Style_Synced
    render, which has no thumbnail of its own); otherwise the newest
    thumbnail image in the folder.
    """
    images = [
        f
        for f in files
        if (f.get("mimeType", "").startswith("image/"))
        and "thumbnail" in f.get("name", "").lower()
    ]
    if not images:
        return None
    if main_file:
        style = _style_token(main_file.get("name", ""))
        if style:
            for img in images:
                if style.lower() in img.get("name", "").lower():
                    return img
    images.sort(key=lambda f: f.get("createdTime", ""), reverse=True)
    return images[0]


def _style_token(filename: str) -> str:
    """Rough style token from a video filename, e.g. 'Dec5Style'."""
    m = re.search(r"(Dec\d+Style|ExactStyle|Synced)", filename)
    if m:
        # 'Dec5Style_Synced' -> 'Dec5Style' (the thumbnail carries that part)
        token = m.group(1)
        return token.replace("_Synced", "")
    return ""


def file_info(f: dict | None) -> dict | None:
    """Normalize a Drive file dict for the API/UI."""
    if not f:
        return None
    meta = f.get("videoMediaMetadata") or {}
    duration_ms = meta.get("durationMillis")
    return {
        "id": f.get("id"),
        "name": f.get("name"),
        "mimeType": f.get("mimeType"),
        "size": int(f["size"]) if f.get("size") else None,
        "created": f.get("createdTime"),
        "modified": f.get("modifiedTime"),
        "duration_sec": round(int(duration_ms) / 1000, 1) if duration_ms else None,
        "width": meta.get("width"),
        "height": meta.get("height"),
    }
