"""
Mengambil ulasan aplikasi mobile banking Indonesia dari Google Play Store.

Cara pakai (jalankan dari folder utama proyek):
    python src/scrape_reviews.py --check          # cek dulu ID aplikasinya benar
    python src/scrape_reviews.py                  # ambil 5000 ulasan terbaru per aplikasi
    python src/scrape_reviews.py --n 1000         # ambil 1000 ulasan per aplikasi
    python src/scrape_reviews.py --apps bca_mobile livin_mandiri

Privasi: nama dan foto pengulas TIDAK disimpan.
"""

from __future__ import annotations

import argparse
import time
from datetime import datetime
from pathlib import Path

import pandas as pd
from google_play_scraper import Sort, app, reviews, search

# Daftar aplikasi yang dianalisis.
# "id" adalah ID aplikasi di Play Store (lihat bagian ?id=... di URL aplikasinya).
# Kalau ID salah, skrip akan mencari ID yang benar memakai "query".
APPS = {
    "livin_mandiri": {"id": "id.bmri.livin", "query": "Livin by Mandiri", "bank": "Mandiri"},
    "brimo_bri": {"id": "id.co.bri.brimo", "query": "BRImo BRI", "bank": "BRI"},
    "wondr_bni": {"id": "id.bni.wondr", "query": "wondr by BNI", "bank": "BNI"},
    "bca_mobile": {"id": "com.bca", "query": "BCA mobile", "bank": "BCA"},
}

# Kolom yang disimpan. userName dan userImage sengaja dibuang demi privasi.
KOLOM = [
    "reviewId",
    "content",
    "score",
    "thumbsUpCount",
    "reviewCreatedVersion",
    "at",
    "replyContent",
    "repliedAt",
    "appVersion",
]

LANG, COUNTRY = "id", "id"
BATCH = 200  # jumlah ulasan per permintaan (maksimum dari Play Store)


def cek_aplikasi(key: str, info: dict) -> str | None:
    """Pastikan ID aplikasi valid. Kalau tidak, cari ID yang benar lewat pencarian."""
    try:
        detail = app(info["id"], lang=LANG, country=COUNTRY)
        print(f"[OK]  {key:15s} {info['id']:22s} -> {detail['title']} ({detail['developer']}), "
              f"rating {detail['score']:.2f}, {detail['installs']} unduhan")
        return info["id"]
    except Exception:
        print(f"[!!]  {key:15s} ID '{info['id']}' tidak ditemukan. Mencari '{info['query']}'...")

    try:
        hasil = search(info["query"], lang=LANG, country=COUNTRY, n_hits=5)
    except Exception as e:
        print(f"      Pencarian gagal: {e}")
        return None

    kandidat = [h for h in hasil if h.get("appId")]
    for h in kandidat:
        print(f"      - {h['appId']:30s} {h['title']} ({h['developer']})")
    if not kandidat:
        print("      Tidak ada kandidat. Cek manual di Play Store lalu perbarui APPS.")
        return None

    terpilih = kandidat[0]["appId"]
    print(f"      Memakai '{terpilih}'. Kalau salah, perbarui ID di APPS.")
    return terpilih


def ambil_ulasan(app_id: str, n: int, jeda: float = 1.0) -> list[dict]:
    """Ambil hingga n ulasan terbaru, per batch, dengan jeda supaya tidak membebani server."""
    semua, token = [], None
    while len(semua) < n:
        for percobaan in range(3):
            try:
                hasil, token = reviews(
                    app_id,
                    lang=LANG,
                    country=COUNTRY,
                    sort=Sort.NEWEST,
                    count=min(BATCH, n - len(semua)),
                    continuation_token=token,
                )
                break
            except Exception as e:
                tunggu = 5 * (percobaan + 1)
                print(f"      Error ({e}); coba lagi dalam {tunggu} detik...")
                time.sleep(tunggu)
        else:
            print("      Gagal 3 kali, berhenti di sini.")
            break

        if not hasil:
            break
        semua.extend(hasil)
        print(f"      {len(semua):>6} ulasan terkumpul", end="\r")
        if token is None or token.token is None:
            break
        time.sleep(jeda)
    print()
    return semua


def main():
    parser = argparse.ArgumentParser(description="Ambil ulasan aplikasi mobile banking dari Play Store")
    parser.add_argument("--n", type=int, default=5000, help="jumlah ulasan per aplikasi (default 5000)")
    parser.add_argument("--apps", nargs="+", choices=list(APPS), default=list(APPS), help="aplikasi yang diambil")
    parser.add_argument("--check", action="store_true", help="hanya cek ID aplikasi, tanpa mengambil ulasan")
    parser.add_argument("--out", default="data/raw", help="folder output")
    args = parser.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    tanggal = datetime.now().strftime("%Y%m%d")

    print("== Cek ID aplikasi ==")
    app_ids = {key: cek_aplikasi(key, APPS[key]) for key in args.apps}
    if args.check:
        return

    frames = []
    for key, app_id in app_ids.items():
        if app_id is None:
            print(f"Lewati {key} (ID tidak valid).")
            continue
        print(f"\n== Mengambil ulasan {key} ({app_id}) ==")
        data = ambil_ulasan(app_id, args.n)
        if not data:
            print("      Tidak ada ulasan.")
            continue

        df = pd.DataFrame(data).reindex(columns=KOLOM)
        df.insert(0, "app", key)
        df.insert(1, "bank", APPS[key]["bank"])
        df.insert(2, "app_id", app_id)

        path = out / f"{key}_{tanggal}.csv"
        df.to_csv(path, index=False)
        print(f"      Disimpan: {path} ({len(df)} baris, {df['at'].min()} s/d {df['at'].max()})")
        frames.append(df)

    if frames:
        gabungan = pd.concat(frames, ignore_index=True).drop_duplicates("reviewId")
        path = out / f"all_reviews_{tanggal}.csv"
        gabungan.to_csv(path, index=False)
        print(f"\nSelesai. Total {len(gabungan)} ulasan -> {path}")
        print(gabungan.groupby("bank")["score"].agg(jumlah="count", rata_rata_rating="mean").round(2))


if __name__ == "__main__":
    main()
