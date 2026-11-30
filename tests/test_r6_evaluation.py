"""Regresi untuk aset evaluasi R6 (akurasi, agreement, dan skema CSV)."""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

import evaluate_r6
import evaluate_r6_agreement
import r6_common

TEMPLAT = ROOT / "research" / "r6" / "templates"


def tulis_csv(path: Path, kolom: list[str], baris: list[dict[str, object]]) -> None:
    with open(path, "w", encoding="utf-8", newline="") as handle:
        penulis = csv.DictWriter(handle, fieldnames=kolom)
        penulis.writeheader()
        penulis.writerows(baris)


def ground_truth_baik() -> tuple[list[str], list[dict[str, object]]]:
    kolom = [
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
    baris: list[dict[str, object]] = []
    for indeks in range(10):
        baris.append(
            {
                "item_id": f"clip01_t{indeks:04d}",
                "clip_id": "clip01",
                "time_ms": indeks * 200,
                "eye_state": "open" if indeks % 2 == 0 else "closed",
                "yaw_deg": float(indeks - 4),
                "pitch_deg": float(4 - indeks),
                "face_visible": "true",
                "adjudicator_id": "ADJ-01",
                "adjudicated_at": "2026-12-01T00:00:00Z",
                "guideline_version": "0.1",
                "notes": "",
            }
        )
    return kolom, baris


def prediksi_baik(
    ground_truth: list[dict[str, object]],
) -> tuple[list[str], list[dict[str, object]]]:
    kolom = ["item_id", "eye_state", "yaw_deg", "pitch_deg", "face_detected", "source"]
    baris: list[dict[str, object]] = []
    for indeks, item in enumerate(ground_truth):
        # Sembilan dari sepuluh benar -> akurasi tepat 0,90.
        mata = item["eye_state"] if indeks < 9 else "squint"
        baris.append(
            {
                "item_id": item["item_id"],
                "eye_state": mata,
                "yaw_deg": item["yaw_deg"] + 1.0,
                "pitch_deg": item["pitch_deg"] - 1.0,
                "face_detected": "true",
                "source": "pipeline-web",
            }
        )
    return kolom, baris


def test_template_memiliki_header_yang_dibutuhkan_evaluator() -> None:
    for nama, wajib in (
        ("ground_truth.csv", evaluate_r6.GT_WAJIB),
        ("predictions.csv", evaluate_r6.PREDIKSI_WAJIB),
        ("independent_labels.csv", evaluate_r6_agreement.WAJIB),
    ):
        kolom, _ = r6_common.baca_csv(TEMPLAT / nama)
        assert set(wajib).issubset(kolom), f"{nama} kehilangan {wajib}"


def test_validasi_kolom_menolak_header_kurang() -> None:
    with pytest.raises(r6_common.DataR6Invalid, match="kehilangan kolom"):
        r6_common.validasi_kolom(["item_id"], ("item_id", "eye_state"), "contoh")


def test_evaluasi_pass_dan_nilai_ambang(tmp_path: Path) -> None:
    gt_kolom, gt_baris = ground_truth_baik()
    pr_kolom, pr_baris = prediksi_baik(gt_baris)
    gt = tmp_path / "ground_truth.csv"
    pr = tmp_path / "predictions.csv"
    tulis_csv(gt, gt_kolom, gt_baris)
    tulis_csv(pr, pr_kolom, pr_baris)

    laporan = evaluate_r6.evaluasi(str(gt), str(pr), bootstrap=0)
    assert laporan["status"] == "PASS"
    assert laporan["eye_state"]["accuracy"] == pytest.approx(0.9)
    assert laporan["eye_state"]["jumlah_benar"] == 9
    assert laporan["head_pose"]["yaw_mae_derajat"] == pytest.approx(1.0)
    assert laporan["head_pose"]["pitch_mae_derajat"] == pytest.approx(1.0)
    assert laporan["head_pose"]["rasio_deteksi_wajah"] == pytest.approx(1.0)


def test_frame_tanpa_wajah_dikecualikan_dari_metrik(tmp_path: Path) -> None:
    gt_kolom, gt_baris = ground_truth_baik()
    gt_baris.append(
        {
            "item_id": "clip01_t9999",
            "clip_id": "clip01",
            "time_ms": 9999,
            "eye_state": "unknown",
            "yaw_deg": "",
            "pitch_deg": "",
            "face_visible": "false",
            "adjudicator_id": "ADJ-01",
            "adjudicated_at": "2026-12-01T00:00:00Z",
            "guideline_version": "0.1",
            "notes": "wajah tertutup tangan",
        }
    )
    pr_kolom, pr_baris = prediksi_baik(gt_baris[:-1])
    pr_baris.append(
        {
            "item_id": "clip01_t9999",
            "eye_state": "not_detected",
            "yaw_deg": "",
            "pitch_deg": "",
            "face_detected": "false",
            "source": "pipeline-web",
        }
    )
    gt = tmp_path / "ground_truth.csv"
    pr = tmp_path / "predictions.csv"
    tulis_csv(gt, gt_kolom, gt_baris)
    tulis_csv(pr, pr_kolom, pr_baris)

    laporan = evaluate_r6.evaluasi(str(gt), str(pr), bootstrap=0)
    assert laporan["jumlah_item_dievaluasi"] == 10
    assert laporan["jumlah_dikecualikan_tanpa_wajah"] == 1


def test_confusion_matrix_mencatat_not_detected_sebagai_salah(tmp_path: Path) -> None:
    gt_kolom, gt_baris = ground_truth_baik()
    pr_kolom, pr_baris = prediksi_baik(gt_baris)
    pr_baris[0]["face_detected"] = "false"
    pr_baris[0]["eye_state"] = "not_detected"
    pr_baris[0]["yaw_deg"] = ""
    pr_baris[0]["pitch_deg"] = ""
    gt = tmp_path / "ground_truth.csv"
    pr = tmp_path / "predictions.csv"
    tulis_csv(gt, gt_kolom, gt_baris)
    tulis_csv(pr, pr_kolom, pr_baris)

    laporan = evaluate_r6.evaluasi(str(gt), str(pr), bootstrap=0)
    assert laporan["eye_state"]["confusion_matrix"]["open"]["not_detected"] == 1
    assert laporan["head_pose"]["jumlah_tanpa_prediksi"] == 1
    assert laporan["status"] == "FAIL"


def test_item_id_bertolak_belakang_ditolak(tmp_path: Path) -> None:
    gt_kolom, gt_baris = ground_truth_baik()
    pr_kolom, pr_baris = prediksi_baik(gt_baris)
    pr_baris.pop()
    gt = tmp_path / "ground_truth.csv"
    pr = tmp_path / "predictions.csv"
    tulis_csv(gt, gt_kolom, gt_baris)
    tulis_csv(pr, pr_kolom, pr_baris)

    with pytest.raises(r6_common.DataR6Invalid, match="item_id identik"):
        evaluate_r6.evaluasi(str(gt), str(pr), bootstrap=0)


def test_exit_code_evaluator(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    gt_kolom, gt_baris = ground_truth_baik()
    pr_kolom, pr_baris = prediksi_baik(gt_baris)
    gt = tmp_path / "ground_truth.csv"
    pr = tmp_path / "predictions.csv"
    tulis_csv(gt, gt_kolom, gt_baris)
    tulis_csv(pr, pr_kolom, pr_baris)

    assert evaluate_r6.main([str(gt), str(pr), "--bootstrap", "0"]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "PASS"

    pr_baris[-1]["eye_state"] = "squint"
    pr_baris[-2]["eye_state"] = "squint"
    tulis_csv(pr, pr_kolom, pr_baris)
    assert evaluate_r6.main([str(gt), str(pr), "--bootstrap", "0"]) == 1
    assert json.loads(capsys.readouterr().out)["status"] == "FAIL"

    assert evaluate_r6.main([str(gt), str(tmp_path / "tidak-ada.csv")]) == 2
    assert "Data R6 tidak valid" in capsys.readouterr().err


def test_cohen_kappa_dan_raw_agreement() -> None:
    kappa, raw = evaluate_r6_agreement.cohen_kappa(
        ["open", "open", "closed", "closed"],
        ["open", "closed", "closed", "closed"],
    )
    assert kappa == pytest.approx(0.5)
    assert raw == pytest.approx(0.75)


def test_icc_2_1_absolute_agreement() -> None:
    nilai = [1.0, 2.0, 3.0, 4.0]
    assert evaluate_r6_agreement.icc_2_1(nilai, list(nilai)) == pytest.approx(1.0)
    assert evaluate_r6_agreement.icc_2_1(nilai, [x + 1 for x in nilai]) < 1.0


def test_agreement_qc_required_tanpa_ambang(tmp_path: Path) -> None:
    kolom = [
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
    baris: list[dict[str, object]] = []
    for indeks in range(6):
        for annotator in ("ANN-01", "ANN-02"):
            baris.append(
                {
                    "item_id": f"clip01_t{indeks:04d}",
                    "annotator_id": annotator,
                    "eye_state": "open" if indeks % 2 == 0 else "closed",
                    "yaw_deg": float(indeks),
                    "pitch_deg": float(-indeks),
                    "face_visible": "true",
                    "confidence": "high",
                    "rationale": "",
                    "annotated_at": "2026-12-01T00:00:00Z",
                    "guideline_version": "0.1",
                    "status": "locked",
                }
            )
    path = tmp_path / "independent_labels.csv"
    tulis_csv(path, kolom, baris)

    laporan = evaluate_r6_agreement.evaluasi(str(path), bootstrap=0)
    assert laporan["status"] == "QC_REQUIRED"
    assert laporan["eye_state"]["cohen_kappa"] == pytest.approx(1.0)
    assert laporan["head_pose"]["icc_2_1_yaw"] == pytest.approx(1.0)


def test_agreement_exit_code_dengan_ambang(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    kolom = [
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
    baris: list[dict[str, object]] = []
    for indeks in range(4):
        for annotator, mata in (
            ("ANN-01", "open"),
            ("ANN-02", "closed" if indeks == 0 else "open"),
        ):
            baris.append(
                {
                    "item_id": f"clip01_t{indeks:04d}",
                    "annotator_id": annotator,
                    "eye_state": mata,
                    "yaw_deg": 2.0,
                    "pitch_deg": 2.0,
                    "face_visible": "true",
                    "confidence": "high",
                    "rationale": "",
                    "annotated_at": "2026-12-01T00:00:00Z",
                    "guideline_version": "0.1",
                    "status": "locked",
                }
            )
    path = tmp_path / "independent_labels.csv"
    tulis_csv(path, kolom, baris)

    assert evaluate_r6_agreement.main([str(path), "--bootstrap", "0"]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "QC_REQUIRED"
    assert (
        evaluate_r6_agreement.main(
            [str(path), "--min-kappa", "0.9", "--min-icc", "0.9", "--bootstrap", "0"]
        )
        == 1
    )
    assert json.loads(capsys.readouterr().out)["status"] == "FAIL"
