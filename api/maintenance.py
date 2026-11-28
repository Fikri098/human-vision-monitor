"""Tugas perawatan database: retensi data dan cleanup token dicabut.

Dijalankan sebagai background task oleh `api.main.lifespan`. Interval dan
retensi dapat diatur lewat environment variable tanpa mengubah kode.
"""

from __future__ import annotations

import asyncio
import datetime
import os
from typing import Tuple

from app.db.database import get_db
from app.db.models import DetectionResult, MonitoringLog, RevokedToken

from .core import _as_utc

RETENTION_DAYS = int(os.getenv("RETENTION_DAYS", "30"))
CLEANUP_INTERVAL_SECONDS = int(os.getenv("CLEANUP_INTERVAL_SECONDS", str(24 * 60 * 60)))


def _cutoff(days: int) -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=days)


def purge_expired_revoked_tokens(db, cutoff: datetime.datetime | None = None) -> int:
    """Hapus catatan refresh token yang sudah kedaluwarsa."""
    batas = cutoff or _cutoff(0)
    rows = db.query(RevokedToken).all()
    count = 0
    for row in rows:
        if row.expires_at is None:
            continue
        if _as_utc(row.expires_at) < batas:
            db.delete(row)
            count += 1
    if count:
        db.commit()
    return count


def purge_old_records(
    db, keep_days: int = RETENTION_DAYS, cutoff: datetime.datetime | None = None
) -> int:
    """Hapus detection_results dan monitoring_logs yang lebih tua dari retensi."""
    batas = cutoff or _cutoff(keep_days)
    count = 0

    for model, column in (
        (DetectionResult, DetectionResult.captured_at),
        (MonitoringLog, MonitoringLog.timestamp),
    ):
        rows = db.query(model).all()
        for row in rows:
            nilai = _as_utc(getattr(row, column.name))
            if nilai is not None and nilai < batas:
                db.delete(row)
                count += 1
    if count:
        db.commit()
    return count


def run_cleanup(db, keep_days: int = RETENTION_DAYS) -> Tuple[int, int]:
    """Jalankan seluruh cleanup. Mengembalikan (revoked, old_rows)."""
    revoked = purge_expired_revoked_tokens(db)
    old_rows = purge_old_records(db, keep_days=keep_days)
    return revoked, old_rows


async def _periodic_cleanup() -> None:
    """Loop tak terbatas: cleanup berkala tanpa memblokir event loop."""
    while True:
        await asyncio.sleep(CLEANUP_INTERVAL_SECONDS)
        db_gen = get_db()
        db = next(db_gen)
        try:
            run_cleanup(db)
        except Exception:
            db.rollback()
        finally:
            db.close()


__all__ = [
    "RETENTION_DAYS",
    "CLEANUP_INTERVAL_SECONDS",
    "purge_expired_revoked_tokens",
    "purge_old_records",
    "run_cleanup",
    "_periodic_cleanup",
]
