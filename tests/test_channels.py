"""Tests for the multi-channel dashboard: Bambo/Adam metadata parsing,
channel config, episode-folder helpers, and the duplicate guard.

Real Drive exports (exported 2026-12-07) are used when present under
/tmp; those tests skip cleanly when the files are absent, so the suite
also runs on a fresh machine.
"""
import os

import pytest

from khulasa.config import (
    CHANNELS,
    DEFAULT_CHANNEL,
    channel_slot_by_id,
    channel_slots,
    get_channel,
)
from khulasa.drive_client import episode_number, pick_caption_files, pick_video_file
from khulasa.metadata import parse_bambo_metadata
from khulasa.youtube_client import YouTubeClient

# --- synthetic samples (all three real formats, trimmed) ----------------------

BAMBO_NEW = """\ufeff================================================================================
حكايات الباندا بامبو | الحلقة 63: الباندا بامبو ورسالة النهر المتبدّلة!
================================================================================


[1] عناوين الفيديو المقترحة (High-CTR Titles - خالية من الهاشتاجات):
--------------------------------------------------------------------------------
• العنوان العربي:
الباندا بامبو ورسالة النهر المتبدّلة! كيف تحولت 3 سلال توت إلى جبل عملاق؟! | حكايات الباندا بامبو - الحلقة 63


• English Title:
Bambo the Panda and the Changed River Message! | Bambo Adventures - Ep 63


[2] وصف الفيديو (Bilingual Video Description):
--------------------------------------------------------------------------------
• الوصف العربي:
في صباحٍ هادئٍ بجانب النهر، طلب العم فلفل من مشمش توصيل رسالة بسيطة.


✨ ماذا نتعلم في هذه الحلقة؟
- الأمانة في نقل الكلام وعدم تحريفه.


حكايات الباندا بامبو: قصص كرتون عربية 3D للأطفال من 3 لـ 10 سنين، كل حلقة بتعلّم قيمة. اشتركوا عشان توصلكم مغامرة جديدة.


#حكايات_الباندا_بامبو #مغامرات_بامبو #كرتون_اطفال


• English Description:
On a calm morning by the river, Uncle Felfel asks Mishmish to pass a message.


[3] التعليق المثبّت التفاعلي (Pinned Comment):
--------------------------------------------------------------------------------
ما هو الموقف المضحك الذي حدث معكم؟ شاركونا في التعليقات! 👇🐼


[4] الكلمات المفتاحية (Tags - عربية وإنجليزية):
--------------------------------------------------------------------------------
حكايات الباندا بامبو, مغامرات بامبو, Bambo Adventures, Bambo the Panda
"""

BAMBO_OLD = """\ufeff=== تصنيف الجمهور (Audience) ===
لا، الفيديو ليس مخصصاً للأطفال (Not Made for Kids)


=== العنوان العربي (Arabic Title) ===
مقعد الحديقة العجيب | حكايات الباندا بامبو - الحلقة 27 (قيمة المحافظة على الممتلكات العامة)


=== العنوان الإنجليزي (English Title) ===
The Wonderful Park Bench | Bambo Adventures - Episode 27 (Caring for Public Property)


=== الوصف العربي (Arabic Description) ===
في حديقة الغابة الجميلة، يطلي العم فلفل المقعد الأزرق الجديد ليسعد به الجميع.


حكايات الباندا بامبو: قصص كرتون عربية 3D للأطفال من 3 لـ 10 سنين، كل حلقة بتعلّم قيمة. اشتركوا عشان توصلكم مغامرة جديدة.


#حكايات_الباندا_بامبو #مغامرات_بامبو #كرتون_اطفال


=== الوصف الإنجليزي (English Description) ===
In the sunny forest park, Uncle Felfel paints a brand-new blue bench.


=== الكلمات المفتاحية (Tags - <500 chars) ===
Bambo Adventures, Bambo the Panda, Arabic 3D cartoon, حكايات الباندا بامبو
"""

SHORT_META = """\ufeff================================================================================
حكايات الباندا بامبو | شورتس 63: لماذا طار حذاء الباندا بامبو في السباق؟!
================================================================================


[1] عناوين الفيديو المقترحة (High-CTR Titles - خالية من الهاشتاجات):
--------------------------------------------------------------------------------
• العنوان العربي:
لماذا طار حذاء الباندا بامبو في السباق؟! 🐼👟 مفاجأة خطوة الأمان! 😂 | حكايات الباندا بامبو - شورتس 63


• English Title:
Why Did Bambo's Shoe Fly Away During the Race?! | Bambo Adventures - Shorts 63


[2] وصف الفيديو (Bilingual Video Description):
--------------------------------------------------------------------------------
• الوصف العربي:
في لحظة انطلاق السباق، طار حذاء الباندا بامبو في الهواء مثل الطائرة الورقية!


حكايات الباندا بامبو: قصص كرتون عربية 3D للأطفال من 3 لـ 10 سنين، كل حلقة بتعلّم قيمة. اشتركوا عشان توصلكم مغامرة جديدة.


#حكايات_الباندا_بامبو #مغامرات_بامبو #كرتون_اطفال


[4] الكلمات المفتاحية (Tags - عربي وإنجليزي):
--------------------------------------------------------------------------------
حكايات الباندا بامبو, Bambo Adventures, Kids Safety Shorts
"""

ADAM_SAMPLE = """\ufeffبيانات نشر الحلقة 76 — حدوتة مع آدم
عنوان الفيديو (YouTube Title)
آدم ولعبة التلات حاجات الحلوة 🌙✨ | حدوتة قبل النوم بالعامية المصرية | الحلقة 76
قائمة التشغيل المقترحة (Playlist)
حكايات آدم قبل النوم — قصص التكيّف والشجاعة 🌙
الوصف (Description)
في ليلة ممطرة، يرجع آدم لسريره وهو زعلان شوية لأن المطر منعه من اللعب.


حكاية دافية وهادئة بالعامية المصرية تساعد الأطفال على الهدوء والنوم المريح.


#حدوتة_مع_آدم #قصص_قبل_النوم #حواديت_اطفال
العلامات (Tags) — (269 حرف، مفصولة بفاصلة إنجليزية فقط)
\uE000حدوتة مع آدم,Storytime with Adam,قصص قبل النوم للاطفال,bedtime story arabic
"""


def test_bambo_new_format_parses():
    meta = parse_bambo_metadata(BAMBO_NEW)
    assert meta["title"] == (
        "الباندا بامبو ورسالة النهر المتبدّلة! كيف تحولت 3 سلال توت إلى جبل عملاق؟! "
        "| حكايات الباندا بامبو - الحلقة 63"
    )
    assert meta["title_en"] == (
        "Bambo the Panda and the Changed River Message! | Bambo Adventures - Ep 63"
    )
    assert "الأمانة في نقل الكلام" in meta["description"]
    assert "#حكايات_الباندا_بامبو" in meta["description"]
    assert "On a calm morning" in meta["description_en"]
    assert meta["tags"] == [
        "حكايات الباندا بامبو", "مغامرات بامبو",
        "Bambo Adventures", "Bambo the Panda",
    ]
    assert meta["pinned_comment"].startswith("ما هو الموقف المضحك")


def test_bambo_old_format_parses():
    meta = parse_bambo_metadata(BAMBO_OLD)
    assert meta["title"] == (
        "مقعد الحديقة العجيب | حكايات الباندا بامبو - الحلقة 27 "
        "(قيمة المحافظة على الممتلكات العامة)"
    )
    assert meta["title_en"] == (
        "The Wonderful Park Bench | Bambo Adventures - Episode 27 "
        "(Caring for Public Property)"
    )
    assert "يطلي العم فلفل المقعد الأزرق" in meta["description"]
    assert "In the sunny forest park" in meta["description_en"]
    assert meta["tags"][0] == "Bambo Adventures"
    assert "حكايات الباندا بامبو" in meta["tags"]


def test_adam_format_parses():
    meta = parse_bambo_metadata(ADAM_SAMPLE)
    assert meta["title"] == (
        "آدم ولعبة التلات حاجات الحلوة 🌙✨ | حدوتة قبل النوم بالعامية المصرية | الحلقة 76"
    )
    assert meta["playlist"] == "حكايات آدم قبل النوم — قصص التكيّف والشجاعة 🌙"
    assert "ليلة ممطرة" in meta["description"]
    assert "#حدوتة_مع_آدم" in meta["description"]
    # The stray private-use char before the first tag must be stripped.
    assert meta["tags"][0] == "حدوتة مع آدم"
    assert "Storytime with Adam" in meta["tags"]
    assert "bedtime story arabic" in meta["tags"]


def test_bambo_metadata_missing_fields_do_not_crash():
    meta = parse_bambo_metadata("نص فاضي من غير أي ليبل معروف\nسطر تاني\n")
    assert meta["title"] is None
    assert meta["description"] == ""
    assert meta["tags"] == []
    assert meta["playlist"] is None


# --- real Drive exports (skip when absent) -------------------------------------

def _load_real(path):
    if not os.path.exists(path):
        pytest.skip(f"real Drive export not present at {path}")
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def test_real_bambo_ep63():
    meta = parse_bambo_metadata(_load_real("/tmp/bambo-meta-63.txt"))
    assert meta["title"].startswith("الباندا بامبو ورسالة النهر المتبدّلة!")
    assert "Bambo Adventures" in meta["tags"]
    assert meta["pinned_comment"].startswith("ما هو الموقف المضحك")


def test_real_bambo_ep27():
    meta = parse_bambo_metadata(_load_real("/tmp/bambo-meta-27.txt"))
    assert meta["title"].startswith("مقعد الحديقة العجيب")
    assert meta["title_en"].startswith("The Wonderful Park Bench")
    assert "Bambo the Panda" in meta["tags"]


def test_real_bambo_short63():
    meta = parse_bambo_metadata(_load_real("/tmp/bambo-meta-short63.txt"))
    assert meta["title"].startswith("لماذا طار حذاء الباندا بامبو في السباق؟!")
    assert "Kids Safety Shorts" in meta["tags"]


def test_real_adam_ep76():
    meta = parse_bambo_metadata(_load_real("/tmp/adam-meta-ep76.txt"))
    assert meta["title"].startswith("آدم ولعبة التلات حاجات الحلوة")
    assert meta["playlist"].startswith("حكايات آدم قبل النوم")
    assert meta["tags"][0] == "حدوتة مع آدم"
    assert "Storytime with Adam" in meta["tags"]


# --- channel config -------------------------------------------------------------

def test_three_channels_configured():
    assert set(CHANNELS) == {"khulasa", "bambo", "adam"}
    assert DEFAULT_CHANNEL == "khulasa"
    assert get_channel(None)["key"] == "khulasa"
    assert get_channel("nope")["key"] == "khulasa"


def test_channel_ids_and_tokens():
    assert CHANNELS["khulasa"]["channel_id"] == "UCfB-OZv307n6Gtm6mHPulZQ"
    assert CHANNELS["bambo"]["channel_id"] == "UCjG6yestMCjUaYxHScUexdw"
    assert CHANNELS["adam"]["channel_id"] == "UCnnBxAV2ypYFsrY7kT_LH1A"
    assert CHANNELS["khulasa"]["token_env"] == "YT_TOKEN_JSON"
    assert CHANNELS["bambo"]["token_env"] == "YT_TOKEN_BAMBO_JSON"
    assert CHANNELS["adam"]["token_env"] == "YT_TOKEN_ADAM_JSON"
    assert CHANNELS["khulasa"]["token_env"] != CHANNELS["bambo"]["token_env"]


def test_channel_slots_golden_schedule():
    kh = {s["slot"]: s["time"] for s in channel_slots("khulasa")}
    assert kh == {"short1": "14:00", "short2": "16:00", "short3": "18:00", "main": "20:00"}
    ba = {s["slot"]: s["time"] for s in channel_slots("bambo")}
    assert ba == {"short": "17:30", "main": "21:30"}
    ad = {s["slot"]: s["time"] for s in channel_slots("adam")}
    assert ad == {"short": "16:30", "main": "20:30"}
    # Bambo/Adam slots are distinct per channel (no shared slot ids).
    assert set(channel_slot_by_id("bambo")) == {"short", "main"}


def test_channel_categories():
    assert CHANNELS["khulasa"]["category_id"] == "28"
    assert CHANNELS["bambo"]["category_id"] == "24"
    assert CHANNELS["adam"]["category_id"] == "24"


def test_channel_metadata_sources():
    assert CHANNELS["khulasa"]["metadata_source"] == "consolidated_doc"
    assert CHANNELS["bambo"]["metadata_source"] == "episode_folder"
    assert CHANNELS["adam"]["metadata_source"] == "episode_folder"


# --- episode folder helpers ------------------------------------------------------

def test_episode_number_parsing():
    assert episode_number("63 - الباندا بامبو ورسالة النهر المتبدّلة") == 63
    assert episode_number("76 - آدم ولعبة التلات حاجات الحلوة") == 76
    assert episode_number("09 - آدم والتابلت قبل النوم") == 9
    assert episode_number("Shorts - فيديوهات قصيرة") is None
    assert episode_number("حكايات بامبو") is None
    assert episode_number("") is None


def test_pick_video_file_largest_mp4():
    files = [
        {"name": "preview.mp4", "mimeType": "video/mp4", "size": "1000"},
        {"name": "ep63.mp4", "mimeType": "video/mp4", "size": "5000000"},
        {"name": "thumbnail.png", "mimeType": "image/png", "size": "90000"},
    ]
    assert pick_video_file(files)["name"] == "ep63.mp4"
    assert pick_video_file([]) is None


def test_pick_caption_files():
    files = [
        {"name": "subtitles_ar.srt", "mimeType": "application/x-subrip"},
        {"name": "subtitles_en.srt", "mimeType": "application/vnd.google-apps.document"},
        {"name": "voice_en.mp3", "mimeType": "audio/mpeg"},
    ]
    caps = pick_caption_files(files)
    assert set(caps) == {"ar", "en"}
    assert caps["en"]["mimeType"] == "application/vnd.google-apps.document"


# --- /api/day end-to-end with stubbed clients (no network) -------------------
# Verifies the episode-day assembly: defaults pick the newest episode
# folder, metadata/file/thumbnail/captions come from the episode folder,
# and the khulasa path is unchanged when no channel is given.

import app as app_module


def _folder(name, fid):
    return {"id": fid, "name": name, "mimeType": "application/vnd.google-apps.folder"}


def _file(name, mime, fid, size="1000"):
    return {"id": fid, "name": name, "mimeType": mime, "size": size,
            "createdTime": "2026-12-06T17:00:00Z", "modifiedTime": "2026-12-06T17:00:00Z"}


class _StubDrive:
    """Fake DriveClient serving canned Bambo episode folders."""

    def __init__(self, meta_text):
        self._meta_text = meta_text

    def list_episode_folders(self, parent_folder_id):
        from khulasa.drive_client import episode_number

        out = []
        for child in self.list_children(parent_folder_id):
            if child.get("mimeType") != "application/vnd.google-apps.folder":
                continue
            number = episode_number(child.get("name", ""))
            if number is None:
                continue
            out.append({"number": number, "name": child["name"], "folder_id": child["id"]})
        out.sort(key=lambda e: e["number"], reverse=True)
        return out

    def list_children(self, folder_id):
        # The stub answers for the real config folder IDs too.
        if folder_id in ("EPISODES", "14RM7S8EtoDXOnr7tYnKasiyJxHoAVkYk"):
            return [
                _folder("90 - حلقة تسعين", "ep90"),
                _folder("63 - الباندا بامبو ورسالة النهر المتبدّلة", "ep63"),
                _folder("27 - مقعد الحديقة العجيب", "ep27"),
            ]
        if folder_id in ("SHORTS", "1iBrjGYGaU7W7a0CsRxEmxDkyRlXKC1pq"):
            return [
                _folder("91 - شورت واحد وتسعين", "sh91"),
                _folder("63 - لماذا طار حذاء الباندا بامبو في السباق", "sh63"),
            ]
        if folder_id in ("ep63", "ep27", "ep90"):
            return [
                _file("episode.mp4", "video/mp4", "vid-" + folder_id, "5000000"),
                _file("thumbnail.png", "image/png", "thumb-" + folder_id, "90000"),
                _file("youtube_metadata", "application/vnd.google-apps.document", "meta-" + folder_id),
                _file("subtitles_ar.srt", "application/x-subrip", "ar-" + folder_id),
                _file("subtitles_en.srt", "application/x-subrip", "en-" + folder_id),
                _file("voice_en.mp3", "audio/mpeg", "voice-" + folder_id),
            ]
        if folder_id in ("sh63", "sh91"):
            return [
                _file("short.mp4", "video/mp4", "vid-" + folder_id, "700000"),
                _file("youtube_metadata", "application/vnd.google-apps.document", "meta-" + folder_id),
                _file("subtitles_ar.srt", "application/x-subrip", "ar-" + folder_id),
            ]
        return []

    def download_text(self, file_meta):
        # Shorts folders get their own (different) metadata text so the
        # stub behaves like real Drive, where a short has its own title.
        if file_meta.get("id", "").startswith("meta-sh"):
            return SHORT_META
        return self._meta_text

    def find_day_folder(self, root_folder_id, date_str):
        return None

    def export_doc_text(self, doc_id):
        return ""


class _StubYouTube:
    """Fake YouTubeClient: find_by_title returns a scheduled match for
    one known title, nothing for the rest."""

    def find_by_title(self, title):
        if title and title.startswith("الباندا بامبو ورسالة النهر"):
            return [{
                "video_id": "scheduled123", "title": title,
                "privacy_status": "private", "publish_at": "2026-12-09T19:30:00Z",
                "published_at": None,
            }]
        return []

    def find_duplicate(self, title, target_date):
        return None


@pytest.fixture()
def api_client(monkeypatch):
    monkeypatch.setattr(app_module, "get_drive_client", lambda: (_StubDrive(BAMBO_NEW), None))
    monkeypatch.setattr(app_module, "get_youtube_client", lambda key: (_StubYouTube(), None))
    app_module.app.config["TESTING"] = True
    with app_module.app.test_client() as client:
        yield client


def test_api_day_bambo_defaults_to_newest_episode(api_client):
    resp = api_client.get("/api/day?date=2026-12-09&channel=bambo")
    assert resp.status_code == 200
    day = resp.get_json()
    assert day["channel"]["key"] == "bambo"
    assert day["drive_status"] == "ok"
    assert day["youtube_status"] == "ok"
    by_slot = {v["slot"]: v for v in day["videos"]}
    assert set(by_slot) == {"short", "main"}
    assert by_slot["main"]["publish_time"] == "21:30"
    assert by_slot["short"]["publish_time"] == "17:30"
    # Newest folders by default: ep90 / sh91.
    assert by_slot["main"]["episode"]["number"] == 90
    assert by_slot["short"]["episode"]["number"] == 91
    assert len(by_slot["main"]["episodes"]) == 3
    assert len(by_slot["short"]["episodes"]) == 2
    # Episode 63's metadata is the BAMBO_NEW sample.
    assert by_slot["main"]["file"]["name"] == "episode.mp4"
    assert by_slot["main"]["thumbnail"]["name"] == "thumbnail.png"
    assert set(by_slot["main"]["captions"]) == {"ar", "en"}
    assert set(by_slot["short"]["captions"]) == {"ar"}


def test_api_day_bambo_explicit_episode_63(api_client):
    resp = api_client.get("/api/day?date=2026-12-09&channel=bambo&main_ep=63&short_ep=63")
    day = resp.get_json()
    by_slot = {v["slot"]: v for v in day["videos"]}
    assert by_slot["main"]["episode"]["number"] == 63
    assert by_slot["short"]["episode"]["number"] == 63
    assert by_slot["main"]["title"].startswith("الباندا بامبو ورسالة النهر")
    assert "Bambo Adventures" in by_slot["main"]["tags"]
    # The stubbed YouTube client reports this title as scheduled.
    assert by_slot["main"]["youtube"]["status"] == "scheduled"
    assert by_slot["main"]["youtube"]["video_id"] == "scheduled123"
    assert by_slot["short"]["youtube"]["status"] == "not_uploaded"


def test_api_day_khulasa_default_unchanged(api_client):
    resp = api_client.get("/api/day?date=2026-12-09")
    day = resp.get_json()
    assert day["channel"]["key"] == "khulasa"
    assert [v["slot"] for v in day["videos"]] == ["short1", "short2", "short3", "main"]
    assert [v["publish_time"] for v in day["videos"]] == ["14:00", "16:00", "18:00", "20:00"]
    assert day["videos"][0]["episode"] is None


def test_api_day_unknown_channel_falls_back_to_khulasa(api_client):
    resp = api_client.get("/api/day?date=2026-12-09&channel=nope")
    assert resp.get_json()["channel"]["key"] == "khulasa"


def test_api_status_lists_channels(api_client):
    resp = api_client.get("/api/status")
    status = resp.get_json()
    assert {c["key"] for c in status["channel_list"]} == {"khulasa", "bambo", "adam"}
    assert status["channels"]["bambo"]["token_env"] == "YT_TOKEN_BAMBO_JSON"

class _FakeCall:
    def __init__(self, payload):
        self._payload = payload
        self.kwargs = {}

    def list(self, **kwargs):
        self.kwargs = kwargs
        return self

    def execute(self):
        return self._payload


class _FakeService:
    def __init__(self, search_items, video_details):
        self._search = _FakeCall({"items": search_items})
        self._videos = _FakeCall({"items": video_details})

    def search(self):
        return self._search

    def videos(self):
        return self._videos


def _client_with(search_items, video_details):
    client = YouTubeClient(credentials=object())
    client._service = _FakeService(search_items, video_details)
    return client


def test_find_by_title_uses_formine_not_channel_id():
    client = _client_with([], [])
    client.find_by_title("عنوان تجريبي")
    kwargs = client._service._search.kwargs
    assert kwargs.get("forMine") is True
    assert "channelId" not in kwargs


def test_find_duplicate_private_video_counts():
    search_items = [{"id": {"videoId": "abc123"}}]
    details = [{
        "id": "abc123",
        "snippet": {"title": "مقعد الحديقة العجيب", "publishedAt": "2026-12-09T19:30:00Z"},
        "status": {"privacyStatus": "private", "publishAt": "2026-12-09T19:30:00Z"},
    }]
    client = _client_with(search_items, details)
    dup = client.find_duplicate("مقعد الحديقة العجيب", "2026-12-09")
    assert dup is not None
    assert dup["video_id"] == "abc123"


def test_find_duplicate_title_must_match_exactly():
    search_items = [{"id": {"videoId": "abc123"}}]
    details = [{
        "id": "abc123",
        "snippet": {"title": "عنوان مختلف تماماً", "publishedAt": "2026-12-09T19:30:00Z"},
        "status": {"privacyStatus": "private", "publishAt": "2026-12-09T19:30:00Z"},
    }]
    client = _client_with(search_items, details)
    assert client.find_duplicate("مقعد الحديقة العجيب", "2026-12-09") is None


def test_find_duplicate_published_on_target_date_counts():
    search_items = [{"id": {"videoId": "xyz"}}]
    details = [{
        "id": "xyz",
        "snippet": {"title": "آدم ولعبة التلات حاجات الحلوة", "publishedAt": "2026-12-09T18:30:00Z"},
        "status": {"privacyStatus": "public", "publishAt": None},
    }]
    client = _client_with(search_items, details)
    dup = client.find_duplicate("آدم ولعبة التلات حاجات الحلوة", "2026-12-09")
    assert dup is not None and dup["video_id"] == "xyz"
    # ... but not for a different date
    assert client.find_duplicate("آدم ولعبة التلات حاجات الحلوة", "2026-12-10") is None
