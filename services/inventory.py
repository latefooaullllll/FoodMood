
from database.db import get_connection


def register_telegram_user(chat_id, username=None, first_name=None):
    """Mendaftarkan pengguna Telegram."""
    conn = get_connection()

    try:
        conn.execute(
            """
            INSERT INTO telegram_users (chat_id, username, first_name)
            VALUES (?, ?, ?)
            ON CONFLICT(chat_id) DO UPDATE SET
                username = excluded.username,
                first_name = excluded.first_name,
                is_active = 1
            """,
            (chat_id, username, first_name)
        )
        conn.commit()
        return True
    finally:
        conn.close()


def add_inventory(
    chat_id,
    food_name,
    quantity,
    unit,
    purchase_date,
    storage_type,
    expiry_date=None,
    expiry_source=None
):
    """Menambahkan makanan ke inventaris."""
    conn = get_connection()

    try:
        cursor = conn.execute(
            """
            INSERT INTO food_inventory (
                chat_id,
                food_name,
                quantity,
                unit,
                purchase_date,
                storage_type,
                expiry_date,
                expiry_source
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                chat_id,
                food_name,
                quantity,
                unit,
                purchase_date,
                storage_type,
                expiry_date,
                expiry_source
            )
        )

        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def get_inventory(chat_id):
    """Mengambil semua inventaris milik pengguna."""
    conn = get_connection()

    try:
        cursor = conn.execute(
            """
            SELECT *
            FROM food_inventory
            WHERE chat_id = ?
            ORDER BY id DESC
            """,
            (chat_id,)
        )
        return cursor.fetchall()
    finally:
        conn.close()


def get_inventory_by_id(chat_id, inventory_id):
    """Mengambil detail satu inventaris milik pengguna."""
    conn = get_connection()

    try:
        cursor = conn.execute(
            """
            SELECT *
            FROM food_inventory
            WHERE id = ? AND chat_id = ?
            """,
            (inventory_id, chat_id)
        )
        return cursor.fetchone()
    finally:
        conn.close()


def update_inventory(
    chat_id,
    inventory_id,
    food_name,
    quantity,
    unit,
    purchase_date,
    storage_type,
    expiry_date=None,
    expiry_source=None
):
    """Memperbarui data inventaris."""
    conn = get_connection()

    try:
        cursor = conn.execute(
            """
            UPDATE food_inventory
            SET
                food_name = ?,
                quantity = ?,
                unit = ?,
                purchase_date = ?,
                storage_type = ?,
                expiry_date = ?,
                expiry_source = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ? AND chat_id = ?
            """,
            (
                food_name,
                quantity,
                unit,
                purchase_date,
                storage_type,
                expiry_date,
                expiry_source,
                inventory_id,
                chat_id
            )
        )

        conn.commit()
        return cursor.rowcount > 0
    finally:
        conn.close()


def delete_inventory(chat_id, inventory_id):
    """Menghapus inventaris milik pengguna."""
    conn = get_connection()

    try:
        cursor = conn.execute(
            """
            DELETE FROM food_inventory
            WHERE id = ? AND chat_id = ?
            """,
            (inventory_id, chat_id)
        )

        conn.commit()
        return cursor.rowcount > 0
    finally:
        conn.close()
