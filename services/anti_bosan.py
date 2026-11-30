
import re

from database.db import get_connection, init_db
from services.recommendation import translate_ingredient, translate_category
from services.translator import translate_text


# ==========================================
# PENERJEMAHAN DENGAN CACHE
# ==========================================

def translate_with_cache(text, cache):
    """Menghindari penerjemahan teks yang sama berulang kali."""

    if not text:
        return text

    original = str(text).strip()

    if original not in cache:
        cache[original] = translate_text(original)

    result = cache[original]

    return result if result else original


def translate_recipe_ingredient(name, cache=None):
    """Menerjemahkan nama bahan menggunakan kamus lokal."""

    if not name:
        return name

    original = str(name).strip()
    normalized = re.sub(r"\s+", " ", original.lower())

    local_translations = {
        "crab meat": "Daging kepiting",
        "crab meay": "Daging kepiting",
        "scotch bonnet": "Cabai Scotch Bonnet",
        "black pepper": "Lada hitam",
        "onion": "Bawang bombai",
        "onions": "Bawang bombai",
        "salt": "Garam",
        "oil": "Minyak"
    }

    if normalized in local_translations:
        return local_translations[normalized]

    translated = translate_ingredient(original)

    if translated and translated.lower() != original.lower():
        return translated

    if cache is None:
        cache = {}

    return translate_with_cache(original, cache)


def translate_measure(measure):
    """Menerjemahkan takaran bahan menggunakan kamus lokal."""

    if not measure:
        return measure

    measure = str(measure).strip()

    phrase_translations = {
        "to taste": "Secukupnya",
        "as needed": "Secukupnya",
        "as required": "Sesuai kebutuhan",
        "as desired": "Sesuai selera",
        "to serve": "Untuk penyajian",
        "for garnish": "Untuk hiasan",
        "optional": "Opsional"
    }

    for english, indonesian in phrase_translations.items():
        if measure.lower() == english:
            return indonesian

    translations = {
        "tablespoons": "sdm",
        "tablespoon": "sdm",
        "tblsp": "sdm",
        "tbsp": "sdm",
        "teaspoons": "sdt",
        "teaspoon": "sdt",
        "tsp": "sdt",
        "cups": "cangkir",
        "cup": "cangkir",
        "pounds": "pon",
        "pound": "pon",
        "lbs": "pon",
        "lb": "pon",
        "ounces": "ons",
        "ounce": "ons",
        "grams": "g",
        "gram": "g",
        "kilograms": "kg",
        "kilogram": "kg",
        "milliliters": "ml",
        "milliliter": "ml",
        "liters": "liter",
        "liter": "liter",
        "large": "besar",
        "medium": "sedang",
        "small": "kecil",
        "bunch": "ikat",
        "cloves": "siung",
        "clove": "siung",
        "pinch": "sejumput",
        "slices": "iris",
        "slice": "iris",
        "pieces": "buah",
        "piece": "buah"
    }

    for english, indonesian in translations.items():
        measure = re.sub(
            rf"\b{re.escape(english)}\b",
            indonesian,
            measure,
            flags=re.IGNORECASE
        )

    measure = re.sub(
        r"(\d)(ml|kg|g)\b",
        r"\1 \2",
        measure,
        flags=re.IGNORECASE
    )

    return measure


# ==========================================
# CACHE TERJEMAHAN INSTRUKSI
# ==========================================

def get_cached_instruction_translation(recipe_id, source_text):
    """Mengambil terjemahan instruksi dari database."""

    conn = get_connection()

    try:
        cursor = conn.cursor()

        cursor.execute("""
            SELECT
                source_instructions,
                translated_instructions
            FROM recipe_instruction_translations
            WHERE recipe_id = ?
        """, (recipe_id,))

        result = cursor.fetchone()

        if not result:
            return None

        if result["source_instructions"] != source_text:
            return None

        return result["translated_instructions"]

    finally:
        conn.close()


def save_instruction_translation(recipe_id, source_text, translated_text):
    """Menyimpan hasil terjemahan instruksi ke database."""

    if not source_text or not translated_text:
        return

    if source_text.strip() == translated_text.strip():
        print("Terjemahan belum berubah. Tidak disimpan ke cache.")
        return

    conn = get_connection()

    try:
        cursor = conn.cursor()

        cursor.execute("""
            INSERT OR REPLACE INTO recipe_instruction_translations (
                recipe_id,
                source_instructions,
                translated_instructions,
                updated_at
            )
            VALUES (?, ?, ?, CURRENT_TIMESTAMP)
        """, (
            recipe_id,
            source_text,
            translated_text
        ))

        conn.commit()

        print(
            f"Terjemahan instruksi resep ID {recipe_id} "
            "berhasil disimpan ke database."
        )

    finally:
        conn.close()


def translate_recipe_instructions(recipe_id, instructions):
    """Menerjemahkan instruksi dan menggunakan terjemahan khusus jika tersedia."""

    if not instructions:
        return instructions

    # Terjemahan khusus resep Kepiting Goreng (ID 26).
    if recipe_id == 26:
        return """1. Merebus kepiting

Cuci kepiting hingga bersih, kemudian rebus dalam panci besar berisi air selama 15 menit. Angkat kepiting dari air rebusan dan biarkan hingga dingin. Pecahkan bagian kaki dan buka cangkangnya untuk mengambil seluruh daging kepiting. Sisihkan.

2. Menyiapkan bumbu

Buang biji cabai Scotch Bonnet, kemudian potong dadu cabai dan bawang bombai. Tumis bawang bombai dan cabai Scotch Bonnet menggunakan minyak dengan api sedang hingga bawang bombai mulai terlihat transparan.

3. Memasak daging kepiting

Masukkan daging kepiting, lada hitam, dan garam. Aduk sesekali, kemudian masak dengan api sedang selama 5–10 menit lagi.

4. Menyajikan

Sajikan bersama bread kind, yaitu hidangan lokal yang terdiri dari berbagai bahan pangan bertepung seperti labu kuning, labu, pisang raja, kentang, singkong, dan sukun.

5. Pilihan penyajian tambahan

Daging kepiting berbumbu juga dapat dimasukkan kembali ke dalam cangkang kepiting yang sudah dibersihkan, kemudian dipanggang. Tutup cangkang berisi daging kepiting menggunakan aluminium foil dan panggang pada suhu 175°C selama 30 menit."""

    # Periksa cache database untuk resep lainnya.
    cached_translation = get_cached_instruction_translation(
        recipe_id,
        instructions
    )

    if cached_translation:
        print(
            f"Menggunakan terjemahan instruksi dari database "
            f"(ID resep {recipe_id})."
        )
        return cached_translation

    print(f"Menerjemahkan instruksi resep ID {recipe_id}...")

    translated = translate_text(instructions)

    if not translated:
        return instructions

    if translated.strip() != instructions.strip():
        save_instruction_translation(
            recipe_id,
            instructions,
            translated
        )

    return translated


# ==========================================
# REKOMENDASI ANTI-BOSAN
# ==========================================

def get_anti_bosan_recommendations(limit=10, recent_limit=5):
    """Mengambil rekomendasi resep secara acak."""

    conn = get_connection()

    try:
        cursor = conn.cursor()

        cursor.execute("""
            SELECT recipe_id
            FROM recommendation_history
            ORDER BY selected_at DESC, id DESC
            LIMIT ?
        """, (recent_limit,))

        recent_ids = [
            row["recipe_id"]
            for row in cursor.fetchall()
        ]

        if recent_ids:
            placeholders = ",".join("?" for _ in recent_ids)

            cursor.execute(f"""
                SELECT id, name, category, image_url
                FROM recipes
                WHERE id NOT IN ({placeholders})
                ORDER BY RANDOM()
                LIMIT ?
            """, (*recent_ids, limit))

        else:
            cursor.execute("""
                SELECT id, name, category, image_url
                FROM recipes
                ORDER BY RANDOM()
                LIMIT ?
            """, (limit,))

        recommendations = cursor.fetchall()

        if not recommendations:
            cursor.execute("""
                SELECT id, name, category, image_url
                FROM recipes
                ORDER BY RANDOM()
                LIMIT ?
            """, (limit,))

            recommendations = cursor.fetchall()

        results = [dict(row) for row in recommendations]

        translation_cache = {}

        for recipe in results:
            recipe["name"] = translate_with_cache(
                recipe["name"],
                translation_cache
            )

            recipe["category"] = translate_category(
                recipe["category"]
            )

        return results

    finally:
        conn.close()


# ==========================================
# MENGAMBIL REKOMENDASI BERDASARKAN ID
# ==========================================

def get_anti_bosan_recommendations_by_ids(recipe_ids):
    """Mengambil kembali rekomendasi berdasarkan ID."""

    if not recipe_ids:
        return []

    conn = get_connection()

    try:
        cursor = conn.cursor()

        placeholders = ",".join("?" for _ in recipe_ids)

        order_conditions = " ".join(
            f"WHEN ? THEN {index}"
            for index, _ in enumerate(recipe_ids)
        )

        query = f"""
            SELECT id, name, category, image_url
            FROM recipes
            WHERE id IN ({placeholders})
            ORDER BY CASE id {order_conditions} END
        """

        cursor.execute(
            query,
            tuple(recipe_ids) + tuple(recipe_ids)
        )

        results = [dict(row) for row in cursor.fetchall()]

        translation_cache = {}

        for recipe in results:
            recipe["name"] = translate_with_cache(
                recipe["name"],
                translation_cache
            )

            recipe["category"] = translate_category(
                recipe["category"]
            )

        return results

    finally:
        conn.close()


# ==========================================
# DETAIL RESEP
# ==========================================

def get_recipe_detail(recipe_id):
    """Mengambil detail resep beserta bahan dan cara memasak."""

    conn = get_connection()

    try:
        cursor = conn.cursor()

        cursor.execute("""
            SELECT
                id,
                meal_id,
                name,
                category,
                area,
                instructions,
                image_url,
                source_url
            FROM recipes
            WHERE id = ?
        """, (recipe_id,))

        recipe = cursor.fetchone()

        if not recipe:
            return None

        recipe = dict(recipe)

    finally:
        conn.close()

    translation_cache = {}

    recipe["name"] = translate_with_cache(
        recipe["name"],
        translation_cache
    )

    recipe["category"] = translate_category(
        recipe["category"]
    )

    recipe["area"] = translate_with_cache(
        recipe["area"],
        translation_cache
    )

    recipe["instructions"] = translate_recipe_instructions(
        recipe["id"],
        recipe["instructions"]
    )

    # Ambil bahan resep.
    conn = get_connection()

    try:
        cursor = conn.cursor()

        cursor.execute("""
            SELECT
                i.name,
                ri.measure
            FROM recipe_ingredients ri
            JOIN ingredients i
                ON ri.ingredient_id = i.id
            WHERE ri.recipe_id = ?
            ORDER BY i.name
        """, (recipe_id,))

        ingredients = []

        ingredient_cache = {}

        for row in cursor.fetchall():
            name = row["name"]

            if name not in ingredient_cache:
                ingredient_cache[name] = translate_recipe_ingredient(
                    name,
                    translation_cache
                )

            ingredients.append({
                "name": ingredient_cache[name],
                "measure": translate_measure(row["measure"])
            })

        recipe["ingredients"] = ingredients

    finally:
        conn.close()

    return recipe


# ==========================================
# MENYIMPAN PILIHAN RESEP
# ==========================================

def record_recipe_selection(recipe_id):
    """Menyimpan resep yang dipilih pengguna."""

    conn = get_connection()

    try:
        cursor = conn.cursor()

        cursor.execute(
            "SELECT id FROM recipes WHERE id = ?",
            (recipe_id,)
        )

        recipe = cursor.fetchone()

        if not recipe:
            return False

        cursor.execute("""
            INSERT INTO recommendation_history (recipe_id)
            VALUES (?)
        """, (recipe_id,))

        conn.commit()

        return True

    finally:
        conn.close()


# ==========================================
# RIWAYAT RESEP
# ==========================================

def get_recent_history(limit=5):
    """Mengambil riwayat resep terakhir."""

    conn = get_connection()

    try:
        cursor = conn.cursor()

        cursor.execute("""
            SELECT
                r.id,
                r.name,
                r.category,
                r.image_url,
                h.selected_at
            FROM recommendation_history h
            JOIN recipes r
                ON h.recipe_id = r.id
            ORDER BY h.selected_at DESC, h.id DESC
            LIMIT ?
        """, (limit,))

        history = [dict(row) for row in cursor.fetchall()]

        translation_cache = {}

        for item in history:
            item["name"] = translate_with_cache(
                item["name"],
                translation_cache
            )

            item["category"] = translate_category(
                item["category"]
            )

        return history

    finally:
        conn.close()


# ==========================================
# PENGUJIAN
# ==========================================

if __name__ == "__main__":

    print("=== FOODMOOD: ANTI-BOSAN MENU ===")

    init_db()

    recommendations = get_anti_bosan_recommendations()

    print("\n=== REKOMENDASI RESEP ===")

    for index, recipe in enumerate(recommendations, start=1):
        print(f"{index}. {recipe['name']}")
        print(f"   Kategori: {recipe['category']}")
        print(f"   ID Resep: {recipe['id']}")

    if not recommendations:
        print("Belum ada data resep.")

    else:
        print("\nPilih resep yang ingin dicoba.")
        choice = input("Masukkan nomor resep (0 untuk batal): ")

        try:
            choice = int(choice)

            if choice == 0:
                print("Tidak ada resep yang dipilih.")

            elif 1 <= choice <= len(recommendations):
                selected_recipe = recommendations[choice - 1]

                success = record_recipe_selection(
                    selected_recipe["id"]
                )

                if success:
                    print(
                        f"\nResep '{selected_recipe['name']}' "
                        "berhasil disimpan ke riwayat!"
                    )
                else:
                    print("\nGagal menyimpan riwayat resep.")

            else:
                print("\nNomor pilihan tidak valid.")

        except ValueError:
            print("\nMasukkan nomor yang benar.")

    print("\n=== RIWAYAT RESEP TERAKHIR ===")

    history = get_recent_history()

    if history:
        for item in history:
            print(f"- {item['name']} ({item['category']})")
            print(f"  Dipilih: {item['selected_at']}")
    else:
        print("Belum ada riwayat resep.")

    print("\nProses Anti-Bosan Menu selesai!")
