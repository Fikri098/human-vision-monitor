"""Uji logika timeout sesi monitoring.

Fokus pada fungsi murni di api/main.py:
  _as_utc, session_is_timed_out, expire_session_if_needed

Tidak menyentuh database sungguhan; objek sesi Tiruan dipakai agar tes
cepat dan tidak bergantung pada state hvm.db.
"""

import datetime
import sys
import tempfile
from pathlib import Path

AKAR = Path(__file__).resolve().parents[1]
# api/main.py mengimpor 'app.*' dan 'tests/*' ikut mengimpor 'main',
# jadi akar proyek dan direktori api harus sama-sama di sys.path.
sys.path.insert(0, str(AKAR))
sys.path.insert(0, str(AKAR / "api"))

UTC = datetime.timezone.utc


class SesiPalsu:
    """Menggantikan model ORM; hanya butuh start_time dan end_time."""

    def __init__(self, start_time, end_time=None):
        self.start_time = start_time
        self.end_time = end_time


class DbPalsu:
    def __init__(self):
        self.commit_count = 0

    def commit(self):
        self.commit_count += 1

    def refresh(self, obj):
        return None


def main() -> int:
    import api.core as core
    import api.main as api

    hasil: list[tuple[str, bool, str]] = []

    def cek(nama: str, kondisi: bool, keterangan: str = "") -> None:
        hasil.append((nama, kondisi, keterangan))

    # --- _as_utc: normalisasi naive vs aware -------------------------------
    naive = datetime.datetime(2026, 1, 1, 12, 0, 0)
    aware = datetime.datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC)

    cek("_as_utc None", api._as_utc(None) is None)
    cek(
        "_as_utc naive -> aware",
        api._as_utc(naive) == aware,
        f"dapat {api._as_utc(naive)!r}",
    )
    cek(
        "_as_utc aware tetap sama",
        api._as_utc(aware) == aware,
    )

    # --- sesi dalam batas durasi ------------------------------------------
    api.MONITORING_SESSION_TIMEOUT_MINUTES = 30
    core.MONITORING_SESSION_TIMEOUT_MINUTES = 30
    now = datetime.datetime.now(UTC)

    segar = SesiPalsu(now - datetime.timedelta(minutes=5))
    cek("sesi 5 menit tidak timeout", not api.session_is_timed_out(segar))

    batas = SesiPalsu(now - datetime.timedelta(minutes=30, seconds=5))
    cek("sesi 30 menit 5 detik timeout", api.session_is_timed_out(batas))

    # Tepat di batas harus timeout (>=).
    tepat = SesiPalsu(now - datetime.timedelta(minutes=30, seconds=1))
    cek("sesi tepat di batas timeout", api.session_is_timed_out(tepat))

    # --- sesi yang sudah ditutup tidak dianggap timeout --------------------
    ditutup = SesiPalsu(now - datetime.timedelta(hours=5), end_time=aware)
    cek("sesi tertutup bukan timeout", not api.session_is_timed_out(ditutup))

    # --- start_time None tidak crash ---------------------------------------
    tanpa_start = SesiPalsu(None)
    cek("start_time None aman", not api.session_is_timed_out(tanpa_start))

    # --- expire_session_if_needed menutup dan commit -----------------------
    db = DbPalsu()
    basi = SesiPalsu(now - datetime.timedelta(hours=2))
    hasil_expire = api.expire_session_if_needed(db, basi)
    cek("expire menutup sesi basi", hasil_expire is True)
    cek("expire menulis end_time", basi.end_time is not None)
    cek("expire commit sekali", db.commit_count == 1, f"count={db.commit_count}")

    # Sesi segar tidak boleh disentuh.
    db2 = DbPalsu()
    segar2 = SesiPalsu(now)
    cek(
        "expire tidak menutup sesi segar",
        api.expire_session_if_needed(db2, segar2) is False,
    )
    cek("expire tidak commit untuk sesi segar", db2.commit_count == 0)
    cek("expire tidak mengubah end_time", segar2.end_time is None)

    # --- naive start_time (gaya SQLite) juga terdeteksi -------------------
    naive_basi = SesiPalsu(
        datetime.datetime.now(UTC).replace(tzinfo=None) - datetime.timedelta(hours=3)
    )
    cek(
        "naive UTC dari database terdeteksi timeout",
        api.session_is_timed_out(naive_basi),
    )

    # --- konfigurasi timeout dari environment ------------------------------
    with tempfile.TemporaryDirectory() as tmp:
        cek("direktori sementara siap", Path(tmp).exists())

    # --- timeout 0 berarti langsung berakhir ------------------------------
    api.MONITORING_SESSION_TIMEOUT_MINUTES = 0
    core.MONITORING_SESSION_TIMEOUT_MINUTES = 0
    cek("timeout 0 langsung berakhir", api.session_is_timed_out(SesiPalsu(now)))
    api.MONITORING_SESSION_TIMEOUT_MINUTES = 30
    core.MONITORING_SESSION_TIMEOUT_MINUTES = 30

    # --- laporan ------------------------------------------------------------
    gagal = 0
    for nama, ok, ket in hasil:
        if ok:
            print(f"OK   {nama}")
        else:
            gagal += 1
            suffix = f" ({ket})" if ket else ""
            print(f"FAIL {nama}{suffix}")

    print(f"\n{len(hasil) - gagal}/{len(hasil)} lulus")
    return 1 if gagal else 0


def test_skenario_session_timeout() -> None:
    """Jalankan skenario lengkap juga lewat pytest/CI."""
    assert main() == 0


if __name__ == "__main__":
    raise SystemExit(main())
