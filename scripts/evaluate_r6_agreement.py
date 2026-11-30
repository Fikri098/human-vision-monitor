"""Analisis kesepakatan antar-two annotator untuk ground truth R6.

Usage:
    python scripts/evaluate_r6_agreement.py independent_labels.csv \
        --min-kappa 0.80 --min-icc 0.80 --output agreement_r6.json

Metrik:
  - eye_state (nominal, dua rater, item berpasangan): Cohen's kappa +
    raw agreement + prevalensi kelas.
  - yaw/pitch (kontinuu, dua rater, item berpasangan): ICC(2,1) absolute
    agreement, single-measure.

Ambang tidak ditentukan oleh skrip; berikan --min-kappa/--min-icc hanya bila
protokol penelitian sudah menetapkannya. Tanpa ambang, status = QC_REQUIRED.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

from r6_common import (
    LABEL_MATA,
    DataR6Invalid,
    angka,
    baca_csv,
    boolean,
    label_mata,
    persentase,
    teks,
    validasi_kolom,
)

WAJIB = (
    "item_id",
    "annotator_id",
    "eye_state",
    "yaw_deg",
    "pitch_deg",
    "face_visible",
    "status",
)
SEED_BOOTSTRAP = 20261130


def muat_label(path: str) -> tuple[dict[str, dict[str, dict]], dict]:
    kolom, baris = baca_csv(path)
    validasi_kolom(kolom, WAJIB, "label independen")

    pasangan_id: set[tuple[str, str]] = set()
    data: dict[str, dict[str, dict]] = defaultdict(dict)
    status_count: Counter[str] = Counter()
    dikecualikan = 0
    for baris_i in baris:
        item = teks(baris_i, "item_id")
        annotator = teks(baris_i, "annotator_id")
        if not item or not annotator:
            raise DataR6Invalid("item_id dan annotator_id wajib diisi")
        kunci = (item, annotator)
        if kunci in pasangan_id:
            raise DataR6Invalid(f"Duplikat item_id + annotator_id: {kunci}")
        pasangan_id.add(kunci)

        status = teks(baris_i, "status").lower()
        status_count[status] += 1
        if status != "locked":
            continue
        if not boolean(baris_i, "face_visible"):
            dikecualikan += 1
            continue
        mata = label_mata(baris_i, "eye_state")
        if mata is None:
            raise DataR6Invalid(f"eye_state kosong pada item locked {item}")
        if mata == "unknown":
            raise DataR6Invalid(
                f"eye_state unknown tidak boleh pada wajah terlihat: {item}"
            )
        data[item][annotator] = {
            "eye_state": mata,
            "yaw": angka(baris_i, "yaw_deg"),
            "pitch": angka(baris_i, "pitch_deg"),
        }

    ringkasan = {
        "jumlah_baris": len(baris),
        "status": dict(status_count),
        "jumlah_item_terkunci": len(data),
        "jumlah_baris_tanpa_wajah_dikecualikan": dikecualikan,
    }
    return dict(data), ringkasan


def pasangkan(data: dict[str, dict[str, dict]]) -> tuple[list[dict], int]:
    berpasangan: list[dict] = []
    tidak_lengkap = 0
    for item, label in data.items():
        if len(label) != 2:
            tidak_lengkap += 1
            continue
        (a_id, a), (b_id, b) = sorted(label.items())
        berpasangan.append(
            {
                "item_id": item,
                "annotator_a": a_id,
                "annotator_b": b_id,
                "eye_a": a["eye_state"],
                "eye_b": b["eye_state"],
                "yaw_a": a["yaw"],
                "yaw_b": b["yaw"],
                "pitch_a": a["pitch"],
                "pitch_b": b["pitch"],
            }
        )
    if not berpasangan:
        raise DataR6Invalid("Tidak ada item dengan dua label terkunci")
    return berpasangan, tidak_lengkap


def cohen_kappa(a: list[str], b: list[str]) -> tuple[float | None, float]:
    n = len(a)
    if n == 0:
        return None, 0.0
    setuju = sum(x == y for x, y in zip(a, b)) / n
    freq_a = Counter(a)
    freq_b = Counter(b)
    expected = sum((freq_a[label] / n) * (freq_b[label] / n) for label in LABEL_MATA)
    if expected >= 1:
        return None, setuju
    return (setuju - expected) / (1 - expected), setuju


def icc_2_1(x: list[float], y: list[float]) -> float | None:
    n = len(x)
    if n < 2:
        return None
    k = 2
    grand = (sum(x) + sum(y)) / (2 * n)
    row_mean = [(xi + yi) / 2 for xi, yi in zip(x, y)]
    col_mean = [sum(x) / n, sum(y) / n]
    msr = k * sum((nilai - grand) ** 2 for nilai in row_mean) / (n - 1)
    msc = n * sum((nilai - grand) ** 2 for nilai in col_mean) / (k - 1)
    sse = sum(
        (xi - row_mean[i] - col_mean[0] + grand) ** 2
        + (yi - row_mean[i] - col_mean[1] + grand) ** 2
        for i, (xi, yi) in enumerate(zip(x, y))
    )
    mse = sse / ((n - 1) * (k - 1))
    penyebut = msr + (k - 1) * mse + k * (msc - mse) / n
    if penyebut == 0:
        return None
    return (msr - mse) / penyebut


def bootstrap_kappa(pasangan: list[dict], ulangan: int) -> dict:
    if ulangan <= 0:
        return {"dijalankan": False, "ulangan": 0}
    rng = random.Random(SEED_BOOTSTRAP)
    n = len(pasangan)
    nilai: list[float] = []
    for _ in range(ulangan):
        sampel = [pasangan[rng.randrange(n)] for _ in range(n)]
        kappa, _ = cohen_kappa(
            [item["eye_a"] for item in sampel],
            [item["eye_b"] for item in sampel],
        )
        if kappa is not None:
            nilai.append(kappa)
    if not nilai:
        return {"dijalankan": True, "ulangan": ulangan, "ci95": None}
    nilai.sort()
    bawah = nilai[max(0, int(0.025 * len(nilai)) - 1)]
    atas = nilai[min(len(nilai) - 1, int(0.975 * len(nilai)))]
    return {
        "dijalankan": True,
        "ulangan": ulangan,
        "seed": SEED_BOOTSTRAP,
        "ci95": [round(bawah, 6), round(atas, 6)],
        "metode": "bootstrap nonparametrik pada item, α=0,05",
    }


def evaluasi(
    path: str,
    *,
    min_kappa: float | None = None,
    min_icc: float | None = None,
    bootstrap: int = 1000,
) -> dict:
    data, ringkasan = muat_label(path)
    pasangan, tidak_lengkap = pasangkan(data)

    kappa, raw = cohen_kappa(
        [item["eye_a"] for item in pasangan],
        [item["eye_b"] for item in pasangan],
    )
    prevalensi_a = Counter(item["eye_a"] for item in pasangan)
    prevalensi_b = Counter(item["eye_b"] for item in pasangan)
    yaw_icc = icc_2_1(
        [item["yaw_a"] for item in pasangan],
        [item["yaw_b"] for item in pasangan],
    )
    pitch_icc = icc_2_1(
        [item["pitch_a"] for item in pasangan],
        [item["pitch_b"] for item in pasangan],
    )

    hasil: dict = {
        "sumber": str(path),
        "unit": "frame tersampel pada 5 fps",
        "jumlah_item_berpasangan": len(pasangan),
        "jumlah_item_tidak_lengkap": tidak_lengkap,
        "ringkasan_pemuatan": ringkasan,
        "eye_state": {
            "cohen_kappa": None if kappa is None else round(kappa, 6),
            "raw_agreement": round(raw, 6),
            "raw_agreement_persen": persentase(raw),
            "prevalensi_annotator_a": {
                label: prevalensi_a[label] for label in LABEL_MATA
            },
            "prevalensi_annotator_b": {
                label: prevalensi_b[label] for label in LABEL_MATA
            },
        },
        "head_pose": {
            "icc_2_1_yaw": None if yaw_icc is None else round(yaw_icc, 6),
            "icc_2_1_pitch": None if pitch_icc is None else round(pitch_icc, 6),
            "jenis": "two-way random, absolute agreement, single-measure",
        },
        "interval_kepercayaan": bootstrap_kappa(pasangan, bootstrap),
        "ambang_protokol": {
            "min_kappa": min_kappa,
            "min_icc": min_icc,
        },
        "catatan": [
            "Hanya label dengan status locked dan face_visible=true yang dianalisis.",
            "Item dengan bukan tepat dua annotator tidak dimasukkan; jumlahnya dilaporkan.",
            "Raw agreement dan prevalensi dilaporkan bersama kappa karena kappa sensitif terhadap prevalensi.",
            "kappa bernilai null bila salah satu annotator tidak memiliki variasi kelas; gunakan raw agreement.",
            "ICC bernilai null bila tidak ada variasi antar-item; kumpulkan sampel yang lebih beragam.",
        ],
    }

    if min_kappa is None and min_icc is None:
        hasil["status"] = "QC_REQUIRED"
    else:
        lolos = True
        if min_kappa is not None and (kappa is None or kappa < min_kappa):
            lolos = False
        if min_icc is not None and (
            yaw_icc is None
            or pitch_icc is None
            or yaw_icc < min_icc
            or pitch_icc < min_icc
        ):
            lolos = False
        hasil["status"] = "PASS" if lolos else "FAIL"
    return hasil


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("labels", help="CSV label independen dari semua annotator")
    parser.add_argument("--min-kappa", type=float, default=None)
    parser.add_argument("--min-icc", type=float, default=None)
    parser.add_argument("--output", help="Tulis laporan JSON ke path ini")
    parser.add_argument(
        "--bootstrap",
        type=int,
        default=1000,
        help="Jumlah ulangan bootstrap CI untuk kappa; 0 untuk menonaktifkan",
    )
    args = parser.parse_args(argv)

    try:
        laporan = evaluasi(
            args.labels,
            min_kappa=args.min_kappa,
            min_icc=args.min_icc,
            bootstrap=args.bootstrap,
        )
    except (DataR6Invalid, OSError) as exc:
        print(f"Data R6 tidak valid: {exc}", file=sys.stderr)
        return 2

    teks_json = json.dumps(laporan, ensure_ascii=False, indent=2)
    if args.output:
        Path(args.output).write_text(teks_json + "\n", encoding="utf-8")
    print(teks_json)
    return 1 if laporan["status"] == "FAIL" else 0


if __name__ == "__main__":
    raise SystemExit(main())
