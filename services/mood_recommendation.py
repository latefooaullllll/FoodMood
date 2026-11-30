
from database.db import get_connection
from services.translator import translate_text


# Pilihan mood dalam Bahasa Indonesia
AVAILABLE_MOODS = [
    "pedas",
    "manis",
    "berkuah",
    "ringan"
]


# Jumlah rekomendasi yang ditampilkan
DEFAULT_LIMIT = 10


# Terjemahan kategori resep
KATEGORI_INDONESIA = {
    "chicken": "Ayam",
    "beef": "Daging sapi",
    "seafood": "Hidangan laut",
    "side": "Hidangan pendamping",
    "vegetarian": "Vegetarian",
    "starter": "Hidangan pembuka",
    "dessert": "Hidangan penutup",
    "pork": "Daging babi",
    "vegan": "Nabati",
    "breakfast": "Sarapan",
    "lamb": "Daging domba",
    "goat": "Daging kambing",
    "pasta": "Pasta",
    "miscellaneous": "Lain-lain"
}


def translate_category(category):
    """Menerjemahkan kategori menggunakan kamus lokal."""

    if not category:
        return "Tidak diketahui"

    original = str(category).strip()
    normalized = original.lower()

    translated = KATEGORI_INDONESIA.get(normalized)

    if translated:
        return translated

    result = translate_text(original)

    return result


def recommend_by_mood(mood, limit=DEFAULT_LIMIT):
    """Mengambil rekomendasi resep berdasarkan mood pengguna."""

    mood = str(mood or "").strip().lower()

    if mood not in AVAILABLE_MOODS:
        return []

    try:
        limit = max(1, int(limit))
    except (TypeError, ValueError):
        limit = DEFAULT_LIMIT

    conn = get_connection()

    try:
        cursor = conn.cursor()

        cursor.execute("""
            SELECT
                r.id,
                r.meal_id,
                r.name,
                r.category,
                r.area,
                r.image_url,
                rt.tag AS mood
            FROM recipes r
            JOIN recipe_tags rt
                ON r.id = rt.recipe_id
            WHERE LOWER(rt.tag) = ?
            ORDER BY r.name
            LIMIT ?
        """, (mood, limit))

        rows = cursor.fetchall()

        recommendations = []

        for row in rows:
            recommendations.append({
                "id": row["id"],
                "meal_id": row["meal_id"],
                "name": translate_text(row["name"]),
                "category": translate_category(row["category"]),
                "area": translate_text(row["area"]) if row["area"] else "",
                "image_url": row["image_url"],
                "mood": row["mood"].capitalize()
            })

        return recommendations

    finally:
        conn.close()


if __name__ == "__main__":
    print("=== FOODMOOD: REKOMENDASI BERDASARKAN MOOD ===")

    print("\nPilihan mood:")

    for index, mood in enumerate(AVAILABLE_MOODS, start=1):
        print(f"{index}. {mood.capitalize()}")

    pilihan = input("\nPilih mood (1-4): ").strip()

    mood_options = {
        "1": "pedas",
        "2": "manis",
        "3": "berkuah",
        "4": "ringan"
    }

    if pilihan not in mood_options:
        print("Pilihan tidak valid.")

    else:
        mood = mood_options[pilihan]
        hasil = recommend_by_mood(mood)

        print(f"\n=== REKOMENDASI MOOD: {mood.upper()} ===")
        print(f"Total resep ditampilkan: {len(hasil)}")

        for index, recipe in enumerate(hasil, start=1):
            print(f"\n{index}. {recipe['name']}")
            print(f"Kategori: {recipe['category']}")
            print(f"Asal: {recipe['area']}")
            print(f"Mood: {recipe['mood']}")
