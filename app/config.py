"""Centralized brand, SEO, and environment configuration for FeatchBox."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

APP_NAME: str = os.getenv("APP_NAME", "FeatchBox")
APP_DOMAIN: str = os.getenv("APP_DOMAIN", "https://featchbox.vercel.app").rstrip("/")
APP_TAGLINE: str = os.getenv(
    "APP_TAGLINE", "Clean, No-Popup YouTube & Multi-Platform Media Tools"
)
CONTACT_EMAIL: str = os.getenv("CONTACT_EMAIL", "support@featchbox.vercel.app")
GA4_MEASUREMENT_ID: str = os.getenv("GA4_MEASUREMENT_ID", "").strip()
GSC_VERIFICATION_CODE: str = os.getenv("GSC_VERIFICATION_CODE", "").strip()

COOKIES_FILE: Path = BASE_DIR / "cookies.txt"


def get_brand_context() -> dict[str, str]:
    """Return global brand and analytics context injected into all templates."""
    return {
        "app_name": APP_NAME,
        "app_domain": APP_DOMAIN,
        "app_tagline": APP_TAGLINE,
        "contact_email": CONTACT_EMAIL,
        "ga4_measurement_id": GA4_MEASUREMENT_ID,
        "gsc_verification_code": GSC_VERIFICATION_CODE,
    }
