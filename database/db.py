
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

        # Tabel pengguna Telegram.
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS telegram_users (
                chat_id INTEGER PRIMARY KEY,
                username TEXT,
                first_name TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                is_active INTEGER NOT NULL DEFAULT 1
                    CHECK (is_active IN (0, 1))
            )
        """)

        # Tabel inventaris makanan.
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS food_inventory (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id INTEGER NOT NULL,
                food_name TEXT NOT NULL,
                quantity REAL NOT NULL CHECK (quantity > 0),
                unit TEXT NOT NULL,
                purchase_date TEXT NOT NULL,
                storage_type TEXT NOT NULL
                    CHECK (
                        storage_type IN (
                            'room_temperature',
                            'refrigerator',
                            'freezer'
                        )
                    ),
                expiry_date TEXT,
                expiry_source TEXT
                    CHECK (
                        expiry_source IS NULL
                        OR expiry_source IN ('packaged', 'estimated')
                    ),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (chat_id)
                    REFERENCES telegram_users(chat_id)
                    ON DELETE CASCADE
            )
        """)

        # Tabel riwayat pengingat kedaluwarsa.
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS expiration_reminder_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                inventory_id INTEGER NOT NULL,
                reminder_type TEXT NOT NULL,
                target_date TEXT NOT NULL,
                sent_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (inventory_id)
                    REFERENCES food_inventory(id)
                    ON DELETE CASCADE,
                UNIQUE (
                    inventory_id,
                    reminder_type,
                    target_date
                )
            )
        """)

        # Tabel referensi masa simpan makanan.
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS food_storage_guidelines (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                food_name TEXT UNIQUE NOT NULL,
                refrigerator_days INTEGER,
                freezer_days INTEGER,
                room_temperature_hours INTEGER NOT NULL DEFAULT 2,
                notes TEXT
            )
        """)

        # Tabel penghubung sesi browser dengan akun Telegram.
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS telegram_web_links (
                browser_id TEXT PRIMARY KEY,
                chat_id INTEGER,
                pairing_code_hash TEXT UNIQUE,
                pairing_expires_at TEXT,
                linked_at TIMESTAMP,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (chat_id)
                    REFERENCES telegram_users(chat_id)
                    ON DELETE CASCADE
            )
        """)

        # Data awal referensi masa simpan.
        guidelines = [
            (
                "ayam",
                2,
                270,
                2,
                "Ayam mentah dalam potongan."
            ),
            (
                "daging sapi",
                3,
                120,
                2,
                "Daging sapi mentah berupa potongan."
            ),
            (
                "daging giling",
                1,
                90,
                2,
                "Daging mentah yang sudah digiling."
            ),
            (
                "ikan",
                1,
                60,
                2,
                "Ikan mentah."
            ),
            (
                "udang",
                3,
                180,
                2,
                "Udang mentah."
            ),
            (
                "telur",
                21,
                None,
                2,
                "Telur mentah utuh dengan cangkang."
            ),
            (
                "makanan matang",
                3,
                60,
                2,
                "Makanan matang atau sisa makanan."
            ),
        ]

        cursor.executemany("""
            INSERT OR IGNORE INTO food_storage_guidelines (
                food_name,
                refrigerator_days,
                freezer_days,
                room_temperature_hours,
                notes
            )
            VALUES (?, ?, ?, ?, ?)
        """, guidelines)

        # Indeks untuk mempercepat pencarian inventaris.
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_food_inventory_chat_id
            ON food_inventory(chat_id)
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_food_inventory_expiry_date
            ON food_inventory(expiry_date)
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_reminder_inventory_id
            ON expiration_reminder_history(inventory_id)
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_telegram_web_links_chat_id
            ON telegram_web_links(chat_id)
        """)

        conn.commit()

        print("Database FoodMood berhasil diperbarui!")
        print("Tabel website tetap dipertahankan.")
        print(
            "Tabel Telegram siap digunakan: "
            "telegram_users, food_inventory, "
            "expiration_reminder_history."
        )
        print("Tabel referensi masa simpan siap digunakan.")
        print("Tabel penghubung website dan Telegram siap digunakan.")

    except sqlite3.Error:
        conn.rollback()
        raise

    finally:
        conn.close()


if __name__ == "__main__":
    init_db()
