
import sqlite3
from pathlib import Path


# Menentukan lokasi file database.
BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "foodmood.db"


def get_connection():
    """
    Membuat koneksi ke database FoodMood.
    """
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")

    return conn


def init_db():
    """
    Membuat tabel database jika belum tersedia.
    Tabel dan data yang sudah ada tidak akan dihapus.
    """
    conn = get_connection()

    try:
        cursor = conn.cursor()

        # Tabel resep.
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS recipes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                meal_id TEXT UNIQUE NOT NULL,
                name TEXT NOT NULL,
                category TEXT,
                area TEXT,
                instructions TEXT,
                image_url TEXT,
                source_url TEXT
            )
        """)

        # Tabel bahan makanan.
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS ingredients (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL
            )
        """)

        # Hubungan resep dan bahan makanan.
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS recipe_ingredients (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                recipe_id INTEGER NOT NULL,
                ingredient_id INTEGER NOT NULL,
                measure TEXT,
                FOREIGN KEY (recipe_id) REFERENCES recipes(id),
                FOREIGN KEY (ingredient_id) REFERENCES ingredients(id),
                UNIQUE (recipe_id, ingredient_id)
            )
        """)

        # Tabel tag preferensi makanan.
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS recipe_tags (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                recipe_id INTEGER NOT NULL,
                tag TEXT NOT NULL,
                FOREIGN KEY (recipe_id) REFERENCES recipes(id),
                UNIQUE (recipe_id, tag)
            )
        """)

        # Tabel riwayat rekomendasi resep.
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS recommendation_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                recipe_id INTEGER NOT NULL,
                selected_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (recipe_id) REFERENCES recipes(id)
            )
        """)

        # Tabel cache terjemahan instruksi resep.
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS recipe_instruction_translations (
                recipe_id INTEGER PRIMARY KEY,
                source_instructions TEXT NOT NULL,
                translated_instructions TEXT NOT NULL,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (recipe_id) REFERENCES recipes(id)
            )
        """)

        conn.commit()

        print("Database FoodMood berhasil diperbarui!")
        print(
            "Tabel recipes, ingredients, recipe_ingredients, "
            "recipe_tags, recommendation_history, dan "
            "recipe_instruction_translations siap digunakan."
        )

    except sqlite3.Error:
        conn.rollback()
        raise

    finally:
        conn.close()


if __name__ == "__main__":
    init_db()
