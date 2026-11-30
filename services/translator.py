
import re
import time
import threading

from deep_translator import MyMemoryTranslator, GoogleTranslator
from database.db import get_connection


# ==========================================
# PENGATURAN PENERJEMAH
# ==========================================

_translation_cache = {}

_cache_initialized = False

_last_request_time = 0

_mymemory_cooldown_until = 0
_google_cooldown_until = 0

MIN_REQUEST_INTERVAL = 2
PROVIDER_COOLDOWN = 120

_cache_lock = threading.Lock()
_api_lock = threading.Lock()

_mymemory_translator = None
_google_translator = None


# ==========================================
# KAMUS LOKAL INSTRUKSI MEMASAK
# ==========================================

COOKING_TRANSLATIONS = {
    "heat": "panaskan",
    "add": "tambahkan",
    "stir": "aduk",
    "mix": "campurkan",
    "cook": "masak",
    "fry": "goreng",
    "boil": "rebus",
    "bake": "panggang",
    "serve": "sajikan",
    "remove": "angkat",
    "place": "letakkan",
    "pour": "tuangkan",
    "chop": "cincang",
    "slice": "iris",
    "cut": "potong",
    "peel": "kupas",
    "wash": "cuci",
    "drain": "tiriskan",
    "cover": "tutup",
    "stir in": "aduk bersama",
    "set aside": "sisihkan",
    "until": "hingga",
    "before": "sebelum",
    "after": "setelah",
    "another": "tambahan",
    "minutes": "menit",
    "minute": "menit",
    "seconds": "detik",
    "second": "detik",
    "hours": "jam",
    "hour": "jam",
    "medium heat": "api sedang",
    "low heat": "api kecil",
    "high heat": "api besar",
    "golden brown": "berwarna cokelat keemasan",
    "frying pan": "wajan",
    "pan": "wajan",
    "pot": "panci",
    "chicken": "ayam",
    "beef": "daging sapi",
    "fish": "ikan",
    "crab": "kepiting",
    "shrimp": "udang",
    "oil": "minyak",
    "garlic": "bawang putih",
    "onion": "bawang bombai",
    "ginger": "jahe",
    "salt": "garam",
    "pepper": "lada",
    "spices": "rempah-rempah",
    "water": "air",
    "sugar": "gula",
    "flour": "tepung",
    "butter": "mentega",
    "eggs": "telur",
    "egg": "telur",
    "vegetables": "sayuran",
    "vegetable": "sayuran",
    "sauce": "saus",
    "and": "dan",
    "with": "dengan",
    "into": "ke dalam",
    "in": "di dalam",
    "for": "selama"
}


def translate_cooking_fallback(text):
    """
    Menerjemahkan istilah memasak umum secara lokal.
    Ini merupakan bantuan jika layanan online gagal,
    bukan pengganti penerjemah untuk semua kalimat.
    """

    result = text

    # Terjemahkan frasa panjang terlebih dahulu.
    phrases = sorted(
        COOKING_TRANSLATIONS.items(),
        key=lambda item: len(item[0]),
        reverse=True
    )

    for english, indonesian in phrases:
        result = re.sub(
            rf"\b{re.escape(english)}\b",
            indonesian,
            result,
            flags=re.IGNORECASE
        )

    return result


# ==========================================
# DATABASE CACHE
# ==========================================

def init_translation_cache():
    global _cache_initialized

    if _cache_initialized:
        return

    with _cache_lock:
        if _cache_initialized:
            return

        conn = get_connection()

        try:
            cursor = conn.cursor()

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS translation_cache (
                    source_text TEXT PRIMARY KEY,
                    translated_text TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            conn.commit()
            _cache_initialized = True

        finally:
            conn.close()


def get_cached_translation(text):
    if text in _translation_cache:
        return _translation_cache[text]

    init_translation_cache()

    conn = get_connection()

    try:
        cursor = conn.cursor()

        cursor.execute("""
            SELECT translated_text
            FROM translation_cache
            WHERE source_text = ?
        """, (text,))

        result = cursor.fetchone()

        if result:
            translated = result["translated_text"]
            _translation_cache[text] = translated
            return translated

        return None

    finally:
        conn.close()


def save_translation(text, translated_text):
    if not text or not translated_text:
        return

    if translated_text.strip() == text.strip():
        return

    _translation_cache[text] = translated_text

    init_translation_cache()

    conn = get_connection()

    try:
        cursor = conn.cursor()

        cursor.execute("""
            INSERT OR REPLACE INTO translation_cache
            (source_text, translated_text)
            VALUES (?, ?)
        """, (text, translated_text))

        conn.commit()

    finally:
        conn.close()


# ==========================================
# MEMECAH TEKS PANJANG
# ==========================================

def split_text(text, max_length=1200):
    """
    Memecah instruksi menjadi bagian yang lebih kecil
    berdasarkan paragraf dan kalimat.
    """

    if len(text) <= max_length:
        return [text]

    chunks = []
    current_chunk = ""

    sentences = re.split(r"(?<=[.!?])\s+", text)

    for sentence in sentences:
        addition = (" " if current_chunk else "") + sentence

        if len(current_chunk) + len(addition) <= max_length:
            current_chunk += addition
        else:
            if current_chunk:
                chunks.append(current_chunk)

            current_chunk = sentence

    if current_chunk:
        chunks.append(current_chunk)

    return chunks


# ==========================================
# INISIALISASI PENERJEMAH
# ==========================================

def get_mymemory_translator():
    global _mymemory_translator

    if _mymemory_translator is None:
        _mymemory_translator = MyMemoryTranslator(
            source="english",
            target="indonesian"
        )

    return _mymemory_translator


def get_google_translator():
    global _google_translator

    if _google_translator is None:
        _google_translator = GoogleTranslator(
            source="english",
            target="indonesian"
        )

    return _google_translator


# ==========================================
# JEDA ANTARPERMINTAAN
# ==========================================

def wait_before_request():
    global _last_request_time

    elapsed = time.monotonic() - _last_request_time

    if elapsed < MIN_REQUEST_INTERVAL:
        time.sleep(MIN_REQUEST_INTERVAL - elapsed)

    _last_request_time = time.monotonic()


# ==========================================
# PENERJEMAH GOOGLE
# ==========================================

def translate_with_google(text):
    global _google_cooldown_until

    if time.monotonic() < _google_cooldown_until:
        return None

    try:
        wait_before_request()

        translator = get_google_translator()
        result = translator.translate(text)

        if result and result.strip():
            print("Terjemahan berhasil menggunakan GoogleTranslator.")
            return result

    except Exception as error:
        print(f"GoogleTranslator gagal: {error}")

        _google_cooldown_until = (
            time.monotonic() + PROVIDER_COOLDOWN
        )

        print(
            f"GoogleTranslator dijeda selama "
            f"{PROVIDER_COOLDOWN} detik."
        )

    return None


# ==========================================
# PENERJEMAH MYMEMORY
# ==========================================

def translate_with_mymemory(text):
    global _mymemory_cooldown_until

    if time.monotonic() < _mymemory_cooldown_until:
        return None

    try:
        wait_before_request()

        translator = get_mymemory_translator()
        result = translator.translate(text)

        if result and result.strip():
            print("Terjemahan berhasil menggunakan MyMemory.")
            return result

    except Exception as error:
        print(f"MyMemory gagal: {error}")

        _mymemory_cooldown_until = (
            time.monotonic() + PROVIDER_COOLDOWN
        )

        print(
            f"MyMemory dijeda selama "
            f"{PROVIDER_COOLDOWN} detik."
        )

    return None


# ==========================================
# PENERJEMAH UTAMA PER BAGIAN
# ==========================================

def translate_chunk(chunk):
    """
    Mencoba Google terlebih dahulu, kemudian MyMemory.
    """

    with _api_lock:

        translated = translate_with_google(chunk)

        if translated:
            return translated

        translated = translate_with_mymemory(chunk)

        if translated:
            return translated

        print("Penerjemah online tidak tersedia.")

        return None


# ==========================================
# FUNGSI UTAMA
# ==========================================

def translate_text(text):
    """
    Menerjemahkan teks bahasa Inggris ke bahasa Indonesia
    menggunakan cache SQLite, cache memori, dan fallback lokal.
    """

    if not text or not str(text).strip():
        return text

    text = str(text)

    cached = get_cached_translation(text)

    if cached:
        return cached

    chunks = split_text(text)

    translated_chunks = []

    for chunk in chunks:

        if not chunk.strip():
            translated_chunks.append(chunk)
            continue

        cached_chunk = get_cached_translation(chunk)

        if cached_chunk:
            translated_chunks.append(cached_chunk)
            continue

        translated = translate_chunk(chunk)

        if not translated:
            translated = translate_cooking_fallback(chunk)

            print(
                "Menggunakan terjemahan lokal untuk "
                "istilah memasak."
            )

        translated_chunks.append(translated)

        if translated.strip() != chunk.strip():
            save_translation(chunk, translated)

    result = " ".join(translated_chunks)

    if result.strip() != text.strip():
        save_translation(text, result)

    return result


# ==========================================
# PENGUJIAN
# ==========================================

if __name__ == "__main__":

    kalimat = """
Heat the oil in a frying pan.
Add the chicken and cook until golden brown.
Stir in the garlic, ginger and spices.
Cook for another ten minutes before serving.
"""

    print("=== PENGUJIAN PENERJEMAH FOODMOOD ===")

    print("\nTeks asli:")
    print(kalimat)

    print("\nHasil terjemahan:")
    print(translate_text(kalimat))
