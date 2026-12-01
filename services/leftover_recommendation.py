
from database.db import get_connection

from services.recommendation import (
    normalize_ingredient,
    translate_ingredient,
    translate_category
)

from services.recipe_similarity import get_recipe_similarity_scores
from services.translator import translate_text


DEFAULT_LIMIT = 10


def translate_ingredient_cached(name, cache):
    """Menerjemahkan bahan tanpa mengulang terjemahan yang sama."""

    if not name:
        return name

    if name not in cache:
        cache[name] = translate_ingredient(name)

    return cache[name] or name


def recommend_by_leftovers(leftover_ingredients, limit=DEFAULT_LIMIT):
    """
    Merekomendasikan resep berdasarkan bahan sisa yang dapat dimanfaatkan.

    Ranking menggabungkan:
    - Jumlah bahan sisa yang digunakan.
    - Skor TF-IDF dan cosine similarity.
    - Persentase pemanfaatan bahan sisa.
    - Persentase kecocokan bahan resep.

    Jika model ML tidak tersedia, sistem menggunakan ranking lama.
    """

    if not leftover_ingredients:
        return []

    try:
        limit = max(1, int(limit))
    except (TypeError, ValueError):
        limit = DEFAULT_LIMIT

    available_ingredients = {
        normalize_ingredient(item)
        for item in leftover_ingredients
        if item and str(item).strip()
    }

    if not available_ingredients:
        return []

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
                i.name AS ingredient_name
            FROM recipes r
            JOIN recipe_ingredients ri
                ON r.id = ri.recipe_id
            JOIN ingredients i
                ON ri.ingredient_id = i.id
        """)

        recipes = {}

        # Mengelompokkan bahan berdasarkan resep.
        for row in cursor.fetchall():
            recipe_id = row["id"]

            if recipe_id not in recipes:
                recipes[recipe_id] = {
                    "id": recipe_id,
                    "meal_id": row["meal_id"],
                    "name": row["name"],
                    "category": row["category"],
                    "area": row["area"],
                    "image_url": row["image_url"],
                    "ingredients": set()
                }

            recipes[recipe_id]["ingredients"].add(
                normalize_ingredient(row["ingredient_name"])
            )

        # Menghitung kemiripan ML untuk seluruh resep.
        # Jika gagal, fungsi akan mengembalikan dict kosong.
        similarity_scores = get_recipe_similarity_scores(
            available_ingredients,
            normalize_ingredient
        )

        ml_available = bool(similarity_scores)

        recommendations = []
        total_leftovers = len(available_ingredients)

        # Menghitung kecocokan bahan setiap resep.
        for recipe in recipes.values():
            recipe_ingredients = recipe["ingredients"]

            if not recipe_ingredients:
                continue

            used_leftovers = (
                recipe_ingredients & available_ingredients
            )

            used_count = len(used_leftovers)

            if used_count == 0:
                continue

            utilization_percentage = (
                used_count / total_leftovers
            ) * 100

            match_percentage = (
                used_count / len(recipe_ingredients)
            ) * 100

            similarity_score = similarity_scores.get(
                recipe["id"],
                0.0
            )

            if ml_available:
                # ML 60%, pemanfaatan bahan sisa 25%,
                # dan kecocokan bahan resep 15%.
                priority_score = (
                    similarity_score * 60
                    + utilization_percentage * 0.25
                    + match_percentage * 0.15
                )
            else:
                # Ranking lama sebagai fallback.
                priority_score = (
                    utilization_percentage
                    + match_percentage
                )

            recommendations.append({
                "id": recipe["id"],
                "meal_id": recipe["meal_id"],
                "name": recipe["name"],
                "category": recipe["category"],
                "area": recipe["area"],
                "image_url": recipe["image_url"],
                "used_count": used_count,
                "total_leftovers": total_leftovers,
                "utilization_percentage": round(
                    utilization_percentage, 2
                ),
                "match_percentage": round(
                    match_percentage, 2
                ),
                "similarity_score": round(
                    similarity_score, 4
                ),
                "ml_enabled": ml_available,
                "priority_score": round(
                    priority_score, 2
                ),
                "used_ingredients": sorted(used_leftovers),
                "unused_leftovers": sorted(
                    available_ingredients - recipe_ingredients
                ),
                "missing_ingredients": sorted(
                    recipe_ingredients - available_ingredients
                )
            })

        # Jumlah bahan sisa yang digunakan tetap menjadi prioritas utama.
        # ML membantu mengurutkan resep dengan jumlah penggunaan yang sama.
        if ml_available:
            recommendations.sort(
                key=lambda item: (
                    item["used_count"],
                    item["priority_score"],
                    item["utilization_percentage"],
                    item["match_percentage"]
                ),
                reverse=True
            )
        else:
            # Mempertahankan urutan ranking lama jika ML gagal.
            recommendations.sort(
                key=lambda item: (
                    item["used_count"],
                    item["utilization_percentage"],
                    item["match_percentage"]
                ),
                reverse=True
            )

        # Mengambil resep terbaik sebelum diterjemahkan.
        recommendations = recommendations[:limit]

        ingredient_cache = {}

        # Menerjemahkan informasi resep.
        for recipe in recommendations:
            recipe["name"] = (
                translate_text(recipe["name"])
                or recipe["name"]
            )

            recipe["category"] = translate_category(
                recipe["category"]
            )

            if recipe["area"]:
                recipe["area"] = (
                    translate_text(recipe["area"])
                    or recipe["area"]
                )

            recipe["used_ingredients"] = sorted([
                translate_ingredient_cached(
                    item,
                    ingredient_cache
                )
                for item in recipe["used_ingredients"]
            ])

            recipe["unused_leftovers"] = sorted([
                translate_ingredient_cached(
                    item,
                    ingredient_cache
                )
                for item in recipe["unused_leftovers"]
            ])

            recipe["missing_ingredients"] = sorted([
                translate_ingredient_cached(
                    item,
                    ingredient_cache
                )
                for item in recipe["missing_ingredients"]
            ])

        return recommendations

    finally:
        conn.close()


if __name__ == "__main__":

    print("=== FOODMOOD: REKOMENDASI BAHAN SISA ===")

    input_bahan = input(
        "\nMasukkan bahan makanan yang tersedia "
        "(pisahkan dengan koma): "
    )

    bahan_sisa = [
        bahan.strip()
        for bahan in input_bahan.split(",")
        if bahan.strip()
    ]

    hasil = recommend_by_leftovers(bahan_sisa)

    print(f"\nBahan tersisa: {', '.join(bahan_sisa)}")
    print(f"Total resep ditampilkan: {len(hasil)}")

    if not hasil:
        print("\nBelum ditemukan resep yang sesuai.")

    for index, recipe in enumerate(hasil, start=1):
        print(f"\n{index}. {recipe['name']}")
        print(f"Kategori: {recipe['category']}")

        print(
            f"Bahan sisa terpakai: "
            f"{recipe['used_count']} dari "
            f"{recipe['total_leftovers']}"
        )

        print(
            f"Persentase pemanfaatan bahan sisa: "
            f"{recipe['utilization_percentage']}%"
        )

        print(
            f"Kecocokan bahan resep: "
            f"{recipe['match_percentage']}%"
        )

        if recipe["ml_enabled"]:
            print(
                f"Kemiripan bahan (ML): "
                f"{recipe['similarity_score'] * 100:.2f}%"
            )

        print("Bahan sisa yang digunakan:")
        for bahan in recipe["used_ingredients"]:
            print(f"- {bahan}")

        print("Bahan sisa yang belum digunakan:")
        for bahan in recipe["unused_leftovers"]:
            print(f"- {bahan}")

        print("Bahan resep yang masih dibutuhkan:")
        for bahan in recipe["missing_ingredients"]:
            print(f"- {bahan}")
