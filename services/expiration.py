
from datetime import datetime, timedelta

from database.db import get_connection


def normalize_food_name(food_name):
    return " ".join(food_name.lower().strip().split())


def estimate_expiry(food_name, purchase_date, storage_type):
    """
    Menghitung estimasi masa simpan berdasarkan referensi database.
    """

    food_name = normalize_food_name(food_name)

    # Memvalidasi tanggal pembelian.
    try:
        if isinstance(purchase_date, str):
            purchase_date = datetime.strptime(
                purchase_date.strip(),
                "%Y-%m-%d"
            ).date()
    except ValueError:
        return {
            "success": False,
            "message": "Format tanggal pembelian harus YYYY-MM-DD."
        }

    # Memvalidasi jenis penyimpanan.
    if storage_type not in (
        "room_temperature",
        "refrigerator",
        "freezer",
    ):
        return {
            "success": False,
            "message": "Jenis penyimpanan tidak valid."
        }

    conn = get_connection()

    try:
        guidelines = conn.execute("""
            SELECT *
            FROM food_storage_guidelines
            ORDER BY LENGTH(food_name) DESC
        """).fetchall()

    finally:
        conn.close()

    # Mencari jenis bahan yang sesuai.
    guideline = None

    for item in guidelines:
        reference_name = normalize_food_name(item["food_name"])

        if (
            food_name == reference_name
            or food_name.startswith(reference_name + " ")
            or reference_name in food_name
        ):
            guideline = item
            break

    if not guideline:
        return {
            "success": False,
            "message": (
                "Jenis makanan belum tersedia dalam referensi "
                "masa simpan FoodMood."
            )
        }

    # Penyimpanan suhu ruang.
    if storage_type == "room_temperature":
        return {
            "success": True,
            "food_name": guideline["food_name"],
            "expiry_date": None,
            "expiry_source": None,
            "duration": guideline["room_temperature_hours"],
            "duration_unit": "jam",
            "message": (
                "Peringatan: bahan makanan mudah rusak tidak "
                "boleh dibiarkan pada suhu ruang lebih dari "
                f"{guideline['room_temperature_hours']} jam."
            ),
            "notes": guideline["notes"],
        }

    # Menentukan durasi penyimpanan.
    if storage_type == "refrigerator":
        duration = guideline["refrigerator_days"]
    else:
        duration = guideline["freezer_days"]

    if duration is None:
        return {
            "success": False,
            "message": (
                f"Estimasi penyimpanan {guideline['food_name']} "
                "di freezer tidak tersedia dalam referensi."
            )
        }

    expiry_date = purchase_date + timedelta(days=duration)

    return {
        "success": True,
        "food_name": guideline["food_name"],
        "expiry_date": expiry_date.isoformat(),
        "expiry_source": "estimated",
        "duration": duration,
        "duration_unit": "hari",
        "message": (
            f"Estimasi masa simpan: {duration} hari."
        ),
        "notes": guideline["notes"],
    }
