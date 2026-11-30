
import re
import time
import threading

from deep_translator import MyMemoryTranslator, GoogleTranslator
from database.db import get_connection


# ==========================================
# CACHE DAN PENGATURAN
# ==========================================

_translation_cache = {}
_missing_translation_cache = set()
_cache_initialized = False

_last_request_time = 0

_google_cooldown_until = 0
_mymemory_cooldown_until = 0

MIN_REQUEST_INTERVAL = 2
PROVIDER_COOLDOWN = 120
MAX_CHUNK_LENGTH = 400

_cache_lock = threading.Lock()
_api_lock = threading.Lock()


# ==========================================
# INISIALISASI CACHE
# ==========================================

def init_translation_cache():
    """Membuat tabel cache jika belum tersedia."""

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
                CREATE TABLE IF NOT EXISTS translation_cache_v2 (
                    source_text TEXT PRIMARY KEY,
                    translated_text TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            conn.commit()
            _cache_initialized = True

        finally:
            conn.close()


# ==========================================
# MENGAMBIL CACHE
# ==========================================

def get_cached_translation(text):
    """Mengambil terjemahan dari cache memori atau database."""

    if not text:
        return None

    with _cache_lock:
        if text in _translation_cache:
            return _translation_cache[text]

        # Jika sebelumnya sudah diperiksa dan tidak ditemukan,
        # database tidak perlu diperiksa lagi.
        if text in _missing_translation_cache:
            return None

    init_translation_cache()

    conn = get_connection()

    try:
        cursor = conn.cursor()

        cursor.execute("""
            SELECT translated_text
            FROM translation_cache_v2
            WHERE source_text = ?
        """, (text,))

        result = cursor.fetchone()

        with _cache_lock:
            if result:
                translated = result["translated_text"]
                _translation_cache[text] = translated
                _missing_translation_cache.discard(text)

                return translated

            _missing_translation_cache.add(text)

        return None

    finally:
        conn.close()


# ==========================================
# MENYIMPAN CACHE SECARA BATCH
# ==========================================

def save_translations(translations):
    """Menyimpan beberapa terjemahan dalam satu transaksi database."""

    if not translations:
        return

    valid_translations = {
        text: translated
        for text, translated in translations.items()
        if (
            text
            and translated
            and translated.strip() != text.strip()
        )
    }

    if not valid_translations:
        return

    init_translation_cache()

    conn = get_connection()

    try:
        cursor = conn.cursor()

        cursor.executemany("""
            INSERT OR REPLACE INTO translation_cache_v2
            (source_text, translated_text)
            VALUES (?, ?)
        """, [
            (text, translated)
            for text, translated in valid_translations.items()
        ])

        conn.commit()

        with _cache_lock:
            for text, translated in valid_translations.items():
                _translation_cache[text] = translated
                _missing_translation_cache.discard(text)

    finally:
        conn.close()


def save_translation(text, translated_text):
    """Menyimpan satu terjemahan."""

    if not text or not translated_text:
        return

    save_translations({
        text: translated_text
    })


# ==========================================
# MEMECAH TEKS PANJANG
# ==========================================

def split_text(text, max_length=MAX_CHUNK_LENGTH):
    """Memecah teks panjang menjadi beberapa bagian."""

    text = text.strip()

    if len(text) <= max_length:
        return [text]

    sentences = re.split(r"(?<=[.!?])\s+", text)

    chunks = []
    current_chunk = ""

    for sentence in sentences:
        sentence = sentence.strip()

        if not sentence:
            continue

        if len(sentence) > max_length:
            if current_chunk:
                chunks.append(current_chunk)
                current_chunk = ""

            words = sentence.split()
            current_part = ""

            for word in words:
                addition = (" " if current_part else "") + word

                if len(current_part) + len(addition) <= max_length:
                    current_part += addition
                else:
                    if current_part:
                        chunks.append(current_part)

                    current_part = word

            if current_part:
                chunks.append(current_part)

            continue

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
# PENGATURAN JEDA API
# ==========================================

def wait_before_request():
    """Mengatur jeda antarpermintaan penerjemah."""

    global _last_request_time

    elapsed = time.monotonic() - _last_request_time

    if elapsed < MIN_REQUEST_INTERVAL:
        time.sleep(MIN_REQUEST_INTERVAL - elapsed)

    _last_request_time = time.monotonic()


# ==========================================
# PENGATURAN BAHASA MYMEMORY
# ==========================================

def get_mymemory_language(language):
    language = language.lower().strip()

    language_mapping = {
        "id": "indonesian",
        "id-id": "indonesian",
        "indonesian": "indonesian",
        "en": "english",
        "en-gb": "english",
        "en-us": "english",
        "english": "english",
        "auto": "indonesian"
    }

    return language_mapping.get(language, language)


# ==========================================
# PENERJEMAHAN ONLINE
# ==========================================

def translate_online(text, source="en", target="id"):
    """Menerjemahkan teks menggunakan Google atau MyMemory."""

    global _google_cooldown_until
    global _mymemory_cooldown_until

    if not text or not text.strip():
        return None

    with _api_lock:

        # Mencoba Google Translator terlebih dahulu.
        if time.monotonic() >= _google_cooldown_until:
            try:
                wait_before_request()

                translator = GoogleTranslator(
                    source=source,
                    target=target
                )

                result = translator.translate(text)

                if result and result.strip():
                    return result.strip()

            except Exception as error:
                print(f"GoogleTranslator gagal: {error}")

                _google_cooldown_until = (
                    time.monotonic() + PROVIDER_COOLDOWN
                )

        # Menggunakan MyMemory jika Google gagal.
        if time.monotonic() >= _mymemory_cooldown_until:
            try:
                wait_before_request()

                translator = MyMemoryTranslator(
                    source=get_mymemory_language(source),
                    target=get_mymemory_language(target)
                )

                result = translator.translate(text)

                if result and result.strip():
                    return result.strip()

            except Exception as error:
                print(f"MyMemory gagal: {error}")

                _mymemory_cooldown_until = (
                    time.monotonic() + PROVIDER_COOLDOWN
                )

    return None


# ==========================================
# PENERJEMAHAN UMUM
# ==========================================

def translate_text(text, source="en", target="id"):
    """Menerjemahkan teks dengan memanfaatkan cache."""

    if not text or not str(text).strip():
        return text

    text = str(text).strip()

    cache_key = f"{source}->{target}:{text}"

    cached = get_cached_translation(cache_key)

    if cached:
        return cached

    # Instruksi dengan format Step 1, Step 2, dan seterusnya.
    if (
        source == "en"
        and target == "id"
        and re.search(r"(?im)^\s*step\s+\d+\s*$", text)
    ):
        return translate_instructions(text)

    chunks = split_text(text)
    translated_chunks = []
    pending_translations = {}
    temporary_cache = {}
    all_success = True

    for chunk in chunks:
        chunk_key = f"{source}->{target}:{chunk}"

        if chunk_key in temporary_cache:
            translated_chunks.append(
                temporary_cache[chunk_key]
            )
            continue

        cached_chunk = get_cached_translation(chunk_key)

        if cached_chunk:
            temporary_cache[chunk_key] = cached_chunk
            translated_chunks.append(cached_chunk)
            continue

        translated = translate_online(
            chunk,
            source,
            target
        )

        if translated and translated.strip() != chunk.strip():
            translated_chunks.append(translated)

            temporary_cache[chunk_key] = translated
            pending_translations[chunk_key] = translated

        else:
            translated_chunks.append(chunk)
            all_success = False

    result = " ".join(translated_chunks)

    # Simpan semua hasil sekaligus.
    if all_success and result.strip() != text.strip():
        pending_translations[cache_key] = result

    save_translations(pending_translations)

    return result


# ==========================================
# PENERJEMAHAN KE BAHASA INGGRIS
# ==========================================

def translate_to_english(text):
    """Menerjemahkan teks ke bahasa Inggris."""

    if not text or not str(text).strip():
        return None

    text = str(text).strip()
    cache_key = f"auto->en:{text}"

    cached = get_cached_translation(cache_key)

    if cached:
        return cached

    translated = translate_online(
        text,
        "auto",
        "en"
    )

    if (
        translated
        and translated.strip().lower() != text.lower()
        and len(translated.strip()) <= len(text) * 3
    ):
        result = translated.strip()

        save_translation(cache_key, result)

        return result

    return None


# ==========================================
# PENERJEMAHAN INSTRUKSI MEMASAK
# ==========================================

def translate_instructions(text):
    """Menerjemahkan instruksi memasak dengan cache."""

    if not text or not text.strip():
        return text

    full_cache_key = f"en->id:{text}"

    cached_full = get_cached_translation(full_cache_key)

    if cached_full:
        return cached_full

    paragraphs = re.split(r"\n\s*\n", text.strip())

    translated_paragraphs = []
    pending_translations = {}
    temporary_cache = {}
    all_success = True

    for paragraph in paragraphs:
        paragraph = paragraph.strip()

        if not paragraph:
            continue

        step_match = re.fullmatch(
            r"step\s+(\d+)",
            paragraph,
            flags=re.IGNORECASE
        )

        if step_match:
            translated_paragraphs.append(
                f"Langkah {step_match.group(1)}"
            )
            continue

        paragraph = re.sub(r"\s+", " ", paragraph)

        chunks = split_text(paragraph)
        translated_chunks = []

        for chunk in chunks:
            chunk_key = f"en->id:{chunk}"

            if chunk_key in temporary_cache:
                translated_chunks.append(
                    temporary_cache[chunk_key]
                )
                continue

            cached = get_cached_translation(chunk_key)

            if cached:
                temporary_cache[chunk_key] = cached
                translated_chunks.append(cached)
                continue

            translated = translate_online(
                chunk,
                "en",
                "id"
            )

            if translated and translated.strip() != chunk.strip():
                translated_chunks.append(translated)

                temporary_cache[chunk_key] = translated
                pending_translations[chunk_key] = translated

            else:
                translated_chunks.append(chunk)
                all_success = False

        translated_paragraphs.append(
            " ".join(translated_chunks)
        )

    result = "\n\n".join(translated_paragraphs)

    if all_success and result.strip() != text.strip():
        pending_translations[full_cache_key] = result

    save_translations(pending_translations)

    return result


# ==========================================
# PENGUJIAN
# ==========================================

if __name__ == "__main__":

    print("=== PENGUJIAN PENERJEMAH FOODMOOD ===")

    print("\nIndonesia ke Inggris:")
    print(translate_to_english("Nasi Goreng Ayam"))

    print("\nInggris ke Indonesia:")
    print(translate_text("Chicken Fried Rice"))
