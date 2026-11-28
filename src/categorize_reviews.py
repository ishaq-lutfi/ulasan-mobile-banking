"""
Mengelompokkan ulasan ke dalam kategori keluhan memakai aturan kata kunci.

Satu ulasan bisa masuk lebih dari satu kategori (multi-label), misalnya
"habis update tidak bisa login" masuk ke "Update & kompatibilitas" dan "Login & akses akun".

Aturan dibuat manual dari kata yang paling sering muncul di ulasan negatif,
lalu dicek dengan membaca sampel ulasan per kategori (lihat notebook).

Cara pakai (dari folder utama proyek):
    python src/categorize_reviews.py

Input : data/processed/reviews_clean.csv
Output: data/processed/reviews_categorized.csv  (tambahan satu kolom boolean per kategori
        + kolom "kategori" berisi daftar kategori dipisah "; ")
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

import pandas as pd

# Urutan menentukan urutan tampil di grafik. Pola dicocokkan ke kolom teks_bersih
# (sudah huruf kecil dan dinormalisasi lewat kamus_slang.csv).
KATEGORI: dict[str, str] = {
    "Login & akses akun": (
        r"\blog ?in\b|\b(?:bisa|gagal|susah|sulit) masuk\b|\bmasuk (?:ke )?(?:aplikasi|akun)\b"
        r"|\b(?:di ?)?buka\b|\bdibuka\b|\bbukanya\b|\b(?:di ?)?akses\b|\bterblokir\b|\bdiblokir\b|\bblokir\b"
        r"|\bpassword\b|\bpin\b|\blog ?out\b|\bakun\b|\bsesi\b"
    ),
    "Verifikasi, OTP & registrasi": (
        r"\bverif\w*|\bwajah\b|\bmuka\b|\bselfi[e]?\b|\botp\b|\bkode\b|\baktivasi\b|\baktifasi\b"
        r"|\bd(?:a)?ftar\b|\bregist(?:rasi|er)\b|\bganti (?:hp|perangkat|device|nomor)\b"
        r"|\bbuka rekening\b|\bpembukaan rekening\b|\bktp\b|\bdata diri\b"
    ),
    "Transaksi gagal": (
        r"\btransfer\b|\btransaksi\b|\bqris\b|\bbayar\b|\bpembayaran\b|\btop ?up\b|\bisi ulang\b|\btoken\b"
        r"|\btarik\b|\bsetor\b|\bpending\b|\b(?:tidak|belum) masuk\b|\bterkirim\b|\brefund\b"
        r"|\bnyangkut\b|\bgaji(?:an)?\b|\bvirtual account\b"
    ),
    "Koneksi & indikator jaringan": (
        r"\bjaringan\b|\bsinyal\b|\bkoneksi\b|\bkonek\b|\bindikator\w*|\bindiktor\b|\blampu\b|\bhijau\b"
        r"|\bwifi\b|\bkuota\b|\boffline\b"
    ),
    "Lambat & error": (
        r"\blambat\b|\blama (?:banget|sekali|amat)\b|\bterlalu lama\b|\bkelamaan\b|\bloading\b|\berror\b"
        r"|\bforce close\b|\bcrash\b|\bmacet\b|\bberat\b|\bhang\b|\bbug\b|\bgangguan\b|\bkendala\b"
        r"|\bmaintenance\b|\bpemeliharaan\b|\bperbaikan\b|\btidak tersedia\b|\bkeluar sendiri\b"
        r"|\bberhenti\b|\bgagal terus\b"
    ),
    "Update & kompatibilitas": (
        r"\bupdate\b|\bupgrade\b|\bapgret\b|\bpembaruan\b|\bdiperbarui\b|\bversi\b|\bkompatibel\b"
        r"|\bandroid\b|\bios\b|\bperangkat\b|\bpindah ke (?:wondr|wonder|aplikasi baru)\b"
    ),
    "Izin & pembatasan keamanan": (
        r"\b(?:mode|opsi|pengaturan|setelan) (?:developer|pengembang)\b|\bdebug(?:ging)?\b|\broot\b"
        r"|\blokasi\b|\bizin\w*|\bkontak\b|\bscreen ?shot\b|\bscrenshot\b|\btangkapan layar\b"
        r"|\bshare screen\b|\bbagi layar\b|\brekam layar\b|\baksesibilitas\b|\bdalam panggilan\b"
    ),
    "Biaya & potongan saldo": (
        r"\bpotong\w*|\bdipotong\b|\bbiaya\b|\badmin\b|\bsaldo (?:berkurang|terpotong|hilang|habis|kurang)"
        r"|\b(?:ke|di)?sedot\b|\bpajak\b|\bbunga\b|\bmahal\b|\bmengendap\b|\brentenir\b|\bdenda\b"
        r"|\bsaldo minimum\b"
    ),
    "Layanan pelanggan": (
        r"\bcs\b|\bcall center\b|\bhalo bca\b|\bpelayanan\b|\bcustomer service\b|\bkomplain\b|\bkeluhan\b"
        r"|\bpengaduan\b|\bkantor cabang\b|\bcabang\b|\bteller\b|\bpegawai\b|\bpetugas\b|\bpulsa\b|\bwa\b"
    ),
    "Tampilan & fitur": (
        r"\btampilan\b|\bfitur\b|\bmenu\w*|\bdesain\b|\bui\b|\bux\b|\biklan\b|\bbingung\w*"
        r"|\bmembingungkan\b|\bmode gelap\b|\bdark mode\b|\bnotifikasi\b|\be-statement\b|\bmutasi\b"
    ),
}

POLA = {nama: re.compile(pola) for nama, pola in KATEGORI.items()}


def kategorikan(teks: str) -> list[str]:
    """Kembalikan daftar kategori yang cocok untuk satu ulasan."""
    t = str(teks) if isinstance(teks, str) else ""
    return [nama for nama, pola in POLA.items() if pola.search(t)]


def tambah_kolom_kategori(df: pd.DataFrame, kolom_teks: str = "teks_bersih") -> pd.DataFrame:
    """Tambahkan satu kolom boolean per kategori dan kolom ringkasan 'kategori'."""
    df = df.copy()
    teks = df[kolom_teks].fillna("")
    for nama, pola in POLA.items():
        df[nama] = teks.str.contains(pola)
    df["kategori"] = df[list(KATEGORI)].apply(
        lambda baris: "; ".join(k for k, v in baris.items() if v), axis=1
    )
    df["jumlah_kategori"] = df[list(KATEGORI)].sum(axis=1)
    return df


def main():
    parser = argparse.ArgumentParser(description="Kategorikan keluhan ulasan mobile banking")
    parser.add_argument("--input", default="data/processed/reviews_clean.csv")
    parser.add_argument("--output", default="data/processed/reviews_categorized.csv")
    args = parser.parse_args()

    df = pd.read_csv(args.input)
    df = tambah_kolom_kategori(df)
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(args.output, index=False)

    neg = df[df["label_rating"] == "negatif"]
    cakupan = (neg["jumlah_kategori"] > 0).mean()
    print(f"Disimpan: {args.output} ({len(df)} baris)")
    print(f"Ulasan negatif yang masuk minimal satu kategori: {cakupan:.1%} dari {len(neg)}")
    print("\nPersentase ulasan negatif per kategori:")
    print((neg[list(KATEGORI)].mean() * 100).round(1).sort_values(ascending=False).to_string())


if __name__ == "__main__":
    main()
