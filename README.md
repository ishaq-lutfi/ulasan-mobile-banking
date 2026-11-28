# Apa yang Dikeluhkan Pengguna Mobile Banking di Indonesia?

Analisis ulasan Google Play Store untuk aplikasi Livin' by Mandiri, BRImo, wondr by BNI, dan BCA mobile.

**Ringkasan:** dari 20.000 ulasan, keluhan terbesar adalah login, aplikasi lambat/error, dan transaksi gagal.
Tetapi setiap bank punya masalah khasnya sendiri, dan dua rilis aplikasi (Livin' 3.10.0 dan BCA mobile 4.9.1)
terlihat jelas menurunkan rating. Analisis lengkap ada di [`notebooks/analisis_ulasan.ipynb`](notebooks/analisis_ulasan.ipynb).

![Kategori keluhan per bank](reports/figures/03_kategori_keluhan.png)

## Latar belakang

Aplikasi mobile banking sekarang menjadi saluran utama nasabah berinteraksi dengan bank. Ulasan di Play Store adalah sumber umpan balik yang jujur, gratis, dan terus diperbarui. Kalau diolah dengan benar, ulasan ini bisa menunjukkan masalah apa yang paling mengganggu nasabah dan bagian mana yang perlu diprioritaskan tim produk.

## Pertanyaan yang ingin dijawab

1. Masalah apa yang paling sering dikeluhkan pengguna (misalnya login, transfer, OTP, update)?
2. Apakah pola keluhan berbeda antar bank?
3. Apakah rating turun setelah versi aplikasi tertentu dirilis?
4. Seberapa sering dan seberapa cepat bank membalas ulasan?

## Data

| | |
|---|---|
| Sumber | Ulasan publik Google Play Store (bahasa Indonesia, wilayah Indonesia) |
| Aplikasi | Livin' by Mandiri, BRImo, wondr by BNI, BCA mobile |
| Periode | 12 Juli – 25 November 2026 (berbeda per aplikasi; periode yang sama untuk semua bank: 5–25 November 2026) |
| Jumlah ulasan | 20.000 (5.000 per aplikasi); 11.993 di periode yang sama |
| Kolom | teks ulasan, rating (1–5), jumlah "membantu", versi aplikasi, tanggal, balasan bank |

## Metodologi

1. **Pengambilan data**: `src/scrape_reviews.py` memakai library `google-play-scraper`.
2. **Pembersihan teks** (`src/clean_reviews.py`):
   - huruf kecil; hapus URL, emoji, dan tanda baca; samarkan pola data pribadi (email, nomor HP, deret angka panjang)
   - kata ulang "kakak²" / "ada2" → "kakak-kakak" / "ada-ada"; huruf berulang "mantappp" → "mantap"
   - normalisasi bahasa tidak baku memakai kamus buatan sendiri (`data/kamus_slang.csv`, disusun dari kata yang paling sering muncul di data ini)
   - duplikat dihapus berdasarkan `reviewId`, bukan isi teks, karena ulasan pendek seperti "mantap" memang ditulis banyak orang
   - kolom tambahan: label dari rating, jumlah kata dan emoji, status dan waktu balasan bank, serta penanda periode yang sama untuk semua bank
   - nama pengulas yang disebut di balasan bank ("Hai Kak Budi, ...") disamarkan menjadi `[nama]`
3. **Analisis eksplorasi**: distribusi rating, tren mingguan, rating per versi aplikasi, serta kecepatan dan isi balasan bank. Perbandingan antar bank memakai periode yang sama (5–25 November 2026), karena 5.000 ulasan terbaru mencakup rentang waktu yang berbeda untuk tiap aplikasi.
4. **Kategorisasi keluhan** (`src/categorize_reviews.py`): aturan kata kunci untuk 10 kategori (login, verifikasi/OTP, transaksi gagal, koneksi, lambat/error, update, izin keamanan, biaya, layanan pelanggan, tampilan). Satu ulasan bisa masuk beberapa kategori. Aturan disusun dari kata yang paling sering muncul di ulasan negatif, lalu dicek dengan membaca sampel acak tiap kategori. 83% ulasan negatif masuk minimal satu kategori.
5. **Analisis sentimen** (`src/sentiment_model.py`): TF-IDF (unigram + bigram) + Logistic Regression, dilatih dengan label dari rating (1–2 negatif, 4–5 positif). Data uji dipisah **per isi teks** supaya ulasan kembar seperti "mantap" tidak bocor dari data latih ke data uji.

| Model | F1-macro | ROC-AUC |
|---|---|---|
| Baseline (tebak kelas terbanyak) | 0,37 | – |
| Naive Bayes | 0,89 | 0,94 |
| **Logistic Regression** | **0,90** | **0,95** |

## Hasil utama

**1. Keluhan terbesar: login, lambat/error, dan transaksi gagal.** Dari ulasan negatif (rating 1–2), 29% menyebut masalah login/akses akun, 25% aplikasi lambat atau error, dan 23% transaksi gagal.

**2. Tiap bank punya masalah khas.**

| Aplikasi | Rating* | Masalah paling menonjol |
|---|---|---|
| BRImo | 3,91 | Aplikasi lambat/berat (35% ulasan negatif) dan update (24%); fitur cicilan emas yang memotong saldo di setiap transaksi |
| wondr by BNI | 3,81 | Login (35%) dan verifikasi/registrasi (17%), terutama setelah migrasi dari BNI mobile; pesan "selesaikan panggilan dulu" yang muncul padahal tidak sedang menelepon |
| Livin' by Mandiri | 3,25 | Login (33%), update (21%), dan potongan biaya/saldo minimum (16%, tertinggi dari keempat bank) |
| BCA mobile | 2,87 | **Indikator koneksi**: menunggu lampu hijau sebelum transaksi (28% ulasan negatif, sementara bank lain ≤7%) dan transaksi gagal (32%) |

\* rata-rata rating di periode yang sama, 5–25 November 2026.

**3. Dua rilis menurunkan rating.**
- **Livin' 3.10.0**: di minggu yang sama, pengguna 3.10.0 memberi rata-rata **2,89**, sedangkan pengguna 3.9.6 memberi **4,01**. Sekitar 10% ulasan negatif versi ini menyebut "mode debugging", keluhan yang tidak ada sama sekali di versi sebelumnya. Aturan keamanan baru tampaknya memblokir pengguna yang opsi pengembang di HP-nya aktif.
- **BCA mobile 4.9.1**: rating turun dari 3,06 ke 2,72 dan belum pulih sampai 4.9.5. Keluhan transaksi gagal dan verifikasi naik.

![Rating per versi](reports/figures/04_rating_per_versi.png)

**4. Hampir semua ulasan dibalas, tetapi kebanyakan dengan template.** Keempat bank membalas 98–100% ulasan. Mandiri paling cepat (median 6 menit) dan 91% balasannya teksnya sama persis setelah nama disamarkan, jadi kemungkinan besar balasan otomatis. BNI paling lambat (median ±23 jam) tetapi balasannya lebih bervariasi.

**5. Rating tidak selalu mencerminkan isi ulasan.** Model menilai **79% ulasan bintang 3** isinya negatif, dengan topik yang sama seperti bintang 1–2. Ada juga **331 ulasan bintang 5** yang isinya jelas keluhan. Lonjakan ulasan pendek bintang 5 untuk Livin' pada 15–21 November juga sempat menaikkan rata-rata rating mingguannya, padahal keluhannya tidak berkurang. Memantau rating rata-rata saja bisa menyesatkan.

### Saran
- **BCA**: sederhanakan atau jelaskan mekanisme indikator koneksi. Keluhan ini tidak dialami pengguna bank lain.
- **Mandiri**: saat mendeteksi mode debugging, tampilkan pesan yang jelas dan tautan langsung ke pengaturan HP, bukan langsung memblokir.
- **BRI**: jadikan cicilan emas opsi yang eksplisit (*opt-in*).
- **Semua bank**: perlakukan ulasan bintang 3 sebagai keluhan, dan pantau ulasan bintang 5 yang isinya keluhan memakai model sentimen.

### Keterbatasan
- Hanya ulasan Play Store (Android) terbaru. Pengguna iOS dan yang tidak menulis ulasan tidak terwakili.
- Di periode yang sama, BCA mobile hanya punya 571 ulasan.
- Kategori memakai kata kunci: mudah diperiksa, tetapi bisa meleset untuk kalimat tanpa kata kunci.
- Label sentimen berasal dari rating, bukan anotasi manual.

## Struktur folder

```
ulasan-mobile-banking/
├── data/
│   ├── raw/              # hasil scraping (tidak diunggah ke GitHub)
│   ├── processed/        # hasil pembersihan (tidak diunggah, bisa dibuat ulang)
│   └── kamus_slang.csv   # kamus normalisasi bahasa tidak baku
├── notebooks/
│   └── analisis_ulasan.ipynb   # analisis lengkap + narasi temuan
├── reports/
│   ├── figures/                # grafik untuk README dan laporan
│   └── sentiment_metrics.json  # metrik evaluasi model sentimen
├── src/
│   ├── scrape_reviews.py       # ambil ulasan dari Play Store
│   ├── clean_reviews.py        # bersihkan teks dan siapkan kolom analisis
│   ├── categorize_reviews.py   # kategori keluhan berbasis kata kunci
│   └── sentiment_model.py      # model sentimen TF-IDF + Logistic Regression
├── requirements.txt
└── README.md
```

## Cara menjalankan

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python src/scrape_reviews.py --check   # cek ID aplikasi
python src/scrape_reviews.py           # ambil ulasan (5000 per aplikasi)
python src/clean_reviews.py            # bersihkan teks
python src/categorize_reviews.py       # kategorikan keluhan
python src/sentiment_model.py          # latih dan evaluasi model sentimen
jupyter notebook notebooks/analisis_ulasan.ipynb
```

Catatan: ulasan Play Store terus bertambah, jadi menjalankan ulang scraper akan menghasilkan data dan angka yang sedikit berbeda dari README ini (data diambil 26 November 2026).

## Etika dan privasi

- Hanya memakai ulasan yang dipublikasikan secara terbuka.
- Nama dan foto pengulas tidak disimpan.
- Data mentah tidak diunggah ke repositori.
- Ini proyek independen untuk pembelajaran dan tidak berafiliasi dengan bank mana pun.

## Penulis

**Ishaq Lutfi** · [LinkedIn](https://www.linkedin.com/in/ishaq-lutfi-jamaluddin-anwar-7b89802a3) · [GitHub](https://github.com/ishaq-lutfi)
