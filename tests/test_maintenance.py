"""Tests untuk cleanup otomatis (retensi data & revoked token)."""

from __future__ import annotations

import datetime

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from api.maintenance import purge_expired_revoked_tokens, purge_old_records, run_cleanup
from app.db.models import (
    Base,
    DetectionResult,
    MonitoringLog,
    RevokedToken,
    Session,
    User,
)

UTS = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
LAMA = UTS - datetime.timedelta(days=60)
BARU = UTS - datetime.timedelta(minutes=5)


def _make_db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    user = User(
        username="pemilik",
        email="pemilik@example.com",
        hashed_password="x",
        is_active=True,
    )
    db.add(user)
    db.commit()
    sesi = Session(title="Sesi uji", owner_id=user.id, start_time=BARU)
    db.add(sesi)
    db.commit()
    return db, sesi.id


def test_purge_expired_revoked_tokens():
    db, _ = _make_db()
    db.add(RevokedToken(token_jti="lama", expires_at=LAMA))
    db.add(RevokedToken(token_jti="baru", expires_at=UTS + datetime.timedelta(days=1)))
    db.commit()

    assert purge_expired_revoked_tokens(db) == 1
    assert [r.token_jti for r in db.query(RevokedToken).all()] == ["baru"]


def test_purge_old_records():
    db, session_id = _make_db()
    db.add(
        DetectionResult(
            session_id=session_id, frame_seq=1, eye_state="open", captured_at=LAMA
        )
    )
    db.add(
        DetectionResult(
            session_id=session_id, frame_seq=2, eye_state="open", captured_at=BARU
        )
    )
    db.add(MonitoringLog(session_id=session_id, timestamp=LAMA))
    db.add(MonitoringLog(session_id=session_id, timestamp=BARU))
    db.commit()

    assert purge_old_records(db, keep_days=30) == 2
    assert [d.frame_seq for d in db.query(DetectionResult).all()] == [2]
    assert db.query(MonitoringLog).count() == 1


def test_run_cleanup_mengembalikan_jumlah():
    db, session_id = _make_db()
    db.add(RevokedToken(token_jti="lama", expires_at=LAMA))
    db.add(
        DetectionResult(
            session_id=session_id, frame_seq=1, eye_state="open", captured_at=LAMA
        )
    )
    db.commit()

    assert run_cleanup(db, keep_days=30) == (1, 1)
