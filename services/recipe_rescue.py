
import re
from difflib import SequenceMatcher

from database.db import get_connection

from services.recommendation import (
    translate_ingredient,
    translate_category
)

from services.translator import (
    translate_text,
    translate_to_english
)


# =========================================================
# PADANAN NAMA BAHAN
# =========================================================

INGREDIENT_ALIASES = {
    # Ayam
    "ayam": "chicken",
    "daging ayam": "chicken",
    "paha ayam": "chicken",
    "dada ayam": "chicken",
    "sayap ayam": "chicken",
    "kaki ayam": "chicken",
    "chicken thigh": "chicken",
    "chicken thighs": "chicken",
    "chicken breast": "chicken",
    "chicken breasts": "chicken",
    "chicken wing": "chicken",
    "chicken wings": "chicken",
    "chicken leg": "chicken",
    "chicken legs": "chicken",
    "drumstick": "chicken",
    "drumsticks": "chicken",

    # Daging sapi
    "daging sapi": "beef",
    "sapi": "beef",
    "beef": "beef",
    "daging sapi cincang": "beef",
    "daging sapi giling": "beef",
    "daging sapi cincang tanpa lemak": "beef",
    "fillet daging sapi": "beef",
    "minced beef": "beef",
    "lean minced beef": "beef",
    "ground beef": "beef",
    "beef mince": "beef",
    "beef fillet": "beef",
    "steak daging sapi": "beef",

    # Bawang
    "bawang bombai": "onion",
    "bawang bombay": "onion",
    "onion": "onion",
    "onions": "onion",
    "bawang merah": "shallot",
    "shallot": "shallot",
    "shallots": "shallot",
    "bawang putih": "garlic",
    "garlic cloves": "garlic",
    "cloves garlic": "garlic",

    # Sayuran dan bahan umum
    "kentang": "potato",
    "potato": "potato",
    "potatoes": "potato",
    "telur": "egg",
    "telur ayam": "egg",
    "egg": "egg",
    "eggs": "egg",
    "tomat": "tomato",
    "tomato": "tomato",
    "tomatoes": "tomato",
    "wortel": "carrot",
    "carrot": "carrot",
    "carrots": "carrot",
    "mentega": "butter",
    "margarin": "margarine",

    # Pisang
    "pisang": "banana",
    "banana": "banana",
    "bananas": "banana",

    # Minyak
    "minyak": "oil",
    "minyak goreng": "oil",
    "minyak sayur": "oil",
    "oil": "oil",
    "vegetable oil": "oil",
    "sunflower oil": "oil",
    "minyak bunga matahari": "oil",
    "minyak zaitun": "olive oil",
    "olive oil": "olive oil",

    # Kacang pecan
    "kacang pecan": "pecan nuts",
    "pecan": "pecan nuts",
    "pecans": "pecan nuts",
    "pecan nut": "pecan nuts",
    "pecan nuts": "pecan nuts",

    # Rasberi
    "rasberi": "raspberry",
    "raspberry": "raspberry",
    "raspberries": "raspberry",

    # Vanila
    "ekstrak vanila": "vanilla extract",
    "ekstrak vanilla": "vanilla extract",
    "vanilla extract": "vanilla extract",
    "vanilla essence": "vanilla extract",
    "esens vanila": "vanilla extract",

    # Baking powder dan bahan pengembang
    "baking powder": "baking powder",
    "bubuk pengembang": "baking powder",
    "baking soda": "baking soda",
    "soda kue": "baking soda",
    "cream of tartar": "cream of tartar",

    # Kecap
    "kecap": "soy sauce",
    "kecap asin": "soy sauce",
    "soy sauce": "soy sauce",
    "soya sauce": "soy sauce",
    "kecap manis": "sweet soy sauce",
    "sweet soy sauce": "sweet soy sauce",

    # Susu
    "susu": "milk",
    "almond milk": "milk",
    "soy milk": "milk",
    "oat milk": "milk",
    "whole milk": "milk",
    "evaporated milk": "milk",

    # Tepung
    "tepung": "flour",
    "tepung terigu": "flour",
    "tepung pengembang": "flour",
    "tepung serbaguna": "flour",
    "plain flour": "flour",
    "self raising flour": "flour",
    "self-raising flour": "flour",
    "all purpose flour": "flour",
    "all-purpose flour": "flour",
    "wheat flour": "flour",

    # Gula
    "gula": "sugar",
    "gula merah": "sugar",
    "gula kelapa": "sugar",
    "gula putih": "sugar",
    "coconut sugar": "sugar",
    "palm sugar": "sugar",
    "white sugar": "sugar",
    "brown sugar": "sugar",

    # Bahan lainnya
    "jeruk nipis": "lime",
    "zaitun hijau": "green olives",
    "zaitun hitam": "black olives",
    "keju parmesan": "parmesan cheese",
    "daun bawang": "spring onions",
    "nasi": "rice",
    "beras": "rice"
}


# =========================================================
# KELOMPOK BAHAN
# =========================================================

INGREDIENT_FAMILIES = {
    "flour": {
        "flour", "plain flour", "self raising flour",
        "all purpose flour", "wheat flour"
    },
    "sugar": {
        "sugar", "white sugar", "brown sugar",
        "coconut sugar", "palm sugar"
    },
    "milk": {
        "milk", "almond milk", "soy milk",
        "oat milk", "whole milk", "evaporated milk"
    },
    "beef": {
        "beef", "minced beef", "ground beef",
        "lean minced beef", "beef mince", "beef fillet"
    },
    "chicken": {
        "chicken", "chicken breast", "chicken thigh",
        "chicken wing", "chicken leg", "drumstick"
    }
}


# =========================================================
# NAMA BAHAN DALAM BAHASA INDONESIA
# =========================================================

TERJEMAHAN_BAHAN = {
    "chicken": "Ayam",
    "beef": "Daging sapi",
    "garlic": "Bawang putih",
    "onion": "Bawang bombai",
    "shallot": "Bawang merah",
    "potato": "Kentang",
    "green olives": "Zaitun hijau",
    "black olives": "Zaitun hitam",
    "olive oil": "Minyak zaitun",
    "sunflower oil": "Minyak bunga matahari",
    "vegetable oil": "Minyak sayur",
    "oil": "Minyak",
    "paprika": "Paprika",
    "smoked paprika": "Paprika asap",
    "roasted pepper": "Paprika panggang",
    "tinned tomatoes": "Tomat kalengan",
    "tomato": "Tomat",
    "garlic powder": "Bubuk bawang putih",
    "flour": "Tepung",
    "plain flour": "Tepung terigu",
    "self raising flour": "Tepung pengembang",
    "self-raising flour": "Tepung pengembang",
    "all purpose flour": "Tepung serbaguna",
    "margarine": "Margarin",
    "butter": "Mentega",
    "melted butter": "Mentega cair",
    "milk": "Susu",
    "almond milk": "Susu almond",
    "soy milk": "Susu kedelai",
    "oat milk": "Susu oat",
    "lemon": "Lemon",
    "lime": "Jeruk nipis",
    "egg": "Telur",
    "carrot": "Wortel",
    "sugar": "Gula",
    "white sugar": "Gula putih",
    "brown sugar": "Gula merah",
    "coconut sugar": "Gula kelapa",
    "spring onions": "Daun bawang",
    "soy sauce": "Kecap",
    "sweet soy sauce": "Kecap manis",
    "salt": "Garam",
    "pepper": "Lada",
    "ginger": "Jahe",
    "ground ginger": "Jahe bubuk",
    "rice": "Beras atau nasi",
    "peas": "Kacang polong",
    "canola oil": "Minyak kanola",
    "sesame oil": "Minyak wijen",
    "sesame seed oil": "Minyak wijen",
    "baking powder": "Baking powder",
    "baking soda": "Soda kue",
    "cream of tartar": "Cream of tartar",
    "baking soda and cream of tartar": "Soda kue dan cream of tartar",
    "cocoa": "Kakao",
    "cocoa powder": "Bubuk kakao",
    "vanilla": "Vanila",
    "vanilla extract": "Ekstrak vanila",
    "banana": "Pisang",
    "pecan nuts": "Kacang pecan",
    "raspberry": "Rasberi",
    "applesauce": "Saus apel",
    "walnuts": "Kacang kenari",
    "almonds": "Kacang almond",
    "strawberries": "Stroberi",
    "blueberries": "Bluberi",
    "water": "Air"
}


# =========================================================
# ALTERNATIF BAHAN
# =========================================================

INGREDIENT_ALTERNATIVES = {
    "butter": ["margarine"],
    "milk": ["soy milk", "oat milk"],
    "double cream": ["heavy cream", "cooking cream"],
    "olive oil": ["sunflower oil", "vegetable oil"],
    "sunflower oil": ["vegetable oil"],
    "vegetable oil": ["sunflower oil"],
    "oil": ["melted butter", "margarine"],
    "paprika": ["smoked paprika", "chili powder"],
    "green olives": ["black olives"],
    "onion": ["shallot"],
    "garlic": ["garlic powder"],
    "lemon": ["lime"],
    "lime": ["lemon"],
    "flour": ["plain flour", "all purpose flour"],
    "brown sugar": ["white sugar"],
    "white sugar": ["brown sugar"],
    "chicken stock": ["chicken stock cube"],
    "chicken stock cube": ["chicken stock"],
    "tomato puree": ["tomato paste"],
    "tomato paste": ["tomato puree"],
    "sour cream": ["plain yogurt"],
    "fresh cream": ["cooking cream"],
    "parmesan cheese": ["cheddar cheese"],
    "spring onions": ["chives"],

    # Alternatif untuk Banana Pancakes
    "banana": ["applesauce"],

    # Baking powder dapat diganti dengan kombinasi soda kue
    # dan cream of tartar, bukan soda kue saja.
    "baking powder": [
        "baking soda and cream of tartar"
    ],

    "pecan nuts": ["walnuts", "almonds"],
    "raspberry": ["strawberries", "blueberries"],
    "vanilla extract": ["vanilla essence"]
}


# =========================================================
# PADANAN NAMA RESEP INDONESIA DAN INGGRIS
# =========================================================

RECIPE_PHRASE_ALIASES = {
    "nasi goreng ayam": "chicken fried rice",
    "ayam goreng": "fried chicken",
    "ayam panggang": "roast chicken",
    "ayam bakar": "grilled chicken",
    "sup ayam": "chicken soup",
    "sop ayam": "chicken soup",
    "ikan goreng": "fried fish",
    "ikan bakar": "grilled fish",
    "telur goreng": "fried egg",
    "kentang goreng": "french fries",
    "mie goreng": "fried noodles",
    "mi goreng": "fried noodles",
    "spageti bolognese": "spaghetti bolognese",
    "spaghetti bolognese": "spaghetti bolognese",
    "daging sapi stroganoff": "beef stroganoff",
    "stroganoff sapi": "beef stroganoff",
    "panekuk": "pancake",
    "kue cokelat": "chocolate cake",
    "kue coklat": "chocolate cake",
    "udang saus bawang putih": "garlic prawns",
    "udang bawang putih": "garlic prawns",
    "salad buah": "fruit salad",
    "sup sayuran": "vegetable soup",
    "lasagna": "lasagna"
}


RECIPE_WORD_ALIASES = {
    "spageti": "spaghetti",
    "panekuk": "pancake",
    "pancakes": "pancake",
    "udang": "prawn",
    "shrimp": "prawn",
    "prawns": "prawn",
    "garlicky": "garlic",
    "saus": "sauce",
    "buah": "fruit",
    "sayuran": "vegetable",
    "sayur": "vegetable",
    "daging": "meat",
    "sapi": "beef",
    "ayam": "chicken",
    "ikan": "fish",
    "telur": "egg",
    "mie": "noodle",
    "mi": "noodle",
    "kentang": "potato",
    "keju": "cheese",
    "sup": "soup",
    "sop": "soup",
    "roti": "bread",
    "kue": "cake",
    "cokelat": "chocolate",
    "coklat": "chocolate",
    "panggang": "roast",
    "bakar": "grilled",
    "goreng": "fried",
    "nasi": "rice",
    "beras": "rice",
    "bolognese": "bolognese"
}


RECIPE_STOP_WORDS = {
    "dan", "dengan", "yang", "untuk", "di", "ke",
    "the", "a", "an", "and", "with", "of", "in",
    "recipe", "menu", "masakan", "hidangan"
}


STOP_WORDS = {
    "i", "want", "to", "make", "please",
    "recipe", "for", "how", "the", "a",
    "an", "of", "me", "would", "like"
}


INVALID_NAME_PREFIXES = (
    "i want ",
    "i want to ",
    "i would like ",
    "please make ",
    "make me ",
    "recipe for ",
    "how to make "
)


# =========================================================
# NORMALISASI TEKS DAN BAHAN
# =========================================================

def clean_text(value):
    if not value:
        return ""

    value = str(value).lower().strip()
    value = value.replace("&", " and ")
    value = value.replace("-", " ")
    value = re.sub(r"[^\w\s]", " ", value)
    value = re.sub(r"\s+", " ", value)

    return value.strip()


def normalize_ingredient(name):
    normalized = clean_text(name)

    if not normalized:
        return ""

    if normalized in INGREDIENT_ALIASES:
        return INGREDIENT_ALIASES[normalized]

    descriptors = {
        "cincang",
        "giling",
        "digiling",
        "tanpa lemak",
        "lean",
        "minced",
        "ground",
        "chopped",
        "diced",
        "fillet",
        "fresh",
        "segar"
    }

    words = normalized.split()
    filtered_words = []
    index = 0

    while index < len(words):
        matched_descriptor = False

        if index + 1 < len(words):
            two_words = " ".join(words[index:index + 2])

            if two_words in descriptors:
                index += 2
                matched_descriptor = True

        if matched_descriptor:
            continue

        if words[index] in descriptors:
            index += 1
            continue

        filtered_words.append(words[index])
        index += 1

    simplified = " ".join(filtered_words).strip()

    if simplified in INGREDIENT_ALIASES:
        return INGREDIENT_ALIASES[simplified]

    return INGREDIENT_ALIASES.get(simplified, simplified)


def get_ingredient_family(name):
    normalized = normalize_ingredient(name)

    if not normalized:
        return ""

    for family, variations in INGREDIENT_FAMILIES.items():
        cleaned_variations = {
            clean_text(item) for item in variations
        }

        if normalized in cleaned_variations or normalized == family:
            return family

    return normalized


def ingredient_matches(recipe_ingredient, available_ingredients):
    recipe_name = normalize_ingredient(recipe_ingredient)

    if not recipe_name:
        return False

    recipe_family = get_ingredient_family(recipe_ingredient)

    for available in available_ingredients:
        available_name = normalize_ingredient(available)

        if not available_name:
            continue

        if recipe_name == available_name:
            return True

        available_family = get_ingredient_family(available)

        if recipe_family == available_family:
            return True

    return False


# =========================================================
# TERJEMAHAN NAMA BAHAN
# =========================================================

def translate_food_name(name):
    if not name:
        return name

    original = str(name).strip()
    normalized = clean_text(original)

    if normalized in TERJEMAHAN_BAHAN:
        return TERJEMAHAN_BAHAN[normalized]

    canonical = normalize_ingredient(original)

    if canonical in TERJEMAHAN_BAHAN:
        return TERJEMAHAN_BAHAN[canonical]

    try:
        translated = translate_ingredient(original)

        if translated and clean_text(translated) != normalized:
            return translated

    except Exception:
        pass

    try:
        translated = translate_text(original)

        if translated and clean_text(translated) != normalized:
            return translated

    except Exception:
        pass

    return original


# =========================================================
# NORMALISASI NAMA RESEP
# =========================================================

def normalize_recipe_name(name):
    normalized = clean_text(name)

    if not normalized:
        return ""

    for prefix in INVALID_NAME_PREFIXES:
        if normalized.startswith(prefix):
            normalized = normalized[len(prefix):]
            break

    for phrase, replacement in sorted(
        RECIPE_PHRASE_ALIASES.items(),
        key=lambda item: len(item[0]),
        reverse=True
    ):
        pattern = r"\b" + re.escape(phrase) + r"\b"

        normalized = re.sub(
            pattern,
            replacement,
            normalized
        )

    words = []

    for word in normalized.split():
        if word in STOP_WORDS or word in RECIPE_STOP_WORDS:
            continue

        word = RECIPE_WORD_ALIASES.get(word, word)
        words.append(word)

    return " ".join(words)


def get_recipe_tokens(name):
    normalized = normalize_recipe_name(name)

    return {
        word for word in normalized.split()
        if len(word) > 1
    }


def is_valid_recipe_name(name):
    if not name:
        return False

    normalized = clean_text(name)

    return not any(
        normalized.startswith(prefix)
        for prefix in INVALID_NAME_PREFIXES
    )


# =========================================================
# MENGAMBIL RESEP DAN TERJEMAHAN JUDUL DARI DATABASE
# =========================================================

def get_all_recipes():
    conn = get_connection()

    try:
        cursor = conn.cursor()

        cursor.execute("""
            SELECT
                r.id,
                r.meal_id,
                r.name,
                r.category,
                tc.translated_text AS translated_name
            FROM recipes r
            LEFT JOIN translation_cache tc
                ON LOWER(TRIM(tc.source_text)) = LOWER(TRIM(r.name))
            ORDER BY r.id
        """)

        return cursor.fetchall()

    except Exception:
        cursor = conn.cursor()

        cursor.execute("""
            SELECT
                id,
                meal_id,
                name,
                category,
                NULL AS translated_name
            FROM recipes
            ORDER BY id
        """)

        return cursor.fetchall()

    finally:
        conn.close()


# =========================================================
# PENCARIAN NAMA RESEP PERSIS
# =========================================================

def search_exact_recipe(recipe_name):
    if not recipe_name:
        return None

    query = clean_text(recipe_name)

    for recipe in get_all_recipes():
        if not is_valid_recipe_name(recipe["name"]):
            continue

        original_name = clean_text(recipe["name"])
        translated_name = clean_text(recipe["translated_name"])

        if query == original_name or (
            translated_name and query == translated_name
        ):
            return recipe

    return None


# =========================================================
# PENILAIAN KECOCOKAN NAMA RESEP
# =========================================================

def calculate_recipe_similarity(query, candidate):
    query_tokens = get_recipe_tokens(query)
    candidate_tokens = get_recipe_tokens(candidate)

    if not query_tokens or not candidate_tokens:
        return 0.0

    common_tokens = query_tokens.intersection(candidate_tokens)

    query_coverage = len(common_tokens) / len(query_tokens)
    candidate_coverage = len(common_tokens) / len(candidate_tokens)

    normalized_query = normalize_recipe_name(query)
    normalized_candidate = normalize_recipe_name(candidate)

    sequence_score = SequenceMatcher(
        None,
        normalized_query,
        normalized_candidate
    ).ratio()

    score = (
        0.60 * query_coverage
        + 0.20 * candidate_coverage
        + 0.20 * sequence_score
    )

    return score


# =========================================================
# PENCARIAN RESEP SELURUH DATABASE
# =========================================================

def search_similar_recipe(recipe_name):
    query_normalized = normalize_recipe_name(recipe_name)
    query_tokens = get_recipe_tokens(recipe_name)

    if not query_normalized or not query_tokens:
        return None

    recipes = get_all_recipes()
    candidates = []

    for recipe in recipes:
        if not is_valid_recipe_name(recipe["name"]):
            continue

        possible_names = [recipe["name"]]

        if recipe["translated_name"]:
            possible_names.append(recipe["translated_name"])

        best_score = 0.0
        best_coverage = 0.0
        best_precision = 0.0

        for possible_name in possible_names:
            candidate_tokens = get_recipe_tokens(possible_name)

            if not candidate_tokens:
                continue

            common_tokens = query_tokens.intersection(candidate_tokens)

            query_coverage = (
                len(common_tokens) / len(query_tokens)
            )

            candidate_coverage = (
                len(common_tokens) / len(candidate_tokens)
            )

            score = calculate_recipe_similarity(
                recipe_name,
                possible_name
            )

            if score > best_score:
                best_score = score
                best_coverage = query_coverage
                best_precision = candidate_coverage

        minimum_coverage = (
            1.0 if len(query_tokens) == 1 else 0.70
        )

        if best_coverage < minimum_coverage:
            continue

        if best_score < 0.55:
            continue

        candidates.append({
            "recipe": recipe,
            "score": best_score,
            "coverage": best_coverage,
            "precision": best_precision
        })

    if not candidates:
        return None

    candidates.sort(
        key=lambda item: (
            item["score"],
            item["coverage"],
            item["precision"]
        ),
        reverse=True
    )

    best = candidates[0]

    if len(candidates) > 1:
        second = candidates[1]

        if (
            best["coverage"] == second["coverage"]
            and abs(best["score"] - second["score"]) < 0.025
            and abs(best["precision"] - second["precision"]) < 0.10
        ):
            print("Nama resep cocok dengan lebih dari satu resep.")
            return None

    return best["recipe"]


# =========================================================
# PENCARIAN RESEP UTAMA
# =========================================================

def find_recipe(recipe_name):
    if not recipe_name or not recipe_name.strip():
        return None

    original_name = recipe_name.strip()

    if not is_valid_recipe_name(original_name):
        return None

    recipe = search_exact_recipe(original_name)

    if recipe:
        print("Resep ditemukan melalui judul database/terjemahan.")
        return recipe

    recipe = search_similar_recipe(original_name)

    if recipe:
        print("Resep ditemukan melalui pencocokan kata dan frasa.")
        return recipe

    try:
        translated_name = translate_to_english(original_name)

        if translated_name:
            recipe = search_exact_recipe(translated_name)

            if recipe:
                print("Resep ditemukan melalui terjemahan.")
                return recipe

            recipe = search_similar_recipe(translated_name)

            if recipe:
                print(
                    "Resep ditemukan melalui pencocokan hasil terjemahan."
                )
                return recipe

    except Exception as error:
        print(f"Terjemahan nama resep dilewati: {error}")

    print("Resep tidak ditemukan atau hasil pencarian ambigu.")
    return None


# =========================================================
# MENERJEMAHKAN JUDUL RESEP
# =========================================================

def translate_recipe_title(name):
    if not name:
        return name

    try:
        translated = translate_text(name)

        if not translated:
            return name

        translated = translated.strip()

        if not translated or len(translated) > len(name) * 3:
            return name

        if any(
            translated.lower().startswith(prefix)
            for prefix in INVALID_NAME_PREFIXES
        ):
            return name

        return translated

    except Exception:
        return name


# =========================================================
# MENGAMBIL ALTERNATIF BAHAN
# =========================================================

def get_ingredient_alternatives(ingredient):
    normalized = normalize_ingredient(ingredient)

    return INGREDIENT_ALTERNATIVES.get(normalized, [])


# =========================================================
# PENYELAMAT RESEP
# =========================================================

def rescue_recipe(recipe_name, available_ingredients):
    if not recipe_name or not recipe_name.strip():
        return None

    available = [
        item.strip()
        for item in available_ingredients
        if item and item.strip()
    ]

    recipe = find_recipe(recipe_name)

    if not recipe:
        return None

    conn = get_connection()

    try:
        cursor = conn.cursor()

        cursor.execute("""
            SELECT i.name
            FROM recipe_ingredients ri
            JOIN ingredients i
                ON ri.ingredient_id = i.id
            WHERE ri.recipe_id = ?
            ORDER BY i.name
        """, (recipe["id"],))

        ingredient_rows = cursor.fetchall()

    finally:
        conn.close()

    recipe_ingredients = [
        row["name"] for row in ingredient_rows
    ]

    matched = []
    missing = []

    for ingredient in recipe_ingredients:
        if ingredient_matches(ingredient, available):
            matched.append(ingredient)
        else:
            missing.append(ingredient)

    translation_cache = {}

    def get_translated_name(name):
        if name not in translation_cache:
            translation_cache[name] = translate_food_name(name)

        return translation_cache[name]

    translated_matched = [
        get_translated_name(item) for item in matched
    ]

    translated_missing = [
        get_translated_name(item) for item in missing
    ]

    rescue_results = []

    for ingredient in missing:
        alternatives = get_ingredient_alternatives(ingredient)

        rescue_results.append({
            "ingredient": get_translated_name(ingredient),
            "alternatives": [
                get_translated_name(item)
                for item in alternatives
            ]
        })

    return {
        "meal_id": recipe["meal_id"],
        "name": translate_recipe_title(recipe["name"]),
        "category": translate_category(recipe["category"]),
        "total_ingredients": len(recipe_ingredients),
        "matched_ingredients": translated_matched,
        "missing_ingredients": translated_missing,
        "rescue_results": rescue_results
    }


# =========================================================
# PENGUJIAN MANDIRI
# =========================================================

if __name__ == "__main__":
    print("=== FOODMOOD: PENYELAMAT RESEP ===")

    recipe_name = input("\nMasukkan nama resep: ")

    ingredients_input = input(
        "Masukkan bahan yang tersedia (pisahkan dengan koma): "
    )

    available_ingredients = [
        item.strip()
        for item in ingredients_input.split(",")
        if item.strip()
    ]

    result = rescue_recipe(
        recipe_name,
        available_ingredients
    )

    if not result:
        print(
            "\nResep tidak ditemukan atau pencarian menghasilkan "
            "lebih dari satu kemungkinan."
        )

    else:
        print(f"\nResep: {result['name']}")
        print(f"Kategori: {result['category']}")

        print(
            f"\nTotal bahan resep: "
            f"{result['total_ingredients']}"
        )

        print(
            f"Bahan tersedia: "
            f"{len(result['matched_ingredients'])}"
        )

        print(
            f"Bahan belum tersedia: "
            f"{len(result['missing_ingredients'])}"
        )

        print("\n=== BAHAN YANG TERSEDIA ===")

        for ingredient in result["matched_ingredients"]:
            print(f"- {ingredient}")

        print("\n=== BAHAN YANG BELUM TERSEDIA ===")

        for item in result["rescue_results"]:
            print(f"\n- {item['ingredient']}")

            if item["alternatives"]:
                print(
                    "  Alternatif: "
                    + ", ".join(item["alternatives"])
                )
            else:
                print("  Alternatif belum tersedia.")

        print("\nProses Penyelamat Resep selesai!")
