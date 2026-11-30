"""Uji mekanisme evaluator R6 memakai data SINTETIS — BUKAN bukti akademik.

Skrip ini menjawab satu pertanyaan sempit: apakah kedua evaluator masih
berfungsi setelah perubahan kode? Ia membuat CSV sintetis di direktori sementara,
menjalankan evaluate_r6_agreement.py dan evaluate_r6.py, lalu menghapus datanya.

Laporan sengaja memuat `boleh_dipakai_sebagai_bukti: false`. Angka di dalamnya
TIDAK boleh dikutip sebagai akurasi/kappa produk, karena tidak berasal dari
klip, annotator, atau consent sungguhan.

Usage:
    python scripts/r6_dry_run.py
"""

from __future__ import annotations

import csv
import json
import sys
import tempfile
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import evaluate_r6
import evaluate_r6_agreement

KOLOM_LABEL = [
    "item_id",
    "annotator_id",
    "eye_state",
    "yaw_deg",
    "pitch_deg",
    "face_visible",
    "confidence",
    "rationale",
    "annotated_at",
    "guideline_version",
    "status",
]
KOLOM_GT = [
    "item_id",
    "clip_id",
    "time_ms",
    "eye_state",
    "yaw_deg",
    "pitch_deg",
    "face_visible",
    "adjudicator_id",
    "adjudicated_at",
    "guideline_version",
    "notes",
]
KOLOM_PREDIKSI = [
    "item_id",
    "eye_state",
    "yaw_deg",
    "pitch_deg",
    "face_detected",
    "source",
]
LAPEL = (
    "open",
    "closed",
    "squint",
    "open",
    "closed",
    "squint",
    "open",
    "open",
    "closed",
    "squint",
    "open",
    "closed",
)
PERINGATAN = (
    "DATA SINTETIS. Hanya menguji alur evaluator, bukan akurasi/kappa produk. "
    "Dilarang dipakai sebagai bukti akademik atau klaim sidang."
)


def tulis(path: Path, kolom: list[str], baris: list[dict[str, object]]) -> None:
    with open(path, "w", encoding="utf-8", newline="") as handle:
        penulis = csv.DictWriter(handle, fieldnames=kolom)
        penulis.writeheader()
        penulis.writerows(baris)


def jalankan() -> dict:
    with tempfile.TemporaryDirectory(prefix="r6_dry_run_") as folder:
        dasar = Path(folder)
        label: list[dict[str, object]] = []
        ground_truth: list[dict[str, object]] = []
        prediksi: list[dict[str, object]] = []
        for indeks, mata in enumerate(LAPEL):
            item_id = f"sintetis_t{indeks * 200:07d}"
            yaw = float(indeks - 5)
            pitch = float(5 - indeks)
            for annotator, pembeda in (("ANN-01", 0.0), ("ANN-02", 0.25)):
                label.append(
                    {
                        "item_id": item_id,
                        "annotator_id": annotator,
                        "eye_state": mata,
                        "yaw_deg": yaw + pembeda,
                        "pitch_deg": pitch + pembeda,
                        "face_visible": "true",
                        "confidence": "high",
                        "rationale": "sintetis",
                        "annotated_at": "",
                        "guideline_version": "simulasi",
                        "status": "locked",
                    }
                )
            ground_truth.append(
                {
                    "item_id": item_id,
                    "clip_id": "sintetis",
                    "time_ms": indeks * 200,
                    "eye_state": mata,
                    "yaw_deg": yaw,
                    "pitch_deg": pitch,
                    "face_visible": "true",
                    "adjudicator_id": "SIMULASI",
                    "adjudicated_at": "",
                    "guideline_version": "simulasi",
                    "notes": "data sintetis",
                }
            )
            prediksi.append(
                {
                    "item_id": item_id,
                    "eye_state": mata if indeks < 11 else "squint",
                    "yaw_deg": yaw + 1.0,
                    "pitch_deg": pitch - 1.0,
                    "face_detected": "true",
                    "source": "sintetis",
                }
            )

        path_label = dasar / "independent_labels.csv"
        path_gt = dasar / "ground_truth.csv"
        path_prediksi = dasar / "predictions.csv"
        tulis(path_label, KOLOM_LABEL, label)
        tulis(path_gt, KOLOM_GT, ground_truth)
        tulis(path_prediksi, KOLOM_PREDIKSI, prediksi)

        agreement = evaluate_r6_agreement.evaluasi(str(path_label), bootstrap=0)
        akurasi = evaluate_r6.evaluasi(str(path_gt), str(path_prediksi), bootstrap=0)

    sesuai = (
        agreement["status"] == "QC_REQUIRED"
        and akurasi["status"] == "PASS"
        and akurasi["head_pose"]["yaw_mae_derajat"] == 1.0
    )
    return {
        "peringatan": PERINGATAN,
        "jenis": "SIMULASI_MEKANISME_EVALUATOR",
        "data_sintetis": True,
        "boleh_dipakai_sebagai_bukti": False,
        "status_pipeline": "PASS" if sesuai else "FAIL",
        "status_r6": "SIAP — MENUNGGU INPUT",
        "agreement": {
            "status": agreement["status"],
            "jumlah_item_berpasangan": agreement["jumlah_item_berpasangan"],
            "min_kappa": agreement["ambang_protokol"]["min_kappa"],
            "min_icc": agreement["ambang_protokol"]["min_icc"],
        },
        "akurasi": {
            "status": akurasi["status"],
            "jumlah_item_dievaluasi": akurasi["jumlah_item_dievaluasi"],
            "yaw_mae_derajat": akurasi["head_pose"]["yaw_mae_derajat"],
        },
        "catatan": [
            "File CSV sintetis dibuat dan dihapus di direktori sementara; tidak masuk repo.",
            "QC_REQUIRED muncul karena skrip tidak mengarang ambang kappa/ICC.",
            "PASS pada akurasi hanya berarti evaluator berjalan, bukan produk lulus R6.",
        ],
    }


def main() -> int:
    laporan = jalankan()
    print(json.dumps(laporan, ensure_ascii=False, indent=2))
    return 0 if laporan["status_pipeline"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
