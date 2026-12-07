"""Bambo / Adam episode folders.

Unlike الخلاصة AI (one consolidated doc + day folders), Bambo and Adam
organize Drive by episode number: one folder per episode/short, named
"63 - <title>", holding the video, a youtube_metadata doc, thumbnails,
voice_en.mp3 and subtitles. This module lists those folders and loads
one episode's files + metadata for the dashboard.
"""
from .drive_client import (
    file_info,
    pick_caption_files,
    pick_metadata_doc,
    pick_thumbnail,
    pick_video_file,
)
from .metadata import parse_bambo_metadata


def load_episode(drive, folder_id: str) -> dict:
    """Everything the dashboard needs for one episode folder.

    Returns {"folder_id", "files", "video", "thumbnail", "metadata_text",
    "metadata", "captions"} where video/thumbnail are file_info dicts
    (or None), metadata is the parsed youtube_metadata doc (or None when
    the folder has no metadata doc), and captions maps "ar"/"en" to
    file_info dicts for the subtitle files present.
    """
    files = drive.list_children(folder_id)
    video_file = pick_video_file(files)
    thumb = pick_thumbnail(files, video_file)
    meta_doc = pick_metadata_doc(files)
    meta_text = None
    metadata = None
    if meta_doc:
        try:
            meta_text = drive.download_text(meta_doc)
            metadata = parse_bambo_metadata(meta_text)
        except Exception:  # noqa: BLE001 - metadata failure must not
            # break the page; the UI falls back to manual entry.
            metadata = None
    captions = {
        lang: file_info(f) for lang, f in pick_caption_files(files).items()
    }
    return {
        "folder_id": folder_id,
        "files": files,
        "video": file_info(video_file),
        "thumbnail": file_info(thumb),
        "metadata_text": meta_text,
        "metadata": metadata,
        "captions": captions,
    }
