"""Smart platform auto-detector and short-URL canonical resolver."""

from __future__ import annotations

import ipaddress
import re
from urllib.parse import urlparse

import httpx

DESKTOP_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)

SHORT_LINK_HOSTS = frozenset(
    {
        "pin.it",
        "fb.watch",
        "youtu.be",
        "vm.tiktok.com",
        "vt.tiktok.com",
        "t.co",
        "instagr.am",
        "redd.it",
    }
)


class UnsupportedURLError(ValueError):
    """Raised when the provided URL is empty, malformed, or unsafe."""


def is_safe_public_url(url: str) -> bool:
    """Reject loopback, link-local, or private IP targets to prevent SSRF."""
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    if not host or host in {"localhost", "127.0.0.1", "::1", "0.0.0.0"}:
        return False
    try:
        ip = ipaddress.ip_address(host)
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
            return False
    except ValueError:
        pass
    return True


def normalize_url(raw_url: str) -> str:
    """Normalize and validate an incoming media URL."""
    url = (raw_url or "").strip()
    if not url:
        raise UnsupportedURLError("Please paste a valid media link.")

    if not re.match(r"^https?://", url, flags=re.IGNORECASE):
        url = f"https://{url}"

    parsed = urlparse(url)
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
        raise UnsupportedURLError(
            "Unsupported URL. Please paste a valid public link from YouTube, "
            "Instagram, Facebook, Pinterest, X, or TikTok."
        )

    if "." not in (parsed.hostname or "") or not is_safe_public_url(url):
        raise UnsupportedURLError(
            "Unsupported URL. Please paste a valid public link."
        )

    return url


async def resolve_short_url(url: str) -> str:
    """Expand shortened URLs (pin.it, fb.watch, youtu.be, vm.tiktok.com, etc.)."""
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower().removeprefix("www.")
    if host not in SHORT_LINK_HOSTS:
        return url

    headers = {"User-Agent": DESKTOP_USER_AGENT}
    try:
        async with httpx.AsyncClient(
            follow_redirects=True,
            timeout=8.0,
            headers=headers,
        ) as client:
            resp = await client.head(url)
            if resp.status_code in {403, 405, 501}:
                async with client.stream("GET", url) as get_resp:
                    final_url = str(get_resp.url)
            else:
                final_url = str(resp.url)
            if final_url and is_safe_public_url(final_url):
                return final_url
    except Exception:
        pass

    return url


def classify_url(url: str) -> dict[str, str]:
    """Classify a canonical URL into platform, sub-type label, icon, and short code."""
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower().removeprefix("www.").removeprefix("m.")
    path = (parsed.path or "").lower()

    if host in {"youtube.com", "music.youtube.com", "youtu.be"}:
        if "/shorts/" in path:
            return {
                "platform": "shorts",
                "short_code": "YT",
                "label": "YouTube Shorts",
                "icon": "shorts",
                "resolved_url": url,
            }
        return {
            "platform": "youtube",
            "short_code": "YT",
            "label": "YouTube Video",
            "icon": "youtube",
            "resolved_url": url,
        }

    if host in {"instagram.com", "instagr.am"}:
        if "/reel/" in path or "/reels/" in path:
            label = "Instagram Reel"
        elif "/p/" in path:
            label = "Instagram Post"
        else:
            label = "Instagram Media"
        return {
            "platform": "instagram",
            "short_code": "IG",
            "label": label,
            "icon": "instagram",
            "resolved_url": url,
        }

    if host in {"facebook.com", "fb.watch", "fb.com"} or host.endswith(".facebook.com"):
        label = "Facebook Reel" if "/reel/" in path else "Facebook Video"
        return {
            "platform": "facebook",
            "short_code": "FB",
            "label": label,
            "icon": "facebook",
            "resolved_url": url,
        }

    if host == "pin.it" or "pinterest." in host:
        return {
            "platform": "pinterest",
            "short_code": "PIN",
            "label": "Pinterest Pin",
            "icon": "pinterest",
            "resolved_url": url,
        }

    if host == "tiktok.com" or host.endswith(".tiktok.com"):
        return {
            "platform": "tiktok",
            "short_code": "TT",
            "label": "TikTok Video",
            "icon": "tiktok",
            "resolved_url": url,
        }

    if host in {"x.com", "twitter.com", "t.co", "mobile.twitter.com"}:
        return {
            "platform": "twitter",
            "short_code": "X",
            "label": "X (Twitter) Media",
            "icon": "twitter",
            "resolved_url": url,
        }

    if host in {"reddit.com", "v.redd.it", "redd.it"} or host.endswith(".reddit.com"):
        return {
            "platform": "reddit",
            "short_code": "RD",
            "label": "Reddit Video",
            "icon": "reddit",
            "resolved_url": url,
        }

    if host == "vimeo.com" or host.endswith(".vimeo.com"):
        return {
            "platform": "vimeo",
            "short_code": "VM",
            "label": "Vimeo Video",
            "icon": "vimeo",
            "resolved_url": url,
        }

    if host == "soundcloud.com" or host.endswith(".soundcloud.com"):
        return {
            "platform": "soundcloud",
            "short_code": "SC",
            "label": "SoundCloud Audio",
            "icon": "soundcloud",
        } | {"resolved_url": url}

    return {
        "platform": "generic",
        "short_code": "WEB",
        "label": "Web Media",
        "icon": "generic",
        "resolved_url": url,
    }


async def detect_url(raw_url: str) -> dict[str, str]:
    """Normalize, resolve short redirects, and classify any supported URL."""
    normalized = normalize_url(raw_url)
    resolved = await resolve_short_url(normalized)
    return classify_url(resolved)
