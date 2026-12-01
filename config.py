
import os
import secrets

from pathlib import Path
from dotenv import load_dotenv


# Menentukan lokasi utama project.
BASE_DIR = Path(__file__).resolve().parent

# Membaca konfigurasi dari file .env jika tersedia.
load_dotenv(BASE_DIR / ".env")


class Config:
    # Kunci rahasia untuk session Flask.
    SECRET_KEY = os.getenv("SECRET_KEY") or secrets.token_hex(32)

    # Debug dinonaktifkan secara default.
    DEBUG = os.getenv("FLASK_DEBUG", "0").lower() in (
        "1",
        "true",
        "yes"
    )

    # Pengaturan keamanan cookie session.
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"

    # Aktifkan hanya jika aplikasi menggunakan HTTPS.
    SESSION_COOKIE_SECURE = (
        os.getenv("SESSION_COOKIE_SECURE", "0").lower()
        in ("1", "true", "yes")
    )

    # Membatasi ukuran data yang diterima aplikasi.
    MAX_CONTENT_LENGTH = 2 * 1024 * 1024
