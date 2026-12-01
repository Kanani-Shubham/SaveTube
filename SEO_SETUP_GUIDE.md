# FeatchBox SEO, AEO & Analytics Setup Guide

This guide covers the post-deployment steps to connect **FeatchBox** (`https://featchbox.vercel.app`) to Google Search Console, Google Analytics 4, and rich-result validators.

## 1. Environment Variables & Brand Config

All brand and analytics settings are centralized in [`app/config.py`](app/config.py) and can be overridden via a `.env` file in `ytmp3-app/`:

```env
APP_NAME=FeatchBox
APP_DOMAIN=https://featchbox.vercel.app
APP_TAGLINE=Clean, No-Popup YouTube & Multi-Platform Media Tools
CONTACT_EMAIL=support@featchbox.vercel.app
GA4_MEASUREMENT_ID=G-XXXXXXXXXX
GSC_VERIFICATION_CODE=your_google_site_verification_token
```

- **GA4**: The Google Analytics 4 script in `app/templates/base.html` only renders when `GA4_MEASUREMENT_ID` is non-empty.
- **Google Search Console**: The `<meta name="google-site-verification" ...>` tag only renders when `GSC_VERIFICATION_CODE` is non-empty.

## 2. Verify in Google Search Console

1. Open [Google Search Console](https://search.google.com/search-console) and add property `https://featchbox.vercel.app`.
2. Choose **HTML tag** verification, copy the `content="..."` token, set `GSC_VERIFICATION_CODE` in `.env`, and redeploy.
3. Click **Verify** in Search Console.
4. Go to **Sitemaps** and submit:
   ```text
   https://featchbox.vercel.app/sitemap.xml
   ```

## 3. Validate Structured Data & AI Crawlers

- **Google Rich Results Test**: Test `https://featchbox.vercel.app/` and `/youtube-mp3-converter` to validate `WebSite`, `WebApplication`, `FAQPage`, `HowTo`, and `BreadcrumbList` JSON-LD schemas.
- **AI Search / GEO**: Confirm `/llms.txt` and `/robots.txt` return `200 OK` and allow `OAI-SearchBot`, `PerplexityBot`, and `ClaudeBot` while disallowing `/api/` and `/downloads/`.
- **API Noindex**: Confirm all `/api/*` responses include the `X-Robots-Tag: noindex, nofollow` header.

## 4. PWA & Android Share Target

When installed from Chrome on Android (`Add to Home Screen` / `Install app`), `/manifest.json` registers FeatchBox as a native **Share Target** (`/?url=...` / `/?text=...`). Sharing any YouTube, Instagram, or Pinterest link from another app opens FeatchBox and automatically fetches the media preview.
