
from database.db import get_connection
from services.recommendation import (
    normalize_ingredient,
    MIN_MATCHED_INGREDIENTS,
    MIN_MATCH_PERCENTAGE,
    CATEGORY_BONUS,
)
from services.recipe_similarity import get_recipe_similarity_scores


LIMIT = 10

BAHAN_INGREDIENT_MATCHER = [
    "Ayam",
    "Bawang putih",
    "Kentang",
    "Susu",
]

BAHAN_SMART_LEFTOVER = [
    ["Ayam", "Tepung", "Telur"],
    ["Kentang", "Wortel", "Bawang bombai"],
]


def load_recipes():
    """Mengambil data resep dan bahan dari database."""

    conn = get_connection()

    try:
        cursor = conn.cursor()

        cursor.execute("""
            SELECT
                r.id,
                r.name,
                r.category,
                i.name AS ingredient_name
            FROM recipes r
            LEFT JOIN recipe_ingredients ri
                ON r.id = ri.recipe_id
            LEFT JOIN ingredients i
                ON ri.ingredient_id = i.id
            ORDER BY r.id
        """)

        recipes = {}

        for row in cursor.fetchall():
            recipe_id = row["id"]

            if recipe_id not in recipes:
                recipes[recipe_id] = {
                    "id": recipe_id,
                    "name": row["name"],
                    "category": row["category"],
                    "ingredients": set(),
                }

            if row["ingredient_name"]:
                ingredient = normalize_ingredient(
                    row["ingredient_name"]
                )

                if ingredient:
                    recipes[recipe_id]["ingredients"].add(
                        ingredient
                    )

        return list(recipes.values())

    finally:
        conn.close()


def compare_ingredient_matcher(recipes, ingredients):
    """Membandingkan ranking lama dan ranking ML."""

    available = {
        normalize_ingredient(item)
        for item in ingredients
        if item and str(item).strip()
    }

    similarity_scores = get_recipe_similarity_scores(
        available,
        normalize_ingredient,
    )

    ml_available = bool(similarity_scores)

    old_results = []
    ml_results = []

    for recipe in recipes:
        recipe_ingredients = recipe["ingredients"]

        if not recipe_ingredients:
            continue

        matched = available & recipe_ingredients
        matched_count = len(matched)

        match_percentage = (
            matched_count / len(recipe_ingredients)
        ) * 100

        if matched_count < MIN_MATCHED_INGREDIENTS:
            continue

        if match_percentage < MIN_MATCH_PERCENTAGE:
            continue

        category_bonus = (
            CATEGORY_BONUS if recipe["category"] else 0
        )

        similarity = similarity_scores.get(recipe["id"], 0)

        old_score = match_percentage + category_bonus

        ml_score = (
            similarity * 60
            + match_percentage * 0.40
            + category_bonus
            if ml_available
            else old_score
        )

        old_results.append({
            **recipe,
            "score": old_score,
        })

        ml_results.append({
            **recipe,
            "score": ml_score,
            "similarity": similarity,
        })

    old_results.sort(
        key=lambda item: item["score"],
        reverse=True,
    )

    ml_results.sort(
        key=lambda item: item["score"],
        reverse=True,
    )

    return old_results[:LIMIT], ml_results[:LIMIT], ml_available


def compare_smart_leftover(recipes, ingredients):
    """Membandingkan ranking lama dan ranking ML."""

    available = {
        normalize_ingredient(item)
        for item in ingredients
        if item and str(item).strip()
    }

    if not available:
        return [], [], False

    similarity_scores = get_recipe_similarity_scores(
        available,
        normalize_ingredient,
    )

    ml_available = bool(similarity_scores)

    old_results = []
    ml_results = []

    for recipe in recipes:
        recipe_ingredients = recipe["ingredients"]

        if not recipe_ingredients:
            continue

        used_count = len(
            available & recipe_ingredients
        )

        if used_count == 0:
            continue

        utilization = (
            used_count / len(available)
        ) * 100

        match_percentage = (
            used_count / len(recipe_ingredients)
        ) * 100

        similarity = similarity_scores.get(recipe["id"], 0)

        old_score = utilization + match_percentage

        ml_score = (
            similarity * 60
            + utilization * 0.25
            + match_percentage * 0.15
            if ml_available
            else old_score
        )

        old_results.append({
            **recipe,
            "used_count": used_count,
            "utilization": utilization,
            "match_percentage": match_percentage,
            "score": old_score,
        })

        ml_results.append({
            **recipe,
            "used_count": used_count,
            "utilization": utilization,
            "match_percentage": match_percentage,
            "similarity": similarity,
            "score": ml_score,
        })

    old_results.sort(
        key=lambda item: (
            item["used_count"],
            item["utilization"],
            item["match_percentage"],
        ),
        reverse=True,
    )

    ml_results.sort(
        key=lambda item: (
            item["used_count"],
            item["score"],
            item["utilization"],
            item["match_percentage"],
        ),
        reverse=True,
    )

    return old_results[:LIMIT], ml_results[:LIMIT], ml_available


def show_results(title, old_results, ml_results, ml_available):
    """Menampilkan hasil perbandingan ranking."""

    print("\n" + "=" * 65)
    print(title)
    print("=" * 65)

    print(
        "Status ML:",
        "Aktif" if ml_available else "Tidak aktif",
    )

    print("\nRANKING LAMA")

    for index, recipe in enumerate(old_results, start=1):
        print(
            f"{index}. {recipe['name']} "
            f"| Skor: {recipe['score']:.2f}"
        )

    print("\nRANKING DENGAN ML")

    for index, recipe in enumerate(ml_results, start=1):
        similarity = recipe.get("similarity", 0) * 100

        print(
            f"{index}. {recipe['name']} "
            f"| Skor: {recipe['score']:.2f} "
            f"| Similarity: {similarity:.2f}%"
        )

    old_positions = {
        recipe["id"]: index
        for index, recipe in enumerate(old_results, start=1)
    }

    ml_positions = {
        recipe["id"]: index
        for index, recipe in enumerate(ml_results, start=1)
    }

    print("\nPERUBAHAN PERINGKAT")

    for recipe in ml_results:
        recipe_id = recipe["id"]

        if recipe_id not in old_positions:
            continue

        old_rank = old_positions[recipe_id]
        new_rank = ml_positions[recipe_id]

        print(
            f"- {recipe['name']}: "
            f"#{old_rank} menjadi #{new_rank}"
        )


def main():
    print("FOODMOOD - PENGUJIAN PERBANDINGAN RANKING ML")

    recipes = load_recipes()

    print(f"Total resep dalam database: {len(recipes)}")

    old_results, ml_results, ml_available = (
        compare_ingredient_matcher(
            recipes,
            BAHAN_INGREDIENT_MATCHER,
        )
    )

    show_results(
        "INGREDIENT MATCHER",
        old_results,
        ml_results,
        ml_available,
    )

    for ingredients in BAHAN_SMART_LEFTOVER:
        old_results, ml_results, ml_available = (
            compare_smart_leftover(
                recipes,
                ingredients,
            )
        )

        show_results(
            "SMART LEFTOVER: " + ", ".join(ingredients),
            old_results,
            ml_results,
            ml_available,
        )


if __name__ == "__main__":
    main()
