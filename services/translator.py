
import logging
import re
import threading
import time

from deep_translator import GoogleTranslator, MyMemoryTranslator

from database.db import get_connection


logger = logging.getLogger(__name__)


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
    """Membuat tabel cache terjemahan jika belum tersedia."""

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

    valid_translations = {}

    for text, translated in translations.items():
        if not text or not translated:
            continue

        text = str(text).strip()
        translated = str(translated).strip()

        if not text or not translated:
            continue

        if translated == text:
            continue

        valid_translations[text] = translated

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

    text = str(text).strip()

    if max_length < 1:
        raise ValueError("max_length harus lebih besar dari 0.")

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
    """Mengatur jeda minimum antarpermintaan penerjemah."""

    global _last_request_time

    elapsed = time.monotonic() - _last_request_time

    if elapsed < MIN_REQUEST_INTERVAL:
        time.sleep(MIN_REQUEST_INTERVAL - elapsed)

    _last_request_time = time.monotonic()


# ==========================================
# PENGATURAN BAHASA MYMEMORY
# ==========================================

def get_mymemory_language(language):
    """Mengubah kode bahasa menjadi format yang dikenali MyMemory."""

    language = str(language or "").lower().strip()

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
# VALIDASI HASIL TERJEMAHAN
# ==========================================

def is_valid_translation(original, translated):
    """Memastikan hasil terjemahan tidak kosong dan berbeda dari sumber."""

    if translated is None:
        return False

    translated = str(translated).strip()

    if not translated:
        return False

    original = str(original or "").strip()

    if translated.casefold() == original.casefold():
        return False

    return True


# ==========================================
# PENERJEMAHAN ONLINE
# ==========================================

def translate_online(text, source="en", target="id"):
    """Menerjemahkan menggunakan Google Translator, lalu MyMemory."""

    global _google_cooldown_until
    global _mymemory_cooldown_until

    if not text or not str(text).strip():
        return None

    text = str(text).strip()

    with _api_lock:

        # --------------------------------------
        # GOOGLE TRANSLATOR
        # --------------------------------------

        if time.monotonic() >= _google_cooldown_until:
            try:
                wait_before_request()

                translator = GoogleTranslator(
                    source=source,
                    target=target
                )

                result = translator.translate(text)

                if is_valid_translation(text, result):
                    return str(result).strip()

                logger.warning(
                    "GoogleTranslator memberikan hasil "
                    "yang belum berubah. Mencoba MyMemory."
                )

            except Exception:
                logger.exception("GoogleTranslator gagal.")

                _google_cooldown_until = (
                    time.monotonic() + PROVIDER_COOLDOWN
                )

        # --------------------------------------
        # MYMEMORY FALLBACK
        # --------------------------------------

        if time.monotonic() >= _mymemory_cooldown_until:
            try:
                wait_before_request()

                translator = MyMemoryTranslator(
                    source=get_mymemory_language(source),
                    target=get_mymemory_language(target)
                )

                result = translator.translate(text)

                if is_valid_translation(text, result):
                    return str(result).strip()

                logger.warning(
                    "MyMemory belum memberikan hasil "
                    "terjemahan yang berbeda."
                )

            except Exception:
                logger.exception("MyMemory gagal.")

                _mymemory_cooldown_until = (
                    time.monotonic() + PROVIDER_COOLDOWN
                )

    return None


# ==========================================
# PENERJEMAHAN POTONGAN TEKS
# ==========================================

def translate_chunks_with_status(text, source="en", target="id"):
    """
    Menerjemahkan potongan teks secara terpisah.

    Bagian yang berhasil langsung disimpan ke cache.
    Bagian yang gagal tetap menggunakan teks asli.
    """

    if not text or not str(text).strip():
        return text, True

    chunks = split_text(str(text).strip())

    translated_chunks = []
    pending_translations = {}
    temporary_cache = {}

    all_success = True

    for chunk in chunks:
        chunk_key = f"{source}->{target}:{chunk}"

        # Periksa cache sementara.
        if chunk_key in temporary_cache:
            translated_chunks.append(
                temporary_cache[chunk_key]
            )
            continue

        # Periksa cache database atau memori.
        cached_chunk = get_cached_translation(chunk_key)

        if cached_chunk:
            temporary_cache[chunk_key] = cached_chunk
            translated_chunks.append(cached_chunk)
            continue

        # Terjemahkan bagian yang belum memiliki cache.
        translated = translate_online(
            chunk,
            source,
            target
        )

        if is_valid_translation(chunk, translated):
            translated = str(translated).strip()

            translated_chunks.append(translated)

            temporary_cache[chunk_key] = translated
            pending_translations[chunk_key] = translated

        else:
            # Bagian gagal tetap ditampilkan dalam teks asli.
            translated_chunks.append(chunk)
            all_success = False

    result = " ".join(translated_chunks)

    # Simpan bagian yang berhasil meskipun ada bagian lain gagal.
    save_translations(pending_translations)

    return result, all_success


# ==========================================
# PENERJEMAHAN INSTRUKSI MEMASAK
# ==========================================

def translate_instructions_with_status(text):
    """
    Menerjemahkan instruksi memasak.

    Mengembalikan:
    - Hasil terjemahan.
    - Status keberhasilan seluruh bagian.
    """

    if not text or not str(text).strip():
        return text, True

    text = str(text).strip()

    full_cache_key = f"en->id:{text}"

    # Gunakan cache lengkap jika tersedia.
    cached_full = get_cached_translation(full_cache_key)

    if cached_full:
        return cached_full, True

    paragraphs = re.split(r"\n\s*\n", text)

    translated_paragraphs = []
    pending_translations = {}

    all_success = True

    for paragraph in paragraphs:
        paragraph = paragraph.strip()

        if not paragraph:
            continue

        # Terjemahkan judul langkah secara lokal.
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

        translated_paragraph, success = (
            translate_chunks_with_status(
                paragraph,
                source="en",
                target="id"
            )
        )

        translated_paragraphs.append(
            translated_paragraph
        )

        if not success:
            all_success = False

    result = "\n\n".join(translated_paragraphs)

    # Cache lengkap hanya jika semua bagian berhasil.
    if all_success and result.strip() != text.strip():
        pending_translations[full_cache_key] = result

    save_translations(pending_translations)

    return result, all_success


def translate_instructions(text):
    """Menerjemahkan instruksi tanpa mengembalikan status tambahan."""

    result, _ = translate_instructions_with_status(text)

    return result


# ==========================================
# PENERJEMAHAN UMUM
# ==========================================

def translate_text_with_status(text, source="en", target="id"):
    """Menerjemahkan teks umum dengan memanfaatkan cache."""

    if not text or not str(text).strip():
        return text, True

    text = str(text).strip()

    cache_key = f"{source}->{target}:{text}"

    cached = get_cached_translation(cache_key)

    if cached:
        return cached, True

    # Instruksi yang memiliki format Step.
    if (
        source == "en"
        and target == "id"
        and re.search(r"(?im)^\s*step\s+\d+\s*$", text)
    ):
        return translate_instructions_with_status(text)

    translated, all_success = translate_chunks_with_status(
        text,
        source,
        target
    )

    # Simpan cache lengkap hanya jika semua bagian berhasil.
    if all_success and translated.strip() != text.strip():
        save_translation(cache_key, translated)

    return translated, all_success


def translate_text(text, source="en", target="id"):
    """Fungsi utama penerjemahan teks."""

    result, _ = translate_text_with_status(
        text,
        source,
        target
    )

    return result


# ==========================================
# PENERJEMAHAN KE BAHASA INGGRIS
# ==========================================

def translate_to_english(text):
    """Menerjemahkan teks masukan pengguna ke bahasa Inggris."""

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
        is_valid_translation(text, translated)
        and len(str(translated).strip()) <= len(text) * 3
    ):
        result = str(translated).strip()

        save_translation(cache_key, result)

        return result

    return None


# ==========================================
# PENGUJIAN
# ==========================================

if __name__ == "__main__":

    logging.basicConfig(level=logging.INFO)

    print("=== PENGUJIAN PENERJEMAH FOODMOOD ===")

    print("\nIndonesia ke Inggris:")
    print(translate_to_english("Nasi Goreng Ayam"))

    print("\nInggris ke Indonesia:")
    print(translate_text("Chicken Fried Rice"))

    print("\nPengujian instruksi memasak:")

    sample = """
Step 1

Heat the oil in a large pan. Add the onions and garlic.

Step 2

Cook the chicken until golden brown. Add salt and pepper.
"""

    translated, success = translate_instructions_with_status(sample)

    print(translated)
    print(f"\nSemua bagian berhasil diterjemahkan: {success}")
