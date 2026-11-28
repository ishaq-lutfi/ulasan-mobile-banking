"""
Model sentimen sederhana: TF-IDF + Logistic Regression.

Tidak ada label sentimen manual, jadi label diambil dari rating:
rating 1-2 = negatif, 4-5 = positif. Rating 3 (netral) tidak dipakai untuk melatih,
tetapi tetap diberi skor oleh model.

Supaya hasil evaluasi jujur, data dibagi berdasarkan ISI TEKS (GroupShuffleSplit):
ulasan yang sama persis (misalnya "mantap" yang ditulis ratusan orang) tidak boleh
muncul di data latih dan data uji sekaligus.

Cara pakai (dari folder utama proyek):
    python src/sentiment_model.py

Input : data/processed/reviews_categorized.csv
Output: data/processed/reviews_sentiment.csv   (+ kolom prob_negatif, sentimen_model)
        reports/sentiment_metrics.json         (metrik evaluasi)
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.dummy import DummyClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix, f1_score, roc_auc_score
from sklearn.model_selection import GroupKFold, GroupShuffleSplit, cross_val_predict
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import Pipeline

SEED = 42


def buat_pipeline(model) -> Pipeline:
    return Pipeline([
        ("tfidf", TfidfVectorizer(ngram_range=(1, 2), min_df=3, max_df=0.9, sublinear_tf=True)),
        ("model", model),
    ])


def main():
    parser = argparse.ArgumentParser(description="Latih model sentimen ulasan mobile banking")
    parser.add_argument("--input", default="data/processed/reviews_categorized.csv")
    parser.add_argument("--output", default="data/processed/reviews_sentiment.csv")
    parser.add_argument("--metrics", default="reports/sentiment_metrics.json")
    args = parser.parse_args()

    df = pd.read_csv(args.input)
    df["teks_bersih"] = df["teks_bersih"].fillna("")
    latih = df[(df["label_rating"] != "netral") & (df["jumlah_kata"] > 0)].copy()
    X, y = latih["teks_bersih"], (latih["label_rating"] == "negatif").astype(int)
    grup = latih["teks_bersih"]

    # 1) Evaluasi di data uji (20%), dibagi per isi teks.
    split = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=SEED)
    idx_latih, idx_uji = next(split.split(X, y, groups=grup))
    X_tr, X_te, y_tr, y_te = X.iloc[idx_latih], X.iloc[idx_uji], y.iloc[idx_latih], y.iloc[idx_uji]

    kandidat = {
        "baseline (tebak kelas terbanyak)": DummyClassifier(strategy="most_frequent"),
        "Naive Bayes": MultinomialNB(),
        "Logistic Regression": LogisticRegression(max_iter=2000, class_weight="balanced", C=4.0),
    }
    hasil = {}
    for nama, model in kandidat.items():
        pipe = buat_pipeline(model).fit(X_tr, y_tr)
        pred = pipe.predict(X_te)
        hasil[nama] = {"f1_macro": round(f1_score(y_te, pred, average="macro"), 3)}
        if hasattr(pipe, "predict_proba") and nama != "baseline (tebak kelas terbanyak)":
            hasil[nama]["roc_auc"] = round(roc_auc_score(y_te, pipe.predict_proba(X_te)[:, 1]), 3)
        print(f"{nama:35s} {hasil[nama]}")

    terbaik = buat_pipeline(kandidat["Logistic Regression"]).fit(X_tr, y_tr)
    pred = terbaik.predict(X_te)
    laporan = classification_report(y_te, pred, target_names=["positif", "negatif"], output_dict=True)
    cm = confusion_matrix(y_te, pred).tolist()
    print("\nLogistic Regression di data uji:")
    print(classification_report(y_te, pred, target_names=["positif", "negatif"], digits=3))

    # 2) Kata dengan bobot terbesar (dari model yang dilatih di data latih).
    fitur = terbaik.named_steps["tfidf"].get_feature_names_out()
    koef = terbaik.named_steps["model"].coef_[0]
    urut = np.argsort(koef)
    kata_negatif = [(fitur[i], round(float(koef[i]), 2)) for i in urut[::-1][:25]]
    kata_positif = [(fitur[i], round(float(koef[i]), 2)) for i in urut[:25]]

    # 3) Skor untuk SEMUA ulasan tanpa bocoran: ulasan latih diberi skor lewat
    #    cross-validation (setiap ulasan dinilai model yang tidak pernah melihatnya),
    #    ulasan netral/kosong dinilai model yang dilatih di semua data latih.
    pipe_cv = buat_pipeline(kandidat["Logistic Regression"])
    prob_cv = cross_val_predict(pipe_cv, X, y, groups=grup, cv=GroupKFold(n_splits=5),
                                method="predict_proba")[:, 1]
    df["prob_negatif"] = np.nan
    df.loc[latih.index, "prob_negatif"] = prob_cv
    sisa = df["prob_negatif"].isna() & (df["jumlah_kata"] > 0)
    model_penuh = buat_pipeline(kandidat["Logistic Regression"]).fit(X, y)
    df.loc[sisa, "prob_negatif"] = model_penuh.predict_proba(df.loc[sisa, "teks_bersih"])[:, 1]
    df["sentimen_model"] = np.where(df["prob_negatif"].isna(), "tidak ada teks",
                                    np.where(df["prob_negatif"] >= 0.5, "negatif", "positif"))

    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(args.output, index=False)

    metrik = {
        "label": "dari rating: 1-2 negatif, 4-5 positif (rating 3 tidak dipakai melatih)",
        "pembagian_data": "GroupShuffleSplit 80/20 per isi teks, seed 42",
        "jumlah_latih": int(len(X_tr)),
        "jumlah_uji": int(len(X_te)),
        "perbandingan_model": hasil,
        "logistic_regression": {
            "precision_negatif": round(laporan["negatif"]["precision"], 3),
            "recall_negatif": round(laporan["negatif"]["recall"], 3),
            "f1_negatif": round(laporan["negatif"]["f1-score"], 3),
            "f1_positif": round(laporan["positif"]["f1-score"], 3),
            "akurasi": round(laporan["accuracy"], 3),
            "confusion_matrix [[pos->pos, pos->neg], [neg->pos, neg->neg]]": cm,
        },
        "kata_paling_negatif": kata_negatif,
        "kata_paling_positif": kata_positif,
    }
    Path(args.metrics).parent.mkdir(parents=True, exist_ok=True)
    Path(args.metrics).write_text(json.dumps(metrik, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Disimpan: {args.output} dan {args.metrics}")


if __name__ == "__main__":
    main()
