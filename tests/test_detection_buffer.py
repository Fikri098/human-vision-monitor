from __future__ import annotations

import pytest

from api.detection_buffer import DetectionBuffer
from app.db.models import DetectionResult


class FailingDatabase:
    def bulk_save_objects(self, items) -> None:
        raise RuntimeError("database unavailable")

    def commit(self) -> None:
        raise AssertionError("commit should not be reached")


class WorkingDatabase:
    def __init__(self) -> None:
        self.saved = []

    def bulk_save_objects(self, items) -> None:
        self.saved.extend(items)

    def commit(self) -> None:
        pass


def test_flush_retains_buffer_when_database_write_fails() -> None:
    buffer = DetectionBuffer()
    detection = DetectionResult(session_id=12, frame_seq=7, eye_state="open")
    buffer.add(12, detection)

    with pytest.raises(RuntimeError, match="database unavailable"):
        buffer.flush(12, FailingDatabase())

    assert buffer.count(12) == 1

    database = WorkingDatabase()
    buffer.flush(12, database)
    assert database.saved == [detection]
    assert buffer.count(12) == 0


def test_flush_all_retains_buffer_on_failure_and_keeps_new_items() -> None:
    buffer = DetectionBuffer()
    first = DetectionResult(session_id=1, frame_seq=0, eye_state="open")
    second = DetectionResult(session_id=1, frame_seq=1, eye_state="closed")
    buffer.add(1, first)

    with pytest.raises(RuntimeError, match="database unavailable"):
        buffer.flush_all(FailingDatabase())
    assert buffer.count(1) == 1

    class ConcurrentInsertDatabase:
        def __init__(self) -> None:
            self.saved = []

        def bulk_save_objects(self, items) -> None:
            self.saved.extend(items)
            # Simulasikan frame baru masuk saat bulk insert berlangsung.
            buffer.add(1, second)

        def commit(self) -> None:
            pass

    concurrent_db = ConcurrentInsertDatabase()
    buffer.flush_all(concurrent_db)
    assert concurrent_db.saved == [first]
    assert buffer.count(1) == 1

    final_db = WorkingDatabase()
    buffer.flush_all(final_db)
    assert final_db.saved == [second]
    assert buffer.count(1) == 0
