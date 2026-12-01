
from datetime import date

from database.db import get_connection


REMINDER_SCHEDULE = {
    3: "three_days_before",
    1: "one_day_before",
    0: "expiry_day",
}


def get_due_reminders(today=None):
    """
    Mengambil inventaris yang perlu mendapatkan pengingat.
    Pengingat diberikan 3 hari, 1 hari, dan pada tanggal kedaluwarsa.
    """

    if today is None:
        today = date.today()
    elif isinstance(today, str):
        today = date.fromisoformat(today)

    conn = get_connection()

    try:
        items = conn.execute(
            """
            SELECT
                fi.id,
                fi.chat_id,
                fi.food_name,
                fi.quantity,
                fi.unit,
                fi.expiry_date
            FROM food_inventory AS fi
            JOIN telegram_users AS tu
                ON tu.chat_id = fi.chat_id
            WHERE
                fi.expiry_date IS NOT NULL
                AND tu.is_active = 1
            ORDER BY fi.expiry_date ASC
            """
        ).fetchall()

        reminders = []

        for item in items:
            try:
                expiry_date = date.fromisoformat(item["expiry_date"])
            except (TypeError, ValueError):
                continue

            days_remaining = (expiry_date - today).days

            reminder_type = REMINDER_SCHEDULE.get(days_remaining)

            if not reminder_type:
                continue

            already_sent = conn.execute(
                """
                SELECT 1
                FROM expiration_reminder_history
                WHERE
                    inventory_id = ?
                    AND reminder_type = ?
                    AND target_date = ?
                LIMIT 1
                """,
                (
                    item["id"],
                    reminder_type,
                    item["expiry_date"],
                ),
            ).fetchone()

            if already_sent:
                continue

            reminder = dict(item)
            reminder["reminder_type"] = reminder_type
            reminder["days_remaining"] = days_remaining

            reminders.append(reminder)

        return reminders

    finally:
        conn.close()


def record_reminder(inventory_id, reminder_type, target_date):
    """
    Mencatat pengingat agar tidak dikirim berulang kali.
    """

    conn = get_connection()

    try:
        cursor = conn.execute(
            """
            INSERT OR IGNORE INTO expiration_reminder_history (
                inventory_id,
                reminder_type,
                target_date
            )
            VALUES (?, ?, ?)
            """,
            (
                inventory_id,
                reminder_type,
                target_date,
            ),
        )

        conn.commit()

        return cursor.rowcount > 0

    finally:
        conn.close()
