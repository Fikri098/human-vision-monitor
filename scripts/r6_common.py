"""Helper bersama untuk evaluasi akurasi R6.

Modul ini sengaja memakai Python standard library saja agar dapat dijalankan
di lingkungan kampus tanpa instalasi tambahan.
"""

from __future__ import annotations

import csv
import math
from pathlib import Path

LABEL_MATA = ("open", "closed", "squint")
LABEL_PREDIKSI = LABEL_MATA + ("not_detected",)
MISSING_TOKENS = {"", "na", "n/a", "null", "none", "nan"}
NILAI_BENAR = {"1", "true", "yes", "y", "ya"}
NILAI_SALAH = {"0", "false", "no", "n", "tidak"}


class DataR6Invalid(ValueError):
    """Raised when an R6 CSV does not satisfy the documented schema."""


def baca_csv(path: str | Path) -> tuple[list[str], list[dict[str, str]]]:
    with open(path, "r", encoding="utf-8-sig", newline="") as handle:
        pembaca = csv.DictReader(handle)
        if pembaca.fieldnames is None:
            raise DataR6Invalid(f"CSV tanpa header: {path}")
        return list(pembaca.fieldnames), list(pembaca)


def validasi_kolom(kolom: list[str], wajib: tuple[str, ...], nama: str) -> None:
    kurang = [k for k in wajib if k not in kolom]
    if kurang:
        raise DataR6Invalid(f"{nama} kehilangan kolom: {', '.join(kurang)}")


def teks(baris: dict[str, str], kolom: str) -> str:
    return (baris.get(kolom) or "").strip()


def label_mata(
    baris: dict[str, str], kolom: str, tambahan: tuple[str, ...] = ()
) -> str | None:
    nilai = teks(baris, kolom).lower()
    if nilai in MISSING_TOKENS:
        return None
    # `unknown` dipakai hanya untuk frame tanpa wajah yang terlihat; pemanggil
    # wajib menolaknya pada baris yang masuk metrik.
    diizinkan = set(LABEL_MATA) | {"unknown"} | set(tambahan)
    if nilai not in diizinkan:
        raise DataR6Invalid(f"Label mata tidak dikenal pada kolom {kolom}: {nilai!r}")
    return nilai


def boolean(baris: dict[str, str], kolom: str) -> bool:
    nilai = teks(baris, kolom).lower()
    if nilai in NILAI_BENAR:
        return True
    if nilai in NILAI_SALAH:
        return False
    raise DataR6Invalid(f"Nilai boolean tidak valid pada kolom {kolom}: {nilai!r}")


def angka(baris: dict[str, str], kolom: str, *, wajib: bool = True) -> float | None:
    nilai = teks(baris, kolom)
    if nilai.lower() in MISSING_TOKENS:
        if wajib:
            raise DataR6Invalid(f"Angka wajib kosong pada kolom {kolom}")
        return None
    try:
        hasil = float(nilai)
    except ValueError as exc:
        raise DataR6Invalid(f"Angka tidak valid pada kolom {kolom}: {nilai!r}") from exc
    if not math.isfinite(hasil):
        raise DataR6Invalid(f"Angka bukan hingga pada kolom {kolom}")
    return hasil


def validasi_item_id(baris: list[dict[str, str]]) -> None:
    ids = [teks(baris_i, "item_id") for baris_i in baris]
    if any(not item for item in ids):
        raise DataR6Invalid("Ada item_id kosong")
    if len(ids) != len(set(ids)):
        raise DataR6Invalid("item_id duplikat; gunakan ID stabil yang unik")


def rata_rata(nilai: list[float]) -> float | None:
    return sum(nilai) / len(nilai) if nilai else None


def mae(nilai: list[float]) -> float | None:
    if not nilai:
        return None
    return sum(abs(item) for item in nilai) / len(nilai)


def persentase(nilai: float | None) -> float | None:
    return None if nilai is None else round(nilai * 100, 4)


__all__ = [
    "LABEL_MATA",
    "LABEL_PREDIKSI",
    "DataR6Invalid",
    "angka",
    "baca_csv",
    "boolean",
    "label_mata",
    "mae",
    "persentase",
    "rata_rata",
    "teks",
    "validasi_item_id",
    "validasi_kolom",
]
