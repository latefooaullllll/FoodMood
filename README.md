# 🍽️ FoodMood – Sistem Rekomendasi Resep Makanan Berbasis Web

FoodMood adalah aplikasi web yang membantu pengguna menemukan rekomendasi resep makanan berdasarkan bahan yang tersedia, suasana hati (*mood*), serta bahan makanan sisa yang ingin dimanfaatkan.

Aplikasi ini dikembangkan menggunakan Python dan Flask dengan database SQLite. Data resep diperoleh dari **TheMealDB API**, kemudian disimpan ke dalam database untuk digunakan dalam proses pencarian dan rekomendasi resep.

## ✨ Fitur Utama

### 1. Rekomendasi Berdasarkan Bahan
Memberikan rekomendasi resep berdasarkan bahan-bahan makanan yang dimiliki pengguna. Sistem mencocokkan bahan yang dimasukkan dengan bahan yang dibutuhkan oleh setiap resep.

### 2. Rekomendasi Berdasarkan Suasana Hati
Memberikan rekomendasi resep berdasarkan suasana hati pengguna. Terdapat empat pilihan suasana hati:
- Pedas
- Manis
- Berkuah
- Ringan

### 3. Rekomendasi Olahan Bahan Sisa
Membantu pengguna memanfaatkan bahan makanan sisa dengan memberikan rekomendasi resep yang dapat dibuat dari bahan-bahan tersebut.

### 4. Penyelamat Resep
Membantu pengguna yang ingin memasak resep tertentu dengan membandingkan bahan yang tersedia dan bahan yang dibutuhkan. Sistem juga memberikan alternatif untuk bahan yang belum tersedia.

### 5. Rekomendasi Menu Anti-Bosan
Memberikan rekomendasi resep secara acak agar pengguna dapat menemukan variasi makanan baru. Sistem menghindari lima resep terakhir yang telah dipilih pengguna.

## 🛠️ Teknologi yang Digunakan

| Teknologi | Kegunaan |
|---|---|
| Python | Bahasa pemrograman utama |
| Flask | Framework pengembangan web |
| SQLite | Penyimpanan data resep dan riwayat rekomendasi |
| HTML | Struktur halaman web |
| CSS | Tampilan dan desain antarmuka |
| TheMealDB API | Sumber data resep makanan |
| deep-translator | Membantu menerjemahkan informasi resep ke bahasa Indonesia |

## 📂 Struktur Proyek

```text
FoodMood/
├── app.py
├── database/
│   ├── foodmood.db
│   └── db.py
├── services/
│   ├── recommendation.py
│   ├── mood_recommendation.py
│   ├── recipe_rescue.py
│   └── translator.py
├── templates/
├── static/
└── requirements.txt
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

### 6. Jalankan Aplikasi

```bash
python app.py
```

### 7. Buka Aplikasi

Buka browser dan akses alamat berikut:

```text
http://127.0.0.1:5000
```

## 🔄 Alur Kerja Sistem

1. Pengguna membuka aplikasi FoodMood.
2. Pengguna memilih fitur rekomendasi yang diinginkan.
3. Pengguna memasukkan bahan makanan, memilih mood, atau menentukan resep.
4. Sistem memproses input dan mengambil data resep dari database SQLite.
5. Sistem melakukan pencocokan atau pemilihan resep sesuai dengan aturan pada fitur yang digunakan.
6. Hasil rekomendasi ditampilkan kepada pengguna.

## 📊 Sumber Data

FoodMood menggunakan **TheMealDB API** sebagai sumber data resep makanan. Data resep yang diperoleh kemudian disimpan ke dalam database SQLite agar dapat digunakan oleh sistem dalam proses rekomendasi.

## 🧠 Metode Rekomendasi

FoodMood menggunakan pendekatan berbasis aturan (*rule-based*) untuk menghasilkan rekomendasi. Sistem melakukan pencocokan bahan, memanfaatkan tag mood, dan menerapkan logika pemilihan resep sesuai fitur yang digunakan.

Aplikasi ini tidak menggunakan model Machine Learning atau Artificial Intelligence untuk menghasilkan rekomendasi.

## 👩‍💻 Pengembang

**Aulia Nur Fatmi**  
Program Studi Teknologi Informasi  
Universitas Negeri Yogyakarta

---

*FoodMood – Temukan inspirasi masakan dari bahan yang kamu punya!* 💙