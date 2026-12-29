"""Endpoint deteksi kantuk/anti-mengemudi (Fase 1).

Menambah endpoint:
- POST /api/v1/drowsiness/events — catat event kantuk per frame
- GET /api/v1/drowsiness/summary — ringkasan event per sesi
- POST /api/v1/drowsiness/acknowledge — tandai event sudah diawasi
"""

from __future__ import annotations

import datetime
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session as OrmSession

from app.db.database import get_db
from app.db.models import DrowsinessEvent, Session

from ..core import expire_session_if_needed, get_user_db

router = APIRouter()


def _sekarang_utc() -> datetime.datetime:
    """Waktu UTC naive agar konsisten dengan kolom DateTime di database."""
    return datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)


def _drowsiness_event_response(event: DrowsinessEvent) -> dict:
    return {
        "id": event.id,
        "session_id": event.session_id,
        "event_type": event.event_type,
        "level": event.level,
        "started_at": event.started_at.isoformat() if event.started_at else None,
        "ended_at": event.ended_at.isoformat() if event.ended_at else None,
        "duration_ms": event.duration_ms,
        "ear_min": event.ear_min if event.ear_min is not None else event.ear,
        "acknowledged": event.acknowledged,
        "created_at": event.created_at.isoformat() if event.created_at else None,
    }


@router.post("/api/v1/drowsiness/events", response_model=dict)
def submit_drowsiness_event(
    request: Request,
    session_id: int,
    event_type: str,  # "NORMAL" | "WARN" | "ALARM"
    level: str,  # "NORMAL" | "WARN" | "ALARM"
    ear: float | None = None,
    yaw: float | None = None,
    pitch: float | None = None,
    acknowledged: bool = False,
    db: OrmSession = Depends(get_db),
):
    """Catat event kantuk untuk frame ini."""
    # Ambil user dari request state (sudah di-set oleh middleware auth)
    user = getattr(request.state, "user", None)
    if not user:
        raise HTTPException(status_code=401, detail="Authentication required")

    # Verify session belongs to user. `user` dari middleware adalah username,
    # jadi harus diterjemahkan ke baris User dulu sebelum memakai id-nya.
    db_user = get_user_db(user, db)
    db_session = (
        db.query(Session)
        .filter(Session.id == session_id, Session.owner_id == db_user.id)
        .first()
    )
    if not db_session:
        raise HTTPException(status_code=404, detail="Session not found")
    if db_session.end_time is not None:
        raise HTTPException(status_code=400, detail="Session has ended")
    # Sesi yang melewati batas durasi diperlakukan seperti sesi berakhir.
    if expire_session_if_needed(db, db_session):
        raise HTTPException(status_code=400, detail="Session has ended")

    # Validasi event_type
    valid_types = ["NORMAL", "WARN", "ALARM"]
    if event_type not in valid_types:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid event_type. Must be one of: {valid_types}",
        )

    # Validasi level
    valid_levels = ["NORMAL", "WARN", "ALARM"]
    if level not in valid_levels:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid level. Must be one of: {valid_levels}",
        )

    sekarang = _sekarang_utc()

    # Satu episode per tipe. Saat event baru datang, episode lama untuk tipe
    # yang sama ditutup dan durasinya dihitung sampai alert berikutnya. Klien
    # tidak mengirim sinyal "kembali normal", jadi akhir episode didekati
    # dengan waktu alert berikutnya.
    ongoing = (
        db.query(DrowsinessEvent)
        .filter(
            DrowsinessEvent.session_id == session_id,
            DrowsinessEvent.event_type == event_type,
            DrowsinessEvent.ended_at.is_(None),
        )
        .order_by(DrowsinessEvent.started_at.desc())
        .first()
    )
    if ongoing:
        ongoing.duration_ms = max(
            0, int((sekarang - ongoing.started_at).total_seconds() * 1000)
        )
        ongoing.ended_at = sekarang

    # Buat event baru untuk episode ini.
    new_event = DrowsinessEvent(
        session_id=session_id,
        event_type=event_type,
        level=level,
        ear=ear,
        ear_min=ear,
        yaw=yaw,
        pitch=pitch,
        acknowledged=acknowledged,
        started_at=sekarang,
        ended_at=None,
        duration_ms=None,
    )
    db.add(new_event)
    db.commit()
    db.refresh(new_event)
    return _drowsiness_event_response(new_event)


@router.get("/api/v1/drowsiness/summary", response_model=dict)
def drowsiness_summary(
    request: Request,
    session_id: int | None = None,
    db: OrmSession = Depends(get_db),
):
    """Ringkasan event kantuk per sesi."""
    # Ambil user dari request state
    user = getattr(request.state, "user", None)
    if not user:
        raise HTTPException(status_code=401, detail="Authentication required")

    # Filter sessions owned by user
    db_user = get_user_db(user, db)
    query = db.query(Session).filter(Session.owner_id == db_user.id)
    if session_id:
        query = query.filter(Session.id == session_id)
    sessions = query.all()
    session_ids = [s.id for s in sessions]

    # Drowsiness events for these sessions
    events = (
        db.query(DrowsinessEvent)
        .filter(DrowsinessEvent.session_id.in_(session_ids))
        .all()
    )

    # Count by level
    level_counts: dict[str, int] = {"NORMAL": 0, "WARN": 0, "ALARM": 0}
    type_counts: dict[str, int] = {"NORMAL": 0, "WARN": 0, "ALARM": 0}
    total_duration = 0
    acknowledged_count = 0

    for e in events:
        level_counts[e.level] = level_counts.get(e.level, 0) + 1
        type_counts[e.event_type] = type_counts.get(e.event_type, 0) + 1
        if e.duration_ms:
            total_duration += e.duration_ms
        if e.acknowledged:
            acknowledged_count += 1

    # Find the most recent ALARM event if any
    last_alarm = None
    alarm_events = [e for e in events if e.level == "ALARM"]
    if alarm_events:
        last_alarm = max(alarm_events, key=lambda e: e.started_at)
        if last_alarm.started_at:
            last_alarm_started = last_alarm.started_at.isoformat()
        else:
            last_alarm_started = None

    return {
        "status": "ok",
        "total_events": len(events),
        "level_counts": level_counts,
        "type_counts": type_counts,
        "total_duration_ms": total_duration,
        "acknowledged_count": acknowledged_count,
        "last_alarm": (
            {
                "event_type": last_alarm.event_type if last_alarm else None,
                "level": last_alarm.level if last_alarm else None,
                "started_at": last_alarm_started,
                "duration_ms": last_alarm.duration_ms if last_alarm else None,
            }
            if last_alarm
            else None
        ),
        "sessions_covered": len(sessions),
    }


@router.post("/api/v1/drowsiness/acknowledge")
def drowsiness_acknowledge(
    request: Request,
    event_id: int,
    db: OrmSession = Depends(get_db),
):
    """Tandai event kantuk sudah diawasi oleh pengguna."""
    # Ambil user dari request state
    user = getattr(request.state, "user", None)
    if not user:
        raise HTTPException(status_code=401, detail="Authentication required")

    db_user = get_user_db(user, db)
    event = (
        db.query(DrowsinessEvent)
        .join(Session, DrowsinessEvent.session_id == Session.id)
        .filter(DrowsinessEvent.id == event_id, Session.owner_id == db_user.id)
        .first()
    )
    if not event:
        raise HTTPException(status_code=404, detail="Drowsiness event not found")

    event.acknowledged = True
    db.commit()
    db.refresh(event)

    return {"status": "ok", "acknowledged": True, "event_id": event.id}
