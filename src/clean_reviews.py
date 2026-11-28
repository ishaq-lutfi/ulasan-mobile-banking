"""
Membersihkan ulasan hasil scraping dan menyiapkan kolom untuk analisis.

Cara pakai (dari folder utama proyek):
    python src/clean_reviews.py
    python src/clean_reviews.py --input data/raw/all_reviews_20261126.csv

Input : file all_reviews_*.csv terbaru di data/raw/
Output: data/processed/reviews_clean.csv
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

import pandas as pd

KAMUS_PATH = Path("data/kamus_slang.csv")

# Pola data pribadi yang disamarkan (jaga-jaga, walau di data awal tidak ditemukan).
POLA_URL = re.compile(r"https?://\S+|www\.\S+")
POLA_EMAIL = re.compile(r"\S+@\S+\.\w+")
POLA_HP = re.compile(r"(\+62|\b62|\b0)8\d{7,12}\b")
POLA_ANGKA_PANJANG = re.compile(r"\d{8,}")  # misalnya nomor rekening atau kartu

# Emoji dan simbol bergambar umum.
POLA_EMOJI = re.compile(
    "[\U0001F000-\U0001FAFF☀-➿⬀-⯿️‍]+", flags=re.UNICODE
)
POLA_ULANG_KATA = re.compile(r"\b([a-z]{2,})[²2]\b")  # "kakak²" / "ada2" -> "kakak-kakak" / "ada-ada"
POLA_HURUF_BERULANG = re.compile(r"([a-z])\1{2,}")  # "mantappp" -> "mantap"
POLA_BUKAN_HURUF = re.compile(r"[^a-z0-9\-\[\]_ ]+")
POLA_SPASI = re.compile(r"\s+")

# Balasan bank sering menyapa pengulas dengan nama ("Hai Kak Budi, ...", "Halo Sahabat @Budi, ...").
# Nama itu disamarkan supaya data olahan dan notebook tidak memuat nama pengulas.
POLA_SAPAAN_NAMA = re.compile(
    r"^(\s*(?:hai|halo|hallo|hello|hi|dear)[,]?\s+"
    r"(?:kak|kakak|sobat bri|sahabat|mr\./mrs\.|bapak/ibu|bapak|ibu|bpk/ibu)?\s*)"
    r"@?([^,.!?\n]{0,60})(?=[,.!?\n])",
    flags=re.IGNORECASE,
)
# Sebutan "@Nama" di tengah balasan (bukan bagian dari alamat email).
POLA_MENTION = re.compile(
    r"(?<![\w.])@[^,.!?\n@]{1,40}?(?=[,.!?\n]|\s(?:terima|makasih|mohon|maaf|kami|thank)\b|$)",
    flags=re.IGNORECASE,
)


def samarkan_nama_balasan(teks) -> str | float:
    """'Hai Kak Budi, makasih ...' -> 'Hai Kak [nama], makasih ...'. Sapaan tanpa nama tidak diubah."""
    if not isinstance(teks, str):
        return teks
    t = POLA_MENTION.sub("[nama]", teks)
    return POLA_SAPAAN_NAMA.sub(lambda m: m.group(1) + ("[nama]" if m.group(2).strip() else m.group(2)), t, count=1)


def samarkan_data_pribadi(teks) -> str | float:
    """Samarkan email, nomor HP, dan deret angka panjang di teks asli (tanpa mengubah huruf besar/kecil)."""
    if not isinstance(teks, str):
        return teks
    t = POLA_EMAIL.sub("[email]", teks)
    t = POLA_HP.sub("[nomor_hp]", t)
    return POLA_ANGKA_PANJANG.sub("[angka]", t)


def muat_kamus(path: Path = KAMUS_PATH) -> dict[str, str]:
    kamus = pd.read_csv(path)
    return dict(zip(kamus["slang"].str.strip(), kamus["baku"].str.strip()))


def bersihkan_teks(teks: str, kamus: dict[str, str]) -> str:
    """Ubah satu ulasan menjadi teks huruf kecil yang baku dan bebas simbol."""
    t = str(teks).lower()
    t = POLA_URL.sub(" ", t)
    t = POLA_EMAIL.sub(" [email] ", t)
    t = POLA_HP.sub(" [nomor_hp] ", t)
    t = POLA_ANGKA_PANJANG.sub(" [angka] ", t)
    t = POLA_ULANG_KATA.sub(r"\1-\1", t)
    t = POLA_EMOJI.sub(" ", t)
    t = POLA_BUKAN_HURUF.sub(" ", t)
    t = POLA_HURUF_BERULANG.sub(r"\1", t)

    kata = []
    for k in t.split():
        k = k.strip("-")
        if k:
            kata.append(kamus.get(k, k))
    return POLA_SPASI.sub(" ", " ".join(kata)).strip()


def label_dari_rating(score: int) -> str:
    if score <= 2:
        return "negatif"
    if score == 3:
        return "netral"
    return "positif"


def main():
    parser = argparse.ArgumentParser(description="Bersihkan ulasan mobile banking")
    parser.add_argument("--input", help="file CSV mentah (default: all_reviews_*.csv terbaru)")
    parser.add_argument("--output", default="data/processed/reviews_clean.csv")
    args = parser.parse_args()

    if args.input:
        path_in = Path(args.input)
    else:
        kandidat = sorted(Path("data/raw").glob("all_reviews_*.csv"))
        if not kandidat:
            raise SystemExit("Tidak ada data/raw/all_reviews_*.csv. Jalankan scrape_reviews.py dulu.")
        path_in = kandidat[-1]

    df = pd.read_csv(path_in, parse_dates=["at", "repliedAt"])
    n_awal = len(df)
    print(f"Membaca {path_in} ({n_awal} baris)")

    # Duplikat dihapus berdasarkan reviewId, BUKAN isi teks.
    # Ulasan pendek seperti "mantap" atau "good" memang ditulis banyak orang berbeda.
    df = df.drop_duplicates("reviewId")
    df = df[df["content"].notna()].copy()

    kamus = muat_kamus()
    df["teks_bersih"] = df["content"].apply(lambda t: bersihkan_teks(t, kamus))
    df["jumlah_kata"] = df["teks_bersih"].str.split().str.len().fillna(0).astype(int)
    df["jumlah_emoji"] = df["content"].astype(str).apply(lambda t: len(POLA_EMOJI.findall(t)))
    df["teks_kosong"] = df["jumlah_kata"] == 0
    df["content"] = df["content"].map(samarkan_data_pribadi)
    df["replyContent"] = df["replyContent"].map(samarkan_nama_balasan)

    df["label_rating"] = df["score"].apply(label_dari_rating)
    df["tanggal"] = df["at"].dt.date
    df["bulan"] = df["at"].dt.to_period("M").astype(str)
    df["dibalas"] = df["replyContent"].notna()
    df["waktu_balas_jam"] = ((df["repliedAt"] - df["at"]).dt.total_seconds() / 3600).round(1)

    # Periode yang dimiliki SEMUA bank, supaya perbandingan antar bank adil.
    awal_bersama = df.groupby("bank")["at"].min().max()
    akhir_bersama = df.groupby("bank")["at"].max().min()
    df["periode_sama"] = df["at"].between(awal_bersama, akhir_bersama)

    kolom = [
        "app", "bank", "reviewId", "at", "tanggal", "bulan", "score", "label_rating",
        "thumbsUpCount", "appVersion", "reviewCreatedVersion", "content", "teks_bersih",
        "jumlah_kata", "jumlah_emoji", "teks_kosong", "dibalas", "waktu_balas_jam",
        "replyContent", "periode_sama",
    ]
    df = df[kolom]

    path_out = Path(args.output)
    path_out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path_out, index=False)

    print(f"Disimpan: {path_out} ({len(df)} baris, {n_awal - len(df)} dibuang)")
    print(f"Periode sama untuk semua bank: {awal_bersama:%d %b %Y} s/d {akhir_bersama:%d %b %Y} "
          f"({df['periode_sama'].sum()} ulasan)")
    print(f"Ulasan yang isinya cuma emoji/simbol: {df['teks_kosong'].sum()}")


if __name__ == "__main__":
    main()
