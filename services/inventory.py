
import hashlib
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone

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


def create_pairing_code(browser_id):
    """
    Membuat kode penghubung untuk sesi browser.
    Kode berlaku selama 5 menit.
    """
    if not browser_id:
        raise ValueError("ID browser tidak boleh kosong.")

    conn = get_connection()

    try:
        existing_link = conn.execute(
            """
            SELECT chat_id
            FROM telegram_web_links
            WHERE browser_id = ?
            """,
            (browser_id,)
        ).fetchone()

        if existing_link and existing_link["chat_id"] is not None:
            raise ValueError("Telegram sudah terhubung dengan browser ini.")

        for _ in range(10):
            code = f"{secrets.randbelow(100_000_000):08d}"
            code_hash = hashlib.sha256(code.encode("utf-8")).hexdigest()

            expires_at = (
                datetime.now(timezone.utc) + timedelta(minutes=5)
            ).isoformat(timespec="seconds")

            try:
                conn.execute(
                    """
                    INSERT INTO telegram_web_links (
                        browser_id,
                        pairing_code_hash,
                        pairing_expires_at
                    )
                    VALUES (?, ?, ?)
                    ON CONFLICT(browser_id) DO UPDATE SET
                        pairing_code_hash = excluded.pairing_code_hash,
                        pairing_expires_at = excluded.pairing_expires_at
                    """,
                    (browser_id, code_hash, expires_at)
                )

                conn.commit()

                return {
                    "code": code,
                    "expires_at": expires_at
                }

            except sqlite3.IntegrityError:
                # Membuat kode baru jika terjadi kode hash yang sama.
                continue

        raise RuntimeError("Gagal membuat kode penghubung.")

    finally:
        conn.close()


def link_telegram_with_code(code, chat_id):
    """
    Menghubungkan akun Telegram menggunakan kode penghubung.
    Kode hanya bisa digunakan satu kali sebelum kedaluwarsa.
    """
    if not code or not code.isdigit() or len(code) != 8:
        return False

    code_hash = hashlib.sha256(code.encode("utf-8")).hexdigest()

    current_time = datetime.now(timezone.utc).isoformat(
        timespec="seconds"
    )

    conn = get_connection()

    try:
        cursor = conn.execute(
            """
            UPDATE telegram_web_links
            SET
                chat_id = ?,
                pairing_code_hash = NULL,
                pairing_expires_at = NULL,
                linked_at = CURRENT_TIMESTAMP
            WHERE
                pairing_code_hash = ?
                AND pairing_expires_at > ?
                AND chat_id IS NULL
                AND EXISTS (
                    SELECT 1
                    FROM telegram_users
                    WHERE telegram_users.chat_id = ?
                    AND telegram_users.is_active = 1
                )
            """,
            (chat_id, code_hash, current_time, chat_id)
        )

        conn.commit()
        return cursor.rowcount > 0

    finally:
        conn.close()


def get_linked_chat_id(browser_id):
    """Mengambil ID Telegram yang terhubung dengan sesi browser."""
    if not browser_id:
        return None

    conn = get_connection()

    try:
        cursor = conn.execute(
            """
            SELECT telegram_web_links.chat_id
            FROM telegram_web_links
            JOIN telegram_users
                ON telegram_users.chat_id = telegram_web_links.chat_id
            WHERE telegram_web_links.browser_id = ?
              AND telegram_users.is_active = 1
            """,
            (browser_id,)
        )

        result = cursor.fetchone()

        return result["chat_id"] if result else None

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
