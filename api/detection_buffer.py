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
    try:
        db.bulk_save_objects(items)
        db.commit()
        return len(items)
    except IntegrityError:
        db.rollback()
        tersimpan = 0
        for item in items:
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
        buf = self._buffers.pop(session_id, [])
        _commit_detections(db, buf)

    def flush_all(self, db: OrmSession):
        all_items: List[DetectionResult] = []
        for buf in self._buffers.values():
            all_items.extend(buf)
        self._buffers.clear()
        _commit_detections(db, all_items)

    def count(self, session_id: int) -> int:
        return len(self._buffers.get(session_id, []))

    def max_seq(self, session_id: int) -> int:
        buf = self._buffers.get(session_id, ())
        return max((int(d.frame_seq) for d in buf), default=-1)


FLUSH_INTERVAL_SECONDS = 3

__all__ = ["DetectionBuffer", "FLUSH_INTERVAL_SECONDS", "_commit_detections"]
