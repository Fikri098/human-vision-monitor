"""Siapkan manifest frame dan kerangka CSV R6 dari metadata klip lokal.

Skrip ini sengaja TIDAK:
- membaca, menyalin, atau mengirim piksel video;
- mengisi label, consent, status etika, atau ambang kappa/ICC;
- menyimpan path absolut klip ke dalam CSV.

Yang dihasilkan hanyalah `item_id` yang stabil, waktu sampel pada 5 fps, dan
baris kosong sesuai template. File keluaran ditujukan untuk folder kerja lokal
atau, setelah diisi dan ditinjau, repo sebagai CSV turunan (tanpa gambar).

Usage:
    python scripts/r6_prepare.py --clip-id clip01 --duration-seconds 600 \
        --clip-file "/path/privat/rekaman.mp4" --output ./r6_work/clip01
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLAT = ROOT / "research" / "r6" / "templates"
KOLOM_MANIFEST = ["item_id", "clip_id", "clip_file", "time_ms", "sampling_fps"]
MAX_FRAME_DEFAULT = 6000
ID_AMAN = re.compile(r"^[A-Za-z0-9_-]+$")


class PrepareR6Invalid(ValueError):
    """Input persiapan R6 tidak memenuhi batas yang terdokumentasi."""


def header_templat(nama: str) -> list[str]:
    with open(TEMPLAT / nama, "r", encoding="utf-8-sig", newline="") as handle:
        return next(csv.reader(handle))


def nama_file_klip(nilai: str) -> str:
    """Ambil basename saja; path privat tidak boleh masuk ke CSV."""
    return Path(nilai.replace("\\", "/")).name


def daftar_waktu(durasi_detik: float, fps: float) -> list[int]:
    if durasi_detik <= 0:
        raise PrepareR6Invalid("--duration-seconds harus > 0")
    if fps <= 0 or fps > 30:
        raise PrepareR6Invalid("--fps harus berada di rentang (0, 30]")
    langkah_ms = round(1000 / fps)
    if langkah_ms <= 0:
        raise PrepareR6Invalid("--fps terlalu besar untuk resolusi milidetik")
    jumlah = int(durasi_detik * fps)
    return [indeks * langkah_ms for indeks in range(jumlah)]


def tulis_csv(path: Path, kolom: list[str], baris: list[dict[str, object]]) -> None:
    with open(path, "w", encoding="utf-8", newline="") as handle:
        penulis = csv.DictWriter(handle, fieldnames=kolom)
        penulis.writeheader()
        penulis.writerows(baris)


def siapkan(
    *,
    clip_id: str,
    output: str | Path,
    duration_seconds: float = 600,
    fps: float = 5,
    clip_file: str = "",
    annotators: str = "ANN-01,ANN-02",
    project_id: str = "R6-2026",
    assignment_id: str = "A01",
    batch: str = "pilot",
    guideline_version: str = "0.1",
    max_frames: int = MAX_FRAME_DEFAULT,
    force: bool = False,
) -> dict:
    if not ID_AMAN.fullmatch(clip_id):
        raise PrepareR6Invalid("clip_id hanya boleh memuat huruf, angka, '-', dan '_'")
    daftar_annotator = [item.strip() for item in annotators.split(",") if item.strip()]
    if len(daftar_annotator) != 2 or len(set(daftar_annotator)) != 2:
        raise PrepareR6Invalid("Protokol R6 memerlukan tepat dua annotator berbeda")
    if max_frames <= 0:
        raise PrepareR6Invalid("--max-frames harus > 0")

    waktu = daftar_waktu(duration_seconds, fps)
    if len(waktu) > max_frames:
        raise PrepareR6Invalid(
            f"Jumlah frame {len(waktu)} melebihi --max-frames {max_frames}; "
            "potong durasi atau naikkan batas secara sadar"
        )

    tujuan = Path(output).expanduser().resolve()
    tujuan.mkdir(parents=True, exist_ok=True)
    nama_target = (
        "frame_manifest.csv",
        "assignment_register.csv",
        "independent_labels.csv",
        "ground_truth.csv",
        "predictions.csv",
        "petunjuk.txt",
    )
    sudah_ada = [n for n in nama_target if (tujuan / n).exists()]
    if sudah_ada and not force:
        raise FileExistsError(
            "File sudah ada dan tidak ditimpa: " + ", ".join(sudah_ada)
        )

    clip_file_aman = nama_file_klip(clip_file)
    manifest = [
        {
            "item_id": f"{clip_id}_t{ms:07d}",
            "clip_id": clip_id,
            "clip_file": clip_file_aman,
            "time_ms": ms,
            "sampling_fps": fps,
        }
        for ms in waktu
    ]

    kolom_register = header_templat("assignment_register.csv")
    register = [
        {
            "project_id": project_id,
            "assignment_id": assignment_id,
            "annotator_id": annotator,
            "item_id": item["item_id"],
            "overlap_group": "OG-01",
            "assignment_batch": batch,
            "assigned_at": "",
            "due_at": "",
            "guideline_version": guideline_version,
            "status": "draft",
        }
        for item in manifest
        for annotator in daftar_annotator
    ]

    kolom_independen = header_templat("independent_labels.csv")
    independen = [
        {
            "item_id": item["item_id"],
            "annotator_id": annotator,
            "eye_state": "",
            "yaw_deg": "",
            "pitch_deg": "",
            "face_visible": "",
            "confidence": "",
            "rationale": "",
            "annotated_at": "",
            "guideline_version": guideline_version,
            "status": "draft",
        }
        for item in manifest
        for annotator in daftar_annotator
    ]

    kolom_gt = header_templat("ground_truth.csv")
    ground_truth = [
        {
            "item_id": item["item_id"],
            "clip_id": clip_id,
            "time_ms": item["time_ms"],
            "eye_state": "",
            "yaw_deg": "",
            "pitch_deg": "",
            "face_visible": "",
            "adjudicator_id": "",
            "adjudicated_at": "",
            "guideline_version": guideline_version,
            "notes": "",
        }
        for item in manifest
    ]

    kolom_prediksi = header_templat("predictions.csv")
    prediksi = [
        {
            "item_id": item["item_id"],
            "eye_state": "",
            "yaw_deg": "",
            "pitch_deg": "",
            "face_detected": "",
            "source": "",
        }
        for item in manifest
    ]

    tulis_csv(tujuan / "frame_manifest.csv", KOLOM_MANIFEST, manifest)
    tulis_csv(tujuan / "assignment_register.csv", kolom_register, register)
    tulis_csv(tujuan / "independent_labels.csv", kolom_independen, independen)
    tulis_csv(tujuan / "ground_truth.csv", kolom_gt, ground_truth)
    tulis_csv(tujuan / "predictions.csv", kolom_prediksi, prediksi)
    (tujuan / "petunjuk.txt").write_text(
        "\n".join(
            [
                "KERANGKA R6 — BELUM BERISI LABEL, BUKAN BUKTI AKADEMIK.",
                "",
                "1. Simpan klip mentah di lokasi privat; jangan salin ke repo.",
                (
                    f"2. Pemetaan {clip_id} -> "
                    f"{clip_file_aman or '(nama klip belum diisi)'} "
                    "hanya disimpan oleh pemilik data."
                ),
                (
                    "3. Isi independent_labels.csv secara buta oleh dua annotator; "
                    "status baru diubah ke locked setelah selesai."
                ),
                (
                    "4. Jalankan scripts/evaluate_r6_agreement.py, lalu adjudikasi "
                    "ke ground_truth.csv tanpa mengubah label independen."
                ),
                (
                    "5. Isi predictions.csv dari pipeline, lalu jalankan "
                    "scripts/evaluate_r6.py."
                ),
                (
                    "6. Isi template consent_and_ethics.md dan protocol_decision.md "
                    "sebelum metrik apa pun diklaim."
                ),
                "",
                "Path absolut klip sengaja tidak ditulis di file mana pun di folder ini.",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    return {
        "status": "DRAFT_SIAP_ANOTASI",
        "label_diisi": 0,
        "klaim_akademik": False,
        "clip_id": clip_id,
        "clip_file": clip_file_aman,
        "sampling_fps": fps,
        "durasi_detik": duration_seconds,
        "jumlah_item": len(manifest),
        "jumlah_baris_independen": len(independen),
        "annotator": daftar_annotator,
        "output": str(tujuan),
        "file": list(nama_target),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--clip-id", required=True)
    parser.add_argument("--duration-seconds", type=float, default=600)
    parser.add_argument("--fps", type=float, default=5)
    parser.add_argument(
        "--clip-file", default="", help="Nama/path klip; hanya basename yang disimpan"
    )
    parser.add_argument("--annotators", default="ANN-01,ANN-02")
    parser.add_argument("--project-id", default="R6-2026")
    parser.add_argument("--assignment-id", default="A01")
    parser.add_argument("--batch", default="pilot")
    parser.add_argument("--guideline-version", default="0.1")
    parser.add_argument("--max-frames", type=int, default=MAX_FRAME_DEFAULT)
    parser.add_argument("--output", required=True)
    parser.add_argument(
        "--force", action="store_true", help="Timpa kerangka yang sudah ada"
    )
    args = parser.parse_args(argv)

    try:
        laporan = siapkan(
            clip_id=args.clip_id,
            output=args.output,
            duration_seconds=args.duration_seconds,
            fps=args.fps,
            clip_file=args.clip_file,
            annotators=args.annotators,
            project_id=args.project_id,
            assignment_id=args.assignment_id,
            batch=args.batch,
            guideline_version=args.guideline_version,
            max_frames=args.max_frames,
            force=args.force,
        )
    except (PrepareR6Invalid, FileExistsError, OSError) as exc:
        print(f"Persiapan R6 gagal: {exc}", file=sys.stderr)
        return 2

    print(json.dumps(laporan, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
