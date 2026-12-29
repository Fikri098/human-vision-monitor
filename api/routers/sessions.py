"""Endpoint sesi monitoring beserta alias kompatibilitas blueprint."""

from __future__ import annotations

import datetime
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session as OrmSession

from app.db.database import get_db
from app.db.models import Session

from ..core import _as_utc, expire_session_if_needed, get_user_db
from ..schemas import (
    CreateSessionPayload,
    ListSessionsResponse,
    SessionResponse,
)
from .detections import ws_status

router = APIRouter()


def _iso_utc(nilai: datetime.datetime | None) -> str | None:
    """Serialisasi waktu DB (naive UTC) dengan penanda UTC eksplisit.

    Tanpa penanda zona, klien JavaScript akan membaca nilai sebagai waktu
    lokal sehingga jam yang ditampilkan bergeser.
    """
    if nilai is None:
        return None
    normal = _as_utc(nilai)
    return normal.isoformat() if normal else None


def _session_response(session: Session) -> SessionResponse:
    return SessionResponse(
        id=session.id,
        title=session.title,
        description=session.description,
        start_time=_iso_utc(session.start_time) or "",
        end_time=_iso_utc(session.end_time),
        owner_id=session.owner_id,
    )


@router.post("/api/v1/sessions", response_model=SessionResponse)
def create_session(
    request: Request, payload: CreateSessionPayload, db: OrmSession = Depends(get_db)
):
    user = getattr(request.state, "user", None)
    if not user:
        raise HTTPException(status_code=401, detail="Authentication required")

    db_user = get_user_db(user, db)

    # Sesi yang sudah lewat batas durasi ditutup lebih dulu, supaya sesi
    # basi tidak terus memblokir pembuatan sesi baru.
    for terbuka in (
        db.query(Session)
        .filter(Session.owner_id == db_user.id, Session.end_time.is_(None))
        .all()
    ):
        expire_session_if_needed(db, terbuka)

    # Check for active session (MON_003 - session conflict)
    active_session = (
        db.query(Session)
        .filter(Session.owner_id == db_user.id, Session.end_time.is_(None))
        .first()
    )
    if active_session:
        raise HTTPException(
            status_code=409,
            detail="Active session already exists",
            headers={"X-Error-Code": "MON_003"},
        )

    new_session = Session(
        title=payload.title, description=payload.description, owner_id=db_user.id
    )
    db.add(new_session)
    db.commit()
    db.refresh(new_session)

    return _session_response(new_session)


@router.get("/api/v1/sessions", response_model=ListSessionsResponse)
def list_sessions(request: Request, db: OrmSession = Depends(get_db)):
    user = getattr(request.state, "user", None)
    if not user:
        raise HTTPException(status_code=401, detail="Authentication required")

    db_user = get_user_db(user, db)
    sessions: List[Session] = (
        db.query(Session)
        .filter(Session.owner_id == db_user.id)
        .order_by(Session.start_time.desc())
        .all()
    )

    # Daftar sesi ikut reflects timeout: sesi basi ditutup saat dibaca.
    for s in sessions:
        expire_session_if_needed(db, s)

    return ListSessionsResponse(sessions=[_session_response(s) for s in sessions])


@router.get("/api/v1/sessions/{session_id}", response_model=SessionResponse)
def session_detail(request: Request, session_id: int, db: OrmSession = Depends(get_db)):
    user = getattr(request.state, "user", None)
    if not user:
        raise HTTPException(status_code=401, detail="Authentication required")

    db_user = get_user_db(user, db)
    session = (
        db.query(Session)
        .filter(Session.id == session_id, Session.owner_id == db_user.id)
        .first()
    )
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    expire_session_if_needed(db, session)

    return _session_response(session)


@router.delete("/api/v1/sessions/{session_id}")
def delete_session(
    request: Request,
    session_id: int,
    db: OrmSession = Depends(get_db),
    hard: bool = False,
):
    """Hapus sesi monitoring (soft by default, ``hard=true`` permanen)."""
    user = getattr(request.state, "user", None)
    if not user:
        raise HTTPException(status_code=401, detail="Authentication required")

    db_user = get_user_db(user, db)
    session = (
        db.query(Session)
        .filter(Session.id == session_id, Session.owner_id == db_user.id)
        .first()
    )
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    if hard:
        # Hard delete: cascade menghapus detection_results & monitoring_logs.
        db.delete(session)
        db.commit()
        return {"detail": f"Sesi {session_id} dihapus permanen", "mode": "hard"}

    # Soft delete: tutup sesi dengan mengisi end_time
    session.end_time = datetime.datetime.now(datetime.timezone.utc)
    db.commit()

    return {"detail": f"Sesi {session_id} dihapus", "mode": "soft"}


# ---------------------------------------------------------------------------
# Blueprint Specification Compatibility Aliases
# ---------------------------------------------------------------------------
@router.get("/api/v1/monitoring/status")
def api_v1_monitoring_status():
    return ws_status()


@router.get("/api/v1/monitoring/history")
def api_v1_monitoring_history(request: Request, db: OrmSession = Depends(get_db)):
    return list_sessions(request, db)


@router.get("/api/v1/monitoring/{session_id}")
def api_v1_monitoring_detail(
    request: Request, session_id: int, db: OrmSession = Depends(get_db)
):
    return session_detail(request, session_id, db)


@router.delete("/api/v1/monitoring/{session_id}")
def api_v1_monitoring_delete(
    request: Request,
    session_id: int,
    db: OrmSession = Depends(get_db),
    hard: bool = False,
):
    return delete_session(request, session_id, db, hard)


@router.post("/api/v1/monitoring/start")
def api_v1_monitoring_start(
    request: Request, payload: CreateSessionPayload, db: OrmSession = Depends(get_db)
):
    return create_session(request, payload, db)


@router.post("/api/v1/monitoring/stop")
def api_v1_monitoring_stop(request: Request, db: OrmSession = Depends(get_db)):
    user = getattr(request.state, "user", None)
    if not user:
        raise HTTPException(status_code=401, detail="Authentication required")
    db_user = get_user_db(user, db)
    active = (
        db.query(Session)
        .filter(Session.owner_id == db_user.id, Session.end_time.is_(None))
        .first()
    )
    if not active:
        raise HTTPException(status_code=404, detail="No active session found")
    active.end_time = datetime.datetime.now(datetime.timezone.utc)
    db.commit()
    return {
        "status": "ok",
        "message": f"Sesi {active.id} dihentikan",
        "session_id": active.id,
    }


__all__ = [
    "router",
    "create_session",
    "list_sessions",
    "session_detail",
    "delete_session",
    "api_v1_monitoring_status",
    "api_v1_monitoring_history",
    "api_v1_monitoring_detail",
    "api_v1_monitoring_delete",
    "api_v1_monitoring_start",
    "api_v1_monitoring_stop",
]
