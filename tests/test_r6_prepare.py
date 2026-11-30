"""Regresi untuk persiapan data R6 dan uji mekanisme evaluator sintetis."""

from __future__ import annotations

import csv
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

import evaluate_r6
import r6_common
import r6_dry_run
import r6_prepare

TEMPLAT = ROOT / "research" / "r6" / "templates"


def baca_header(path: Path) -> list[str]:
    with open(path, "r", encoding="utf-8-sig", newline="") as handle:
        return next(csv.reader(handle))


def test_manifest_deterministik_dan_item_id_stabil(tmp_path: Path) -> None:
    pertama = r6_prepare.siapkan(
        clip_id="clip01",
        output=tmp_path / "satu",
        duration_seconds=4,
        fps=5,
        clip_file="C:/privat/rekaman asli.mp4",
    )
    kedua = r6_prepare.siapkan(
        clip_id="clip01",
        output=tmp_path / "dua",
        duration_seconds=4,
        fps=5,
        clip_file="C:/privat/rekaman asli.mp4",
    )
    assert pertama["jumlah_item"] == 20
    assert pertama["file"] == kedua["file"]

    with open(
        tmp_path / "satu" / "frame_manifest.csv", encoding="utf-8", newline=""
    ) as handle:
        baris = list(csv.DictReader(handle))
    with open(
        tmp_path / "dua" / "frame_manifest.csv", encoding="utf-8", newline=""
    ) as handle:
        baris_lain = list(csv.DictReader(handle))
    assert baris == baris_lain
    assert baris[0]["item_id"] == "clip01_t0000000"
    assert baris[1]["item_id"] == "clip01_t0000200"


def test_skeleton_mengikuti_header_template(tmp_path: Path) -> None:
    r6_prepare.siapkan(clip_id="clip01", output=tmp_path, duration_seconds=2, fps=5)
    for nama, templat in (
        ("assignment_register.csv", "assignment_register.csv"),
        ("independent_labels.csv", "independent_labels.csv"),
        ("ground_truth.csv", "ground_truth.csv"),
        ("predictions.csv", "predictions.csv"),
    ):
        assert baca_header(tmp_path / nama) == baca_header(TEMPLAT / templat)


def test_skeleton_tidak_mengarang_label_dan_path_privat(tmp_path: Path) -> None:
    laporan = r6_prepare.siapkan(
        clip_id="clip01",
        output=tmp_path,
        duration_seconds=2,
        fps=5,
        clip_file="D:/folder privat/rekaman.mp4",
    )
    assert laporan["label_diisi"] == 0
    assert laporan["klaim_akademik"] is False
    assert laporan["clip_file"] == "rekaman.mp4"

    for nama in ("independent_labels.csv", "ground_truth.csv", "predictions.csv"):
        teks = (tmp_path / nama).read_text(encoding="utf-8")
        assert "D:/folder privat" not in teks
        assert "rekaman.mp4" not in teks or nama == "frame_manifest.csv"

    with open(
        tmp_path / "independent_labels.csv", encoding="utf-8", newline=""
    ) as handle:
        label = list(csv.DictReader(handle))
    assert {baris["status"] for baris in label} == {"draft"}
    assert all(baris["eye_state"] == "" for baris in label)
    assert all(baris["face_visible"] == "" for baris in label)


def test_skeleton_belum_bisa_dievaluasi(tmp_path: Path) -> None:
    r6_prepare.siapkan(clip_id="clip01", output=tmp_path, duration_seconds=2, fps=5)
    with pytest.raises(r6_common.DataR6Invalid):
        evaluate_r6.evaluasi(
            str(tmp_path / "ground_truth.csv"),
            str(tmp_path / "predictions.csv"),
            bootstrap=0,
        )


def test_menolak_timpa_tanpa_force_dan_jumlah_annotator_salah(tmp_path: Path) -> None:
    r6_prepare.siapkan(clip_id="clip01", output=tmp_path, duration_seconds=1, fps=5)
    with pytest.raises(FileExistsError, match="tidak ditimpa"):
        r6_prepare.siapkan(clip_id="clip01", output=tmp_path, duration_seconds=1, fps=5)
    with pytest.raises(r6_prepare.PrepareR6Invalid, match="dua annotator"):
        r6_prepare.siapkan(
            clip_id="clip01",
            output=tmp_path / "lain",
            annotators="ANN-01",
            duration_seconds=1,
            fps=5,
        )


def test_dry_run_menandai_simulasi_dan_tidak_mengarang_ambang() -> None:
    laporan = r6_dry_run.jalankan()
    assert laporan["status_pipeline"] == "PASS"
    assert laporan["status_r6"] == "SIAP — MENUNGGU INPUT"
    assert laporan["data_sintetis"] is True
    assert laporan["boleh_dipakai_sebagai_bukti"] is False
    assert laporan["agreement"]["status"] == "QC_REQUIRED"
    assert laporan["agreement"]["min_kappa"] is None
    assert laporan["akurasi"]["status"] == "PASS"
