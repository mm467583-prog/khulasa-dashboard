"""Tests for the Khulasa dashboard's metadata parser and helpers.

The real-doc tests use the consolidated doc export when it is available
(KHULASA_DOC_FILE env var, or /tmp/khulasa-doc.txt); they skip cleanly
when it is not, so the suite also runs on a fresh machine.
"""
import os

import pytest

from khulasa.config import publish_iso
from khulasa.drive_client import day_folder_matches, pick_latest_by_prefix, pick_thumbnail
from khulasa.metadata import get_day, parse_doc_text

DOC_PATH = os.environ.get("KHULASA_DOC_FILE", "/tmp/khulasa-doc.txt")


def _load_doc():
    if not os.path.exists(DOC_PATH):
        pytest.skip(f"consolidated doc export not present at {DOC_PATH}")
    with open(DOC_PATH, encoding="utf-8") as fh:
        return fh.read()


# --- real doc: Dec 9 (the verified reference day) ---------------------------

def test_dec9_has_all_four_slots():
    days = parse_doc_text(_load_doc())
    day = days.get("2026-12-09")
    assert day is not None
    assert set(day["videos"]) == {"main", "short1", "short2", "short3"}


def test_dec9_main_metadata():
    day = get_day(_load_doc(), "2026-12-09")
    main = day["videos"]["main"]
    assert main["title"] == (
        "اخبار الذكاء الاصطناعي النهاردة: اعتراف Anthropic وOpenAI "
        "+ أزمة Nvidia + موديل مايكروسوفت"
    )
    assert "Anthropic OpenAI joint statement cryptography" in main["tags"]
    assert "Nvidia delays 10-Q Form 12b-25" in main["tags"]
    assert "الخلاصة AI" in main["tags"]
    assert "00:00 المقدمة وأخبار 9 ديسمبر" in main["description"]
    assert "#الخلاصة_AI" in main["description"]
    assert main["doc_filename"] == (
        "00_Main_Video_Dec9_CryptoJoint_Nvidia10Q_MAITranscribe_ExactStyle.mp4"
    )
    assert main["doc_thumbnail"] == "00_Main_Video_Thumbnail_Dec9.jpg"


def test_dec9_shorts_metadata():
    day = get_day(_load_doc(), "2026-12-09")
    s1 = day["videos"]["short1"]
    assert s1["title"].startswith("اعتراف رسمي من Anthropic وOpenAI")
    assert "Post-Quantum 2027" in s1["tags"]
    s2 = day["videos"]["short2"]
    assert s2["title"].startswith("زلزال في Nvidia")
    assert "NVDA stock drop" in s2["tags"]
    s3 = day["videos"]["short3"]
    assert s3["title"].startswith("موديل مايكروسوفت الجديد")
    assert "9x faster GPT-Transcribe" in s3["tags"]


def test_dec10_and_dec8_parse():
    days = parse_doc_text(_load_doc())
    assert days["2026-12-10"]["videos"]["main"]["title"].startswith(
        "اخبار الذكاء الاصطناعي النهاردة: سباق SpaceX"
    )
    assert days["2026-12-08"]["videos"]["main"]["title"].startswith(
        "اخبار الذكاء الاصطناعي النهاردة: Qwen4"
    )
    assert days["2026-12-08"]["videos"]["short1"]["title"].startswith(
        "موديل Qwen4 الجديد"
    )


def test_unknown_day_returns_none():
    assert get_day(_load_doc(), "2026-12-31") is None


# --- synthetic doc (no file needed) ------------------------------------------

SYNTHETIC = """حزمة المحتوى اليومية — 15 ديسمبر 2026 (مسودة)
الحالة: مسودة جاهزة للمراجعة
1. الفيديو الرئيسي (16:9 | ~6:00 دقيقة)
اسم الملف: 00_Main_Video_Dec15_Test.mp4 | الصورة المصغرة: 00_Main_Video_Thumbnail_Dec15.png
العنوان المقترح (90 حرفاً)
عنوان تجريبي للحلقة
الوصف الجاهز للنسخ (SEO Description)
وصف تجريبي سطر أول
سطر ثاني
#هاشتاج
التاجز (SEO Tags)
tag one, tag two, الخلاصة AI
السكريبت الكامل
نص السكريبت هنا
2. شورت 1 (9:16 | ~28 ثانية)
اسم الملف: 01_Short_Dec15_Test.mp4
العنوان (80 حرفاً)
عنوان الشورت التجريبي #shorts
الوصف الجاهز للنسخ
وصف الشورت
التاجز
short tag, الخلاصة AI
السكريبت الكامل
نص شورت
"""


def test_synthetic_doc_parses():
    day = get_day(SYNTHETIC, "2026-12-15")
    assert day is not None
    assert day["status"] == "مسودة جاهزة للمراجعة"
    main = day["videos"]["main"]
    assert main["title"] == "عنوان تجريبي للحلقة"
    assert main["description"] == "وصف تجريبي سطر أول\nسطر ثاني\n#هاشتاج"
    assert main["tags"] == ["tag one", "tag two", "الخلاصة AI"]
    assert main["doc_thumbnail"] == "00_Main_Video_Thumbnail_Dec15.png"
    assert main["script"] == "نص السكريبت هنا"
    short1 = day["videos"]["short1"]
    assert short1["title"] == "عنوان الشورت التجريبي #shorts"
    assert short1["tags"] == ["short tag", "الخلاصة AI"]


def test_missing_fields_do_not_crash():
    day = get_day("حزمة المحتوى اليومية — 20 ديسمبر 2026 (مسودة)\n1. الفيديو الرئيسي\n", "2026-12-20")
    assert day is not None
    assert day["videos"]["main"]["title"] is None
    assert day["videos"]["main"]["tags"] == []


# --- helpers ------------------------------------------------------------------

def test_publish_iso_cairo_offset():
    assert publish_iso("2026-12-09", "20:00") == "2026-12-09T20:00:00+02:00"
    assert publish_iso("2026-12-09", "14:00") == "2026-12-09T14:00:00+02:00"


def test_day_folder_matches():
    assert day_folder_matches("2026-12-08 | Qwen4 على كارت واحد", "2026-12-08")
    assert day_folder_matches("09_Dec_2026 - ثغرات تشفير", "2026-12-09")
    assert day_folder_matches("10_Dec_2026 - سباق SpaceX", "2026-12-10")
    assert not day_folder_matches("2026-12-08 | Qwen4", "2026-12-09")
    assert not day_folder_matches("09_Dec_2026 - ثغرات", "2026-12-08")


def test_pick_latest_by_prefix():
    files = [
        {"name": "00_Main_Video_Dec9_ExactStyle.mp4", "createdTime": "2026-12-05T18:20:00Z"},
        {"name": "00_Main_Video_Dec9_Dec5Style_Synced.mp4", "createdTime": "2026-12-06T17:25:00Z"},
        {"name": "00_Main_Video_Dec9_Dec5Style.mp4", "createdTime": "2026-12-05T21:15:00Z"},
        {"name": "01_Short_Dec9_X.mp4", "createdTime": "2026-12-06T17:26:00Z"},
    ]
    picked = pick_latest_by_prefix(files, "00_")
    assert picked["name"] == "00_Main_Video_Dec9_Dec5Style_Synced.mp4"
    assert pick_latest_by_prefix(files, "03_") is None


def test_pick_thumbnail_prefers_matching_style():
    main = {"name": "00_Main_Video_Dec9_CryptoJoint_Dec5Style_Synced.mp4"}
    files = [
        {"name": "00_Main_Video_Thumbnail_Dec9.jpg", "mimeType": "image/jpeg", "createdTime": "2026-12-05T18:20:00Z"},
        {"name": "00_Main_Video_Thumbnail_Dec9_Dec5Style.png", "mimeType": "image/png", "createdTime": "2026-12-05T21:15:00Z"},
    ]
    picked = pick_thumbnail(files, main)
    assert picked["name"] == "00_Main_Video_Thumbnail_Dec9_Dec5Style.png"
    assert pick_thumbnail([], main) is None
