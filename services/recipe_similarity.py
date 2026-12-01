"""TF-IDF dan cosine similarity untuk kemiripan komposisi bahan resep."""

import sqlite3
import threading
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from database.db import DB_PATH, get_connection


_model_cache = None
_cache_signature = None
_cache_lock = threading.Lock()


def _database_signature():
    """Menghasilkan penanda perubahan file database untuk invalidasi cache."""
    database_path = Path(DB_PATH)

    if not database_path.exists():
        return None

    stat = database_path.stat()
    return stat.st_mtime_ns, stat.st_size


def _normalize_token(name, normalizer):
    """Menormalisasi satu bahan dan menjaga nama majemuk sebagai satu token."""
    normalized = normalizer(name)
    normalized = " ".join(str(normalized or "").strip().lower().split())

    if not normalized:
        return ""

    return normalized.replace(" ", "_")


def _load_recipe_documents(normalizer):
    """Mengambil resep dan bahan dari database dalam satu query."""
    connection = get_connection()

    try:
        cursor = connection.cursor()
        cursor.execute("""
            SELECT
                r.id AS recipe_id,
                i.name AS ingredient_name
            FROM recipes r
            LEFT JOIN recipe_ingredients ri
                ON r.id = ri.recipe_id
            LEFT JOIN ingredients i
                ON ri.ingredient_id = i.id
            ORDER BY r.id, i.name
        """)

        recipe_ingredients = {}

        for row in cursor.fetchall():
            recipe_id = row["recipe_id"]
            recipe_ingredients.setdefault(recipe_id, set())

            if row["ingredient_name"]:
                token = _normalize_token(row["ingredient_name"], normalizer)
                if token:
                    recipe_ingredients[recipe_id].add(token)

        recipe_ids = []
        documents = []

        for recipe_id, ingredients in recipe_ingredients.items():
            if not ingredients:
                continue

            recipe_ids.append(recipe_id)
            documents.append(" ".join(sorted(ingredients)))

        return recipe_ids, documents

    finally:
        connection.close()


def _get_model(normalizer):
    """Membangun model sekali dan memperbaruinya saat file database berubah."""
    global _model_cache, _cache_signature

    signature = _database_signature()

    with _cache_lock:
        if _model_cache is not None and signature == _cache_signature:
            return _model_cache

        recipe_ids, documents = _load_recipe_documents(normalizer)

        if not documents:
            _model_cache = None
            _cache_signature = signature
            return None

        vectorizer = TfidfVectorizer(
            lowercase=False,
            token_pattern=r"(?u)\b[\w-]+\b",
            norm="l2"
        )

        matrix = vectorizer.fit_transform(documents)

        _model_cache = {
            "recipe_ids": recipe_ids,
            "vectorizer": vectorizer,
            "matrix": matrix
        }
        _cache_signature = signature

        return _model_cache


def get_recipe_similarity_scores(user_ingredients, normalizer):
    """
    Mengembalikan skor cosine similarity per ID resep (rentang 0 sampai 1).

    Skor adalah ukuran kemiripan komposisi bahan, bukan probabilitas keberhasilan.
    Jika input/model/database tidak dapat diproses, fungsi mengembalikan dict kosong
    agar pemanggil dapat menggunakan ranking berbasis aturan sebagai fallback.
    """
    if isinstance(user_ingredients, str):
        user_ingredients = [user_ingredients]

    query_tokens = {
        _normalize_token(item, normalizer)
        for item in (user_ingredients or [])
        if item and str(item).strip()
    }
    query_tokens.discard("")

    if not query_tokens:
        return {}

    try:
        model = _get_model(normalizer)

        if not model:
            return {}

        query_document = " ".join(sorted(query_tokens))
        query_vector = model["vectorizer"].transform([query_document])

        if query_vector.nnz == 0:
            return {}

        similarities = cosine_similarity(
            query_vector,
            model["matrix"]
        ).ravel()

        return {
            recipe_id: float(score)
            for recipe_id, score in zip(model["recipe_ids"], similarities)
        }

    except (ValueError, RuntimeError, sqlite3.Error):
        return {}

    except Exception:
        # Kegagalan ML tidak boleh menghentikan fitur rekomendasi lama.
        return {}


def clear_similarity_cache():
    """Menghapus cache model, terutama untuk kebutuhan pengujian."""
    global _model_cache, _cache_signature

    with _cache_lock:
        _model_cache = None
        _cache_signature = None
