"""FastAPI application for FeatchBox Multi-Platform Media Downloader & Creator Tools."""

from __future__ import annotations

import asyncio
import contextlib
from datetime import datetime
import json
import logging
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Literal
from urllib.parse import quote, urlparse

import httpx
from fastapi import BackgroundTasks, FastAPI, HTTPException, Query, Request
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

from app.cache import info_cache, playlist_cache, transcript_cache
from app.config import APP_DOMAIN, APP_NAME, APP_TAGLINE, BASE_DIR, get_brand_context
from app.detector import (
    DESKTOP_USER_AGENT,
    UnsupportedURLError,
    detect_url,
    is_safe_public_url,
    normalize_url,
)
from app.downloader import (
    InvalidTrimRangeError,
    MediaConversionError,
    calculate_playlist_length,
    cleanup_stale_files,
    convert_media,
    delete_download_artifacts,
    fetch_transcript,
    fetch_video_info,
    get_download_info,
    get_temp_downloads_dir,
    sanitize_filename,
    validate_trim_range,
)
from app.pages import (
    DOWNLOADER_PAGES,
    LEGAL_PAGES,
    PUBLIC_SITEMAP_PATHS,
    TOOL_PAGES,
    build_page_context,
)

logger = logging.getLogger(__name__)

APP_DIR = Path(__file__).resolve().parent
DOWNLOADS_DIR = get_temp_downloads_dir()
TEMPLATES_DIR = APP_DIR / "templates"
STATIC_DIR = APP_DIR / "static"

STALE_FILE_MAX_AGE_SECONDS = 900  # 15 minutes
CLEANUP_INTERVAL_SECONDS = 300  # 5 minutes


class URLRequest(BaseModel):
    """Shared request payload containing a media URL."""

    url: str = Field(..., min_length=1, description="Media URL from any supported platform")


class TranscriptRequest(BaseModel):
    """Request payload for POST /api/transcript."""

    url: str = Field(..., min_length=1)
    lang: str = Field(default="en")


class PlaylistLengthRequest(BaseModel):
    """Request payload for POST /api/playlist-length."""

    url: str = Field(..., min_length=1)
    start_index: int | None = Field(default=None, ge=1)
    end_index: int | None = Field(default=None, ge=1)


class DetectResponse(BaseModel):
    """Response payload for POST /api/detect."""

    platform: str
    short_code: str
    label: str
    icon: str
    resolved_url: str


class InfoResponse(BaseModel):
    """Response payload for POST /api/info."""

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
    image_width: int | None = None
    image_height: int | None = None
    thumbnail_options: list[dict[str, str]]
    chapters: list[dict[str, Any]]
    tags: list[str]
    category: str = ""
    is_live: bool
    mp4_options: list[dict[str, Any]]
    mp3_options: list[dict[str, str]]


class ConvertRequest(BaseModel):
    """Request payload for POST /api/convert."""

    url: str = Field(..., min_length=1, description="Media URL")
    format: Literal["mp3", "m4a", "wav", "mp4"] = Field(
        default="mp3", description="Target output format"
    )
    quality: str | None = Field(
        default=None, description="Audio bitrate (320/192/128) or MP4 height (1080/720/480/360)"
    )
    start_time: str | None = Field(default=None)
    end_time: str | None = Field(default=None)


class ConvertTaskResponse(BaseModel):
    """Response payload for POST /api/convert."""

    task_id: str
    status: str


_TASKS_LOCK = threading.Lock()
CONVERSION_TASKS: dict[str, dict[str, Any]] = {}


def _set_task_state(task_id: str, **updates: Any) -> None:
    with _TASKS_LOCK:
        task = CONVERSION_TASKS.get(task_id)
        if task is not None:
            task.update(updates)
            task["updated_at"] = time.time()


def _get_task_snapshot(task_id: str) -> dict[str, Any] | None:
    with _TASKS_LOCK:
        task = CONVERSION_TASKS.get(task_id)
        return dict(task) if task is not None else None


def _cleanup_stale_tasks(max_age_seconds: int = STALE_FILE_MAX_AGE_SECONDS) -> int:
    now = time.time()
    removed = 0
    with _TASKS_LOCK:
        stale_ids = [
            tid
            for tid, state in CONVERSION_TASKS.items()
            if state.get("status") in {"ready", "error"}
            and (now - state.get("updated_at", now)) > max_age_seconds
        ]
        for tid in stale_ids:
            CONVERSION_TASKS.pop(tid, None)
            removed += 1
    return removed


async def _periodic_cleanup_loop() -> None:
    while True:
        await asyncio.sleep(CLEANUP_INTERVAL_SECONDS)
        try:
            cleanup_stale_files(DOWNLOADS_DIR, max_age_seconds=STALE_FILE_MAX_AGE_SECONDS)
            _cleanup_stale_tasks(max_age_seconds=STALE_FILE_MAX_AGE_SECONDS)
        except Exception:
            logger.exception("Error during periodic cleanup")


@contextlib.asynccontextmanager
async def lifespan(_app: FastAPI):
    DOWNLOADS_DIR.mkdir(parents=True, exist_ok=True)
    cleanup_stale_files(DOWNLOADS_DIR, max_age_seconds=STALE_FILE_MAX_AGE_SECONDS)
    cleanup_task = asyncio.create_task(_periodic_cleanup_loop())
    try:
        yield
    finally:
        cleanup_task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await cleanup_task


app = FastAPI(
    title=APP_NAME,
    description=APP_TAGLINE,
    version="4.0.0",
    lifespan=lifespan,
)

app.add_middleware(GZipMiddleware, minimum_size=500)


@app.middleware("http")
async def seo_and_cache_headers(request: Request, call_next):
    """Apply X-Robots-Tag noindex on /api/* and static asset cache headers."""
    response = await call_next(request)
    path = request.url.path
    if path.startswith("/api/"):
        response.headers["X-Robots-Tag"] = "noindex, nofollow"
    elif path.startswith("/static/"):
        response.headers.setdefault("Cache-Control", "public, max-age=86400")
    return response


app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
templates.env.globals.update(get_brand_context())


def _build_content_disposition(filename: str) -> str:
    ascii_fallback = filename.encode("ascii", "ignore").decode("ascii").strip()
    if not ascii_fallback or ascii_fallback.startswith("."):
        ext = Path(filename).suffix or ""
        ascii_fallback = f"featchbox_media{ext}"
    ascii_fallback = ascii_fallback.replace('"', "")
    utf8_encoded = quote(filename, safe="")
    return f'attachment; filename="{ascii_fallback}"; filename*=UTF-8\'\'{utf8_encoded}'


async def _run_conversion_task(
    task_id: str,
    url: str,
    media_format: Literal["mp3", "m4a", "wav", "mp4"],
    quality: str,
    start_time: str | None,
    end_time: str | None,
) -> None:
    def on_progress(status: str, progress: float, message: str) -> None:
        _set_task_state(task_id, status=status, progress=round(progress, 1), message=message)

    try:
        result = await asyncio.to_thread(
            convert_media,
            url,
            media_format,
            DOWNLOADS_DIR,
            quality,
            start_time,
            end_time,
            on_progress,
        )
        _set_task_state(
            task_id,
            status="ready",
            progress=100.0,
            message="Saved to your device's Downloads folder.",
            file_id=result.file_id,
            title=result.title,
            thumbnail=result.thumbnail,
            duration=result.duration,
            format=result.media_format,
            quality=result.quality,
            download_url=f"/api/download/{result.file_id}",
        )
    except (UnsupportedURLError, InvalidTrimRangeError, MediaConversionError) as exc:
        _set_task_state(task_id, status="error", progress=0.0, message="Conversion failed", error=str(exc))
    except Exception:
        logger.exception("Unhandled error in background conversion task %s", task_id)
        _set_task_state(
            task_id,
            status="error",
            progress=0.0,
            message="Conversion failed",
            error="An unexpected error occurred during conversion.",
        )


# =============================================================================
# Technical SEO, AEO, GEO & PWA Routes
# =============================================================================
@app.get("/favicon.ico", include_in_schema=False)
async def favicon() -> FileResponse:
    return FileResponse(STATIC_DIR / "favicon.svg", media_type="image/svg+xml")


@app.get("/google916f6c497417c2af.html", include_in_schema=False)
async def google_site_verification() -> FileResponse:
    return FileResponse(BASE_DIR / "google916f6c497417c2af.html", media_type="text/html")


@app.get("/manifest.json", include_in_schema=False)
async def pwa_manifest() -> FileResponse:
    return FileResponse(STATIC_DIR / "manifest.json", media_type="application/manifest+json")


@app.get("/sw.js", include_in_schema=False)
async def service_worker() -> FileResponse:
    return FileResponse(
        STATIC_DIR / "sw.js",
        media_type="application/javascript",
        headers={"Cache-Control": "no-cache"},
    )


@app.get("/robots.txt", include_in_schema=False)
async def robots_txt() -> PlainTextResponse:
    body = "\n".join(
        [
            "User-agent: Googlebot",
            "Allow: /",
            "Disallow: /api/",
            "Disallow: /downloads/",
            "",
            "User-agent: Bingbot",
            "Allow: /",
            "Disallow: /api/",
            "Disallow: /downloads/",
            "",
            "User-agent: OAI-SearchBot",
            "Allow: /",
            "Disallow: /api/",
            "Disallow: /downloads/",
            "",
            "User-agent: PerplexityBot",
            "Allow: /",
            "Disallow: /api/",
            "Disallow: /downloads/",
            "",
            "User-agent: ClaudeBot",
            "Allow: /",
            "Disallow: /api/",
            "Disallow: /downloads/",
            "",
            "User-agent: *",
            "Allow: /",
            "Disallow: /api/",
            "Disallow: /downloads/",
            "",
            f"Sitemap: {APP_DOMAIN}/sitemap.xml",
        ]
    )
    return PlainTextResponse(body, media_type="text/plain; charset=utf-8")


@app.get("/llms.txt", include_in_schema=False)
async def llms_txt() -> PlainTextResponse:
    lines = [
        f"# {APP_NAME}",
        f"> {APP_TAGLINE}",
        "",
        f"Canonical URL: {APP_DOMAIN}",
        "",
        "## Overview",
        f"{APP_NAME} is an independent, ad-free, no-popup web utility for downloading public media and extracting creator metadata.",
        "Supported formats: MP3 (128/192/320 kbps), M4A (AAC), WAV (lossless), MP4 (360p-1080p+), JPG/PNG/WebP images, and TXT/SRT transcripts.",
        "",
        "## Available Tools & Pages",
        f"- All Tools Directory: {APP_DOMAIN}/tools",
        f"- Main Multi-Platform Downloader: {APP_DOMAIN}/",
        f"- Hindi Downloader: {APP_DOMAIN}/hi/",
        f"- Hindi YouTube to MP3: {APP_DOMAIN}/hi/youtube-mp3-converter",
        f"- Hindi Instagram Reels Downloader: {APP_DOMAIN}/hi/instagram-video-downloader",
        f"- Hindi Instagram Reels Audio: {APP_DOMAIN}/hi/instagram-reels-audio-downloader",
        f"- YouTube to MP3 Converter: {APP_DOMAIN}/youtube-mp3-converter",
        f"- YouTube MP4 1080p Downloader: {APP_DOMAIN}/youtube-mp4-downloader",
        f"- Instagram Video & Reels Downloader: {APP_DOMAIN}/instagram-video-downloader",
        f"- Instagram Reels Audio Downloader: {APP_DOMAIN}/instagram-reels-audio-downloader",
        f"- Pinterest Video & Image Pin Downloader: {APP_DOMAIN}/pinterest-video-downloader",
        f"- Facebook Video & Reels Downloader: {APP_DOMAIN}/facebook-video-downloader",
        f"- TikTok Video & Audio Downloader: {APP_DOMAIN}/tiktok-video-downloader",
        f"- X (Twitter) Video Downloader: {APP_DOMAIN}/x-video-downloader",
        f"- YouTube Shorts Downloader: {APP_DOMAIN}/youtube-shorts-downloader",
        f"- YouTube Tag & Metadata Extractor: {APP_DOMAIN}/youtube-tag-extractor",
        f"- YouTube Transcript & Subtitle Downloader: {APP_DOMAIN}/youtube-transcript-downloader",
        f"- YouTube Playlist Length Calculator: {APP_DOMAIN}/youtube-playlist-length-calculator",
        f"- YouTube HD Thumbnail Grabber: {APP_DOMAIN}/youtube-thumbnail-downloader",
        f"- YouTube MP3 Cutter & Ringtone Maker: {APP_DOMAIN}/youtube-mp3-cutter",
        "",
        "## Disclaimer",
        f"{APP_NAME} is an independent utility and is not affiliated with YouTube, Google, Meta, Pinterest, TikTok, or X. Users are responsible for respecting applicable copyright laws.",
    ]
    return PlainTextResponse("\n".join(lines), media_type="text/plain; charset=utf-8")


@app.get("/sitemap.xml", include_in_schema=False)
async def sitemap_xml() -> Response:
    url_nodes = "\n".join(
        f"  <url>\n    <loc>{APP_DOMAIN}{path}</loc>\n    <changefreq>{freq}</changefreq>\n    <priority>{prio}</priority>\n  </url>"
        for path, prio, freq in PUBLIC_SITEMAP_PATHS
    )
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{url_nodes}\n"
        "</urlset>"
    )
    return Response(content=xml, media_type="application/xml")


# =============================================================================
# Centralized Safe Page Renderer & Branded Error Handlers
# =============================================================================
def _get_asset_version() -> str:
    """Compute a cache-busting version string from static CSS/JS mtimes."""
    try:
        css_mtime = int((STATIC_DIR / "style.css").stat().st_mtime)
        js_mtime = int((STATIC_DIR / "script.js").stat().st_mtime)
        return str(max(css_mtime, js_mtime))
    except OSError:
        return "1"


def render_page(
    request: Request,
    template_name: str,
    context: dict[str, Any] | None = None,
    status_code: int = 200,
) -> HTMLResponse:
    """Render any HTML page with guaranteed base.html context defaults."""
    base_defaults: dict[str, Any] = {
        **get_brand_context(),
        "asset_version": _get_asset_version(),
        "current_month_year": datetime.now().strftime("%B %Y"),
        "html_lang": "en",
        "page_title": f"{APP_NAME} — {APP_TAGLINE}",
        "meta_description": APP_TAGLINE,
        "canonical_url": f"{APP_DOMAIN}{request.url.path}",
        "hreflang_links": None,
        "breadcrumbs": None,
        "json_ld_blocks": [],
        "active_path": request.url.path,
    }
    merged = {**base_defaults, **(context or {})}
    return templates.TemplateResponse(
        request=request,
        name=template_name,
        context=merged,
        status_code=status_code,
    )


@app.exception_handler(404)
async def not_found_handler(request: Request, exc: HTTPException) -> Response:
    if request.url.path.startswith("/api/"):
        return JSONResponse({"detail": getattr(exc, "detail", "Not found")}, status_code=404)
    return render_page(
        request,
        "404.html",
        {"page_title": f"404 Page Not Found — {APP_NAME}"},
        status_code=404,
    )


@app.exception_handler(500)
async def server_error_handler(request: Request, exc: Exception) -> Response:
    logger.exception("Unhandled 500 error on %s", request.url.path)
    if request.url.path.startswith("/api/"):
        return JSONResponse({"detail": "Internal server error"}, status_code=500)
    return render_page(
        request,
        "500.html",
        {"page_title": f"500 Server Error — {APP_NAME}"},
        status_code=500,
    )


# =============================================================================
# Public HTML Pages (Downloader, Platform Landing Pages, Tools & Legal)
# =============================================================================
def _render_downloader_route(path: str, request: Request) -> HTMLResponse:
    data = DOWNLOADER_PAGES[path]
    extra_fn = data.get("extra_schemas")
    extra = extra_fn() if callable(extra_fn) else None
    ctx = build_page_context(path, data, extra_schemas=extra)
    return render_page(request, "downloader_page.html", ctx)


for _dl_path in DOWNLOADER_PAGES:
    def _make_dl_handler(p: str):
        async def _handler(request: Request) -> HTMLResponse:
            return _render_downloader_route(p, request)
        return _handler

    app.add_api_route(
        _dl_path,
        _make_dl_handler(_dl_path),
        methods=["GET"],
        include_in_schema=False,
    )


for _tool_path, _tool_data in TOOL_PAGES.items():
    def _make_tool_handler(p: str, d: dict[str, Any]):
        async def _handler(request: Request) -> HTMLResponse:
            ctx = build_page_context(p, d)
            return render_page(request, d["template"], ctx)
        return _handler

    app.add_api_route(
        _tool_path,
        _make_tool_handler(_tool_path, _tool_data),
        methods=["GET"],
        include_in_schema=False,
    )


for _legal_path, _legal_data in LEGAL_PAGES.items():
    def _make_legal_handler(p: str, d: dict[str, Any]):
        async def _handler(request: Request) -> HTMLResponse:
            ctx = build_page_context(p, d)
            return render_page(request, "legal_page.html", ctx)
        return _handler

    app.add_api_route(
        _legal_path,
        _make_legal_handler(_legal_path, _legal_data),
        methods=["GET"],
        include_in_schema=False,
    )


# =============================================================================
# API Endpoints (Protected with X-Robots-Tag: noindex, nofollow)
# =============================================================================
@app.post("/api/detect", response_model=DetectResponse)
async def detect_media_platform(payload: URLRequest) -> DetectResponse:
    try:
        detected = await detect_url(payload.url)
    except UnsupportedURLError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return DetectResponse(**detected)


@app.post("/api/info", response_model=InfoResponse)
async def get_media_info(payload: URLRequest) -> InfoResponse:
    try:
        detected = await detect_url(payload.url)
        resolved_url = detected["resolved_url"]
        info = info_cache.get(resolved_url)
        if info is None:
            info = await asyncio.to_thread(fetch_video_info, resolved_url, detected)
            info_cache.set(resolved_url, info)
    except UnsupportedURLError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except MediaConversionError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    return InfoResponse(
        url=info.url,
        platform=info.platform,
        platform_label=info.platform_label,
        short_code=info.short_code,
        media_type=info.media_type,
        title=info.title,
        description=info.description,
        uploader=info.uploader,
        view_count=info.view_count,
        upload_date=info.upload_date,
        duration=info.duration,
        duration_seconds=info.duration_seconds,
        thumbnail=info.thumbnail,
        image_url=info.image_url,
        image_width=info.image_width,
        image_height=info.image_height,
        thumbnail_options=info.thumbnail_options,
        chapters=info.chapters,
        tags=info.tags,
        category=info.category,
        is_live=info.is_live,
        mp4_options=info.mp4_options,
        mp3_options=info.mp3_options,
    )


@app.post("/api/tags")
async def get_video_tags(payload: URLRequest) -> dict[str, Any]:
    """Dedicated cached endpoint for YouTube Tag & Metadata Extractor."""
    try:
        detected = await detect_url(payload.url)
        resolved_url = detected["resolved_url"]
        info = info_cache.get(resolved_url)
        if info is None:
            info = await asyncio.to_thread(fetch_video_info, resolved_url, detected)
            info_cache.set(resolved_url, info)
    except UnsupportedURLError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except MediaConversionError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    return {
        "title": info.title,
        "channel": info.uploader,
        "view_count": info.view_count,
        "upload_date": info.upload_date,
        "category": info.category,
        "description": info.description,
        "thumbnail": info.thumbnail,
        "tags": info.tags,
    }


@app.post("/api/transcript")
async def get_video_transcript(payload: TranscriptRequest) -> dict[str, Any]:
    try:
        detected = await detect_url(payload.url)
        resolved_url = detected["resolved_url"]
        cache_key = f"{resolved_url}::{payload.lang.strip().lower()}"
        cached = transcript_cache.get(cache_key)
        if cached is not None:
            return cached
        result = await asyncio.to_thread(fetch_transcript, resolved_url, payload.lang)
        transcript_cache.set(cache_key, result)
        return result
    except UnsupportedURLError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except MediaConversionError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/api/playlist-length")
async def get_playlist_length(payload: PlaylistLengthRequest) -> dict[str, Any]:
    try:
        normalized = normalize_url(payload.url)
        cache_key = f"{normalized}::{payload.start_index}::{payload.end_index}"
        cached = playlist_cache.get(cache_key)
        if cached is not None:
            return cached
        result = await asyncio.to_thread(
            calculate_playlist_length,
            normalized,
            payload.start_index,
            payload.end_index,
        )
        playlist_cache.set(cache_key, result)
        return result
    except (UnsupportedURLError, InvalidTrimRangeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except MediaConversionError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/api/convert", response_model=ConvertTaskResponse)
async def start_conversion(payload: ConvertRequest) -> ConvertTaskResponse:
    try:
        detected = await detect_url(payload.url)
        validate_trim_range(payload.start_time, payload.end_time)
    except (UnsupportedURLError, InvalidTrimRangeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    default_quality = "720" if payload.format == "mp4" else "192"
    quality = (payload.quality or default_quality).strip()

    cleanup_stale_files(DOWNLOADS_DIR, max_age_seconds=STALE_FILE_MAX_AGE_SECONDS)

    task_id = str(uuid.uuid4())
    with _TASKS_LOCK:
        CONVERSION_TASKS[task_id] = {
            "task_id": task_id,
            "status": "queued",
            "progress": 0.0,
            "message": "Queued...",
            "updated_at": time.time(),
        }

    asyncio.create_task(
        _run_conversion_task(
            task_id=task_id,
            url=detected["resolved_url"],
            media_format=payload.format,
            quality=quality,
            start_time=payload.start_time,
            end_time=payload.end_time,
        )
    )
    return ConvertTaskResponse(task_id=task_id, status="queued")


@app.get("/api/progress/{task_id}")
async def stream_progress(task_id: str) -> StreamingResponse:
    if _get_task_snapshot(task_id) is None:
        raise HTTPException(status_code=404, detail="Conversion task not found.")

    async def event_generator():
        last_sent = None
        while True:
            snapshot = _get_task_snapshot(task_id)
            if snapshot is None:
                break
            serialized = json.dumps(snapshot)
            if serialized != last_sent:
                yield f"data: {serialized}\n\n"
                last_sent = serialized
            if snapshot.get("status") in {"ready", "error"}:
                break
            await asyncio.sleep(0.25)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive", "X-Accel-Buffering": "no"},
    )


async def _stream_remote_image(url: str, title: str, suffix: str = "") -> StreamingResponse:
    try:
        normalized = normalize_url(url)
    except UnsupportedURLError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if not is_safe_public_url(normalized):
        raise HTTPException(status_code=400, detail="Unsafe image URL.")

    parsed = urlparse(normalized)
    host = (parsed.hostname or "").lower()
    headers = {"User-Agent": DESKTOP_USER_AGENT}
    if "pinimg.com" in host or "pinterest." in host:
        headers["Referer"] = "https://www.pinterest.com/"

    client = httpx.AsyncClient(
        follow_redirects=True,
        timeout=15.0,
        headers=headers,
    )
    try:
        req = client.build_request("GET", normalized)
        resp = await client.send(req, stream=True)
        resp.raise_for_status()
    except Exception as exc:
        await client.aclose()
        raise HTTPException(status_code=502, detail="Unable to download image from source.") from exc

    content_type = resp.headers.get("content-type", "").lower().split(";")[0].strip()
    if not content_type.startswith("image/"):
        await resp.aclose()
        await client.aclose()
        raise HTTPException(status_code=502, detail="Source did not return a valid image.")

    ext_map = {
        "image/jpeg": "jpg",
        "image/jpg": "jpg",
        "image/png": "png",
        "image/webp": "webp",
        "image/gif": "gif",
    }
    ext = ext_map.get(content_type, "jpg")
    safe_title = sanitize_filename(title)
    filename = f"{safe_title}{suffix}.{ext}"

    async def iter_bytes():
        try:
            async for chunk in resp.aiter_bytes(chunk_size=65536):
                yield chunk
        finally:
            await resp.aclose()
            await client.aclose()

    return StreamingResponse(
        iter_bytes(),
        media_type=content_type,
        headers={
            "Content-Disposition": _build_content_disposition(filename),
            "Cache-Control": "no-store",
        },
    )


@app.get("/api/download-image")
async def download_image(
    url: str = Query(..., min_length=1),
    title: str = Query(default="featchbox_image"),
) -> StreamingResponse:
    return await _stream_remote_image(url, title)


@app.get("/api/thumbnail")
async def download_thumbnail(
    url: str = Query(..., min_length=1),
    title: str = Query(default="thumbnail"),
) -> StreamingResponse:
    return await _stream_remote_image(url, title, suffix="_thumbnail")


@app.get("/api/download/{file_id}")
async def download_file(file_id: str, background_tasks: BackgroundTasks) -> FileResponse:
    info = get_download_info(file_id, DOWNLOADS_DIR)
    if info is None:
        raise HTTPException(status_code=404, detail="File not found or has already expired.")

    file_path, download_filename, media_type = info
    background_tasks.add_task(delete_download_artifacts, file_id, DOWNLOADS_DIR)

    return FileResponse(
        path=file_path,
        media_type=media_type,
        headers={
            "Content-Disposition": _build_content_disposition(download_filename),
            "Cache-Control": "no-store",
        },
    )
