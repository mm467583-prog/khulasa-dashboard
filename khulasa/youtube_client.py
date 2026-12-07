"""YouTube Data API v3 access for the dashboard.

Credentials come from a per-channel token env var (full JSON contents of
the OAuth token created by the Colab authorization flow, including
refresh_token). Tokens are tied to ONE channel each (Google delegation
chooser), so each channel has its own env var:
  khulasa -> YT_TOKEN_JSON, bambo -> YT_TOKEN_BAMBO_JSON,
  adam -> YT_TOKEN_ADAM_JSON.
YT_CLIENT_SECRET_JSON is only needed if a token JSON is missing its
client_id/client_secret, in which case they are merged in from the
client-secret file contents.

If no token is set, YouTubeClient raises YouTubeNotConfigured naming
the missing env var; the app keeps serving the page with YouTube
features marked unavailable.
"""
import io
import json
import os

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload, MediaIoBaseUpload

from .config import CHANNEL_ID, YOUTUBE_SCOPES

CHUNK_SIZE = 8 * 1024 * 1024


class YouTubeNotConfigured(Exception):
    pass


class YouTubeError(Exception):
    pass


def credentials_from_env(env_var: str = "YT_TOKEN_JSON"):
    """Build YouTube credentials from a token env var, or raise a clear error."""
    raw = os.environ.get(env_var)
    if not raw:
        raise YouTubeNotConfigured(
            f"YouTube is not configured: set the {env_var} environment "
            "variable to the full JSON contents of the channel's "
            "yt_token.json (created by the Colab authorization run — "
            "authorize once, choosing this channel in the Google "
            "delegation step)."
        )
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise YouTubeNotConfigured(f"{env_var} is not valid JSON: {exc}")
    if not isinstance(data, dict) or "refresh_token" not in data:
        raise YouTubeNotConfigured(
            f"{env_var} does not look like an OAuth token "
            "(no refresh_token found). Paste the full contents of "
            "yt_token.json, not just the access token."
        )
    if "client_secret" not in data or "client_id" not in data:
        secret = _load_client_secret()
        if secret:
            data.setdefault("client_id", secret.get("client_id"))
            data.setdefault("client_secret", secret.get("client_secret"))
            data.setdefault("token_uri", "https://oauth2.googleapis.com/token")
    try:
        return Credentials.from_authorized_user_info(data, scopes=YOUTUBE_SCOPES)
    except Exception as exc:  # noqa: BLE001
        raise YouTubeNotConfigured(f"YT_TOKEN_JSON could not be used: {exc}")


def _load_client_secret():
    raw = os.environ.get("YT_CLIENT_SECRET_JSON")
    if not raw:
        return None
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return None
    if isinstance(data, dict):
        if "installed" in data and isinstance(data["installed"], dict):
            return data["installed"]
        if "web" in data and isinstance(data["web"], dict):
            return data["web"]
        return data
    return None


class YouTubeClient:
    """Upload + lookup wrapper around the YouTube Data API.

    One instance serves one channel: pass the channel's token env var
    (credentials are bound to that channel via the delegation chooser,
    so forMine searches and uploads always stay on the right channel).
    """

    def __init__(self, credentials=None, token_env: str = "YT_TOKEN_JSON"):
        self.token_env = token_env
        self._creds = credentials or credentials_from_env(token_env)
        self._service = None

    @property
    def service(self):
        if self._service is None:
            self._service = build("youtube", "v3", credentials=self._creds)
        return self._service

    # -- lookups ---------------------------------------------------------------
    def find_by_title(self, title: str, channel_id: str = CHANNEL_ID) -> list:
        """Videos on the channel whose title matches (YouTube search).

        Returns [{video_id, title, privacy_status, publish_at}]. Uses
        forMine=True so the channel's own private/scheduled videos are
        included — a plain search with channelId only returns public
        videos, which made the duplicate guard blind to scheduled
        uploads (Dec 7: Dec 9 videos showed as "not_uploaded").
        """
        try:
            resp = (
                self.service.search()
                .list(
                    part="snippet",
                    q=title,
                    type="video",
                    forMine=True,
                    maxResults=10,
                )
                .execute()
            )
        except HttpError as exc:
            raise YouTubeError(f"YouTube search failed: {exc}")
        ids = [
            item["id"]["videoId"]
            for item in resp.get("items", [])
            if item.get("id", {}).get("videoId")
        ]
        if not ids:
            return []
        try:
            details = (
                self.service.videos()
                .list(part="snippet,status", id=",".join(ids))
                .execute()
            )
        except HttpError as exc:
            raise YouTubeError(f"YouTube video lookup failed: {exc}")
        out = []
        for item in details.get("items", []):
            snippet = item.get("snippet", {})
            status = item.get("status", {})
            out.append(
                {
                    "video_id": item.get("id"),
                    "title": snippet.get("title"),
                    "privacy_status": status.get("privacyStatus"),
                    "publish_at": status.get("publishAt"),
                    "published_at": snippet.get("publishedAt"),
                }
            )
        return out

    def find_duplicate(self, title: str, target_date: str):
        """Duplicate guard (the Dec 5 bug: two copies of each video were
        scheduled at the same time).

        A video counts as a duplicate when its title matches exactly
        (case-insensitive, trimmed) AND it is either still private
        (scheduled) or its publish date is the target date. Returns the
        matching video dict or None.
        """
        wanted = (title or "").strip().lower()
        if not wanted:
            return None
        for video in self.find_by_title(title):
            if (video.get("title") or "").strip().lower() != wanted:
                continue
            if video.get("privacy_status") == "private":
                return video
            publish_at = video.get("publish_at") or video.get("published_at") or ""
            if publish_at[:10] == target_date:
                return video
        return None

    # -- upload ------------------------------------------------------------------
    def upload_video(
        self,
        video_path: str,
        title: str,
        description: str,
        tags: list,
        publish_at_iso: str,
        thumbnail_path: str | None = None,
        progress_cb=None,
        category_id: str = "28",
    ) -> dict:
        """Upload one video as private + scheduled, set its thumbnail.

        Same spec as the working Colab script: private with publishAt,
        selfDeclaredMadeForKids False. Category is per-channel
        (الخلاصة: 28 Science & Technology; Bambo/Adam: 24 Entertainment).
        Returns {video_id, url, thumbnail_set}.
        """
        body = {
            "snippet": {
                "title": (title or "")[:100],
                "description": (description or "")[:5000],
                "tags": [t for t in (tags or []) if t],
                "categoryId": category_id,
            },
            "status": {
                "privacyStatus": "private",
                "publishAt": publish_at_iso,
                "selfDeclaredMadeForKids": False,
            },
        }
        media = MediaFileUpload(
            video_path, mimetype="video/*",
            chunksize=CHUNK_SIZE, resumable=True,
        )
        try:
            request = self.service.videos().insert(
                part="snippet,status", body=body, media_body=media
            )
            response = None
            while response is None:
                status, response = request.next_chunk()
                if status and progress_cb:
                    progress_cb(int(status.progress() * 100))
        except HttpError as exc:
            raise YouTubeError(f"YouTube refused the upload: {exc}")
        video_id = response["id"]
        result = {
            "video_id": video_id,
            "url": f"https://youtu.be/{video_id}",
            "thumbnail_set": False,
        }
        if thumbnail_path:
            mime = (
                "image/png"
                if thumbnail_path.lower().endswith(".png")
                else "image/jpeg"
            )
            try:
                self.service.thumbnails().set(
                    videoId=video_id,
                    media_body=MediaFileUpload(thumbnail_path, mimetype=mime),
                ).execute()
                result["thumbnail_set"] = True
            except HttpError as exc:
                # Thumbnail failure must not fail the upload itself.
                result["thumbnail_error"] = str(exc)[:200]
        return result

    # -- captions (best-effort; SOP wants ar+en CC on Bambo/Adam videos) -------
    def upload_caption(self, video_id: str, content: bytes, language: str,
                       name: str) -> dict:
        """Upload one subtitle track (.srt content) for a video.

        Best-effort: callers treat failures as non-fatal (the upload
        itself already succeeded). Returns {caption_id}.
        """
        try:
            media = MediaIoBaseUpload(
                io.BytesIO(content), mimetype="application/x-subrip",
                resumable=False,
            )
            resp = (
                self.service.captions()
                .insert(
                    part="snippet",
                    body={
                        "snippet": {
                            "videoId": video_id,
                            "language": language,
                            "name": name,
                            "isDraft": False,
                        }
                    },
                    media_body=media,
                )
                .execute()
            )
        except HttpError as exc:
            raise YouTubeError(f"YouTube refused the {language} captions: {exc}")
        return {"caption_id": resp.get("id")}
