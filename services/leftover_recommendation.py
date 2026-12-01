
from database.db import get_connection

from services.recommendation import (
    normalize_ingredient,
    translate_ingredient,
    translate_category
)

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
    Merekomendasikan resep berdasarkan jumlah bahan sisa
    yang dapat dimanfaatkan.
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
                "match_percentage": round(match_percentage, 2),
                "used_ingredients": sorted(used_leftovers),
                "unused_leftovers": sorted(
                    available_ingredients - recipe_ingredients
                ),
                "missing_ingredients": sorted(
                    recipe_ingredients - available_ingredients
                )
            })

        # Mengurutkan resep berdasarkan hasil terbaik.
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
                translate_ingredient_cached(item, ingredient_cache)
                for item in recipe["used_ingredients"]
            ])

            recipe["unused_leftovers"] = sorted([
                translate_ingredient_cached(item, ingredient_cache)
                for item in recipe["unused_leftovers"]
            ])

            recipe["missing_ingredients"] = sorted([
                translate_ingredient_cached(item, ingredient_cache)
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

        print("Bahan sisa yang digunakan:")
        for bahan in recipe["used_ingredients"]:
            print(f"- {bahan}")

        print("Bahan sisa yang belum digunakan:")
        for bahan in recipe["unused_leftovers"]:
            print(f"- {bahan}")

        print("Bahan resep yang masih dibutuhkan:")
        for bahan in recipe["missing_ingredients"]:
            print(f"- {bahan}")
