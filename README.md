# FeatchBox — Universal Multi-Platform Media Downloader

A self-hosted, multi-platform auto-detect media downloader built with **FastAPI**, **yt-dlp**, **FFmpeg**, **httpx**, and **BeautifulSoup4** with a purple-and-white mobile-first UI.

## Supported Platforms

- **YouTube & YouTube Shorts** (`youtube.com`, `youtu.be`, `youtube.com/shorts/`) — MP4 (`1080p`/`720p`/`480p`/`360p`), MP3 (`320`/`192`/`128 kbps`), and optional start/end trimming
- **Instagram** (`instagram.com`, `instagr.am`) — Reels, Videos (MP4/MP3), and static Photo posts (HD Image)
- **Facebook** (`facebook.com`, `fb.watch`) — Public Videos & Reels (MP4/MP3)
- **Pinterest** (`pinterest.com`, `pin.it`) — Video Pins (MP4/MP3) & static Image Pins (HD Image)
- **TikTok, X (Twitter), Reddit, Vimeo, SoundCloud** — Video/Audio extraction

## Prerequisites

1. **Python 3.10+**
2. **FFmpeg** on `PATH` (e.g., `winget install Gyan.FFmpeg` on Windows, `brew install ffmpeg` on macOS, `sudo apt install ffmpeg` on Linux)

## Setup & Run

```bash
cd ytmp3-app
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000) in your browser.

## Optional `cookies.txt` Support

If Instagram, Facebook, or YouTube rate-limits requests or requires authentication for certain public posts, export a Netscape-format `cookies.txt` file into the `ytmp3-app/` root directory. The backend automatically detects and passes `cookies.txt` to `yt-dlp` when present (and `cookies.txt` is excluded via `.gitignore`).
