
import requests

from database.db import get_connection


# Konfigurasi API TheMealDB.
BASE_URL = "https://www.themealdb.com/api/json/v1/1"
REQUEST_TIMEOUT = 20


def get_categories():
    """Mengambil seluruh kategori resep dari TheMealDB."""
    response = requests.get(
        f"{BASE_URL}/list.php",
        params={"c": "list"},
        timeout=REQUEST_TIMEOUT
    )
    response.raise_for_status()

    data = response.json()
    return data.get("meals") or []


def get_meals_by_category(category):
    """Mengambil daftar resep berdasarkan kategori."""
    response = requests.get(
        f"{BASE_URL}/filter.php",
        params={"c": category},
        timeout=REQUEST_TIMEOUT
    )
    response.raise_for_status()

    data = response.json()
    return data.get("meals") or []


def get_meal_detail(meal_id):
    """Mengambil detail satu resep berdasarkan ID."""
    response = requests.get(
        f"{BASE_URL}/lookup.php",
        params={"i": meal_id},
        timeout=REQUEST_TIMEOUT
    )
    response.raise_for_status()

    data = response.json()
    meals = data.get("meals")

    return meals[0] if meals else None


def save_meal(meal):
    """Menyimpan data resep dan bahan makanan ke SQLite."""
    if not meal or not meal.get("idMeal"):
        raise ValueError("Data resep tidak memiliki ID yang valid.")

    conn = get_connection()

    try:
        cursor = conn.cursor()

        # Menyimpan informasi resep.
        cursor.execute("""
            INSERT OR IGNORE INTO recipes
            (meal_id, name, category, area, instructions, image_url, source_url)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            meal.get("idMeal"),
            meal.get("strMeal"),
            meal.get("strCategory"),
            meal.get("strArea"),
            meal.get("strInstructions"),
            meal.get("strMealThumb"),
            meal.get("strSource")
        ))

        # Mengambil ID resep dari database.
        cursor.execute(
            "SELECT id FROM recipes WHERE meal_id = ?",
            (meal.get("idMeal"),)
        )

        recipe = cursor.fetchone()

        if not recipe:
            raise ValueError("Resep gagal ditemukan setelah disimpan.")

        recipe_id = recipe["id"]

        # Menyimpan bahan makanan dan hubungannya dengan resep.
        for i in range(1, 21):
            ingredient = meal.get(f"strIngredient{i}")
            measure = meal.get(f"strMeasure{i}")

            if not ingredient or not ingredient.strip():
                continue

            ingredient = ingredient.strip()
            measure = (measure or "").strip()

            cursor.execute("""
                INSERT OR IGNORE INTO ingredients (name)
                VALUES (?)
            """, (ingredient,))

            cursor.execute(
                "SELECT id FROM ingredients WHERE name = ?",
                (ingredient,)
            )

            ingredient_data = cursor.fetchone()

            if not ingredient_data:
                continue

            cursor.execute("""
                INSERT OR IGNORE INTO recipe_ingredients
                (recipe_id, ingredient_id, measure)
                VALUES (?, ?, ?)
            """, (
                recipe_id,
                ingredient_data["id"],
                measure
            ))

        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


def import_recipes(category):
    """Mengambil dan menyimpan resep dari satu kategori."""
    print(f"\nMengambil resep kategori: {category}")

    meals = get_meals_by_category(category)

    if not meals:
        print("Tidak ada resep yang ditemukan.")
        return 0

    total_processed = 0

    for item in meals:
        detail = get_meal_detail(item["idMeal"])

        if detail:
            save_meal(detail)
            total_processed += 1
            print(f"Berhasil memproses: {detail['strMeal']}")

    print(f"Total resep diproses dari {category}: {total_processed}")

    return total_processed


def import_all_categories():
    """Mengambil dan menyimpan resep dari seluruh kategori."""
    print("Mengambil seluruh kategori dari TheMealDB...")

    try:
        categories = get_categories()

    except requests.RequestException as error:
        print(f"Gagal mengambil daftar kategori: {error}")
        return

    if not categories:
        print("Kategori tidak ditemukan.")
        return

    print(f"\nDitemukan {len(categories)} kategori resep.")

    total_processed = 0

    for category_data in categories:
        category = category_data["strCategory"]

        try:
            total_processed += import_recipes(category)

        except requests.RequestException as error:
            print(f"Gagal mengambil kategori {category}: {error}")

        except (ValueError, KeyError, TypeError) as error:
            print(f"Gagal memproses kategori {category}: {error}")

    print("\n===================================")
    print("PROSES IMPORT SELURUH KATEGORI SELESAI")
    print(f"Jumlah kategori : {len(categories)}")
    print(f"Total diproses  : {total_processed}")
    print("===================================")


if __name__ == "__main__":
    import_all_categories()
