# FoodMood – Sistem Rekomendasi Resep Makanan Berbasis Web

FoodMood adalah aplikasi web yang membantu pengguna menemukan inspirasi resep makanan berdasarkan bahan yang tersedia, suasana hati (*mood*), serta bahan makanan sisa yang ingin dimanfaatkan.

Aplikasi ini dikembangkan menggunakan Python dan Flask dengan database SQLite. Data resep diperoleh dari **TheMealDB API**, kemudian disimpan ke dalam database untuk digunakan dalam proses pencarian dan rekomendasi resep.

## ✨ Fitur Utama

### 1. Rekomendasi Berdasarkan Bahan (*Ingredient Matcher*)
Memberikan rekomendasi resep berdasarkan bahan makanan yang dimiliki pengguna. Sistem mencocokkan bahan yang dimasukkan dengan bahan yang dibutuhkan oleh setiap resep.

### 2. Rekomendasi Berdasarkan Suasana Hati (*Mood Recommendation*)
Memberikan rekomendasi resep berdasarkan suasana hati pengguna. Terdapat empat pilihan suasana hati:
- Pedas
- Manis
- Berkuah
- Ringan

Pengguna juga dapat mencari rekomendasi resep lainnya tanpa mengulang resep yang sudah ditampilkan.

### 3. Rekomendasi Olahan Bahan Sisa (*Smart Leftover*)
Membantu pengguna memanfaatkan bahan makanan sisa dengan memberikan rekomendasi resep yang sesuai dengan bahan yang tersedia.

### 4. Penyelamat Resep (*Recipe Rescue*)
Membantu pengguna yang ingin memasak resep tertentu dengan membandingkan bahan yang tersedia dan bahan yang dibutuhkan. Sistem juga memberikan alternatif untuk bahan yang belum tersedia.

### 5. Rekomendasi Menu Anti-Bosan (*Anti-Bosan Menu*)
Memberikan rekomendasi resep secara acak agar pengguna dapat menemukan variasi makanan baru. Sistem juga menyimpan riwayat resep yang dipilih dan menghindari resep yang baru saja dipilih.

### 6. Detail Resep
Menampilkan informasi resep berupa nama masakan, kategori, asal masakan, bahan-bahan yang diperlukan, ukuran bahan, dan langkah-langkah memasak.

## 🛠️ Teknologi yang Digunakan

| Teknologi | Kegunaan |
|---|---|
| Python | Bahasa pemrograman utama |
| Flask | Framework pengembangan web |
| SQLite | Penyimpanan data resep dan riwayat rekomendasi |
| HTML | Struktur halaman web |
| CSS | Tampilan dan desain antarmuka |
| TheMealDB API | Sumber data resep makanan |
| Requests | Mengakses API |
| python-dotenv | Membaca konfigurasi dari file `.env` |
| deep-translator | Membantu menerjemahkan informasi resep ke bahasa Indonesia |

## 📂 Struktur Proyek

```text
FoodMood/
├── .env.example
├── .gitignore
├── app.py
├── config.py
├── requirements.txt
├── README.md
├── database/
│   ├── __init__.py
│   ├── db.py
│   ├── check_db.py
│   ├── check_tables.py
│   └── foodmood.db
├── services/
│   ├── __init__.py
│   ├── anti_bosan.py
│   ├── leftover_recommendation.py
│   ├── meal_api.py
│   ├── mood_recommendation.py
│   ├── mood_tagger.py
│   ├── recipe_rescue.py
│   ├── recommendation.py
│   └── translator.py
├── templates/
│   ├── anti_bosan.html
│   ├── anti_bosan_detail.html
│   ├── index.html
│   ├── ingredient_matcher.html
│   ├── mood_recommendation.html
│   ├── recipe_rescue.html
│   └── smart_leftover.html
└── screenshots/
```

## ⚙️ Instalasi dan Menjalankan Aplikasi

### 1. Clone Repository

```bash
git clone https://github.com/latefooaullllll/FoodMood.git
```

### 2. Masuk ke Folder Proyek

```bash
cd FoodMood
```

### 3. Buat Virtual Environment

```bash
python -m venv venv
```

### 4. Aktifkan Virtual Environment

Untuk Windows PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

### 5. Install Dependencies

```bash
python -m pip install -r requirements.txt
```

### 6. Siapkan File Konfigurasi

Salin `.env.example` menjadi `.env`, kemudian isi `SECRET_KEY` dengan nilai acak.

Contoh membuat secret key:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

Masukkan hasilnya ke dalam file `.env`.

### 7. Jalankan Aplikasi

```bash
python app.py
```

### 8. Buka Aplikasi

Buka browser dan akses alamat:

```text
http://127.0.0.1:5000
```

## 🔄 Alur Kerja Sistem

1. Pengguna membuka aplikasi FoodMood.
2. Pengguna memilih fitur rekomendasi yang diinginkan.
3. Pengguna memasukkan bahan makanan, memilih mood, atau menentukan resep.
4. Sistem menerima dan memproses input pengguna.
5. Sistem mengambil data resep dari database SQLite.
6. Sistem melakukan pencocokan atau pemilihan resep berdasarkan aturan pada fitur yang digunakan.
7. Hasil rekomendasi ditampilkan kepada pengguna.

## 📊 Sumber Data

FoodMood menggunakan **TheMealDB API** sebagai sumber data resep makanan. Data resep yang diperoleh disimpan ke dalam database SQLite agar dapat digunakan dalam proses pencarian dan rekomendasi.

## 🧠 Metode Rekomendasi

FoodMood menggunakan pendekatan berbasis aturan (*rule-based*) untuk menghasilkan rekomendasi. Sistem melakukan pencocokan bahan makanan, memanfaatkan tag mood, dan menerapkan logika pemilihan resep sesuai fitur yang digunakan.

Aplikasi ini tidak menggunakan model Machine Learning untuk menghasilkan rekomendasi.

## 👩‍💻 Pengembang

**Aulia Nur Fatmi**  
Program Studi Teknologi Informasi  
Universitas Negeri Yogyakarta

---

*FoodMood – Temukan inspirasi masakan dari bahan yang kamu punya!* 💙