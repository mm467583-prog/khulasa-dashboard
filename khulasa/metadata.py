"""Parser for the consolidated publishing doc
"سكريبت وبيانات النشر — قناة الخلاصة AI".

The doc is one plain-text export, newest day first. Each day is a section
starting with a header line like:

    حزمة المحتوى اليومية — 9 ديسمبر 2026 (مسودة للمراجعة — ...)

Inside a section there are four numbered items:

    1. الفيديو الرئيسي (16:9 | ~6:31 دقيقة — شرح تفصيلي)
    2. شورت 1 (9:16 | ~28 ثانية)
    3. شورت 2 ...
    4. شورت 3 ...

Each item has (labels are on their own line, values follow):
    اسم الملف: <file> | الصورة المصغرة: <thumb>     (main only)
    العنوان المقترح (90 حرفاً)   /   العنوان (80 حرفاً)
    <title line>
    الوصف الجاهز للنسخ (SEO Description)
    <description lines, until the "التاجز" label>
    التاجز (SEO Tags)
    <comma-separated tags line>
    السكريبت الكامل ...
    <script lines>

The parser is deliberately tolerant: if a day section exists but an item
is missing a field, that field comes back as None/"" and the raw section
text is returned too, so the UI can show it and let the operator fix the
metadata by hand before uploading.
"""
import re

ARABIC_MONTHS = {
    "يناير": 1, "فبراير": 2, "مارس": 3, "أبريل": 4, "ابريل": 4,
    "مايو": 5, "يونيو": 6, "يوليو": 7, "أغسطس": 8, "اغسطس": 8,
    "سبتمبر": 9, "أكتوبر": 10, "اكتوبر": 10, "نوفمبر": 11, "ديسمبر": 12,
}
ENGLISH_MONTHS = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5,
    "june": 6, "july": 7, "august": 8, "september": 9, "october": 10,
    "november": 11, "december": 12,
}

SECTION_RE = re.compile(
    r"^\s*حزمة المحتوى اليومية\s*[—\-–]\s*(\d{1,2})\s+(\S+)\s+(\d{4})",
    re.MULTILINE,
)
ITEM_RE = re.compile(
    r"^(\d+)\.\s+(الفيديو الرئيسي|شورت\s*\d+)",
    re.MULTILINE,
)
FILENAME_RE = re.compile(r"اسم الملف:\s*([^\n|]+)")
THUMB_RE = re.compile(r"الصورة المصغرة:\s*([^\n]+)")
STATUS_RE = re.compile(r"الحالة:\s*([^\n]+)")


def _month_number(name: str):
    name = name.strip().strip(",")
    if name in ARABIC_MONTHS:
        return ARABIC_MONTHS[name]
    return ENGLISH_MONTHS.get(name.lower())


def _next_nonempty(lines, start):
    """Index of the first non-empty line at or after `start`, or None."""
    for i in range(start, len(lines)):
        if lines[i].strip():
            return i
    return None


def _parse_item(block: str) -> dict:
    """Parse one numbered item (main episode or one Short) into metadata."""
    lines = block.splitlines()
    out = {
        "title": None,
        "description": "",
        "tags": [],
        "doc_filename": None,
        "doc_thumbnail": None,
        "script": "",
    }

    m = FILENAME_RE.search(block)
    if m:
        out["doc_filename"] = m.group(1).strip()
    m = THUMB_RE.search(block)
    if m:
        out["doc_thumbnail"] = m.group(1).strip()

    # Title: the line starting with "العنوان" is a label; the value is the
    # next non-empty line.
    for i, line in enumerate(lines):
        if line.strip().startswith("العنوان"):
            j = _next_nonempty(lines, i + 1)
            if j is not None:
                out["title"] = lines[j].strip()
            break

    # Description: lines after the "الوصف الجاهز للنسخ" label until the
    # "التاجز" label.
    for i, line in enumerate(lines):
        if line.strip().startswith("الوصف الجاهز للنسخ"):
            desc_lines = []
            for j in range(i + 1, len(lines)):
                if lines[j].strip().startswith("التاجز"):
                    break
                desc_lines.append(lines[j])
            out["description"] = "\n".join(desc_lines).strip()
            break

    # Tags: the line after the "التاجز" label, comma-separated.
    for i, line in enumerate(lines):
        if line.strip().startswith("التاجز"):
            j = _next_nonempty(lines, i + 1)
            if j is not None:
                out["tags"] = [t.strip() for t in lines[j].split(",") if t.strip()]
            break

    # Script: everything after the "السكريبت الكامل" label, cut off at the
    # sources table (which belongs to the day, not the video).
    for i, line in enumerate(lines):
        if line.strip().startswith("السكريبت الكامل"):
            script_lines = []
            for j in range(i + 1, len(lines)):
                if lines[j].strip().startswith("جدول المصادر"):
                    break
                script_lines.append(lines[j])
            out["script"] = "\n".join(script_lines).strip()
            break

    return out


def parse_doc_text(text: str) -> dict:
    """Parse the whole consolidated doc export.

    Returns {date_str "YYYY-MM-DD": day_dict} where day_dict is:
        {"date", "status", "raw_section", "videos": {slot: item_dict}}
    Slots present depend on what the section contains (normally all four).
    """
    days = {}
    matches = list(SECTION_RE.finditer(text))
    for idx, match in enumerate(matches):
        day_num = int(match.group(1))
        month = _month_number(match.group(2))
        year = int(match.group(3))
        if not month:
            continue
        date_str = f"{year:04d}-{month:02d}-{day_num:02d}"
        start = match.start()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
        section = text[start:end]

        status = None
        m = STATUS_RE.search(section)
        if m:
            status = m.group(1).strip()

        videos = {}
        item_matches = list(ITEM_RE.finditer(section))
        for j, im in enumerate(item_matches):
            item_end = (
                item_matches[j + 1].start()
                if j + 1 < len(item_matches)
                else len(section)
            )
            item_block = section[im.start():item_end]
            kind = im.group(2)
            if kind.startswith("الفيديو"):
                slot = "main"
            else:
                num = re.search(r"\d+", kind)
                slot = f"short{num.group(0)}" if num else None
            if slot:
                videos[slot] = _parse_item(item_block)

        days[date_str] = {
            "date": date_str,
            "status": status,
            "raw_section": section.strip(),
            "videos": videos,
        }
    return days


def get_day(text: str, date_str: str):
    """Parsed metadata for one day, or None if the doc has no such section."""
    return parse_doc_text(text).get(date_str)
