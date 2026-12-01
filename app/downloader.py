"""Multi-platform media metadata extraction, static image fallback, and yt-dlp/FFmpeg conversion."""

from __future__ import annotations

import json
import logging
import re
import shutil
import tempfile
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Literal

import httpx
import yt_dlp
from bs4 import BeautifulSoup
from yt_dlp.utils import DownloadError as YtDlpDownloadError
from yt_dlp.utils import download_range_func

from app.config import COOKIES_FILE
from app.detector import (
    DESKTOP_USER_AGENT,
    UnsupportedURLError,
    classify_url,
    normalize_url,
)
from app.pinterest import extract_pinterest_pin_sync

logger = logging.getLogger(__name__)

MP3_BITRATE_OPTIONS: list[dict[str, str]] = [
    {"value": "320", "label": "320 kbps - Best"},
    {"value": "192", "label": "192 kbps - Standard"},
    {"value": "128", "label": "128 kbps - Small"},
]

RESOLUTION_LABELS: dict[int, str] = {
    2160: "2160p 4K",
    1440: "1440p QHD",
    1080: "1080p Full HD",
    720: "720p HD",
    480: "480p",
    360: "360p",
    240: "240p",
    144: "144p",
}


class InvalidTrimRangeError(ValueError):
    """Raised when start/end trim timestamps are malformed or out of order."""


class MediaConversionError(RuntimeError):
    """Raised when extraction, download, or FFmpeg conversion fails."""


@dataclass(frozen=True, slots=True)
class VideoInfoResult:
    """Metadata and available quality options for video, audio, or image media."""

    url: str
    platform: str
    platform_label: str
    short_code: str
    media_type: Literal["video", "audio", "image"]
    title: str
    description: str
    uploader: str
    view_count: int | None
    upload_date: str
    duration: str
    duration_seconds: int | None
    thumbnail: str
    image_url: str | None
    thumbnail_options: list[dict[str, str]]
    chapters: list[dict[str, Any]]
    tags: list[str]
    category: str
    is_live: bool
    mp4_options: list[dict[str, Any]]
    mp3_options: list[dict[str, str]]
    image_width: int | None = None
    image_height: int | None = None


@dataclass(frozen=True, slots=True)
class ConversionResult:
    """Metadata returned after a successful media conversion."""

    file_id: str
    title: str
    thumbnail: str
    duration: str
    media_format: Literal["mp3", "m4a", "wav", "mp4"]
    quality: str
    file_path: Path


def parse_timestamp(value: str | None) -> float | None:
    """Parse HH:MM:SS, MM:SS, or seconds string into total seconds."""
    if value is None:
        return None
    text = value.strip()
    if not text:
        return None

    if re.fullmatch(r"\d+(\.\d+)?", text):
        seconds = float(text)
        if seconds < 0:
            raise InvalidTrimRangeError("Timestamps cannot be negative.")
        return seconds

    parts = text.split(":")
    if len(parts) not in (2, 3):
        raise InvalidTrimRangeError(
            f"Invalid timestamp '{text}'. Use MM:SS or HH:MM:SS format."
        )

    try:
        nums = [float(p) for p in parts]
    except ValueError as exc:
        raise InvalidTrimRangeError(
            f"Invalid timestamp '{text}'. Use MM:SS or HH:MM:SS format."
        ) from exc

    if any(n < 0 for n in nums):
        raise InvalidTrimRangeError("Timestamps cannot be negative.")

    if len(parts) == 2:
        minutes, secs = nums
        if secs >= 60:
            raise InvalidTrimRangeError(f"Seconds must be under 60 in '{text}'.")
        return minutes * 60 + secs

    hours, minutes, secs = nums
    if minutes >= 60 or secs >= 60:
        raise InvalidTrimRangeError(
            f"Minutes and seconds must be under 60 in '{text}'."
        )
    return hours * 3600 + minutes * 60 + secs


def validate_trim_range(
    start_time: str | None,
    end_time: str | None,
) -> tuple[float | None, float | None]:
    """Validate optional start/end trim timestamps and return (start_sec, end_sec)."""
    start_sec = parse_timestamp(start_time)
    end_sec = parse_timestamp(end_time)

    if start_sec is not None and end_sec is not None and end_sec <= start_sec:
        raise InvalidTrimRangeError("End time must be greater than start time.")

    return start_sec, end_sec


def format_duration(seconds: int | float | None) -> str:
    """Format duration in seconds into M:SS or H:MM:SS."""
    if seconds is None or seconds < 0:
        return "Live / Unknown"

    total_seconds = int(round(seconds))
    hours, remainder = divmod(total_seconds, 3600)
    minutes, secs = divmod(remainder, 60)

    if hours > 0:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


def format_upload_date(raw_date: str | None) -> str:
    """Format YYYYMMDD upload date into YYYY-MM-DD."""
    if not raw_date or len(raw_date) != 8 or not raw_date.isdigit():
        return "Unknown"
    return f"{raw_date[:4]}-{raw_date[4:6]}-{raw_date[6:8]}"


def format_filesize(num_bytes: int | float | None) -> str | None:
    """Format byte count into a human-readable size string."""
    if not num_bytes or num_bytes <= 0:
        return None
    mb = num_bytes / (1024 * 1024)
    if mb >= 1024:
        return f"~{mb / 1024:.2f} GB"
    return f"~{mb:.1f} MB"


def sanitize_filename(title: str, max_length: int = 120) -> str:
    """Sanitize a media title for safe use in Content-Disposition headers and filenames."""
    cleaned = re.sub(r'[\x00-\x1f\x7f<>:"/\\|?*]+', "", title or "")
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" .")
    if not cleaned:
        return "featchbox_media"
    return cleaned[:max_length].rstrip(" .")


def _base_ydl_headers_and_cookies() -> dict[str, Any]:
    """Return shared yt-dlp reliability, desktop header, and optional cookies options."""
    opts: dict[str, Any] = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "retries": 3,
        "fragment_retries": 3,
        "socket_timeout": 20,
        "http_headers": {
            "User-Agent": DESKTOP_USER_AGENT,
            "Accept-Language": "en-US,en;q=0.9",
        },
    }
    if COOKIES_FILE.is_file():
        opts["cookiefile"] = str(COOKIES_FILE)
    return opts


def _translate_ytdlp_error(exc: Exception) -> str:
    """Translate raw yt-dlp errors into clean user-facing messages."""
    raw = re.sub(r"\x1b\[[0-9;]*m", "", str(exc)).strip()
    lower = raw.lower()

    if any(
        kw in lower
        for kw in ("private", "login", "sign in", "logged-in", "cookies", "age-restricted", "confirm your age")
    ):
        return (
            "This post is private or requires login. Only public links can be downloaded "
            "(or provide an optional cookies.txt file)."
        )

    if any(
        kw in lower
        for kw in ("unavailable", "removed", "deleted", "geo", "blocked", "http error 404", "not available")
    ):
        return "This media is unavailable or restricted in this region."

    if "unsupported url" in lower:
        return (
            "Unsupported URL. Please paste a valid public link from YouTube, "
            "Instagram, Facebook, Pinterest, X, or TikTok."
        )

    return raw or "Unable to extract media from this URL."


def _select_best_thumbnail(info: dict[str, Any]) -> str:
    """Pick the highest-resolution thumbnail URL from yt-dlp metadata."""
    thumbnails = info.get("thumbnails") or []
    best_url = ""
    best_score = -1

    for thumb in thumbnails:
        url = thumb.get("url")
        if not url:
            continue
        width = thumb.get("width") or 0
        height = thumb.get("height") or 0
        pref = thumb.get("preference") or 0
        score = (width * height) if (width and height) else pref
        if score >= best_score:
            best_score = score
            best_url = url

    return best_url or str(info.get("thumbnail") or "")


def _extract_thumbnail_options(
    info: dict[str, Any],
    platform: str,
) -> list[dict[str, str]]:
    """Extract selectable thumbnail resolutions for the HD Thumbnail Grabber."""
    video_id = str(info.get("id") or "").strip()
    if platform in {"youtube", "shorts"} and video_id:
        return [
            {
                "label": "MaxRes HD",
                "resolution": "1280x720",
                "url": f"https://i.ytimg.com/vi/{video_id}/maxresdefault.jpg",
            },
            {
                "label": "SD",
                "resolution": "640x480",
                "url": f"https://i.ytimg.com/vi/{video_id}/sddefault.jpg",
            },
            {
                "label": "HQ",
                "resolution": "480x360",
                "url": f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg",
            },
            {
                "label": "MQ",
                "resolution": "320x180",
                "url": f"https://i.ytimg.com/vi/{video_id}/mqdefault.jpg",
            },
        ]

    seen_urls: set[str] = set()
    options: list[dict[str, str]] = []
    thumbnails = sorted(
        info.get("thumbnails") or [],
        key=lambda t: (t.get("width") or 0) * (t.get("height") or 0),
        reverse=True,
    )
    for idx, thumb in enumerate(thumbnails):
        url = str(thumb.get("url") or "").strip()
        if not url or url in seen_urls:
            continue
        seen_urls.add(url)
        w = thumb.get("width")
        h = thumb.get("height")
        res = f"{w}x{h}" if w and h else "Original"
        options.append(
            {
                "label": "HD" if idx == 0 else f"Option {idx + 1}",
                "resolution": res,
                "url": url,
            }
        )
        if len(options) >= 4:
            break

    if not options and info.get("thumbnail"):
        options.append(
            {
                "label": "Original",
                "resolution": "Auto",
                "url": str(info["thumbnail"]),
            }
        )
    return options


def _extract_chapters(info: dict[str, Any]) -> list[dict[str, Any]]:
    """Extract clickable video chapters for one-tap start/end trimming."""
    raw_chapters = info.get("chapters") or []
    chapters: list[dict[str, Any]] = []
    for idx, ch in enumerate(raw_chapters[:40]):
        start = ch.get("start_time")
        end = ch.get("end_time")
        if start is None or end is None:
            continue
        chapters.append(
            {
                "title": str(ch.get("title") or f"Chapter {idx + 1}").strip(),
                "start_time": int(start),
                "end_time": int(end),
                "start_label": format_duration(start),
                "end_label": format_duration(end),
            }
        )
    return chapters


def _extract_mp4_options(info: dict[str, Any]) -> list[dict[str, Any]]:
    """Extract available MP4 video resolutions and approximate combined file sizes."""
    formats = info.get("formats") or []
    duration = info.get("duration") or 0

    best_audio_size = 0
    for fmt in formats:
        if fmt.get("vcodec") == "none" and fmt.get("acodec") != "none":
            size = fmt.get("filesize") or fmt.get("filesize_approx") or 0
            if not size and fmt.get("abr") and duration:
                size = (fmt["abr"] * 1000 / 8) * duration
            if size > best_audio_size:
                best_audio_size = size

    by_height: dict[int, int] = {}
    for fmt in formats:
        height = fmt.get("height")
        vcodec = fmt.get("vcodec")
        if not height or not vcodec or vcodec == "none":
            continue
        if height < 144:
            continue

        video_size = fmt.get("filesize") or fmt.get("filesize_approx") or 0
        if not video_size and fmt.get("vbr") and duration:
            video_size = (fmt["vbr"] * 1000 / 8) * duration
        elif not video_size and fmt.get("tbr") and duration:
            video_size = (fmt["tbr"] * 1000 / 8) * duration

        total_size = int(video_size + (best_audio_size if fmt.get("acodec") == "none" else 0))
        if height not in by_height or total_size > by_height[height]:
            by_height[height] = total_size

    if not by_height:
        return [
            {"value": "1080", "label": "1080p Full HD", "size_text": None},
            {"value": "720", "label": "720p HD", "size_text": None},
            {"value": "480", "label": "480p", "size_text": None},
            {"value": "360", "label": "360p", "size_text": None},
        ]

    options: list[dict[str, Any]] = []
    for height in sorted(by_height.keys(), reverse=True):
        base_label = RESOLUTION_LABELS.get(height, f"{height}p")
        size_text = format_filesize(by_height[height])
        label = f"{base_label} ({size_text})" if size_text else base_label
        options.append(
            {
                "value": str(height),
                "label": label,
                "size_text": size_text,
            }
        )
    return options


def _is_audio_only(info: dict[str, Any], platform: str) -> bool:
    """Determine if extracted metadata represents an audio-only track."""
    if platform == "soundcloud":
        return True
    formats = info.get("formats") or []
    if not formats:
        return False
    has_video = any(
        fmt.get("vcodec") and fmt.get("vcodec") != "none" for fmt in formats
    )
    return not has_video


def _extract_instagram_image_fallback(url: str) -> VideoInfoResult | None:
    """Fallback HTML/OpenGraph extractor for static Instagram photo posts."""
    headers = {
        "User-Agent": DESKTOP_USER_AGENT,
        "Accept-Language": "en-US,en;q=0.9",
    }
    try:
        with httpx.Client(follow_redirects=True, timeout=15.0, headers=headers) as client:
            resp = client.get(url)
            resp.raise_for_status()
            html = resp.text
    except Exception as exc:
        logger.warning("Instagram fallback fetch failed: %s", exc)
        return None

    soup = BeautifulSoup(html, "html.parser")
    image_url: str | None = None

    display_match = re.search(r'"display_url"\s*:\s*"(https:[^"]+)"', html)
    if display_match:
        image_url = (
            display_match.group(1)
            .replace("\\u0026", "&")
            .replace("\\/", "/")
        )

    if not image_url:
        og_img = soup.find("meta", attrs={"property": "og:image"})
        if og_img and og_img.get("content"):
            image_url = str(og_img["content"]).strip()

    if not image_url:
        return None

    og_title = soup.find("meta", attrs={"property": "og:title"})
    og_desc = soup.find("meta", attrs={"property": "og:description"})
    title = (
        str(og_title["content"]).strip()
        if og_title and og_title.get("content")
        else "Instagram Photo"
    )
    description = (
        str(og_desc["content"]).strip()
        if og_desc and og_desc.get("content")
        else ""
    )

    return VideoInfoResult(
        url=url,
        platform="instagram",
        platform_label="Instagram Photo",
        short_code="IG",
        media_type="image",
        title=title,
        description=description,
        uploader="Instagram",
        view_count=None,
        upload_date="Unknown",
        duration="Image",
        duration_seconds=None,
        thumbnail=image_url,
        image_url=image_url,
        thumbnail_options=[{"label": "Original", "resolution": "HD", "url": image_url}],
        chapters=[],
        tags=[],
        category="",
        is_live=False,
        mp4_options=[],
        mp3_options=[],
    )


def fetch_video_info(
    raw_url: str,
    platform_info: dict[str, str] | None = None,
) -> VideoInfoResult:
    """Fetch metadata for video, audio, or static image posts across platforms."""
    normalized_url = normalize_url(raw_url)
    detected = platform_info or classify_url(normalized_url)
    platform = detected["platform"]
    platform_label = detected["label"]
    short_code = detected["short_code"]

    # Pinterest fast-path: run Pin-ID-locked extractor first so static image pins
    # return immediately without triggering noisy yt-dlp "No video formats found" errors.
    if platform == "pinterest":
        pin_res = extract_pinterest_pin_sync(normalized_url)
        if pin_res is not None and pin_res.media_type == "image" and pin_res.image_url:
            dim_label = (
                f"{pin_res.image_width} x {pin_res.image_height}"
                if pin_res.image_width and pin_res.image_height
                else "HD"
            )
            thumb_opts = [
                {"label": f"Image {i + 1}" if i > 0 else "Original", "resolution": dim_label, "url": u}
                for i, u in enumerate(pin_res.carousel_images or [pin_res.image_url])
            ]
            return VideoInfoResult(
                url=pin_res.canonical_url,
                platform="pinterest",
                platform_label="Pinterest Image Pin",
                short_code="PIN",
                media_type="image",
                title=pin_res.title,
                description=pin_res.description,
                uploader=pin_res.uploader,
                view_count=None,
                upload_date="Unknown",
                duration=dim_label if dim_label != "HD" else "Image",
                duration_seconds=None,
                thumbnail=pin_res.image_url,
                image_url=pin_res.image_url,
                image_width=pin_res.image_width,
                image_height=pin_res.image_height,
                thumbnail_options=thumb_opts,
                chapters=[],
                tags=[],
                category="",
                is_live=False,
                mp4_options=[],
                mp3_options=[],
            )
        if pin_res is not None:
            normalized_url = pin_res.canonical_url

    ydl_opts = {
        **_base_ydl_headers_and_cookies(),
        "skip_download": True,
    }

    info: dict[str, Any] | None = None
    ydl_error: Exception | None = None

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(normalized_url, download=False)
    except YtDlpDownloadError as exc:
        ydl_error = exc
    except Exception as exc:
        logger.exception("Unexpected error fetching media metadata")
        ydl_error = exc

    # Static image fallback for Instagram when yt-dlp finds no video
    if info is None or ydl_error is not None:
        if platform == "instagram":
            fallback = _extract_instagram_image_fallback(normalized_url)
            if fallback is not None:
                return fallback

        if ydl_error is not None:
            raise MediaConversionError(_translate_ytdlp_error(ydl_error)) from ydl_error
        raise MediaConversionError("Could not retrieve media information.")

    # Handle playlist/carousel wrapper if yt-dlp returns entries
    if "entries" in info and info["entries"]:
        first_entry = next((e for e in info["entries"] if e), None)
        if first_entry:
            info = first_entry

    raw_tags = info.get("tags") or []
    tags = [str(t) for t in raw_tags[:25]]
    raw_categories = info.get("categories") or []
    category = str(raw_categories[0]) if raw_categories else ""
    duration_sec = info.get("duration")
    audio_only = _is_audio_only(info, platform)

    return VideoInfoResult(
        url=normalized_url,
        platform=platform,
        platform_label=platform_label,
        short_code=short_code,
        media_type="audio" if audio_only else "video",
        title=str(info.get("title") or f"{platform_label}").strip(),
        description=str(info.get("description") or "").strip(),
        uploader=str(
            info.get("uploader") or info.get("channel") or platform_label
        ).strip(),
        view_count=info.get("view_count"),
        upload_date=format_upload_date(info.get("upload_date")),
        duration=format_duration(duration_sec),
        duration_seconds=int(duration_sec) if duration_sec is not None else None,
        thumbnail=_select_best_thumbnail(info),
        image_url=None,
        thumbnail_options=_extract_thumbnail_options(info, platform),
        chapters=_extract_chapters(info),
        tags=tags,
        category=category,
        is_live=bool(info.get("is_live")),
        mp4_options=[] if audio_only else _extract_mp4_options(info),
        mp3_options=MP3_BITRATE_OPTIONS,
    )


def _find_ffmpeg_path() -> str | None:
    """Locate ffmpeg on PATH, WinGet install directories, or imageio-ffmpeg."""
    on_path = shutil.which("ffmpeg")
    if on_path:
        return on_path

    winget_link = (
        Path.home() / "AppData" / "Local" / "Microsoft" / "WinGet" / "Links" / "ffmpeg.exe"
    )
    if winget_link.is_file():
        return str(winget_link)

    winget_packages = (
        Path.home() / "AppData" / "Local" / "Microsoft" / "WinGet" / "Packages"
    )
    if winget_packages.is_dir():
        for candidate in winget_packages.glob("Gyan.FFmpeg*/*/bin/ffmpeg.exe"):
            if candidate.is_file():
                return str(candidate)

    try:
        import imageio_ffmpeg  # type: ignore

        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe and Path(exe).is_file():
            return exe
    except Exception:
        pass

    return None


def _build_ydl_options(
    file_id: str,
    media_format: Literal["mp3", "m4a", "wav", "mp4"],
    quality: str,
    downloads_dir: Path,
    start_sec: float | None,
    end_sec: float | None,
    ffmpeg_location: str | None = None,
    progress_hook: Callable[[dict[str, Any]], None] | None = None,
    postprocessor_hook: Callable[[dict[str, Any]], None] | None = None,
) -> dict[str, Any]:
    """Construct yt-dlp options for MP3/M4A/WAV extraction or MP4 merging with optional clipping."""
    output_template = str(downloads_dir / f"{file_id}.%(ext)s")

    common_opts: dict[str, Any] = {
        **_base_ydl_headers_and_cookies(),
        "outtmpl": output_template,
        "restrictfilenames": True,
        "concurrent_fragment_downloads": 8,
        "http_chunk_size": 10485760,
    }

    if ffmpeg_location:
        common_opts["ffmpeg_location"] = ffmpeg_location
    if progress_hook is not None:
        common_opts["progress_hooks"] = [progress_hook]
    if postprocessor_hook is not None:
        common_opts["postprocessor_hooks"] = [postprocessor_hook]

    if start_sec is not None or end_sec is not None:
        range_start = start_sec if start_sec is not None else 0.0
        range_end = end_sec if end_sec is not None else float("inf")
        common_opts["download_ranges"] = download_range_func(
            None, [(range_start, range_end)]
        )
        common_opts["force_keyframes_at_cuts"] = True

    if media_format in {"mp3", "m4a", "wav"}:
        bitrate = quality if quality in {"320", "192", "128"} else "192"
        postprocessor: dict[str, Any] = {
            "key": "FFmpegExtractAudio",
            "preferredcodec": media_format,
        }
        if media_format != "wav":
            postprocessor["preferredquality"] = bitrate
        return {
            **common_opts,
            "format": "bestaudio/best",
            "postprocessors": [postprocessor],
        }

    height_match = re.fullmatch(r"\d{3,4}", quality or "")
    if height_match:
        max_height = int(quality)
        format_selector = (
            f"bestvideo[height<={max_height}][ext=mp4]+bestaudio[ext=m4a]/"
            f"bestvideo[height<={max_height}]+bestaudio/"
            f"best[height<={max_height}]/best"
        )
    else:
        format_selector = "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best"

    return {
        **common_opts,
        "format": format_selector,
        "merge_output_format": "mp4",
        "postprocessor_args": {"Merger": ["-c", "copy"]},
    }


def _find_output_file(
    file_id: str,
    media_format: Literal["mp3", "m4a", "wav", "mp4"],
    downloads_dir: Path,
) -> Path | None:
    """Locate the final converted file in the temp directory."""
    expected = downloads_dir / f"{file_id}.{media_format}"
    if expected.is_file():
        return expected

    for candidate in downloads_dir.glob(f"{file_id}.*"):
        if candidate.suffix.lower() in {".json", ".part", ".ytdl"}:
            continue
        if candidate.is_file():
            return candidate
    return None


def convert_media(
    raw_url: str,
    media_format: Literal["mp3", "m4a", "wav", "mp4"],
    downloads_dir: Path,
    quality: str = "192",
    start_time: str | None = None,
    end_time: str | None = None,
    on_progress: Callable[[str, float, str], None] | None = None,
) -> ConversionResult:
    """Download via yt-dlp, convert/merge via FFmpeg, and persist temp metadata."""
    normalized_url = normalize_url(raw_url)
    start_sec, end_sec = validate_trim_range(start_time, end_time)

    ffmpeg_path = _find_ffmpeg_path()
    if ffmpeg_path is None:
        raise MediaConversionError(
            "FFmpeg is not installed on the server. Please install FFmpeg and restart your terminal."
        )

    downloads_dir.mkdir(parents=True, exist_ok=True)
    file_id = str(uuid.uuid4())

    def emit(status: str, percent: float, message: str) -> None:
        if on_progress is not None:
            on_progress(status, max(0.0, min(100.0, percent)), message)

    def progress_hook(data: dict[str, Any]) -> None:
        state = data.get("status")
        if state == "downloading":
            total = data.get("total_bytes") or data.get("total_bytes_estimate") or 0
            downloaded = data.get("downloaded_bytes") or 0
            pct = (downloaded / total * 100.0) if total > 0 else 0.0
            emit("downloading", pct * 0.85, f"Downloading: {pct:.0f}%")
        elif state == "finished":
            msg = (
                f"Converting to {media_format.upper()}..."
                if media_format in {"mp3", "m4a", "wav"}
                else "Merging audio & video..."
            )
            emit("processing", 88.0, msg)

    def postprocessor_hook(data: dict[str, Any]) -> None:
        state = data.get("status")
        if state in {"started", "processing"}:
            msg = (
                f"Converting to {media_format.upper()}..."
                if media_format in {"mp3", "m4a", "wav"}
                else "Merging audio & video..."
            )
            emit("processing", 94.0, msg)
        elif state == "finished":
            emit("processing", 98.0, "Finalizing file...")

    ydl_opts = _build_ydl_options(
        file_id=file_id,
        media_format=media_format,
        quality=quality,
        downloads_dir=downloads_dir,
        start_sec=start_sec,
        end_sec=end_sec,
        ffmpeg_location=ffmpeg_path,
        progress_hook=progress_hook,
        postprocessor_hook=postprocessor_hook,
    )

    emit("downloading", 2.0, "Starting download...")

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(normalized_url, download=True)
    except YtDlpDownloadError as exc:
        delete_download_artifacts(file_id, downloads_dir)
        msg = _translate_ytdlp_error(exc)
        logger.error("yt-dlp download failed: %s", msg)
        raise MediaConversionError(msg) from exc
    except Exception as exc:
        delete_download_artifacts(file_id, downloads_dir)
        logger.exception("Unexpected error during yt-dlp conversion")
        raise MediaConversionError(
            "An unexpected error occurred while processing the media."
        ) from exc

    if not info:
        delete_download_artifacts(file_id, downloads_dir)
        raise MediaConversionError("Could not retrieve media information.")

    if "entries" in info and info["entries"]:
        first_entry = next((e for e in info["entries"] if e), None)
        if first_entry:
            info = first_entry

    output_path = _find_output_file(file_id, media_format, downloads_dir)
    if output_path is None:
        delete_download_artifacts(file_id, downloads_dir)
        raise MediaConversionError("Conversion finished, but output file was not found.")

    title = str(info.get("title") or "FeatchBox Media").strip()
    thumbnail = _select_best_thumbnail(info)
    duration = format_duration(info.get("duration"))
    actual_ext = output_path.suffix.lstrip(".") or media_format
    safe_title = sanitize_filename(title)

    meta_path = downloads_dir / f"{file_id}.meta.json"
    meta_payload = {
        "file_id": file_id,
        "title": title,
        "safe_filename": f"{safe_title}.{actual_ext}",
        "format": actual_ext,
        "quality": quality,
        "file_name": output_path.name,
    }
    meta_path.write_text(json.dumps(meta_payload), encoding="utf-8")

    return ConversionResult(
        file_id=file_id,
        title=title,
        thumbnail=thumbnail,
        duration=duration,
        media_format=media_format,
        quality=quality,
        file_path=output_path,
    )


def get_temp_downloads_dir() -> Path:
    """Return the isolated system temporary directory for media downloads."""
    return Path(tempfile.gettempdir()) / "media_downloader_tmp"


def get_download_info(
    file_id: str,
    downloads_dir: Path,
) -> tuple[Path, str, str] | None:
    """Resolve a validated UUID file_id to (file_path, download_filename, media_type)."""
    try:
        parsed_uuid = uuid.UUID(file_id)
    except ValueError:
        return None

    clean_id = str(parsed_uuid)
    meta_path = downloads_dir / f"{clean_id}.meta.json"
    if not meta_path.is_file():
        return None

    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        file_path = downloads_dir / meta["file_name"]
    except (OSError, json.JSONDecodeError, KeyError):
        return None

    if not file_path.is_file():
        return None

    download_filename = meta.get("safe_filename") or file_path.name
    ext = file_path.suffix.lower()
    if ext == ".mp3":
        media_type = "audio/mpeg"
    elif ext == ".m4a":
        media_type = "audio/mp4"
    elif ext == ".wav":
        media_type = "audio/wav"
    elif ext == ".mp4":
        media_type = "video/mp4"
    else:
        media_type = "application/octet-stream"
    return file_path, download_filename, media_type


def delete_download_artifacts(file_id: str, downloads_dir: Path) -> None:
    """Delete all temporary files associated with a file_id."""
    try:
        clean_id = str(uuid.UUID(file_id))
    except ValueError:
        return

    for path in downloads_dir.glob(f"{clean_id}*"):
        try:
            if path.is_file():
                path.unlink(missing_ok=True)
        except OSError:
            logger.warning("Failed to delete temporary file %s", path)


def cleanup_stale_files(downloads_dir: Path, max_age_seconds: int = 900) -> int:
    """Remove temporary files older than max_age_seconds. Returns count deleted."""
    if not downloads_dir.exists():
        return 0

    now = time.time()
    deleted_count = 0

    for path in downloads_dir.iterdir():
        if not path.is_file():
            continue
        try:
            age = now - path.stat().st_mtime
            if age > max_age_seconds:
                path.unlink(missing_ok=True)
                deleted_count += 1
        except OSError:
            logger.warning("Could not remove stale file %s", path)

    return deleted_count


def _vtt_to_srt_and_clean(vtt_content: str) -> tuple[str, str, str]:
    """Convert WebVTT subtitle content into (srt_text, clean_plain_text, timestamped_text)."""
    lines = vtt_content.replace("\r\n", "\n").split("\n")
    cues: list[tuple[str, str, str]] = []
    clean_lines: list[str] = []
    timestamped_lines: list[str] = []

    ts_pattern = re.compile(
        r"^(\d{1,2}:)?\d{2}:\d{2}\.\d{3}\s+-->\s+(\d{1,2}:)?\d{2}:\d{2}\.\d{3}"
    )

    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if ts_pattern.match(line):
            parts = line.split("-->")
            start_ts = parts[0].strip().split()[0].replace(".", ",")
            end_ts = parts[1].strip().split()[0].replace(".", ",")
            if start_ts.count(":") == 1:
                start_ts = f"00:{start_ts}"
            if end_ts.count(":") == 1:
                end_ts = f"00:{end_ts}"

            i += 1
            cue_text_lines: list[str] = []
            while i < len(lines) and lines[i].strip():
                raw_txt = re.sub(r"<[^>]+>", "", lines[i]).strip()
                if raw_txt:
                    cue_text_lines.append(raw_txt)
                i += 1

            cue_text = " ".join(cue_text_lines).strip()
            if cue_text:
                cues.append((start_ts, end_ts, cue_text))
                if not clean_lines or clean_lines[-1] != cue_text:
                    clean_lines.append(cue_text)
                    short_ts = start_ts.split(",")[0]
                    if short_ts.startswith("00:"):
                        short_ts = short_ts[3:]
                    timestamped_lines.append(f"[{short_ts}] {cue_text}")
        i += 1

    srt_blocks = [
        f"{idx}\n{start} --> {end}\n{text}"
        for idx, (start, end, text) in enumerate(cues, start=1)
    ]
    return "\n\n".join(srt_blocks), "\n".join(clean_lines), "\n".join(timestamped_lines)


def fetch_transcript(raw_url: str, lang: str = "en") -> dict[str, Any]:
    """Fetch manual or auto-generated subtitles/transcript for a video."""
    normalized_url = normalize_url(raw_url)
    ydl_opts = {
        **_base_ydl_headers_and_cookies(),
        "skip_download": True,
        "writesubtitles": True,
        "writeautomaticsub": True,
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(normalized_url, download=False)
    except YtDlpDownloadError as exc:
        raise MediaConversionError(_translate_ytdlp_error(exc)) from exc
    except Exception as exc:
        raise MediaConversionError("Unable to extract video subtitles.") from exc

    if not info:
        raise MediaConversionError("Could not retrieve video information.")

    manual_subs = info.get("subtitles") or {}
    auto_subs = info.get("automatic_captions") or {}
    combined: dict[str, list[dict[str, Any]]] = {}

    for code, tracks in auto_subs.items():
        if code != "live_chat":
            combined[code] = tracks
    for code, tracks in manual_subs.items():
        if code != "live_chat":
            combined[code] = tracks

    if not combined:
        raise MediaConversionError("No subtitles or captions are available for this video.")

    available_languages = [
        {"code": code, "name": (tracks[0].get("name") or code) if tracks else code}
        for code, tracks in sorted(combined.items())
    ]

    selected_lang = lang.strip().lower() if lang else "en"
    if selected_lang not in combined:
        for fallback in ("en", "en-US", "hi"):
            if fallback in combined:
                selected_lang = fallback
                break
        else:
            selected_lang = next(iter(combined.keys()))

    tracks = combined[selected_lang]
    vtt_track = next((t for t in tracks if t.get("ext") == "vtt"), None) or tracks[0]
    sub_url = vtt_track.get("url")
    if not sub_url:
        raise MediaConversionError("Subtitle download URL was not found.")

    try:
        with httpx.Client(
            follow_redirects=True,
            timeout=15.0,
            headers={"User-Agent": DESKTOP_USER_AGENT},
        ) as client:
            resp = client.get(sub_url)
            resp.raise_for_status()
            raw_sub = resp.text
    except Exception as exc:
        raise MediaConversionError("Failed to download subtitle track.") from exc

    srt_text, clean_text, timestamped_text = _vtt_to_srt_and_clean(raw_sub)
    if not clean_text:
        clean_text = raw_sub
        timestamped_text = raw_sub
        srt_text = raw_sub

    return {
        "title": str(info.get("title") or "Video Transcript").strip(),
        "language": selected_lang,
        "available_languages": available_languages[:40],
        "clean_text": clean_text,
        "timestamped_text": timestamped_text,
        "srt_text": srt_text,
    }


def calculate_playlist_length(
    raw_url: str,
    start_index: int | None = None,
    end_index: int | None = None,
) -> dict[str, Any]:
    """Calculate total duration, average length, and speed-adjusted watch times for a playlist."""
    from urllib.parse import parse_qs, urlparse

    normalized_url = normalize_url(raw_url)
    parsed = urlparse(normalized_url)
    list_id = parse_qs(parsed.query).get("list", [""])[0].strip()
    if list_id and "youtube.com" in (parsed.hostname or "").lower():
        normalized_url = f"https://www.youtube.com/playlist?list={list_id}"

    ydl_opts = {
        **_base_ydl_headers_and_cookies(),
        "noplaylist": False,
        "extract_flat": "in_playlist",
        "ignoreerrors": True,
        "skip_download": True,
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(normalized_url, download=False)
    except YtDlpDownloadError as exc:
        raise MediaConversionError(_translate_ytdlp_error(exc)) from exc
    except Exception as exc:
        raise MediaConversionError("Unable to read playlist information.") from exc

    if not info or "entries" not in info:
        raise MediaConversionError(
            "No playlist entries found. Please paste a valid public YouTube playlist URL."
        )

    entries = [e for e in (info.get("entries") or []) if e]
    total_count = len(entries)
    if total_count == 0:
        raise MediaConversionError("This playlist appears to be empty or private.")

    start_idx = max(1, start_index) if start_index else 1
    end_idx = min(total_count, end_index) if end_index else total_count
    if end_idx < start_idx:
        raise InvalidTrimRangeError("End Video # must be greater than or equal to Start Video #.")

    sliced = entries[start_idx - 1 : end_idx]
    durations = [int(e.get("duration") or 0) for e in sliced]
    total_seconds = sum(durations)
    selected_count = len(sliced)
    avg_seconds = int(round(total_seconds / selected_count)) if selected_count else 0

    speeds = [
        {"speed": "1x", "duration": format_duration(total_seconds)},
        {"speed": "1.25x", "duration": format_duration(total_seconds / 1.25)},
        {"speed": "1.5x", "duration": format_duration(total_seconds / 1.5)},
        {"speed": "1.75x", "duration": format_duration(total_seconds / 1.75)},
        {"speed": "2x", "duration": format_duration(total_seconds / 2.0)},
    ]

    return {
        "title": str(info.get("title") or "YouTube Playlist").strip(),
        "uploader": str(info.get("uploader") or info.get("channel") or "YouTube").strip(),
        "total_videos": total_count,
        "selected_videos": selected_count,
        "start_index": start_idx,
        "end_index": end_idx,
        "total_seconds": total_seconds,
        "formatted_total": format_duration(total_seconds),
        "formatted_average": format_duration(avg_seconds),
        "speeds": speeds,
        "durations": [int(e.get("duration") or 0) for e in entries],
    }
