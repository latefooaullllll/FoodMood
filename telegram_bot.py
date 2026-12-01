
import re
import time
import unicodedata
from datetime import datetime

import requests

from config import Config
from services.inventory import (
    register_telegram_user,
    add_inventory,
    get_inventory,
    get_inventory_by_id,
    update_inventory,
    delete_inventory,
    link_telegram_with_code,
)
from services.expiration import estimate_expiry
from services.reminders import get_due_reminders, record_reminder


class FoodMoodTelegramBot:
    def __init__(self):
        self.token = Config.TELEGRAM_BOT_TOKEN

        if not self.token:
            raise ValueError(
                "TELEGRAM_BOT_TOKEN belum diatur di file .env"
            )

        self.base_url = f"https://api.telegram.org/bot{self.token}"
        self.session = requests.Session()
        self.offset = None
        self.conversations = {}
        self.last_reminder_check = 0
        self.reminder_check_interval = 60

    @staticmethod
    def normalize_text(text):
        text = unicodedata.normalize("NFKC", text)
        text = text.lower().strip()
        text = re.sub(r"[^\w\s]", " ", text)
        return re.sub(r"\s+", " ", text)

    @staticmethod
    def contains_phrase(text, phrases):
        for phrase in phrases:
            pattern = r"(?<!\w)" + re.escape(phrase) + r"(?!\w)"

            if re.search(pattern, text):
                return True

        return False

    @staticmethod
    def normalize_date(value):
        value = unicodedata.normalize("NFKC", value)
        value = re.sub(r"[\u200b-\u200d\ufeff]", "", value)
        value = value.strip()

        for separator in ("–", "—", "−"):
            value = value.replace(separator, "-")

        return value

    @staticmethod
    def is_valid_date(value):
        value = FoodMoodTelegramBot.normalize_date(value)

        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            return False

        try:
            datetime.strptime(value, "%Y-%m-%d")
            return True
        except ValueError:
            return False

    @staticmethod
    def get_storage_type(value):
        choices = {
            "1": "room_temperature",
            "suhu ruang": "room_temperature",
            "2": "refrigerator",
            "kulkas": "refrigerator",
            "3": "freezer",
        }

        return choices.get(
            FoodMoodTelegramBot.normalize_text(value)
        )

    @staticmethod
    def get_expiry_source(value):
        choices = {
            "1": "packaged",
            "kemasan": "packaged",
            "tanggal kemasan": "packaged",
            "2": "estimated",
            "estimasi": "estimated",
            "perkiraan": "estimated",
        }

        return choices.get(
            FoodMoodTelegramBot.normalize_text(value)
        )

    def telegram_request(self, method, data=None, timeout=35):
        response = self.session.post(
            f"{self.base_url}/{method}",
            json=data or {},
            timeout=timeout,
        )

        response.raise_for_status()
        result = response.json()

        if not result.get("ok"):
            raise RuntimeError(
                result.get("description", "Telegram API error")
            )

        return result.get("result")

    def send_message(self, chat_id, message):
        self.telegram_request(
            "sendMessage",
            {
                "chat_id": chat_id,
                "text": message,
            },
            timeout=15,
        )

    def send_due_reminders(self):
        """
        Memeriksa dan mengirim pengingat kedaluwarsa.
        Pemeriksaan dilakukan setiap 60 detik.
        """

        current_time = time.monotonic()

        if (
            current_time - self.last_reminder_check
            < self.reminder_check_interval
        ):
            return

        self.last_reminder_check = current_time

        reminders = get_due_reminders()

        for reminder in reminders:
            days_remaining = reminder["days_remaining"]

            if days_remaining == 3:
                title = "⏰ PENGINGAT KEDALUWARSA"
                description = "akan kedaluwarsa dalam 3 hari"

            elif days_remaining == 1:
                title = "⚠️ PENGINGAT KEDALUWARSA"
                description = "akan kedaluwarsa besok"

            else:
                title = "🚨 HARI KEDALUWARSA"
                description = "mencapai tanggal kedaluwarsa hari ini"

            message = (
                f"{title}\n\n"
                f"Makanan: {reminder['food_name']}\n"
                f"Jumlah: {reminder['quantity']:g} "
                f"{reminder['unit']}\n"
                f"Tanggal kedaluwarsa: {reminder['expiry_date']}\n\n"
                f"Makanan ini {description}.\n"
                "Silakan periksa kondisi makanan sebelum digunakan."
            )

            try:
                self.send_message(
                    reminder["chat_id"],
                    message,
                )

                recorded = record_reminder(
                    reminder["id"],
                    reminder["reminder_type"],
                    reminder["expiry_date"],
                )

                if recorded:
                    print(
                        f"Pengingat terkirim: "
                        f"{reminder['food_name']} "
                        f"({reminder['reminder_type']})"
                    )

            except Exception as error:
                print(
                    f"Gagal mengirim pengingat untuk "
                    f"{reminder['food_name']}: {error}"
                )

    def get_menu_message(self):
        return (
            "📋 MENU FOODMOOD BOT\n\n"
            "Perintah yang tersedia:\n"
            "/tambah - Menambahkan makanan\n"
            "/inventaris - Melihat daftar makanan\n"
            "/detail - Melihat detail makanan\n"
            "/ubah - Mengubah data makanan\n"
            "/hapus - Menghapus makanan\n"
            "/hubungkan - Menghubungkan Telegram ke website\n"
            "/batal - Membatalkan proses\n\n"
            "Ketik /help untuk melihat panduan."
        )

    def get_help_message(self):
        return (
            "📖 BANTUAN FOODMOOD BOT\n\n"
            "/start - Memulai chatbot\n"
            "/menu - Melihat daftar fitur\n"
            "/help - Menampilkan bantuan\n"
            "/tambah - Menambahkan makanan\n"
            "/inventaris - Melihat daftar makanan\n"
            "/detail - Melihat detail makanan\n"
            "/ubah - Mengubah data makanan\n"
            "/hapus - Menghapus makanan\n"
            "/hubungkan KODE - Menghubungkan Telegram ke website\n"
            "/batal - Membatalkan proses\n\n"
            "Untuk menghubungkan Telegram dengan website:\n"
            "1. Buat kode melalui website FoodMood.\n"
            "2. Kirim /hubungkan diikuti kode tersebut ke bot.\n\n"
            "Kamu juga dapat mengirim pesan seperti "
            "Halo, Hai, atau Terima kasih."
        )

    def get_response(self, text):
        normalized = self.normalize_text(text)

        if self.contains_phrase(
            normalized,
            ["help", "bantuan", "cara menggunakan", "panduan"],
        ):
            return self.get_help_message()

        if self.contains_phrase(
            normalized,
            ["menu", "fitur", "daftar fitur"],
        ):
            return self.get_menu_message()

        if self.contains_phrase(
            normalized,
            ["terima kasih", "makasih", "makasi", "thanks", "thank you"],
        ):
            return (
                "Sama-sama! 😊\n\n"
                "Senang bisa membantu. Semoga FoodMood bermanfaat!"
            )

        if self.contains_phrase(
            normalized,
            [
                "halo", "hai", "hi", "hello", "hey",
                "selamat pagi", "selamat siang",
                "selamat sore", "selamat malam",
                "assalamualaikum",
            ],
        ):
            return (
                "Halo! 👋 Selamat datang di FoodMood Bot.\n\n"
                "Saya siap membantu mengelola persediaan makanan.\n\n"
                "Ketik /menu untuk melihat fitur."
            )

        return (
            "Maaf, saya belum memahami pesan tersebut. 😊\n\n"
            "Ketik /menu untuk melihat fitur atau /help "
            "untuk mendapatkan bantuan."
        )

    def show_inventory(self, chat_id):
        items = get_inventory(chat_id)

        if not items:
            self.send_message(
                chat_id,
                "📦 Inventarismu masih kosong.\n\n"
                "Gunakan /tambah untuk mencatat makanan."
            )
            return

        message = ["📦 DAFTAR INVENTARIS MAKANAN\n"]

        for item in items:
            message.append(
                f"ID: {item['id']}\n"
                f"Nama: {item['food_name']}\n"
                f"Jumlah: {item['quantity']:g} {item['unit']}\n"
                f"Kedaluwarsa: {item['expiry_date'] or '-'}\n"
            )

        self.send_message(chat_id, "\n".join(message))

    def start_conversation(self, chat_id, action):
        self.conversations[chat_id] = {
            "action": action,
            "step": "food_name" if action == "add" else "inventory_id",
            "data": {},
        }

        if action == "add":
            message = (
                "🍎 TAMBAH INVENTARIS\n\n"
                "Masukkan nama makanan:"
            )
        elif action == "detail":
            message = "Masukkan ID makanan yang ingin dilihat:"
        elif action == "update":
            message = "Masukkan ID makanan yang ingin diubah:"
        else:
            message = "Masukkan ID makanan yang ingin dihapus:"

        self.send_message(chat_id, message)

    def calculate_expiry(self, data):
        result = estimate_expiry(
            data["food_name"],
            data["purchase_date"],
            data["storage_type"],
        )

        if not result["success"]:
            data["expiry_date"] = None
            data["expiry_source"] = None

            return (
                "⚠️ Estimasi kedaluwarsa belum tersedia.\n"
                f"{result['message']}\n\n"
                "Inventaris tetap akan disimpan tanpa tanggal "
                "kedaluwarsa."
            )

        data["expiry_date"] = result["expiry_date"]
        data["expiry_source"] = result["expiry_source"]

        if result["expiry_date"] is None:
            return (
                "⚠️ " + result["message"] + "\n\n"
                "Inventaris tetap akan disimpan tanpa tanggal "
                "kedaluwarsa."
            )

        return (
            "📅 HASIL ESTIMASI KEDALUWARSA\n\n"
            f"Nama makanan: {data['food_name']}\n"
            f"Tanggal pembelian: {data['purchase_date']}\n"
            f"Masa simpan: {result['duration']} "
            f"{result['duration_unit']}\n"
            f"Perkiraan kedaluwarsa: {result['expiry_date']}\n\n"
            "Catatan: tanggal ini merupakan perkiraan masa simpan, "
            "bukan jaminan keamanan makanan."
        )

    def finish_add(self, chat_id, data, extra_message=None):
        inventory_id = add_inventory(
            chat_id=chat_id,
            food_name=data["food_name"],
            quantity=data["quantity"],
            unit=data["unit"],
            purchase_date=data["purchase_date"],
            storage_type=data["storage_type"],
            expiry_date=data.get("expiry_date"),
            expiry_source=data.get("expiry_source"),
        )

        self.conversations.pop(chat_id, None)

        message = (
            "✅ Makanan berhasil ditambahkan!\n\n"
            f"ID: {inventory_id}\n"
            f"Nama: {data['food_name']}\n"
            f"Jumlah: {data['quantity']:g} {data['unit']}\n"
            f"Kedaluwarsa: {data.get('expiry_date') or '-'}"
        )

        if extra_message:
            message += "\n\n" + extra_message

        self.send_message(chat_id, message)

    def finish_update(self, chat_id, conversation, extra_message=None):
        data = conversation["data"]

        changed_field = conversation.get("field")

        if (
            data.get("expiry_source") == "estimated"
            and changed_field in ("food_name", "purchase_date", "storage_type")
            and not conversation.get("expiry_was_set")
        ):
            extra_message = self.calculate_expiry(data)

        updated = update_inventory(
            chat_id=chat_id,
            inventory_id=conversation["inventory_id"],
            food_name=data["food_name"],
            quantity=data["quantity"],
            unit=data["unit"],
            purchase_date=data["purchase_date"],
            storage_type=data["storage_type"],
            expiry_date=data.get("expiry_date"),
            expiry_source=data.get("expiry_source"),
        )

        self.conversations.pop(chat_id, None)

        if updated:
            message = "✅ Data makanan berhasil diperbarui."
        else:
            message = "Data makanan gagal diperbarui."

        if extra_message:
            message += "\n\n" + extra_message

        self.send_message(chat_id, message)

    def finish_expiry_selection(self, chat_id, conversation, source):
        data = conversation["data"]
        action = conversation["action"]

        data["expiry_source"] = source

        if source == "packaged":
            conversation["step"] = "expiry_date"
            self.send_message(
                chat_id,
                "Masukkan tanggal kedaluwarsa yang tertera "
                "pada kemasan (YYYY-MM-DD):"
            )
            return

        message = self.calculate_expiry(data)

        if action == "add":
            self.finish_add(chat_id, data, message)
        else:
            conversation["expiry_was_set"] = True
            self.finish_update(chat_id, conversation, message)

    def process_conversation(self, chat_id, text):
        conversation = self.conversations[chat_id]
        action = conversation["action"]
        step = conversation["step"]
        data = conversation["data"]

        if step == "inventory_id":
            try:
                inventory_id = int(text)

                if inventory_id <= 0:
                    raise ValueError
            except ValueError:
                self.send_message(
                    chat_id,
                    "ID harus berupa angka positif. Coba lagi:"
                )
                return

            item = get_inventory_by_id(chat_id, inventory_id)

            if not item:
                self.send_message(
                    chat_id,
                    "Makanan dengan ID tersebut tidak ditemukan."
                )
                self.conversations.pop(chat_id, None)
                return

            if action == "detail":
                storage = {
                    "room_temperature": "Suhu ruang",
                    "refrigerator": "Kulkas",
                    "freezer": "Freezer",
                }

                source = {
                    "packaged": "Tanggal pada kemasan",
                    "estimated": "Estimasi FoodMood",
                }

                self.send_message(
                    chat_id,
                    "🔎 DETAIL MAKANAN\n\n"
                    f"ID: {item['id']}\n"
                    f"Nama: {item['food_name']}\n"
                    f"Jumlah: {item['quantity']:g} {item['unit']}\n"
                    f"Tanggal pembelian: {item['purchase_date']}\n"
                    f"Penyimpanan: "
                    f"{storage.get(item['storage_type'], '-')}\n"
                    f"Kedaluwarsa: {item['expiry_date'] or '-'}\n"
                    f"Sumber tanggal: "
                    f"{source.get(item['expiry_source'], '-')}"
                )

                self.conversations.pop(chat_id, None)
                return

            if action == "delete":
                deleted = delete_inventory(chat_id, inventory_id)
                self.conversations.pop(chat_id, None)

                self.send_message(
                    chat_id,
                    "✅ Makanan berhasil dihapus."
                    if deleted
                    else "Makanan gagal dihapus."
                )
                return

            conversation["inventory_id"] = inventory_id
            conversation["data"] = dict(item)
            conversation["step"] = "update_field"

            self.send_message(
                chat_id,
                "Pilih data yang ingin diubah:\n\n"
                "1. Nama makanan\n"
                "2. Jumlah\n"
                "3. Satuan\n"
                "4. Tanggal pembelian\n"
                "5. Jenis penyimpanan\n"
                "6. Sumber/tanggal kedaluwarsa"
            )
            return

        if step == "update_field":
            fields = {
                "1": "food_name",
                "2": "quantity",
                "3": "unit",
                "4": "purchase_date",
                "5": "storage_type",
                "6": "expiry_method",
            }

            if text not in fields:
                self.send_message(chat_id, "Masukkan pilihan angka 1-6:")
                return

            conversation["field"] = fields[text]

            if fields[text] == "expiry_method":
                conversation["step"] = "expiry_method"
                self.send_message(
                    chat_id,
                    "Pilih sumber tanggal kedaluwarsa:\n\n"
                    "1. Tanggal pada kemasan\n"
                    "2. Estimasi otomatis FoodMood"
                )
                return

            conversation["step"] = "update_value"

            prompts = {
                "food_name": "Masukkan nama makanan baru:",
                "quantity": "Masukkan jumlah baru:",
                "unit": "Masukkan satuan baru:",
                "purchase_date": (
                    "Masukkan tanggal pembelian (YYYY-MM-DD):"
                ),
                "storage_type": (
                    "Pilih penyimpanan:\n"
                    "1. Suhu ruang\n2. Kulkas\n3. Freezer"
                ),
            }

            self.send_message(
                chat_id,
                prompts[conversation["field"]]
            )
            return

        if step == "expiry_method":
            source = self.get_expiry_source(text)

            if not source:
                self.send_message(
                    chat_id,
                    "Pilihan tidak valid.\n\n"
                    "1. Tanggal pada kemasan\n"
                    "2. Estimasi otomatis FoodMood"
                )
                return

            self.finish_expiry_selection(
                chat_id,
                conversation,
                source,
            )
            return

        if step == "expiry_date":
            if not self.is_valid_date(text):
                self.send_message(
                    chat_id,
                    "Format tanggal harus YYYY-MM-DD. "
                    "Contoh: 2026-12-08. Coba lagi:"
                )
                return

            data["expiry_date"] = self.normalize_date(text)
            data["expiry_source"] = "packaged"

            if action == "add":
                self.finish_add(chat_id, data)
            else:
                conversation["expiry_was_set"] = True
                self.finish_update(chat_id, conversation)

            return

        field = conversation.get("field", step)

        if field == "quantity":
            try:
                value = float(text)

                if value <= 0:
                    raise ValueError
            except ValueError:
                self.send_message(
                    chat_id,
                    "Jumlah harus berupa angka lebih dari 0. Coba lagi:"
                )
                return

        elif field == "purchase_date":
            if self.is_valid_date(text):
                value = self.normalize_date(text)
            else:
                self.send_message(
                    chat_id,
                    "Format tanggal harus YYYY-MM-DD. "
                    "Contoh: 2026-12-08. Coba lagi:"
                )
                return

        elif field == "storage_type":
            value = self.get_storage_type(text)

            if not value:
                self.send_message(
                    chat_id,
                    "Pilihan tidak valid.\n"
                    "1. Suhu ruang\n2. Kulkas\n3. Freezer"
                )
                return

        else:
            value = text.strip()

            if not value:
                self.send_message(chat_id, "Data tidak boleh kosong:")
                return

        data[field] = value

        if action == "add":
            fields = [
                "food_name",
                "quantity",
                "unit",
                "purchase_date",
                "storage_type",
            ]

            current_index = fields.index(field)

            if current_index < len(fields) - 1:
                next_field = fields[current_index + 1]
                conversation["step"] = next_field

                prompts = {
                    "quantity": "Masukkan jumlah makanan:",
                    "unit": "Masukkan satuan (contoh: kg, gram, buah):",
                    "purchase_date": (
                        "Masukkan tanggal pembelian (YYYY-MM-DD):"
                    ),
                    "storage_type": (
                        "Pilih penyimpanan:\n"
                        "1. Suhu ruang\n2. Kulkas\n3. Freezer"
                    ),
                }

                self.send_message(chat_id, prompts[next_field])
            else:
                conversation["step"] = "expiry_method"
                self.send_message(
                    chat_id,
                    "Pilih sumber tanggal kedaluwarsa:\n\n"
                    "1. Tanggal pada kemasan\n"
                    "2. Estimasi otomatis FoodMood"
                )

        else:
            self.finish_update(chat_id, conversation)

    def handle_message(self, message):
        chat = message.get("chat", {})
        chat_id = chat.get("id")
        text = (message.get("text") or "").strip()

        if not chat_id or not text:
            return

        user = message.get("from", {})

        register_telegram_user(
            chat_id,
            user.get("username"),
            user.get("first_name"),
        )

        command_parts = text.split()
        command = command_parts[0].split("@")[0].lower()

        if command == "/hubungkan":
            self.conversations.pop(chat_id, None)

            if chat.get("type") != "private":
                response = (
                    "⚠️ Perintah /hubungkan hanya dapat digunakan "
                    "melalui chat pribadi dengan FoodMood Bot."
                )

            elif len(command_parts) != 2:
                response = (
                    "🔗 HUBUNGKAN TELEGRAM KE FOODMOOD\n\n"
                    "Format perintah:\n"
                    "/hubungkan KODE\n\n"
                    "Contoh:\n"
                    "/hubungkan 12345678\n\n"
                    "Buat kode penghubung terlebih dahulu "
                    "melalui website FoodMood."
                )

            else:
                pairing_code = command_parts[1]

                if not re.fullmatch(r"\d{8}", pairing_code):
                    response = (
                        "⚠️ Kode penghubung harus terdiri dari "
                        "8 angka.\n\n"
                        "Silakan periksa kembali kode dari website."
                    )

                else:
                    linked = link_telegram_with_code(
                        pairing_code,
                        chat_id,
                    )

                    if linked:
                        response = (
                            "✅ TELEGRAM BERHASIL TERHUBUNG!\n\n"
                            "Akun Telegram kamu sekarang sudah "
                            "terhubung dengan website FoodMood.\n\n"
                            "Kamu bisa kembali ke website untuk "
                            "menggunakan inventaris makanan "
                            "sebagai bahan rekomendasi resep."
                        )
                    else:
                        response = (
                            "❌ KODE PENGHUBUNG TIDAK VALID.\n\n"
                            "Kemungkinan kode salah, sudah digunakan, "
                            "atau sudah kedaluwarsa.\n\n"
                            "Silakan buat kode baru melalui "
                            "website FoodMood."
                        )

        elif command == "/batal":
            self.conversations.pop(chat_id, None)
            response = "Proses berhasil dibatalkan."

        elif command == "/start":
            self.conversations.pop(chat_id, None)
            first_name = user.get("first_name") or "Pengguna"

            response = (
                f"Halo, {first_name}! 👋\n\n"
                "Selamat datang di FoodMood Telegram Bot.\n\n"
                "Bot ini membantu mengelola inventaris "
                "makanan dan memantau kedaluwarsanya.\n\n"
                "Ketik /menu untuk melihat fitur."
            )

        elif command == "/menu":
            response = self.get_menu_message()

        elif command == "/help":
            response = self.get_help_message()

        elif command == "/tambah":
            self.start_conversation(chat_id, "add")
            return

        elif command == "/inventaris":
            self.conversations.pop(chat_id, None)
            self.show_inventory(chat_id)
            return

        elif command == "/detail":
            self.start_conversation(chat_id, "detail")
            return

        elif command == "/ubah":
            self.start_conversation(chat_id, "update")
            return

        elif command == "/hapus":
            self.start_conversation(chat_id, "delete")
            return

        elif command.startswith("/"):
            response = (
                "Perintah belum tersedia. "
                "Ketik /menu untuk melihat daftar fitur."
            )

        elif chat_id in self.conversations:
            self.process_conversation(chat_id, text)
            return

        else:
            normalized = self.normalize_text(text)

            if self.contains_phrase(
                normalized,
                ["tambah makanan", "tambah stok", "catat makanan"],
            ):
                self.start_conversation(chat_id, "add")
                return

            if self.contains_phrase(
                normalized,
                [
                    "lihat stok", "cek stok", "daftar makanan",
                    "lihat makanan", "inventaris",
                ],
            ):
                self.show_inventory(chat_id)
                return

            if self.contains_phrase(
                normalized,
                ["ubah stok", "ubah makanan", "edit makanan"],
            ):
                self.start_conversation(chat_id, "update")
                return

            if self.contains_phrase(
                normalized,
                ["hapus stok", "hapus makanan"],
            ):
                self.start_conversation(chat_id, "delete")
                return

            response = self.get_response(text)

        self.send_message(chat_id, response)

    def get_updates(self):
        data = {
            "timeout": 25,
            "allowed_updates": ["message"],
        }

        if self.offset is not None:
            data["offset"] = self.offset

        return self.telegram_request(
            "getUpdates",
            data,
            timeout=35,
        )

    def run(self):
        bot_info = self.telegram_request("getMe", timeout=15)

        print("=" * 45)
        print("FOODMOOD TELEGRAM BOT")
        print("=" * 45)
        print(f"Nama bot : {bot_info.get('first_name')}")
        print(f"Username : @{bot_info.get('username', 'unknown')}")
        print("Status   : Aktif")
        print("Metode   : Long Polling")
        print("Pengingat: Pemeriksaan setiap 60 detik")
        print("=" * 45)
        print("Menunggu pesan dari Telegram...")
        print("Tekan CTRL + C untuk menghentikan bot.\n")

        try:
            while True:
                try:
                    self.send_due_reminders()

                    for update in self.get_updates():
                        update_id = update.get("update_id")

                        try:
                            message = update.get("message")

                            if message:
                                self.handle_message(message)

                        except Exception as error:
                            print(
                                f"Gagal memproses pesan "
                                f"{update_id}: {error}"
                            )

                        finally:
                            if update_id is not None:
                                self.offset = update_id + 1

                except (requests.RequestException, RuntimeError) as error:
                    print(f"Koneksi bermasalah: {error}")
                    print("Mencoba kembali dalam 5 detik...")
                    time.sleep(5)

        except KeyboardInterrupt:
            print("\nFoodMood Telegram Bot dihentikan.")

        finally:
            self.session.close()


if __name__ == "__main__":
    try:
        bot = FoodMoodTelegramBot()
        bot.run()

    except ValueError as error:
        print(f"Konfigurasi belum lengkap: {error}")

    except requests.RequestException as error:
        print(f"Gagal menghubungi Telegram: {error}")
