
from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    session
)

from services.recommendation import recommend_by_ingredients
from services.mood_recommendation import recommend_by_mood
from services.leftover_recommendation import recommend_by_leftovers
from services.recipe_rescue import rescue_recipe

from services.anti_bosan import (
    get_anti_bosan_recommendations,
    get_anti_bosan_recommendations_by_ids,
    get_recipe_detail,
    record_recipe_selection,
    get_recent_history
)


app = Flask(__name__)
app.secret_key = "foodmood-secret-key"


@app.route("/")
def home():
    return render_template("index.html")


# ==========================================
# 1. INGREDIENT MATCHER
# ==========================================

@app.route("/ingredient-matcher", methods=["GET", "POST"])
def ingredient_matcher():
    results = []
    ingredients = ""

    if request.method == "POST":
        ingredients = request.form.get("ingredients", "")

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
# 2. MOOD-BASED RECOMMENDATION
# ==========================================

@app.route("/mood-recommendation", methods=["GET", "POST"])
def mood_recommendation():
    results = []
    selected_mood = ""

    if request.method == "POST":

        selected_mood = request.form.get("mood", "").strip().lower()

        if selected_mood:

            # Simpan mood terakhir ke session.
            session["mood_recommendation_mood"] = selected_mood

            # Ambil rekomendasi berdasarkan mood yang dipilih.
            results = recommend_by_mood(selected_mood)

        else:

            # Hapus pilihan sebelumnya jika tidak ada mood yang dipilih.
            session.pop("mood_recommendation_mood", None)

    else:

        # Ketika halaman dibuka kembali, ambil mood terakhir.
        selected_mood = session.get(
            "mood_recommendation_mood",
            ""
        )

        # Tampilkan kembali rekomendasi berdasarkan mood terakhir.
        if selected_mood:
            results = recommend_by_mood(selected_mood)

    return render_template(
        "mood_recommendation.html",
        results=results,
        selected_mood=selected_mood
    )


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

    # Ketika pengguna memilih resep.
    if request.method == "POST":

        recipe_id = request.form.get("recipe_id", type=int)

        if recipe_id and record_recipe_selection(recipe_id):

            flash("Resep berhasil disimpan ke riwayat!")

            return redirect(
                url_for("anti_bosan_detail", recipe_id=recipe_id)
            )

        flash("Gagal menyimpan pilihan resep.")

        return redirect(url_for("anti_bosan"))

    # Ambil ID rekomendasi yang tersimpan di session.
    recipe_ids = session.get("anti_bosan_recipe_ids")

    if recipe_ids:

        recommendations = get_anti_bosan_recommendations_by_ids(
            recipe_ids
        )

        # Jika data rekomendasi sudah tidak tersedia,
        # buat daftar rekomendasi baru.
        if not recommendations:

            recommendations = get_anti_bosan_recommendations()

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
# MEMBUAT REKOMENDASI BARU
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


if __name__ == "__main__":
    app.run(debug=True)
