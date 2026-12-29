"""Buffer deteksi di memori sebelum bulk-insert ke DB."""

from __future__ import annotations

from collections import defaultdict
from typing import Dict, List

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as OrmSession

from app.db.models import DetectionResult


def _commit_detections(db: OrmSession, items: List[DetectionResult]) -> int:
    if not items:
        return 0

    # Buang duplikat di dalam satu batch. Tanpa ini, bulk insert gagal dan
    # fallback per-item ikut gagal karena dua objek dengan kunci sama
    # ditambahkan sebelum commit.
    unik: List[DetectionResult] = []
    terlihat: set[tuple[int, int]] = set()
    for item in items:
        kunci = (int(item.session_id), int(item.frame_seq))
        if kunci in terlihat:
            continue
        terlihat.add(kunci)
        unik.append(item)

    try:
        db.bulk_save_objects(unik)
        db.commit()
        return len(unik)
    except IntegrityError:
        db.rollback()
        tersimpan = 0
        for item in unik:
            duplikat = (
                db.query(DetectionResult.id)
                .filter(
                    DetectionResult.session_id == item.session_id,
                    DetectionResult.frame_seq == item.frame_seq,
                )
                .first()
            )
            if duplikat is None:
                db.add(item)
                tersimpan += 1
        db.commit()
        return tersimpan


class DetectionBuffer:
    def __init__(self):
        self._buffers: Dict[int, List[DetectionResult]] = defaultdict(list)

    def add(self, session_id: int, detection: DetectionResult):
        self._buffers[session_id].append(detection)

    def flush(self, session_id: int, db: OrmSession):
        buf = self._buffers.get(session_id)
        if not buf:
            return
        snapshot = list(buf)
        jumlah = len(snapshot)
        _commit_detections(db, snapshot)
        # Hapus hanya item yang sudah tersimpan agar frame baru yang masuk
        # saat commit tidak ikut terbuang.
        del buf[:jumlah]
        if not buf:
            self._buffers.pop(session_id, None)

    def flush_all(self, db: OrmSession):
        snapshot_counts: Dict[int, int] = {}
        all_items: List[DetectionResult] = []
        for session_id, buf in list(self._buffers.items()):
            if not buf:
                continue
            snapshot = list(buf)
            snapshot_counts[session_id] = len(snapshot)
            all_items.extend(snapshot)
        if not all_items:
            return
        # Commit dulu; bila gagal (error apa pun), buffer dipertahankan
        # agar frame tidak hilang dan dapat dicoba ulang.
        _commit_detections(db, all_items)
        for session_id, jumlah in snapshot_counts.items():
            buf = self._buffers.get(session_id)
            if buf is None:
                continue
            del buf[:jumlah]
            if not buf:
                self._buffers.pop(session_id, None)

    def count(self, session_id: int) -> int:
        return len(self._buffers.get(session_id, []))

    def max_seq(self, session_id: int) -> int:
        buf = self._buffers.get(session_id, ())
        return max((int(d.frame_seq) for d in buf), default=-1)


FLUSH_INTERVAL_SECONDS = 3

__all__ = ["DetectionBuffer", "FLUSH_INTERVAL_SECONDS", "_commit_detections"]
