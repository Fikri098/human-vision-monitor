"""Uji integritas untuk migrasi b7d2e5a41c93.

Menjalankan upgrade pada database sementara lalu memeriksa:
  1. batasan unik (session_id, frame_seq) menolak duplikat
  2. sessions.owner_id memakai ON DELETE RESTRICT, bukan CASCADE
  3. cascade dari sessions ke detection_results tetap bekerja
  4. satu langkah downgrade mengembalikan skema ke CASCADE dan tanpa batasan unik

Catatan: pesan galat SQLite untuk UNIQUE tidak memuat nama constraint, jadi
pengujian lewat pesan tidak dim dipakai. Yang diperiksa adalah efeknya.
"""

import os
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

AKAR = Path(__file__).resolve().parents[1]
REVISI_AWAL = "c91484631827"


def jalankan_alembic(db_path: Path, *target: str) -> None:
    env = dict(os.environ)
    env["DATABASE_URL"] = f"sqlite:///{db_path.as_posix()}"
    hasil = subprocess.run(
        [sys.executable, "-m", "alembic", *target],
        cwd=AKAR,
        env=env,
        capture_output=True,
        text=True,
    )
    if hasil.returncode != 0:
        raise AssertionError(
            f"alembic {' '.join(target)} gagal:\n{hasil.stdout}\n{hasil.stderr}"
        )


def seed(conn: sqlite3.Connection) -> None:
    """Isi data dasar: satu user, satu sesi, dua frame berbeda."""
    conn.execute(
        "INSERT INTO users (username, email, hashed_password) "
        "VALUES ('u1', 'u1@example.com', 'hash')"
    )
    conn.execute("INSERT INTO sessions (owner_id) VALUES (1)")
    conn.execute(
        "INSERT INTO detection_results (session_id, frame_seq, eye_state) "
        "VALUES (1, 0, 'open')"
    )
    conn.execute(
        "INSERT INTO detection_results (session_id, frame_seq, eye_state) "
        "VALUES (1, 1, 'closed')"
    )
    conn.commit()


def test_upgrade_menerapkan_batasan_unik_dan_restrict() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp) / "test.db"
        jalankan_alembic(db, "upgrade", "head")

        conn = sqlite3.connect(db)
        try:
            # 0. Indeks komposit untuk detail sesi harus tersedia.
            indeks = {
                baris[1]
                for baris in conn.execute("PRAGMA index_list(detection_results)")
            }
            assert "idx_detection_session_ts" in indeks, "indeks detail sesi hilang"
            kolom = [
                baris[2]
                for baris in conn.execute("PRAGMA index_info(idx_detection_session_ts)")
            ]
            assert kolom == ["session_id", "captured_at"], f"kolom indeks: {kolom}"

            # 1. Foreign key sessions.owner_id harus RESTRICT.
            fk = list(conn.execute("PRAGMA foreign_key_list(sessions)"))
            assert fk, "foreign key sessions.owner_id hilang"
            assert fk[0][6].upper() == "RESTRICT", f"ondelete={fk[0][6]}"

            # 2. Batasan unik menolak duplikat pada sesi yang sama.
            seed(conn)
            try:
                conn.execute(
                    "INSERT INTO detection_results "
                    "(session_id, frame_seq, eye_state) VALUES (1, 0, 'squint')"
                )
                conn.commit()
            except sqlite3.IntegrityError:
                conn.rollback()
            else:
                raise AssertionError(
                    "duplikat (session_id, frame_seq) berhasil disimpan"
                )

            # Data yang gagal tidak boleh menambah baris baru.
            jumlah = conn.execute(
                "SELECT COUNT(*) FROM detection_results WHERE session_id = 1"
            ).fetchone()[0]
            assert jumlah == 2, f"expected 2 rows, got {jumlah}"

            # 3. Frame dengan seq berbeda pada sesi sama tetap boleh.
            conn.execute(
                "INSERT INTO detection_results "
                "(session_id, frame_seq, eye_state) VALUES (1, 2, 'open')"
            )
            conn.commit()
            jumlah = conn.execute(
                "SELECT COUNT(*) FROM detection_results WHERE session_id = 1"
            ).fetchone()[0]
            assert jumlah == 3, f"expected 3 rows after new seq, got {jumlah}"

            # 4. Seq yang sama pada sesi berbeda juga boleh.
            conn.execute("INSERT INTO sessions (owner_id) VALUES (1)")
            conn.execute(
                "INSERT INTO detection_results (session_id, frame_seq) VALUES (2, 0)"
            )
            conn.commit()

            # 5. RESTRICT harus benar-benar memblokir penghapusan user.
            conn.execute("PRAGMA foreign_keys = ON")
            try:
                conn.execute("DELETE FROM users WHERE id = 1")
                conn.commit()
            except sqlite3.IntegrityError:
                conn.rollback()
            else:
                raise AssertionError(
                    "user dengan sesi aktif masih bisa dihapus; harus RESTRICT"
                )

            # 6. Setelah sesi dihapus, user boleh dihapus dan cascade jalan.
            conn.execute("DELETE FROM sessions")
            conn.execute("DELETE FROM users WHERE id = 1")
            conn.commit()
            sisa = conn.execute("SELECT COUNT(*) FROM detection_results").fetchone()[0]
            assert sisa == 0, f"cascade gagal, {sisa} baris tersisa"
        finally:
            conn.close()


def test_downgrade_mengembalikan_skema() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp) / "test.db"
        jalankan_alembic(db, "upgrade", "head")
        jalankan_alembic(db, "downgrade", REVISI_AWAL)

        conn = sqlite3.connect(db)
        try:
            indeks = {
                baris[1]
                for baris in conn.execute("PRAGMA index_list(detection_results)")
            }
            assert (
                "idx_detection_session_ts" not in indeks
            ), "indeks tidak dihapus saat downgrade"

            fk = list(conn.execute("PRAGMA foreign_key_list(sessions)"))
            assert fk, "foreign key sessions.owner_id hilang setelah downgrade"
            assert fk[0][6].upper() == "CASCADE", f"ondelete={fk[0][6]}"

            # Batasan unik harus hilang: duplikat seq kini diterima.
            seed(conn)
            conn.execute(
                "INSERT INTO detection_results (session_id, frame_seq) VALUES (1, 0)"
            )
            conn.commit()
            jumlah = conn.execute(
                "SELECT COUNT(*) FROM detection_results WHERE session_id = 1 AND frame_seq = 0"
            ).fetchone()[0]
            assert jumlah == 2, f"expected 2 duplicate rows, got {jumlah}"
        finally:
            conn.close()


def test_skema_drowsiness_events_sesuai_model() -> None:
    """Head migrasi harus menghasilkan kolom dan default yang dipakai ORM."""
    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp) / "test.db"
        jalankan_alembic(db, "upgrade", "head")

        conn = sqlite3.connect(db)
        try:
            kolom = {
                baris[1]: baris
                for baris in conn.execute("PRAGMA table_info(drowsiness_events)")
            }
            for nama in ("ear", "ear_min", "yaw", "pitch"):
                assert nama in kolom, f"kolom {nama} hilang dari drowsiness_events"

            started = kolom["started_at"]
            assert started[3] == 1, "started_at harus NOT NULL"
            assert started[4], "started_at harus punya server_default"

            conn.execute(
                "INSERT INTO users (username, email, hashed_password) "
                "VALUES ('u2', 'u2@example.com', 'hash')"
            )
            conn.execute("INSERT INTO sessions (owner_id) VALUES (1)")
            conn.execute(
                "INSERT INTO drowsiness_events (session_id, event_type, level) "
                "VALUES (1, 'WARN', 'WARN')"
            )
            conn.commit()
            tersimpan = conn.execute(
                "SELECT started_at FROM drowsiness_events"
            ).fetchone()[0]
            assert tersimpan, "started_at tidak terisi otomatis"
        finally:
            conn.close()


def test_file_migrasi_tidak_terkena_gitignore() -> None:
    """Semua file revisi wajib ikut ter-commit, termasuk yang namanya fix*.

    ``.gitignore`` memiliki pola ``fix*.py`` untuk skrip scratch lokal. Pola
    itu pernah tanpa sengaja mengecualikan ``fix_sessions_pk.py``, sehingga
    clone baru gagal menjalankan ``alembic upgrade head`` karena revisi
    ``c3d4e5f6a7b8`` tidak ada.
    """
    hasil = subprocess.run(
        [
            "git",
            "ls-files",
            "--others",
            "--ignored",
            "--exclude-standard",
            "alembic/versions",
        ],
        cwd=AKAR,
        capture_output=True,
        text=True,
    )
    if hasil.returncode:
        raise AssertionError(f"git ls-files gagal: {hasil.stderr}")
    terabaikan = [
        baris
        for baris in hasil.stdout.splitlines()
        if baris.endswith(".py") and "__pycache__" not in baris
    ]
    assert not terabaikan, f"file migrasi terabaikan: {terabaikan}"


def main() -> int:
    tes = [
        test_upgrade_menerapkan_batasan_unik_dan_restrict,
        test_downgrade_mengembalikan_skema,
        test_skema_drowsiness_events_sesuai_model,
        test_file_migrasi_tidak_terkena_gitignore,
    ]
    gagal = 0
    for t in tes:
        try:
            t()
        except AssertionError as galat:
            gagal += 1
            print(f"FAIL {t.__name__}: {galat}")
        else:
            print(f"OK   {t.__name__}")
    print(f"\n{len(tes) - gagal}/{len(tes)} lulus")
    return 1 if gagal else 0


if __name__ == "__main__":
    raise SystemExit(main())
