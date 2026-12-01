
import secrets

from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    session,
    jsonify
)

from config import Config

from services.recommendation import recommend_by_ingredients
from services.mood_recommendation import (
    recommend_by_mood,
    get_mood_recommendations_by_ids
)
from services.leftover_recommendation import recommend_by_leftovers
from services.recipe_rescue import rescue_recipe

from services.anti_bosan import (
    get_anti_bosan_recommendations,
    get_anti_bosan_recommendations_by_ids,
    get_anti_bosan_replacement,
    get_recipe_detail,
    record_recipe_selection,
    get_recent_history
)

from services.inventory import (
    create_pairing_code,
    get_linked_chat_id,
    get_inventory
)


# ==========================================
# KONFIGURASI APLIKASI
# ==========================================

app = Flask(__name__)
app.config.from_object(Config)


# ==========================================
# IDENTITAS ANONIM BROWSER
# ==========================================

def get_browser_id():

    browser_id = session.get("browser_id")

    if not browser_id:
        browser_id = secrets.token_urlsafe(32)
        session["browser_id"] = browser_id

    return browser_id


# ==========================================
# HOME
# ==========================================

@app.route("/")
def home():
    return render_template("index.html")


# ==========================================
# HUBUNGKAN TELEGRAM DENGAN WEBSITE
# ==========================================

@app.route("/telegram/pairing", methods=["POST"])
def create_telegram_pairing():

    browser_id = get_browser_id()

    linked_chat_id = get_linked_chat_id(browser_id)

    if linked_chat_id:
        return jsonify({
            "success": True,
            "linked": True,
            "message": "Telegram sudah terhubung."
        })

    try:
        pairing = create_pairing_code(browser_id)

        return jsonify({
            "success": True,
            "linked": False,
            "code": pairing["code"],
            "expires_at": pairing["expires_at"],
            "message": "Kode penghubung berhasil dibuat."
        })

    except Exception:
        app.logger.exception(
            "Terjadi kesalahan saat membuat kode pairing Telegram."
        )

        return jsonify({
            "success": False,
            "message": "Gagal membuat kode penghubung. Silakan coba lagi."
        }), 500


# ==========================================
# MEMERIKSA STATUS KONEKSI TELEGRAM
# ==========================================

@app.route("/telegram/status", methods=["GET"])
def telegram_pairing_status():

    browser_id = session.get("browser_id")

    if not browser_id:
        return jsonify({
            "success": True,
            "linked": False
        })

    linked_chat_id = get_linked_chat_id(browser_id)

    return jsonify({
        "success": True,
        "linked": bool(linked_chat_id)
    })


# ==========================================
# 1. INGREDIENT MATCHER
# ==========================================

@app.route("/ingredient-matcher", methods=["GET", "POST"])
def ingredient_matcher():

    results = []
    ingredients = ""

    if request.method == "POST":

        ingredients = request.form.get(
            "ingredients", ""
        ).strip()

        session["ingredient_matcher_ingredients"] = ingredients

    else:

        ingredients = session.get(
            "ingredient_matcher_ingredients",
            ""
        )

    ingredient_list = [
        item.strip()
        for item in ingredients.split(",")
        if item.strip()
    ]

    if ingredient_list:
        results = recommend_by_ingredients(ingredient_list)

    return render_template(
        "ingredient_matcher.html",
        results=results,
        ingredients=ingredients
    )


# ==========================================
# DETAIL RESEP DARI INGREDIENT MATCHER
# ==========================================

@app.route("/ingredient-matcher/detail/<int:recipe_id>")
def ingredient_recipe_detail(recipe_id):

    recipe = get_recipe_detail(recipe_id)

    if not recipe:
        flash("Detail resep tidak ditemukan.")
        return redirect(url_for("ingredient_matcher"))

    return render_template(
        "anti_bosan_detail.html",
        recipe=recipe,
        source="ingredient"
    )


# ==========================================
# 2. MOOD-BASED RECOMMENDATION
# ==========================================

@app.route("/mood-recommendation", methods=["GET", "POST"])
def mood_recommendation():

    results = []
    selected_mood = ""

    if request.method == "POST":

        selected_mood = request.form.get(
            "mood", ""
        ).strip().lower()

        if selected_mood:

            session["mood_recommendation_mood"] = selected_mood
            session["mood_seen_recipe_ids"] = []

            results = recommend_by_mood(
                selected_mood,
                limit=10
            )

            current_ids = [
                recipe["id"] for recipe in results
            ]

            session["mood_current_recipe_ids"] = current_ids
            session["mood_seen_recipe_ids"] = current_ids
            session["mood_recommendation_exhausted"] = False

        else:

            session.pop("mood_recommendation_mood", None)
            session.pop("mood_seen_recipe_ids", None)
            session.pop("mood_current_recipe_ids", None)
            session.pop("mood_recommendation_exhausted", None)

    else:

        selected_mood = session.get(
            "mood_recommendation_mood",
            ""
        )

        if selected_mood:

            current_ids = session.get(
                "mood_current_recipe_ids",
                []
            )

            if current_ids:
                results = get_mood_recommendations_by_ids(
                    current_ids
                )

    return render_template(
        "mood_recommendation.html",
        results=results,
        selected_mood=selected_mood,
        exhausted=session.get(
            "mood_recommendation_exhausted",
            False
        )
    )


# ==========================================
# MENAMPILKAN REKOMENDASI MOOD LAIN
# ==========================================

@app.route("/mood-recommendation/refresh", methods=["POST"])
def refresh_mood_recommendation():

    selected_mood = session.get(
        "mood_recommendation_mood"
    )

    if not selected_mood:
        flash("Silakan pilih mood terlebih dahulu.")
        return redirect(url_for("mood_recommendation"))

    seen_ids = session.get(
        "mood_seen_recipe_ids",
        []
    )

    new_results = recommend_by_mood(
        selected_mood,
        limit=10,
        exclude_ids=seen_ids
    )

    new_ids = [
        recipe["id"] for recipe in new_results
    ]

    session["mood_current_recipe_ids"] = new_ids

    session["mood_seen_recipe_ids"] = list(
        dict.fromkeys(seen_ids + new_ids)
    )

    session["mood_recommendation_exhausted"] = (
        len(new_results) == 0
    )

    if new_results:
        flash("Rekomendasi baru berhasil ditampilkan!")
    else:
        flash(
            "Semua resep dengan kategori mood ini sudah ditampilkan. "
            "Silakan pilih mood lain."
        )

    return redirect(url_for("mood_recommendation"))


# ==========================================
# DETAIL RESEP DARI MOOD RECOMMENDATION
# ==========================================

@app.route("/mood-recommendation/detail/<int:recipe_id>")
def mood_recipe_detail(recipe_id):

    recipe = get_recipe_detail(recipe_id)

    if not recipe:
        flash("Detail resep tidak ditemukan.")
        return redirect(url_for("mood_recommendation"))

    return render_template(
        "anti_bosan_detail.html",
        recipe=recipe,
        source="mood"
    )


# ==========================================
# 3. SMART LEFTOVER
# ==========================================

@app.route("/smart-leftover", methods=["GET", "POST"])
def smart_leftover():

    results = []
    leftovers = ""

    if request.method == "POST":

        leftovers = request.form.get("leftovers", "")

        leftover_list = [
            item.strip()
            for item in leftovers.split(",")
            if item.strip()
        ]

        if leftover_list:
            results = recommend_by_leftovers(leftover_list)

    return render_template(
        "smart_leftover.html",
        results=results,
        leftovers=leftovers
    )


# ==========================================
# 4. RECIPE RESCUE
# ==========================================

@app.route("/recipe-rescue", methods=["GET", "POST"])
def recipe_rescue():

    result = None
    recipe_name = ""
    ingredients = ""

    if request.method == "POST":

        recipe_name = request.form.get("recipe_name", "")
        ingredients = request.form.get("ingredients", "")

        available_ingredients = [
            item.strip()
            for item in ingredients.split(",")
            if item.strip()
        ]

        result = rescue_recipe(
            recipe_name,
            available_ingredients
        )

    return render_template(
        "recipe_rescue.html",
        result=result,
        recipe_name=recipe_name,
        ingredients=ingredients
    )


# ==========================================
# 5. ANTI-BOSAN MENU
# ==========================================

@app.route("/anti-bosan", methods=["GET", "POST"])
def anti_bosan():

    if request.method == "POST":

        recipe_id = request.form.get(
            "recipe_id",
            type=int
        )

        if not recipe_id:
            flash("Pilihan resep tidak valid.")
            return redirect(url_for("anti_bosan"))

        if record_recipe_selection(recipe_id):

            current_ids = session.get(
                "anti_bosan_recipe_ids",
                []
            )

            if not isinstance(current_ids, list):
                current_ids = []

            remaining_ids = [
                item for item in current_ids
                if int(item) != recipe_id
            ]

            replacement = get_anti_bosan_replacement(
                excluded_recipe_ids=remaining_ids,
                limit=max(0, 10 - len(remaining_ids))
            )

            replacement_ids = [
                recipe["id"] for recipe in replacement
            ]

            updated_ids = remaining_ids + replacement_ids

            session["anti_bosan_recipe_ids"] = updated_ids
            session.modified = True

            flash(
                "Resep berhasil disimpan ke riwayat. "
                "Rekomendasi telah diperbarui!"
            )

            return redirect(
                url_for(
                    "anti_bosan_detail",
                    recipe_id=recipe_id
                )
            )

        flash("Gagal menyimpan pilihan resep.")
        return redirect(url_for("anti_bosan"))

    recipe_ids = session.get("anti_bosan_recipe_ids")

    if recipe_ids:

        recommendations = get_anti_bosan_recommendations_by_ids(
            recipe_ids
        )

        if len(recommendations) < 10:

            existing_ids = [
                recipe["id"] for recipe in recommendations
            ]

            replacements = get_anti_bosan_replacement(
                excluded_recipe_ids=existing_ids,
                limit=10 - len(existing_ids)
            )

            recommendations.extend(replacements)

            session["anti_bosan_recipe_ids"] = [
                recipe["id"] for recipe in recommendations
            ]

    else:

        recommendations = get_anti_bosan_recommendations()

        session["anti_bosan_recipe_ids"] = [
            recipe["id"] for recipe in recommendations
        ]

    history = get_recent_history()

    return render_template(
        "anti_bosan.html",
        recommendations=recommendations,
        history=history
    )


# ==========================================
# MEMBUAT REKOMENDASI BARU ANTI-BOSAN
# ==========================================

@app.route("/anti-bosan/refresh", methods=["POST"])
def refresh_anti_bosan():

    recommendations = get_anti_bosan_recommendations()

    session["anti_bosan_recipe_ids"] = [
        recipe["id"] for recipe in recommendations
    ]

    flash("Rekomendasi resep berhasil diperbarui!")

    return redirect(url_for("anti_bosan"))


# ==========================================
# DETAIL RESEP ANTI-BOSAN
# ==========================================

@app.route("/anti-bosan/detail/<int:recipe_id>")
def anti_bosan_detail(recipe_id):

    recipe = get_recipe_detail(recipe_id)

    if not recipe:
        flash("Detail resep tidak ditemukan.")
        return redirect(url_for("anti_bosan"))

    return render_template(
        "anti_bosan_detail.html",
        recipe=recipe,
        source="anti_bosan"
    )


# ==========================================
# 6. COOK FROM MY PANTRY
# ==========================================

@app.route("/cook-from-pantry", methods=["GET", "POST"])
def cook_from_pantry():

    results = []
    inventory = []
    selected_ids = []
    manual_ingredients = ""

    browser_id = session.get("browser_id")
    chat_id = get_linked_chat_id(browser_id)

    # Memastikan browser sudah terhubung ke Telegram.
    if not chat_id:

        flash(
            "Hubungkan akun Telegram terlebih dahulu "
            "untuk menggunakan fitur Cook From My Pantry."
        )

        return render_template(
            "cook_from_pantry.html",
            linked=False,
            inventory=[],
            selected_ids=[],
            manual_ingredients="",
            results=[]
        )

    # Mengambil inventaris milik akun Telegram yang terhubung.
    inventory = get_inventory(chat_id)

    if request.method == "POST":

        selected_ids = request.form.getlist("inventory_ids")

        manual_ingredients = request.form.get(
            "manual_ingredients",
            ""
        ).strip()

        ingredient_list = []

        # Hanya mengambil bahan dari inventaris milik pengguna.
        for item in inventory:

            inventory_id = str(item["id"])

            if inventory_id in selected_ids:
                ingredient_list.append(item["food_name"])

        # Menambahkan bahan yang dimasukkan secara manual.
        manual_list = [
            item.strip()
            for item in manual_ingredients.split(",")
            if item.strip()
        ]

        ingredient_list.extend(manual_list)

        # Menghilangkan bahan duplikat tanpa mengubah urutan.
        unique_ingredients = []
        seen_ingredients = set()

        for ingredient in ingredient_list:

            normalized = ingredient.casefold()

            if normalized not in seen_ingredients:
                seen_ingredients.add(normalized)
                unique_ingredients.append(ingredient)

        if not unique_ingredients:

            flash(
                "Pilih minimal satu bahan dari inventaris "
                "atau masukkan bahan secara manual."
            )

        else:

            results = recommend_by_ingredients(
                unique_ingredients
            )

            if not results:
                flash(
                    "Belum ditemukan resep yang sesuai. "
                    "Coba pilih bahan lainnya."
                )

    return render_template(
        "cook_from_pantry.html",
        linked=True,
        inventory=inventory,
        selected_ids=selected_ids,
        manual_ingredients=manual_ingredients,
        results=results
    )


# ==========================================
# MENJALANKAN APLIKASI
# ==========================================

if __name__ == "__main__":
    app.run(debug=app.config["DEBUG"])
