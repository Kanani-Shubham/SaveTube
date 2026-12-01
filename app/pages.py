"""SEO, AEO, GEO, JSON-LD schema, and page context definitions for FeatchBox."""

from __future__ import annotations

import json
from typing import Any

from app.config import APP_DOMAIN, APP_NAME, APP_TAGLINE, CONTACT_EMAIL

PUBLIC_SITEMAP_PATHS: list[tuple[str, str, str]] = [
    ("/", "1.0", "daily"),
    ("/tools", "0.95", "weekly"),
    ("/hi/", "0.9", "daily"),
    ("/hi/youtube-mp3-converter", "0.85", "weekly"),
    ("/hi/instagram-video-downloader", "0.85", "weekly"),
    ("/hi/instagram-reels-audio-downloader", "0.85", "weekly"),
    ("/youtube-mp3-converter", "0.9", "weekly"),
    ("/youtube-mp4-downloader", "0.9", "weekly"),
    ("/instagram-video-downloader", "0.9", "weekly"),
    ("/instagram-reels-audio-downloader", "0.85", "weekly"),
    ("/pinterest-video-downloader", "0.85", "weekly"),
    ("/facebook-video-downloader", "0.85", "weekly"),
    ("/tiktok-video-downloader", "0.85", "weekly"),
    ("/x-video-downloader", "0.85", "weekly"),
    ("/youtube-shorts-downloader", "0.85", "weekly"),
    ("/youtube-tag-extractor", "0.9", "weekly"),
    ("/youtube-transcript-downloader", "0.9", "weekly"),
    ("/youtube-playlist-length-calculator", "0.9", "weekly"),
    ("/youtube-thumbnail-downloader", "0.85", "weekly"),
    ("/youtube-mp3-cutter", "0.85", "weekly"),
    ("/about", "0.5", "monthly"),
    ("/contact", "0.4", "monthly"),
    ("/privacy-policy", "0.3", "monthly"),
    ("/terms-of-service", "0.3", "monthly"),
    ("/copyright-policy", "0.3", "monthly"),
]


def _breadcrumb_schema(crumbs: list[dict[str, str]]) -> str:
    return json.dumps(
        {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {
                    "@type": "ListItem",
                    "position": idx,
                    "name": c["name"],
                    "item": f"{APP_DOMAIN}{c['url']}",
                }
                for idx, c in enumerate(crumbs, start=1)
            ],
        },
        ensure_ascii=False,
    )


def _faq_schema(faqs: list[dict[str, str]]) -> str:
    return json.dumps(
        {
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {
                    "@type": "Question",
                    "name": item["q"],
                    "acceptedAnswer": {"@type": "Answer", "text": item["a"]},
                }
                for item in faqs
            ],
        },
        ensure_ascii=False,
    )


def _homepage_schemas(faqs: list[dict[str, str]], steps: list[str]) -> list[str]:
    website = json.dumps(
        {
            "@context": "https://schema.org",
            "@type": "WebSite",
            "name": APP_NAME,
            "alternateName": [f"{APP_NAME} Video Downloader", f"{APP_NAME} YT MP3"],
            "url": APP_DOMAIN,
            "description": APP_TAGLINE,
        },
        ensure_ascii=False,
    )
    webapp = json.dumps(
        {
            "@context": "https://schema.org",
            "@type": "WebApplication",
            "name": APP_NAME,
            "url": APP_DOMAIN,
            "applicationCategory": "MultimediaApplication",
            "operatingSystem": "Any",
            "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
            "featureList": [
                "YouTube Video Downloader (1080p, 720p, 480p, 360p MP4)",
                "YouTube Audio Converter (MP3, M4A, WAV)",
                "Instagram Reels & Photo Downloader",
                "Pinterest Video & HD Image Pin Downloader",
                "Facebook Video & Reels Downloader",
                "YouTube Tag Extractor, Transcript Downloader & Playlist Calculator",
            ],
        },
        ensure_ascii=False,
    )
    howto = json.dumps(
        {
            "@context": "https://schema.org",
            "@type": "HowTo",
            "name": f"How to Download Videos and Audio with {APP_NAME}",
            "step": [
                {"@type": "HowToStep", "position": i, "text": step}
                for i, step in enumerate(steps, start=1)
            ],
        },
        ensure_ascii=False,
    )
    return [website, webapp, _faq_schema(faqs), howto]


def _build_platform_faqs(platform_name: str, is_audio: bool = False) -> list[dict[str, str]]:
    """Generate 8 high-intent, 40-60 word direct-answer FAQs tailored to each platform."""
    media_noun = "audio tracks" if is_audio else "videos and audio"
    return [
        {
            "q": f"Is {APP_NAME} free for {platform_name} and does it require login?",
            "a": f"Yes, {APP_NAME} is 100% free to use for {platform_name} downloads with no account sign-up, no subscription, and no popup redirects. Simply paste any public {platform_name} link to preview metadata and save directly to your device.",
        },
        {
            "q": f"How do I download {platform_name} {media_noun} on Android and iPhone (iOS)?",
            "a": f"Open {platform_name}, tap Share and Copy Link, then paste the URL into {APP_NAME}. On Android Chrome, files save straight to your Downloads folder. On iPhone Safari, tap Download and find your saved file inside the Files app under Downloads.",
        },
        {
            "q": f"Where are downloaded {platform_name} MP3 and MP4 files saved?",
            "a": f"Every file downloaded through {APP_NAME} streams directly into your browser's default Downloads folder—inside the Files app on iPhone/iPad, the Downloads app on Android, or C:\\Users\\<You>\\Downloads and ~/Downloads on Windows and Mac.",
        },
        {
            "q": f"What video resolutions and MP3 bitrates are supported for {platform_name}?",
            "a": f"{APP_NAME} supports MP4 video downloads up to 1080p Full HD (and 4K when provided by {platform_name}), alongside MP3 audio at 320 kbps, 192 kbps, and 128 kbps, plus Apple-friendly M4A and uncompressed WAV.",
        },
        {
            "q": f"Can I download from private {platform_name} accounts or age-restricted links?",
            "a": f"No. {APP_NAME} only processes publicly accessible {platform_name} URLs and respects platform privacy boundaries. Private posts, followers-only content, and login-gated or age-restricted media cannot be fetched without authorization.",
        },
        {
            "q": f"Does {APP_NAME} store my downloaded {platform_name} files or history on its server?",
            "a": f"No. {APP_NAME} extracts and converts media inside an isolated temporary OS directory and deletes temporary files immediately after your browser download finishes. Your My Downloads history stays strictly in your own browser's localStorage.",
        },
        {
            "q": f"Why did a {platform_name} link fail or show as unavailable?",
            "a": f"A {platform_name} link can fail if the post was deleted, switched to private, geo-restricted in the server's region, or is an active livestream. Verify that the link opens in an incognito browser tab and try pasting the clean URL again.",
        },
        {
            "q": f"Is it legal to download {platform_name} videos or audio for personal use?",
            "a": f"Downloading is intended only for content you own, have creator permission to save, or that carries an open license (such as the YouTube Audio Library for royalty-free music). Always respect copyright laws and platform terms of service.",
        },
    ]


def _default_mobile_steps(platform_label: str) -> list[str]:
    return [
        f"Open the {platform_label} app or mobile site, tap Share, and choose Copy Link.",
        f"Paste the copied link into {APP_NAME}—messy captions and hashtags are cleaned automatically.",
        "Pick MP4, MP3, M4A, or WAV and tap Download (check Files → Downloads on iPhone or Downloads on Android).",
    ]


def _default_desktop_steps(platform_label: str) -> list[str]:
    return [
        f"Copy the public {platform_label} URL from your browser address bar.",
        f"Paste it into {APP_NAME} (Ctrl+V / Cmd+V) to auto-fetch quality options immediately.",
        "Select your preferred resolution or bitrate and save straight to your PC or Mac Downloads folder.",
    ]


HOME_FAQS = _build_platform_faqs("YouTube and social media")

HOME_STEPS = [
    "Copy a public video, audio, or image link from YouTube, Instagram, Facebook, Pinterest, TikTok, or X.",
    "Paste the link into the FeatchBox input bar and click Fetch to preview metadata and available qualities.",
    "Choose Audio (MP3, M4A, or WAV) or Video (MP4), select your preferred quality, and optionally set trim timestamps.",
    "Click Download to watch live conversion progress and save the file directly to your device.",
]

DOWNLOADER_PAGES: dict[str, dict[str, Any]] = {
    "/": {
        "page_title": f"{APP_NAME} — All In One Video Downloader & YT MP3 Download Tool",
        "meta_description": f"{APP_NAME} is a clean, no-popup all-in-one video downloader and YT MP3 download tool. Save 1080p MP4, 320kbps MP3, M4A, WAV, Instagram Reels, TikTok, and Pinterest Pins directly.",
        "canonical_path": "/",
        "html_lang": "en",
        "hreflang_links": [
            {"lang": "en", "url": f"{APP_DOMAIN}/"},
            {"lang": "hi", "url": f"{APP_DOMAIN}/hi/"},
            {"lang": "x-default", "url": f"{APP_DOMAIN}/"},
        ],
        "h1_title": f"{APP_NAME} — All In One Video Downloader",
        "subtitle": "Fast YT MP3 download, 1080p MP4 videos, Instagram Reels, TikTok & Pinterest Pins with zero popups.",
        "default_format": "mp3",
        "comparison_mode": "video",
        "auto_expand_trim": False,
        "seo_heading": f"Why {APP_NAME} Is a Clean All-In-One Video Downloader & YT MP3 Tool",
        "seo_direct_answer": f"{APP_NAME} is a fast, ad-free all-in-one video downloader and YT MP3 download utility powered by yt-dlp and FFmpeg. Paste any public link from YouTube, Instagram, Facebook, Pinterest, TikTok, or X to preview metadata, select 1080p MP4 or 320kbps MP3/M4A/WAV, and save directly to your device.",
        "mobile_steps": _default_mobile_steps("YouTube or social media"),
        "desktop_steps": _default_desktop_steps("YouTube or social media"),
        "howto_steps": HOME_STEPS,
        "faqs": HOME_FAQS,
        "breadcrumbs": None,
        "extra_schemas": lambda: _homepage_schemas(HOME_FAQS, HOME_STEPS),
    },
    "/hi/": {
        "page_title": f"{APP_NAME} हिंदी — YouTube से वीडियो और MP3 डाउनलोड करें",
        "meta_description": "बिना किसी पॉपअप के YouTube वीडियो, Shorts, Instagram Reels Audio MP3 और Pinterest पिन सीधे अपने मोबाइल या कंप्यूटर में डाउनलोड करें।",
        "canonical_path": "/hi/",
        "html_lang": "hi",
        "eyebrow": "क्लीन, नो-पॉपअप इंटरफ़ेस",
        "hreflang_links": [
            {"lang": "en", "url": f"{APP_DOMAIN}/"},
            {"lang": "hi", "url": f"{APP_DOMAIN}/hi/"},
            {"lang": "x-default", "url": f"{APP_DOMAIN}/"},
        ],
        "h1_title": "YouTube से वीडियो और MP3 डाउनलोड करें",
        "subtitle": "YouTube, Shorts, Instagram Reels Audio और Facebook वीडियो 1080p MP4 या 320kbps MP3 में सेव करें।",
        "input_placeholder": "यहाँ YouTube, Instagram Reels, Facebook या Pinterest लिंक पेस्ट करें...",
        "default_format": "mp3",
        "comparison_mode": "video",
        "auto_expand_trim": False,
        "seo_heading": "FeatchBox हिंदी में कैसे उपयोग करें?",
        "seo_direct_answer": "FeatchBox एक सुरक्षित और तेज़ ऑनलाइन टूल है जो बिना किसी विज्ञापन या पॉपअप के YouTube वीडियो, Shorts और Instagram Reels Audio को MP3, M4A, WAV या HD MP4 में बदलकर सीधे आपके डिवाइस के Downloads फ़ोल्डर में सेव करता है।",
        "mobile_steps": [
            "YouTube, Instagram या Facebook ऐप में Share पर टैप करके Copy Link चुनें।",
            "FeatchBox के बॉक्स में लिंक पेस्ट करें—कैप्शन और हैशटैग अपने-आप हट जाएँगे।",
            "MP4, MP3, M4A या WAV चुनें और सीधे अपने फ़ोन के Downloads फ़ोल्डर में सेव करें।",
        ],
        "desktop_steps": [
            "ब्राउज़र के एड्रेस बार से पब्लिक वीडियो लिंक कॉपी करें।",
            "FeatchBox में पेस्ट करें (Ctrl+V) और अपनी पसंदीदा क्वालिटी चुनें।",
            "Download बटन दबाएँ—फ़ाइल सीधे आपके कंप्यूटर के Downloads फ़ोल्डर में सेव होगी।",
        ],
        "howto_heading": "डाउनलोड करने के 4 आसान स्टेप्स",
        "howto_steps": [
            "YouTube, Shorts, Instagram Reels या Pinterest से वीडियो लिंक कॉपी करें।",
            "ऊपर दिए गए बॉक्स में लिंक पेस्ट करें और डाउनलोड बटन दबाएँ।",
            "अपनी पसंद का फ़ॉर्मेट (MP3, M4A, WAV या 1080p MP4) चुनें।",
            "कन्वर्ज़न पूरा होते ही फ़ाइल सीधे आपके डिवाइस में सेव हो जाएगी।",
        ],
        "faqs": [
            {
                "q": "क्या FeatchBox से Instagram Reels Audio MP3 डाउनलोड कर सकते हैं?",
                "a": "हाँ, आप किसी भी पब्लिक Instagram Reel का लिंक पेस्ट करके उसका ऑडियो सीधे MP3 (128kbps, 192kbps, या 320kbps) फ़ॉर्मेट में डाउनलोड कर सकते हैं।",
            },
            {
                "q": "क्या FeatchBox उपयोग करने के लिए मुफ़्त है?",
                "a": "हाँ, FeatchBox पूरी तरह मुफ़्त है और इसमें कोई साइन-अप, ऐप इंस्टॉल या पॉपअप विज्ञापन नहीं है।",
            },
        ],
        "breadcrumbs": [{"name": "Home", "url": "/"}, {"name": "हिंदी", "url": "/hi/"}],
    },
    "/hi/youtube-mp3-converter": {
        "page_title": f"YouTube से MP3 डाउनलोडर (320kbps / M4A / WAV) — {APP_NAME} हिंदी",
        "meta_description": "बिना किसी पॉपअप के YouTube वीडियो और Shorts को 320kbps MP3, M4A या WAV ऑडियो में बदलें और सीधे फ़ोन में सेव करें।",
        "canonical_path": "/hi/youtube-mp3-converter",
        "html_lang": "hi",
        "active_platform": "youtube",
        "eyebrow": "तेज़ और मुफ़्त MP3 कन्वर्टर",
        "hreflang_links": [
            {"lang": "en", "url": f"{APP_DOMAIN}/youtube-mp3-converter"},
            {"lang": "hi", "url": f"{APP_DOMAIN}/hi/youtube-mp3-converter"},
            {"lang": "x-default", "url": f"{APP_DOMAIN}/youtube-mp3-converter"},
        ],
        "h1_title": "YouTube से MP3 डाउनलोडर",
        "subtitle": "किसी भी पब्लिक YouTube वीडियो या Short से 320kbps MP3, M4A या WAV ऑडियो निकालें।",
        "input_placeholder": "यहाँ YouTube लिंक पेस्ट करें...",
        "default_format": "mp3",
        "comparison_mode": "audio",
        "auto_expand_trim": False,
        "seo_heading": "YouTube से MP3 ऑडियो कैसे सेव करें?",
        "seo_direct_answer": "FeatchBox किसी भी पब्लिक YouTube वीडियो से सबसे साफ़ ऑडियो ट्रैक निकालकर उसे 320kbps MP3, 192kbps MP3, M4A या WAV में बदलता है और सीधे आपके मोबाइल या पीसी के Downloads फ़ोल्डर में सेव करता है।",
        "mobile_steps": _default_mobile_steps("YouTube"),
        "desktop_steps": _default_desktop_steps("YouTube"),
        "faqs": _build_platform_faqs("YouTube", is_audio=True),
        "breadcrumbs": [{"name": "हिंदी", "url": "/hi/"}, {"name": "YouTube से MP3", "url": "/hi/youtube-mp3-converter"}],
    },
    "/hi/instagram-video-downloader": {
        "page_title": f"Instagram Reels वीडियो डाउनलोडर (HD MP4) — {APP_NAME} हिंदी",
        "meta_description": "पब्लिक Instagram Reels, वीडियो और फ़ोटो पोस्ट बिना किसी लॉगिन या पॉपअप के सीधे HD MP4 में डाउनलोड करें।",
        "canonical_path": "/hi/instagram-video-downloader",
        "html_lang": "hi",
        "active_platform": "instagram",
        "eyebrow": "बिना लॉगिन के Reels सेव करें",
        "hreflang_links": [
            {"lang": "en", "url": f"{APP_DOMAIN}/instagram-video-downloader"},
            {"lang": "hi", "url": f"{APP_DOMAIN}/hi/instagram-video-downloader"},
            {"lang": "x-default", "url": f"{APP_DOMAIN}/instagram-video-downloader"},
        ],
        "h1_title": "Instagram Reels वीडियो डाउनलोडर",
        "subtitle": "पब्लिक Instagram Reels, वीडियो और HD फ़ोटो सीधे अपने डिवाइस में डाउनलोड करें।",
        "input_placeholder": "यहाँ Instagram Reel या Post लिंक पेस्ट करें...",
        "default_format": "mp4",
        "comparison_mode": "video",
        "auto_expand_trim": False,
        "seo_heading": "Instagram Reels वीडियो कैसे डाउनलोड करें?",
        "seo_direct_answer": "Instagram ऐप से किसी भी पब्लिक Reel का लिंक कॉपी करें और FeatchBox में पेस्ट करें। कुछ ही सेकंड में आप उसे HD MP4 वीडियो या MP3 ऑडियो के रूप में अपने फ़ोन में सेव कर सकते हैं।",
        "mobile_steps": _default_mobile_steps("Instagram"),
        "desktop_steps": _default_desktop_steps("Instagram"),
        "faqs": _build_platform_faqs("Instagram"),
        "breadcrumbs": [{"name": "हिंदी", "url": "/hi/"}, {"name": "Instagram वीडियो", "url": "/hi/instagram-video-downloader"}],
    },
    "/hi/instagram-reels-audio-downloader": {
        "page_title": f"Instagram Reels Audio MP3 डाउनलोडर — {APP_NAME} हिंदी",
        "meta_description": "किसी भी पब्लिक Instagram Reel का ट्रेंडिंग ऑडियो सीधे 320kbps MP3 फ़ॉर्मेट में डाउनलोड करें।",
        "canonical_path": "/hi/instagram-reels-audio-downloader",
        "html_lang": "hi",
        "active_platform": "instagram",
        "eyebrow": "Reels ऑडियो MP3 टूल",
        "hreflang_links": [
            {"lang": "en", "url": f"{APP_DOMAIN}/instagram-reels-audio-downloader"},
            {"lang": "hi", "url": f"{APP_DOMAIN}/hi/instagram-reels-audio-downloader"},
            {"lang": "x-default", "url": f"{APP_DOMAIN}/instagram-reels-audio-downloader"},
        ],
        "h1_title": "Instagram Reels Audio MP3 डाउनलोडर",
        "subtitle": "पब्लिक Instagram Reels का साउंडट्रैक सीधे MP3, M4A या WAV में सेव करें।",
        "input_placeholder": "यहाँ Instagram Reel लिंक पेस्ट करें...",
        "default_format": "mp3",
        "comparison_mode": "audio",
        "auto_expand_trim": False,
        "seo_heading": "Instagram Reels से MP3 ऑडियो कैसे निकालें?",
        "seo_direct_answer": "FeatchBox किसी भी पब्लिक Instagram Reel लिंक से उसका ऑडियो अलग करके 320kbps या 192kbps MP3 फ़ाइल में बदल देता है। इसके लिए किसी ऐप इंस्टॉल या लॉगिन की ज़रूरत नहीं है।",
        "mobile_steps": _default_mobile_steps("Instagram Reels"),
        "desktop_steps": _default_desktop_steps("Instagram Reels"),
        "faqs": _build_platform_faqs("Instagram Reels", is_audio=True),
        "breadcrumbs": [{"name": "हिंदी", "url": "/hi/"}, {"name": "Reels Audio MP3", "url": "/hi/instagram-reels-audio-downloader"}],
    },
    "/youtube-mp3-converter": {
        "page_title": f"YouTube to MP3 Converter (320kbps / M4A / WAV) — {APP_NAME}",
        "meta_description": "Convert YouTube videos and Shorts to crisp 320kbps MP3, M4A, or lossless WAV audio with chapter trimming and zero popups.",
        "canonical_path": "/youtube-mp3-converter",
        "active_platform": "youtube",
        "hreflang_links": [
            {"lang": "en", "url": f"{APP_DOMAIN}/youtube-mp3-converter"},
            {"lang": "hi", "url": f"{APP_DOMAIN}/hi/youtube-mp3-converter"},
            {"lang": "x-default", "url": f"{APP_DOMAIN}/youtube-mp3-converter"},
        ],
        "h1_title": "YouTube to MP3 Converter",
        "subtitle": "Extract 320kbps MP3, Apple-ready M4A, or uncompressed WAV audio from any public YouTube link.",
        "input_placeholder": "e.g. https://www.youtube.com/watch?v=...",
        "default_format": "mp3",
        "comparison_mode": "audio",
        "auto_expand_trim": False,
        "seo_heading": "Why Convert YouTube to MP3 with FeatchBox?",
        "seo_direct_answer": "FeatchBox extracts the highest-bitrate audio stream from YouTube and encodes it with FFmpeg into 320kbps MP3, 192kbps MP3, M4A, or lossless WAV. You can also trim exact timestamps or tap video chapters before downloading.",
        "mobile_steps": _default_mobile_steps("YouTube"),
        "desktop_steps": _default_desktop_steps("YouTube"),
        "howto_steps": HOME_STEPS,
        "faqs": _build_platform_faqs("YouTube", is_audio=True),
        "breadcrumbs": [{"name": "Home", "url": "/"}, {"name": "YouTube to MP3", "url": "/youtube-mp3-converter"}],
    },
    "/youtube-mp4-downloader": {
        "page_title": f"YouTube MP4 Downloader (1080p Full HD & 720p) — {APP_NAME}",
        "meta_description": "Download YouTube videos in 1080p Full HD, 720p HD, 480p, or 360p MP4 with merged audio cleanly and directly.",
        "canonical_path": "/youtube-mp4-downloader",
        "active_platform": "youtube",
        "h1_title": "YouTube MP4 Downloader 1080p",
        "subtitle": "Save crisp 1080p Full HD and 720p MP4 videos with automatically merged audio streams.",
        "input_placeholder": "e.g. https://www.youtube.com/watch?v=...",
        "default_format": "mp4",
        "comparison_mode": "video",
        "auto_expand_trim": False,
        "seo_heading": "How FeatchBox Merges 1080p MP4 Video and Audio",
        "seo_direct_answer": "High-definition YouTube streams above 720p separate video and audio tracks. FeatchBox downloads both best-quality streams and merges them into a single, universally playable MP4 container using FFmpeg.",
        "mobile_steps": _default_mobile_steps("YouTube"),
        "desktop_steps": _default_desktop_steps("YouTube"),
        "howto_steps": HOME_STEPS,
        "faqs": _build_platform_faqs("YouTube"),
        "breadcrumbs": [{"name": "Home", "url": "/"}, {"name": "YouTube MP4 1080p", "url": "/youtube-mp4-downloader"}],
    },
    "/instagram-video-downloader": {
        "page_title": f"Instagram Video & Reels Downloader — {APP_NAME}",
        "meta_description": "Download public Instagram Reels, videos, and photo posts in HD directly to your device with zero popups.",
        "canonical_path": "/instagram-video-downloader",
        "active_platform": "instagram",
        "hreflang_links": [
            {"lang": "en", "url": f"{APP_DOMAIN}/instagram-video-downloader"},
            {"lang": "hi", "url": f"{APP_DOMAIN}/hi/instagram-video-downloader"},
            {"lang": "x-default", "url": f"{APP_DOMAIN}/instagram-video-downloader"},
        ],
        "h1_title": "Instagram Video & Reels Downloader",
        "subtitle": "Save public Instagram Reels, videos, and high-resolution photo posts in seconds.",
        "input_placeholder": "e.g. https://www.instagram.com/reel/...",
        "default_format": "mp4",
        "comparison_mode": "video",
        "auto_expand_trim": False,
        "seo_heading": "Download Public Instagram Reels and Photos",
        "seo_direct_answer": "Paste any public Instagram Reel or photo post URL into FeatchBox. Our hybrid extractor fetches MP4 video streams via yt-dlp or falls back to Open Graph metadata for static photo posts.",
        "mobile_steps": _default_mobile_steps("Instagram"),
        "desktop_steps": _default_desktop_steps("Instagram"),
        "howto_steps": HOME_STEPS,
        "faqs": _build_platform_faqs("Instagram"),
        "breadcrumbs": [{"name": "Home", "url": "/"}, {"name": "Instagram Downloader", "url": "/instagram-video-downloader"}],
    },
    "/instagram-reels-audio-downloader": {
        "page_title": f"Instagram Reels Audio Download MP3 — {APP_NAME}",
        "meta_description": "Extract trending Instagram Reels audio directly into MP3, M4A, or WAV format cleanly on any device.",
        "canonical_path": "/instagram-reels-audio-downloader",
        "active_platform": "instagram",
        "hreflang_links": [
            {"lang": "en", "url": f"{APP_DOMAIN}/instagram-reels-audio-downloader"},
            {"lang": "hi", "url": f"{APP_DOMAIN}/hi/instagram-reels-audio-downloader"},
            {"lang": "x-default", "url": f"{APP_DOMAIN}/instagram-reels-audio-downloader"},
        ],
        "h1_title": "Instagram Reels Audio Downloader (MP3)",
        "subtitle": "Turn any public Instagram Reel into a clean 320kbps or 192kbps MP3 audio file.",
        "input_placeholder": "e.g. https://www.instagram.com/reel/...",
        "default_format": "mp3",
        "comparison_mode": "audio",
        "auto_expand_trim": False,
        "seo_heading": "How to Extract MP3 Audio from Instagram Reels",
        "seo_direct_answer": "FeatchBox isolates the audio track from any public Instagram Reel URL and converts it via FFmpeg into MP3, M4A, or WAV. No account login or third-party app installation is required.",
        "mobile_steps": _default_mobile_steps("Instagram Reels"),
        "desktop_steps": _default_desktop_steps("Instagram Reels"),
        "howto_steps": HOME_STEPS,
        "faqs": _build_platform_faqs("Instagram Reels", is_audio=True),
        "breadcrumbs": [{"name": "Home", "url": "/"}, {"name": "Instagram Reels Audio", "url": "/instagram-reels-audio-downloader"}],
    },
    "/pinterest-video-downloader": {
        "page_title": f"Pinterest Video & HD Image Pin Downloader — {APP_NAME}",
        "meta_description": "Expand pin.it short links and download Pinterest video pins (MP4) or original high-resolution image pins directly.",
        "canonical_path": "/pinterest-video-downloader",
        "active_platform": "pinterest",
        "h1_title": "Pinterest Video & Image Pin Downloader",
        "subtitle": "Supports pin.it short links, Idea Pins, MP4 video pins, and original HD image pins.",
        "input_placeholder": "e.g. https://pin.it/... or pinterest.com/pin/...",
        "default_format": "mp4",
        "comparison_mode": "video",
        "auto_expand_trim": False,
        "seo_heading": "How FeatchBox Extracts Pinterest Videos and Original Images",
        "seo_direct_answer": "FeatchBox automatically expands pin.it short URLs, extracts MP4 video pins via yt-dlp (remuxing HLS streams when needed), and falls back to original i.pinimg.com/originals/ image extraction for static pins.",
        "mobile_steps": _default_mobile_steps("Pinterest"),
        "desktop_steps": _default_desktop_steps("Pinterest"),
        "howto_steps": HOME_STEPS,
        "faqs": _build_platform_faqs("Pinterest"),
        "breadcrumbs": [{"name": "Home", "url": "/"}, {"name": "Pinterest Downloader", "url": "/pinterest-video-downloader"}],
    },
    "/facebook-video-downloader": {
        "page_title": f"Facebook Video & Reels Downloader (HD MP4) — {APP_NAME}",
        "meta_description": "Download public Facebook Watch videos, Reels, and fb.watch links in HD MP4 or MP3 audio format.",
        "canonical_path": "/facebook-video-downloader",
        "active_platform": "facebook",
        "h1_title": "Facebook Video & Reels Downloader",
        "subtitle": "Save public Facebook Watch videos, Reels, and fb.watch links in HD MP4 or MP3.",
        "input_placeholder": "e.g. https://www.facebook.com/watch/?v=...",
        "default_format": "mp4",
        "comparison_mode": "video",
        "auto_expand_trim": False,
        "seo_heading": "Download Public Facebook Videos and Reels",
        "seo_direct_answer": "FeatchBox resolves fb.watch short links and downloads public Facebook Watch videos and Reels in HD or SD MP4, or converts them directly to MP3 audio.",
        "mobile_steps": _default_mobile_steps("Facebook"),
        "desktop_steps": _default_desktop_steps("Facebook"),
        "howto_steps": HOME_STEPS,
        "faqs": _build_platform_faqs("Facebook"),
        "breadcrumbs": [{"name": "Home", "url": "/"}, {"name": "Facebook Downloader", "url": "/facebook-video-downloader"}],
    },
    "/tiktok-video-downloader": {
        "page_title": f"TikTok Video Downloader – HD MP4 & MP3 Audio | {APP_NAME}",
        "meta_description": "Download public TikTok videos in HD MP4 or extract MP3 audio using FeatchBox. Supports tiktok.com and vm.tiktok.com links in a clean, no-popup interface.",
        "canonical_path": "/tiktok-video-downloader",
        "active_platform": "tiktok",
        "h1_title": "TikTok Video & Audio Downloader",
        "subtitle": "Save public tiktok.com and vm.tiktok.com videos in HD MP4 or extract crisp MP3 audio.",
        "input_placeholder": "e.g. https://www.tiktok.com/@user/video/...",
        "default_format": "mp4",
        "comparison_mode": "video",
        "auto_expand_trim": False,
        "seo_heading": "How to Download TikTok Videos and Audio",
        "seo_direct_answer": "FeatchBox expands vm.tiktok.com short links and downloads public TikTok videos into universally playable HD MP4 files or extracts trending audio into 320kbps MP3, M4A, or WAV directly to your device's Downloads folder with zero popups.",
        "mobile_steps": _default_mobile_steps("TikTok"),
        "desktop_steps": _default_desktop_steps("TikTok"),
        "howto_steps": [
            "Copy any public tiktok.com or vm.tiktok.com video link.",
            "Paste the link into FeatchBox and click Fetch to preview available qualities.",
            "Select Video (MP4) or Audio (MP3/M4A/WAV) and click Download to save to your device.",
        ],
        "faqs": _build_platform_faqs("TikTok"),
        "breadcrumbs": [{"name": "Home", "url": "/"}, {"name": "TikTok Downloader", "url": "/tiktok-video-downloader"}],
    },
    "/x-video-downloader": {
        "page_title": f"X (Twitter) Video Downloader – Save MP4 & GIFs | {APP_NAME}",
        "meta_description": "Save public X (Twitter) videos in HD MP4 or convert clips to MP3 audio with FeatchBox. Works with x.com, twitter.com, and t.co links on mobile and desktop.",
        "canonical_path": "/x-video-downloader",
        "active_platform": "twitter",
        "h1_title": "X (Twitter) Video Downloader",
        "subtitle": "Save public x.com, twitter.com, and t.co video clips in HD MP4 or MP3.",
        "input_placeholder": "e.g. https://x.com/user/status/...",
        "default_format": "mp4",
        "comparison_mode": "video",
        "auto_expand_trim": False,
        "seo_heading": "Download Public X (Twitter) Videos Cleanly",
        "seo_direct_answer": "FeatchBox resolves t.co redirects and extracts public x.com and twitter.com video posts into clean HD MP4 files or MP3 audio tracks. Everything streams straight to your browser's Downloads folder with no popups or extensions.",
        "mobile_steps": _default_mobile_steps("X (Twitter)"),
        "desktop_steps": _default_desktop_steps("X (Twitter)"),
        "howto_steps": [
            "Copy the link of any public X (Twitter) post containing a video or GIF.",
            "Paste the x.com, twitter.com, or t.co URL into FeatchBox and click Fetch.",
            "Choose your MP4 resolution or MP3 audio quality and click Download.",
        ],
        "faqs": _build_platform_faqs("X (Twitter)"),
        "breadcrumbs": [{"name": "Home", "url": "/"}, {"name": "X Video Downloader", "url": "/x-video-downloader"}],
    },
    "/youtube-shorts-downloader": {
        "page_title": f"YouTube Shorts Downloader – Save Vertical HD MP4 & MP3 | {APP_NAME}",
        "meta_description": "Download YouTube Shorts in full vertical 1080p MP4 or extract MP3 audio fast with FeatchBox. Clean, mobile-friendly tool with zero popups.",
        "canonical_path": "/youtube-shorts-downloader",
        "active_platform": "shorts",
        "h1_title": "YouTube Shorts Video & MP3 Downloader",
        "subtitle": "Save vertical 1080p YouTube Shorts as MP4 or extract audio to 320kbps MP3.",
        "input_placeholder": "e.g. https://www.youtube.com/shorts/...",
        "default_format": "mp4",
        "comparison_mode": "video",
        "auto_expand_trim": False,
        "seo_heading": "How to Save YouTube Shorts in Vertical HD",
        "seo_direct_answer": "FeatchBox automatically detects youtube.com/shorts/ URLs and extracts the full vertical 1080p or 720p MP4 video stream with merged audio. You can also switch to Audio mode to save any Short's background audio as a 320kbps MP3, M4A, or WAV file.",
        "mobile_steps": _default_mobile_steps("YouTube Shorts"),
        "desktop_steps": _default_desktop_steps("YouTube Shorts"),
        "howto_steps": [
            "Tap Share on any YouTube Short and copy its youtube.com/shorts/ link.",
            "Paste the Shorts URL into FeatchBox and click Fetch to load quality options.",
            "Pick 1080p/720p MP4 or MP3 audio and click Download to save directly.",
        ],
        "faqs": _build_platform_faqs("YouTube Shorts"),
        "breadcrumbs": [{"name": "Home", "url": "/"}, {"name": "YouTube Shorts", "url": "/youtube-shorts-downloader"}],
    },
    "/youtube-mp3-cutter": {
        "page_title": f"YouTube MP3 Cutter & Ringtone Maker — {APP_NAME}",
        "meta_description": "Cut any exact segment of a YouTube video into an MP3 or M4A ringtone using start/end timestamps or clickable chapters.",
        "canonical_path": "/youtube-mp3-cutter",
        "h1_title": "YouTube MP3 Cutter & Ringtone Maker",
        "subtitle": "Trim exact start and end timestamps—or tap a video chapter—to export a custom MP3 or M4A clip.",
        "default_format": "mp3",
        "comparison_mode": "audio",
        "auto_expand_trim": True,
        "seo_heading": "How to Cut a YouTube Video into a Custom MP3 Ringtone",
        "seo_direct_answer": "Paste any YouTube URL, click Fetch, and set your exact Start Time and End Time (or tap a detected video chapter). FeatchBox uses FFmpeg keyframe-accurate cutting to export only your chosen segment.",
        "mobile_steps": _default_mobile_steps("YouTube"),
        "desktop_steps": _default_desktop_steps("YouTube"),
        "howto_steps": HOME_STEPS,
        "faqs": _build_platform_faqs("YouTube", is_audio=True),
        "breadcrumbs": [{"name": "Home", "url": "/"}, {"name": "MP3 Cutter", "url": "/youtube-mp3-cutter"}],
    },
}

TOOL_PAGES: dict[str, dict[str, Any]] = {
    "/youtube-tag-extractor": {
        "template": "tool_tags.html",
        "page_title": f"YouTube Tag & Metadata Extractor — {APP_NAME}",
        "meta_description": "Extract hidden YouTube video tags, channel info, and metadata in one click. Copy individual or comma-separated tags.",
        "canonical_path": "/youtube-tag-extractor",
        "breadcrumbs": [{"name": "Home", "url": "/"}, {"name": "Tag Extractor", "url": "/youtube-tag-extractor"}],
    },
    "/youtube-transcript-downloader": {
        "template": "tool_transcript.html",
        "page_title": f"YouTube Transcript & Subtitle Downloader (.TXT / .SRT) — {APP_NAME}",
        "meta_description": "Download clean YouTube transcripts as plain text (.TXT) or timed subtitle files (.SRT) in English, Hindi, and more.",
        "canonical_path": "/youtube-transcript-downloader",
        "breadcrumbs": [{"name": "Home", "url": "/"}, {"name": "Transcript Downloader", "url": "/youtube-transcript-downloader"}],
    },
    "/youtube-playlist-length-calculator": {
        "template": "tool_playlist.html",
        "page_title": f"YouTube Playlist Length Calculator (1x–2x Speed) — {APP_NAME}",
        "meta_description": "Calculate total YouTube playlist duration, average video length, custom video ranges, and watch times at 1x, 1.25x, 1.5x, 1.75x, and 2x.",
        "canonical_path": "/youtube-playlist-length-calculator",
        "breadcrumbs": [{"name": "Home", "url": "/"}, {"name": "Playlist Calculator", "url": "/youtube-playlist-length-calculator"}],
    },
    "/youtube-thumbnail-downloader": {
        "template": "tool_thumbnail.html",
        "page_title": f"YouTube HD Thumbnail Grabber (1280x720 MaxRes) — {APP_NAME}",
        "meta_description": "Preview and download MaxRes (1280x720), SD, HQ, and MQ YouTube video thumbnails directly to your device.",
        "canonical_path": "/youtube-thumbnail-downloader",
        "breadcrumbs": [{"name": "Home", "url": "/"}, {"name": "HD Thumbnail Grabber", "url": "/youtube-thumbnail-downloader"}],
    },
    "/tools": {
        "template": "tools_directory.html",
        "page_title": f"All Free Video, Audio & Creator Tools — {APP_NAME}",
        "meta_description": "Explore all 14 free FeatchBox tools: YouTube, Instagram, TikTok, Facebook, Pinterest, X downloaders, MP3 cutter, tag extractor, transcript downloader, and playlist calculator.",
        "canonical_path": "/tools",
        "breadcrumbs": [{"name": "Home", "url": "/"}, {"name": "All Tools", "url": "/tools"}],
    },
}

LEGAL_PAGES: dict[str, dict[str, Any]] = {
    "/about": {
        "page_title": f"About {APP_NAME} — Clean, No-Popup Media Tools",
        "meta_description": f"Learn about {APP_NAME}, an independent, ad-free web utility for downloading public media and creator metadata.",
        "canonical_path": "/about",
        "h1_title": f"About {APP_NAME}",
        "subtitle": APP_TAGLINE,
        "breadcrumbs": [{"name": "Home", "url": "/"}, {"name": "About", "url": "/about"}],
        "sections": [
            {
                "heading": "Our Mission",
                "body": f"{APP_NAME} was built to replace cluttered, popup-heavy downloader sites with a fast, transparent, and privacy-respecting web utility powered by FastAPI, yt-dlp, and FFmpeg.",
            },
            {
                "heading": "Independent Utility",
                "body": f"{APP_NAME} is an independent software tool and is not affiliated with, endorsed by, or sponsored by YouTube, Google, Meta (Instagram/Facebook), Pinterest, TikTok, or X.",
            },
        ],
    },
    "/contact": {
        "page_title": f"Contact {APP_NAME}",
        "meta_description": f"Get in touch with {APP_NAME} support for bug reports, copyright inquiries, or feedback.",
        "canonical_path": "/contact",
        "h1_title": f"Contact {APP_NAME}",
        "subtitle": "Questions, feedback, or copyright inquiries.",
        "breadcrumbs": [{"name": "Home", "url": "/"}, {"name": "Contact", "url": "/contact"}],
        "sections": [
            {
                "heading": "Support & Inquiries",
                "body": f"For technical support, bug reports, or copyright takedown inquiries, please email us at {CONTACT_EMAIL}.",
            }
        ],
    },
    "/privacy-policy": {
        "page_title": f"Privacy Policy — {APP_NAME}",
        "meta_description": f"Read how {APP_NAME} handles URLs, temporary processing files, and browser localStorage history.",
        "canonical_path": "/privacy-policy",
        "h1_title": "Privacy Policy",
        "subtitle": "Minimal data, automatic temp cleanup, and client-side history.",
        "breadcrumbs": [{"name": "Home", "url": "/"}, {"name": "Privacy Policy", "url": "/privacy-policy"}],
        "sections": [
            {
                "heading": "Temporary Processing",
                "body": "Media files are processed in an isolated OS temporary directory only for the duration of your download and are deleted immediately after transfer completes (or purged within 15 minutes if abandoned).",
            },
            {
                "heading": "Browser Storage",
                "body": "Your My Downloads history is stored locally in your own browser via localStorage and can be cleared at any time with one click.",
            },
        ],
    },
    "/terms-of-service": {
        "page_title": f"Terms of Service — {APP_NAME}",
        "meta_description": f"Terms of use for {APP_NAME} media downloader and creator micro-tools.",
        "canonical_path": "/terms-of-service",
        "h1_title": "Terms of Service",
        "subtitle": "Responsible and lawful personal use guidelines.",
        "breadcrumbs": [{"name": "Home", "url": "/"}, {"name": "Terms of Service", "url": "/terms-of-service"}],
        "sections": [
            {
                "heading": "Permitted Use",
                "body": f"By using {APP_NAME}, you agree to download only publicly accessible content that you own, have permission to save, or are permitted to archive under applicable copyright law and platform terms.",
            }
        ],
    },
    "/copyright-policy": {
        "page_title": f"Copyright & DMCA Policy — {APP_NAME}",
        "meta_description": f"DMCA compliance (17 U.S.C. § 512) and copyright policy for {APP_NAME}.",
        "canonical_path": "/copyright-policy",
        "h1_title": "Copyright & DMCA Policy",
        "subtitle": "Respecting creators and intellectual property under 17 U.S.C. § 512.",
        "breadcrumbs": [{"name": "Home", "url": "/"}, {"name": "Copyright Policy", "url": "/copyright-policy"}],
        "sections": [
            {
                "heading": "No Media Hosting & Independence Disclaimer",
                "body": f"{APP_NAME} does not host, index, cache, or permanently store any copyrighted audio, video, or image files. All processing happens on-demand from user-supplied public URLs in an isolated temporary directory that auto-deletes immediately after transfer. {APP_NAME} is an independent utility and is not affiliated with YouTube, Google, Meta, TikTok, Pinterest, or X.",
            },
            {
                "heading": "DMCA Compliance (17 U.S.C. § 512)",
                "body": f"If you are a copyright owner or authorized agent and believe that any functionality on {APP_NAME} is being misused to infringe your rights, please send a formal DMCA notice to {CONTACT_EMAIL} including:",
                "bullets": [
                    "Identification of the copyrighted work claimed to have been infringed.",
                    "The exact public URL(s) or technical details needed to locate the issue.",
                    "Your full name, organization (if applicable), and electronic contact details.",
                    "A good-faith statement that the disputed use is not authorized by the copyright owner or the law.",
                ],
            },
        ],
    },
}


def build_page_context(path: str, data: dict[str, Any], extra_schemas: list[str] | None = None) -> dict[str, Any]:
    """Assemble common template context including canonical URL and JSON-LD schemas."""
    canonical_url = f"{APP_DOMAIN}{data['canonical_path']}"
    schemas: list[str] = list(extra_schemas or [])

    if path != "/":
        schemas.append(
            json.dumps(
                {
                    "@context": "https://schema.org",
                    "@type": "WebPage",
                    "name": data["page_title"],
                    "description": data["meta_description"],
                    "url": canonical_url,
                },
                ensure_ascii=False,
            )
        )
    if data.get("breadcrumbs"):
        schemas.append(_breadcrumb_schema(data["breadcrumbs"]))
    if data.get("faqs") and path != "/":
        schemas.append(_faq_schema(data["faqs"]))

    return {
        **data,
        "canonical_url": canonical_url,
        "json_ld_blocks": schemas,
    }
