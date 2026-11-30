"""Evaluasi akurasi R6: eye state dan head pose terhadap ground truth.

Usage:
    python scripts/evaluate_r6.py ground_truth.csv predictions.csv \
        --output laporan_r6.json

Skema CSV ada di research/r6/README.md. Script tidak mengubah data sumber,
tidak membutuhkan paket pihak ketiga, dan mengembalikan:
  0 -> semua ambang terpenuhi;
  1 -> ambang tidak terpenuhi;
  2 -> data tidak valid.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

from r6_common import (
    LABEL_MATA,
    DataR6Invalid,
    angka,
    baca_csv,
    boolean,
    label_mata,
    mae,
    persentase,
    teks,
    validasi_item_id,
    validasi_kolom,
)

AMBANG_AKURASI = 0.90
AMBANG_MAE_DERAJAT = 10.0
SEED_BOOTSTRAP = 20261130

GT_WAJIB = (
    "item_id",
    "eye_state",
    "yaw_deg",
    "pitch_deg",
    "face_visible",
)
PREDIKSI_WAJIB = (
    "item_id",
    "eye_state",
    "yaw_deg",
    "pitch_deg",
    "face_detected",
)


def muat_ground_truth(path: str) -> tuple[dict[str, dict], list[str]]:
    kolom, baris = baca_csv(path)
    validasi_kolom(kolom, GT_WAJIB, "ground truth")
    validasi_item_id(baris)

    hasil: dict[str, dict] = {}
    dikecualikan: list[str] = []
    for baris_i in baris:
        if not boolean(baris_i, "face_visible"):
            dikecualikan.append(teks(baris_i, "item_id"))
            continue
        mata = label_mata(baris_i, "eye_state")
        if mata is None:
            raise DataR6Invalid(
                f"Ground truth final tidak boleh memiliki eye_state kosong: "
                f"{teks(baris_i, 'item_id')}"
            )
        if mata == "unknown":
            raise DataR6Invalid(
                f"Ground truth dengan wajah terlihat tidak boleh unknown: "
                f"{teks(baris_i, 'item_id')}"
            )
        hasil[teks(baris_i, "item_id")] = {
            "eye_state": mata,
            "yaw": angka(baris_i, "yaw_deg"),
            "pitch": angka(baris_i, "pitch_deg"),
        }
    if not hasil:
        raise DataR6Invalid("Ground truth tidak memiliki frame dengan wajah terlihat")
    return hasil, dikecualikan


def muat_prediksi(path: str) -> dict[str, dict]:
    kolom, baris = baca_csv(path)
    validasi_kolom(kolom, PREDIKSI_WAJIB, "prediksi")
    validasi_item_id(baris)

    hasil: dict[str, dict] = {}
    for baris_i in baris:
        item_id = teks(baris_i, "item_id")
        terdeteksi = boolean(baris_i, "face_detected")
        prediksi_mata = label_mata(baris_i, "eye_state", tambahan=("not_detected",))
        if prediksi_mata is None:
            raise DataR6Invalid(f"eye_state prediksi kosong: {item_id}")
        if prediksi_mata == "unknown":
            raise DataR6Invalid(f"Prediksi tidak boleh unknown: {item_id}")
        if terdeteksi and prediksi_mata == "not_detected":
            raise DataR6Invalid(
                f"face_detected=true tetapi eye_state=not_detected: {item_id}"
            )
        if not terdeteksi and prediksi_mata != "not_detected":
            raise DataR6Invalid(
                f"face_detected=false tetapi eye_state={prediksi_mata}: {item_id}"
            )
        yaw = angka(baris_i, "yaw_deg", wajib=terdeteksi)
        pitch = angka(baris_i, "pitch_deg", wajib=terdeteksi)
        hasil[item_id] = {
            "eye_state": prediksi_mata,
            "yaw": yaw,
            "pitch": pitch,
            "face_detected": terdeteksi,
        }
    return hasil


def pasangkan(ground_truth: dict[str, dict], prediksi: dict[str, dict]) -> list[dict]:
    hilang = sorted(set(ground_truth) - set(prediksi))
    ekstra = sorted(set(prediksi) - set(ground_truth))
    if hilang or ekstra:
        contoh_hilang = ", ".join(hilang[:5])
        contoh_ekstra = ", ".join(ekstra[:5])
        raise DataR6Invalid(
            "Ground truth dan prediksi harus memiliki item_id identik. "
            f"Hilang: {len(hilang)} ({contoh_hilang}); ekstra: {len(ekstra)} "
            f"({contoh_ekstra})"
        )

    pasangan: list[dict] = []
    for item_id, benar in ground_truth.items():
        hasil = prediksi[item_id]
        terdeteksi = hasil["face_detected"]
        pasangan.append(
            {
                "item_id": item_id,
                "eye_benar": benar["eye_state"],
                "eye_prediksi": hasil["eye_state"],
                "yaw_benar": benar["yaw"],
                "pitch_benar": benar["pitch"],
                "yaw_prediksi": hasil["yaw"],
                "pitch_prediksi": hasil["pitch"],
                "terdeteksi": terdeteksi,
                "yaw_error": abs(benar["yaw"] - hasil["yaw"]) if terdeteksi else None,
                "pitch_error": (
                    abs(benar["pitch"] - hasil["pitch"]) if terdeteksi else None
                ),
            }
        )
    return pasangan


def metrik_eye_state(pasangan: list[dict]) -> dict:
    label = LABEL_MATA + ("not_detected",)
    matriks = {benar: {pred: 0 for pred in label} for benar in LABEL_MATA}
    benar_benar = 0
    for item in pasangan:
        matriks[item["eye_benar"]][item["eye_prediksi"]] += 1
        if item["eye_benar"] == item["eye_prediksi"]:
            benar_benar += 1

    total = len(pasangan)
    akurasi = benar_benar / total
    per_kelas: dict[str, dict] = {}
    for kelas in LABEL_MATA:
        tp = matriks[kelas][kelas]
        diprediksi = sum(matriks[kelas][pred] for pred in label)
        aktual = sum(matriks[benar][kelas] for benar in LABEL_MATA)
        presisi = tp / diprediksi if diprediksi else None
        recall = tp / aktual if aktual else None
        f1 = (
            2 * presisi * recall / (presisi + recall)
            if presisi is not None and recall is not None and presisi + recall > 0
            else (0.0 if presisi is not None and recall is not None else None)
        )
        per_kelas[kelas] = {
            "precision": None if presisi is None else round(presisi, 6),
            "recall": None if recall is None else round(recall, 6),
            "f1": None if f1 is None else round(f1, 6),
            "jumlah_aktual": aktual,
        }

    return {
        "accuracy": round(akurasi, 6),
        "accuracy_persen": persentase(akurasi),
        "jumlah_benar": benar_benar,
        "jumlah_item": total,
        "confusion_matrix": matriks,
        "per_class": per_kelas,
        "target": AMBANG_AKURASI,
        "lulus": akurasi >= AMBANG_AKURASI,
    }


def metrik_head_pose(pasangan: list[dict]) -> dict:
    terdeteksi = [item for item in pasangan if item["terdeteksi"]]
    yaw_mae = mae([item["yaw_error"] for item in terdeteksi])
    pitch_mae = mae([item["pitch_error"] for item in terdeteksi])
    return {
        "yaw_mae_derajat": None if yaw_mae is None else round(yaw_mae, 6),
        "pitch_mae_derajat": None if pitch_mae is None else round(pitch_mae, 6),
        "jumlah_dengan_prediksi": len(terdeteksi),
        "jumlah_tanpa_prediksi": len(pasangan) - len(terdeteksi),
        "rasio_deteksi_wajah": round(len(terdeteksi) / len(pasangan), 6),
        "target_mae_derajat": AMBANG_MAE_DERAJAT,
        "lulus": (
            yaw_mae is not None
            and pitch_mae is not None
            and yaw_mae <= AMBANG_MAE_DERAJAT
            and pitch_mae <= AMBANG_MAE_DERAJAT
        ),
    }


def bootstrap_ci(pasangan: list[dict], ulangan: int) -> dict:
    if ulangan <= 0 or not pasangan:
        return {"dijalankan": False, "ulangan": 0}
    rng = random.Random(SEED_BOOTSTRAP)
    n = len(pasangan)
    akurasi: list[float] = []
    yaw_mae: list[float] = []
    pitch_mae: list[float] = []

    for _ in range(ulangan):
        sampel = [pasangan[rng.randrange(n)] for _ in range(n)]
        benar = sum(1 for item in sampel if item["eye_benar"] == item["eye_prediksi"])
        akurasi.append(benar / n)
        terdeteksi = [item for item in sampel if item["terdeteksi"]]
        nilai_yaw = [item["yaw_error"] for item in terdeteksi]
        nilai_pitch = [item["pitch_error"] for item in terdeteksi]
        if nilai_yaw:
            yaw_mae.append(sum(nilai_yaw) / len(nilai_yaw))
        if nilai_pitch:
            pitch_mae.append(sum(nilai_pitch) / len(nilai_pitch))

    def interval(nilai: list[float]) -> list[float] | None:
        if not nilai:
            return None
        nilai = sorted(nilai)
        bawah = nilai[max(0, int(0.025 * len(nilai)) - 1)]
        atas = nilai[min(len(nilai) - 1, int(0.975 * len(nilai)))]
        return [round(bawah, 6), round(atas, 6)]

    return {
        "dijalankan": True,
        "ulangan": ulangan,
        "seed": SEED_BOOTSTRAP,
        "accuracy_ci95": interval(akurasi),
        "yaw_mae_ci95": interval(yaw_mae),
        "pitch_mae_ci95": interval(pitch_mae),
        "metode": "bootstrap nonparametrik pada item_id, α=0,05",
    }


def evaluasi(
    ground_truth_path: str, predictions_path: str, bootstrap: int = 1000
) -> dict:
    ground_truth, dikecualikan = muat_ground_truth(ground_truth_path)
    prediksi = muat_prediksi(predictions_path)

    dikecualikan_set = set(dikecualikan)
    item_tidak_dikenal = sorted(set(prediksi) - set(ground_truth) - dikecualikan_set)
    if item_tidak_dikenal:
        raise DataR6Invalid(
            "Prediksi memiliki item_id yang tidak ada di ground truth: "
            + ", ".join(item_tidak_dikenal[:5])
        )
    prediksi_dievaluasi = {
        item_id: nilai for item_id, nilai in prediksi.items() if item_id in ground_truth
    }
    diabaikan = len(dikecualikan_set & set(prediksi))
    pasangan = pasangkan(ground_truth, prediksi_dievaluasi)
    eye = metrik_eye_state(pasangan)
    pose = metrik_head_pose(pasangan)
    lulus = eye["lulus"] and pose["lulus"]
    return {
        "status": "PASS" if lulus else "FAIL",
        "sumber": {
            "ground_truth": str(ground_truth_path),
            "predictions": str(predictions_path),
        },
        "jumlah_item_dievaluasi": len(pasangan),
        "jumlah_dikecualikan_tanpa_wajah": len(dikecualikan),
        "jumlah_prediksi_diabaikan_tanpa_wajah": diabaikan,
        "eye_state": eye,
        "head_pose": pose,
        "interval_kepercayaan": bootstrap_ci(pasangan, bootstrap),
        "catatan": [
            "Frame tanpa wajah pada ground truth dikecualikan dari metrik.",
            "Prediksi face_detected=false dihitung salah pada eye state.",
            (
                "MAE yaw/pitch dihitung hanya pada frame dengan prediksi wajah; "
                "jumlah frame tanpa prediksi dilaporkan terpisah."
            ),
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "ground_truth", help="CSV ground truth final yang telah deadjudikasi"
    )
    parser.add_argument("predictions", help="CSV hasil deteksi pipeline")
    parser.add_argument("--output", help="Tulis laporan JSON ke path ini")
    parser.add_argument(
        "--bootstrap",
        type=int,
        default=1000,
        help="Jumlah ulangan bootstrap CI; 0 untuk menonaktifkan",
    )
    args = parser.parse_args(argv)

    try:
        laporan = evaluasi(args.ground_truth, args.predictions, args.bootstrap)
    except (DataR6Invalid, OSError) as exc:
        print(f"Data R6 tidak valid: {exc}", file=sys.stderr)
        return 2

    teks_json = json.dumps(laporan, ensure_ascii=False, indent=2)
    if args.output:
        Path(args.output).write_text(teks_json + "\n", encoding="utf-8")
    print(teks_json)
    return 0 if laporan["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
