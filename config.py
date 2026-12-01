
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / ".env")


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "").strip()

    if not SECRET_KEY:
        raise ValueError(
            "SECRET_KEY belum diatur. "
            "Tambahkan SECRET_KEY ke file .env."
        )

    DEBUG = os.getenv("FLASK_DEBUG", "0").lower() in (
        "1",
        "true",
        "yes",
    )

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"

    SESSION_COOKIE_SECURE = os.getenv(
        "SESSION_COOKIE_SECURE", "0"
    ).lower() in ("1", "true", "yes")

    MAX_CONTENT_LENGTH = 2 * 1024 * 1024

    # Konfigurasi Telegram Bot
    TELEGRAM_BOT_TOKEN = os.getenv(
        "TELEGRAM_BOT_TOKEN", ""
    ).strip()
