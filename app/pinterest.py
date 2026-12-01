"""Pin-ID-locked Pinterest extractor for full-resolution images and video pins."""

from __future__ import annotations

import asyncio
import json
import logging
import re
from dataclasses import dataclass, field
from typing import Any, Literal

import httpx
from bs4 import BeautifulSoup

from app.detector import DESKTOP_USER_AGENT

logger = logging.getLogger(__name__)

PIN_ID_RE = re.compile(r"/pin/(\d+)")
SIZE_SEGMENT_RE = re.compile(r"/(?:236x|474x|564x|736x|600x315)/")
JUNK_URL_TOKENS = (
    "avatars",
    "75x75",
    "30x30",
    "profile",
    "favicon",
    "sprite",
    "webapp",
)
MIN_IMAGE_DIMENSION = 200
MIN_IMAGE_BYTES = 5120  # 5 KB


@dataclass(frozen=True, slots=True)
class PinterestExtractionResult:
    """Structured result from Pin-ID-locked Pinterest extraction."""

    pin_id: str
    canonical_url: str
    media_type: Literal["image", "video"]
    title: str
    description: str
    uploader: str
    image_url: str | None = None
    image_width: int | None = None
    image_height: int | None = None
    carousel_images: list[str] = field(default_factory=list)
    video_url: str | None = None


def _is_junk_image_url(
    url: str | None,
    width: int | None = None,
    height: int | None = None,
) -> bool:
    """Reject avatars, UI sprites, swatches, and low-dimension thumbnails."""
    if not url or not url.startswith("http"):
        return True
    lower = url.lower()
    if any(token in lower for token in JUNK_URL_TOKENS):
        return True
    if width is not None and width < MIN_IMAGE_DIMENSION:
        return True
    if height is not None and height < MIN_IMAGE_DIMENSION:
        return True
    return False


async def _verify_image_url(
    client: httpx.AsyncClient,
    url: str,
) -> tuple[bool, str]:
    """Verify image URL via HEAD request (200 OK, image/*, >= 5 KB)."""
    if _is_junk_image_url(url):
        return False, ""
    try:
        resp = await client.head(
            url,
            headers={
                "User-Agent": DESKTOP_USER_AGENT,
                "Referer": "https://www.pinterest.com/",
            },
            follow_redirects=True,
        )
        if resp.status_code != 200:
            return False, ""
        content_type = resp.headers.get("content-type", "").lower().split(";")[0].strip()
        if not content_type.startswith("image/"):
            return False, ""
        cl_header = resp.headers.get("content-length")
        if cl_header and cl_header.isdigit() and int(cl_header) < MIN_IMAGE_BYTES:
            return False, ""
        return True, content_type
    except Exception:
        return False, ""


def _find_pin_node(obj: Any, pin_id: str) -> dict[str, Any] | None:
    """Recursively locate the exact JSON object matching pin_id."""
    if isinstance(obj, dict):
        node_id = str(obj.get("id") or obj.get("entityId") or "").strip()
        if node_id == pin_id and (
            "images" in obj or "videos" in obj or "story_pin_data" in obj
        ):
            return obj
        for val in obj.values():
            found = _find_pin_node(val, pin_id)
            if found is not None:
                return found
    elif isinstance(obj, list):
        for item in obj:
            found = _find_pin_node(item, pin_id)
            if found is not None:
                return found
    return None


def _extract_from_pin_node(
    node: dict[str, Any],
    pin_id: str,
    canonical_url: str,
    fallback_title: str,
    fallback_desc: str,
) -> PinterestExtractionResult | None:
    """Extract video or high-res image(s) from a Pin-ID-locked JSON node."""
    title = str(
        node.get("grid_title")
        or node.get("title")
        or node.get("seo_title")
        or fallback_title
        or "Pinterest Pin"
    ).strip()
    description = str(node.get("description") or fallback_desc or "").strip()

    pinner = node.get("pinner") or node.get("native_creator") or {}
    uploader = str(
        pinner.get("full_name") or pinner.get("username") or "Pinterest"
    ).strip()

    # Check Video Pin first
    videos = node.get("videos") or {}
    video_list = videos.get("video_list") if isinstance(videos, dict) else None
    if isinstance(video_list, dict) and video_list:
        for key in ("V_720P", "V_HLSV4", "V_HLSV3_MOBILE"):
            v_entry = video_list.get(key)
            if isinstance(v_entry, dict) and v_entry.get("url"):
                return PinterestExtractionResult(
                    pin_id=pin_id,
                    canonical_url=canonical_url,
                    media_type="video",
                    title=title,
                    description=description,
                    uploader=uploader,
                    video_url=str(v_entry["url"]),
                )

    # Check Story / Idea Pin video blocks
    story_data = node.get("story_pin_data") or {}
    pages = story_data.get("pages") if isinstance(story_data, dict) else None
    carousel_images: list[str] = []
    if isinstance(pages, list):
        for page in pages:
            blocks = page.get("blocks") if isinstance(page, dict) else None
            if not isinstance(blocks, list):
                continue
            for block in blocks:
                if not isinstance(block, dict):
                    continue
                b_video = block.get("video") or {}
                b_vlist = b_video.get("video_list") if isinstance(b_video, dict) else None
                if isinstance(b_vlist, dict) and b_vlist:
                    for key in ("V_720P", "V_HLSV4", "V_HLSV3_MOBILE"):
                        v_entry = b_vlist.get(key)
                        if isinstance(v_entry, dict) and v_entry.get("url"):
                            return PinterestExtractionResult(
                                pin_id=pin_id,
                                canonical_url=canonical_url,
                                media_type="video",
                                title=title,
                                description=description,
                                uploader=uploader,
                                video_url=str(v_entry["url"]),
                            )
                b_img = block.get("image") or {}
                b_imgs = b_img.get("images") if isinstance(b_img, dict) else None
                if isinstance(b_imgs, dict):
                    orig = b_imgs.get("originals") or b_imgs.get("orig") or b_imgs.get("736x")
                    if isinstance(orig, dict):
                        u = orig.get("url")
                        w = orig.get("width")
                        h = orig.get("height")
                        if u and not _is_junk_image_url(u, w, h):
                            carousel_images.append(str(u))

    # Standard Image Pin
    images = node.get("images") or {}
    if isinstance(images, dict):
        for key in ("orig", "736x", "564x"):
            img_obj = images.get(key)
            if isinstance(img_obj, dict) and img_obj.get("url"):
                u = str(img_obj["url"])
                w = img_obj.get("width")
                h = img_obj.get("height")
                if not _is_junk_image_url(u, w, h):
                    return PinterestExtractionResult(
                        pin_id=pin_id,
                        canonical_url=canonical_url,
                        media_type="image",
                        title=title,
                        description=description,
                        uploader=uploader,
                        image_url=u,
                        image_width=int(w) if w else None,
                        image_height=int(h) if h else None,
                        carousel_images=carousel_images or [u],
                    )

    if carousel_images:
        return PinterestExtractionResult(
            pin_id=pin_id,
            canonical_url=canonical_url,
            media_type="image",
            title=title,
            description=description,
            uploader=uploader,
            image_url=carousel_images[0],
            carousel_images=carousel_images,
        )

    return None


def _extract_ld_image_url(ld_obj: Any) -> tuple[str | None, str | None]:
    """Extract (image_url, video_url) from a JSON-LD object."""
    if not isinstance(ld_obj, dict):
        return None, None
    ld_type = ld_obj.get("@type")
    if isinstance(ld_type, list):
        ld_types = set(ld_type)
    else:
        ld_types = {ld_type}

    if not ld_types.intersection({"SocialMediaPosting", "ImageObject", "VideoObject"}):
        return None, None

    if "VideoObject" in ld_types and ld_obj.get("contentUrl"):
        return None, str(ld_obj["contentUrl"])

    img_field = ld_obj.get("image") or ld_obj.get("contentUrl")
    if isinstance(img_field, str):
        return img_field, None
    if isinstance(img_field, list) and img_field:
        first = img_field[0]
        if isinstance(first, str):
            return first, None
        if isinstance(first, dict) and first.get("url"):
            return str(first["url"]), None
    if isinstance(img_field, dict) and img_field.get("url"):
        return str(img_field["url"]), None
    return None, None


async def extract_pinterest_pin(raw_url: str) -> PinterestExtractionResult | None:
    """Resolve and extract a Pinterest image or video pin locked strictly to its Pin ID."""
    headers = {
        "User-Agent": DESKTOP_USER_AGENT,
        "Accept-Language": "en-US,en;q=0.9",
        "Referer": "https://www.pinterest.com/",
    }

    async with httpx.AsyncClient(
        follow_redirects=True,
        timeout=15.0,
        headers=headers,
    ) as client:
        try:
            resp = await client.get(raw_url)
            resp.raise_for_status()
        except Exception as exc:
            logger.warning("Pinterest initial fetch failed for %s: %s", raw_url, exc)
            return None

        resolved_url = str(resp.url)
        pin_match = PIN_ID_RE.search(resolved_url)
        if not pin_match:
            pin_match = PIN_ID_RE.search(raw_url)
        if not pin_match:
            logger.warning("Could not extract numeric Pin ID from %s", resolved_url)
            return None

        pin_id = pin_match.group(1)
        canonical_url = f"https://www.pinterest.com/pin/{pin_id}/"

        # Fetch canonical pin page if we landed on a regional/non-canonical URL
        if f"/pin/{pin_id}/" not in resolved_url or "www.pinterest.com" not in resolved_url:
            try:
                canon_resp = await client.get(canonical_url)
                if canon_resp.status_code == 200:
                    html = canon_resp.text
                else:
                    html = resp.text
            except Exception:
                html = resp.text
        else:
            html = resp.text

        soup = BeautifulSoup(html, "html.parser")
        og_title_tag = soup.find("meta", attrs={"property": "og:title"})
        og_desc_tag = soup.find("meta", attrs={"property": "og:description"})
        fallback_title = (
            str(og_title_tag["content"]).strip()
            if og_title_tag and og_title_tag.get("content")
            else (soup.title.string.strip() if soup.title and soup.title.string else "Pinterest Pin")
        )
        fallback_desc = (
            str(og_desc_tag["content"]).strip()
            if og_desc_tag and og_desc_tag.get("content")
            else ""
        )

        # Priority 1: Embedded Relay / PWS JSON locked to pin_id
        for script in soup.find_all("script"):
            script_id = script.get("id") or ""
            is_relay = script.get("data-relay-response") == "true"
            is_pws = script_id in {"__PWS_INITIAL_PROPS__", "__PWS_DATA__"}
            raw_text = script.string or ""
            if not (is_relay or is_pws or (pin_id in raw_text and "images" in raw_text)):
                continue
            try:
                parsed_json = json.loads(raw_text)
            except Exception:
                continue

            pin_node = _find_pin_node(parsed_json, pin_id)
            if pin_node is not None:
                extracted = _extract_from_pin_node(
                    pin_node,
                    pin_id=pin_id,
                    canonical_url=canonical_url,
                    fallback_title=fallback_title,
                    fallback_desc=fallback_desc,
                )
                if extracted is not None:
                    if extracted.media_type == "video":
                        return extracted
                    if extracted.image_url:
                        ok, _ = await _verify_image_url(client, extracted.image_url)
                        if ok:
                            return extracted

        # Priority 2: JSON-LD (<script type="application/ld+json">)
        for ld_script in soup.find_all("script", attrs={"type": "application/ld+json"}):
            try:
                ld_data = json.loads(ld_script.string or "")
            except Exception:
                continue
            ld_items = ld_data if isinstance(ld_data, list) else [ld_data]
            for ld_item in ld_items:
                img_cand, vid_cand = _extract_ld_image_url(ld_item)
                if vid_cand:
                    return PinterestExtractionResult(
                        pin_id=pin_id,
                        canonical_url=canonical_url,
                        media_type="video",
                        title=fallback_title,
                        description=fallback_desc,
                        uploader="Pinterest",
                        video_url=vid_cand,
                    )
                if img_cand:
                    upgraded = SIZE_SEGMENT_RE.sub("/originals/", img_cand)
                    for cand in (upgraded, img_cand):
                        ok, _ = await _verify_image_url(client, cand)
                        if ok:
                            return PinterestExtractionResult(
                                pin_id=pin_id,
                                canonical_url=canonical_url,
                                media_type="image",
                                title=fallback_title,
                                description=fallback_desc,
                                uploader="Pinterest",
                                image_url=cand,
                            )

        # Priority 3: Open Graph / Twitter Meta Tags
        meta_candidates: list[str] = []
        for attr_key, attr_val in (
            ("property", "og:image"),
            ("name", "twitter:image"),
            ("property", "og:image:secure_url"),
        ):
            tag = soup.find("meta", attrs={attr_key: attr_val})
            if tag and tag.get("content"):
                meta_candidates.append(str(tag["content"]).strip())

        for meta_url in meta_candidates:
            upgraded_orig = SIZE_SEGMENT_RE.sub("/originals/", meta_url)
            upgraded_736 = SIZE_SEGMENT_RE.sub("/736x/", meta_url)
            for cand in dict.fromkeys((upgraded_orig, upgraded_736, meta_url)):
                ok, _ = await _verify_image_url(client, cand)
                if ok:
                    return PinterestExtractionResult(
                        pin_id=pin_id,
                        canonical_url=canonical_url,
                        media_type="image",
                        title=fallback_title,
                        description=fallback_desc,
                        uploader="Pinterest",
                        image_url=cand,
                    )

    return None


def extract_pinterest_pin_sync(raw_url: str) -> PinterestExtractionResult | None:
    """Synchronous wrapper for extract_pinterest_pin (safe inside asyncio.to_thread)."""
    return asyncio.run(extract_pinterest_pin(raw_url))
