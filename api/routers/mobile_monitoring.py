"""Endpoint batch metrik turunan untuk klien Android.

Klien mengirim frame dalam kelompok kecil (maksimal 500) agar tidak perlu
membuka WebSocket. Request hanya berisi metrik turunan, tidak pernah gambar
atau video mentah.
"""

from __future__ import annotations

import datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session as OrmSession

from app.db.database import get_db
from app.db.models import DetectionResult, Session

from ..core import expire_session_if_needed, get_user_db
from ..detection_buffer import _commit_detections
from ..schemas import MobileDetectionBatchPayload

router = APIRouter()


def _parse_captured_at(nilai: str | None) -> datetime.datetime | None:
    if not nilai:
        return None
    try:
        dt = datetime.datetime.fromisoformat(nilai)
    except ValueError:
        raise HTTPException(status_code=422, detail="Invalid captured_at format")
    # Simpan sebagai UTC naive agar konsisten dengan kolom DateTime database.
    # Nilai tanpa offset dianggap UTC (klien mengirim ISO 8601 dengan Z).
    if dt.tzinfo is None:
        return dt
    return dt.astimezone(datetime.timezone.utc).replace(tzinfo=None)


@router.post("/api/v1/mobile/monitoring/frames", response_model=dict)
def submit_mobile_frames(
    request: Request,
    payload: MobileDetectionBatchPayload,
    db: OrmSession = Depends(get_db),
):
    username = getattr(request.state, "user", None)
    if not username:
        raise HTTPException(status_code=401, detail="Authentication required")

    user = get_user_db(username, db)
    sesi = (
        db.query(Session)
        .filter(Session.id == payload.session_id, Session.owner_id == user.id)
        .first()
    )
    if not sesi:
        raise HTTPException(status_code=404, detail="Session not found")

    expire_session_if_needed(db, sesi)
    if sesi.end_time is not None:
        raise HTTPException(status_code=400, detail="Session has ended")

    seqs = [frame.frame_seq for frame in payload.frames]
    if len(seqs) != len(set(seqs)):
        raise HTTPException(status_code=422, detail="Duplicate frame_seq in batch")

    sudah_ada = {
        int(baris[0])
        for baris in (
            db.query(DetectionResult.frame_seq)
            .filter(
                DetectionResult.session_id == sesi.id,
                DetectionResult.frame_seq.in_(seqs),
            )
            .all()
        )
    }

    items: list[DetectionResult] = []
    for frame in payload.frames:
        if frame.frame_seq in sudah_ada:
            continue
        kepala = frame.head_pose.model_dump() if frame.head_pose else None
        captured = _parse_captured_at(frame.captured_at)
        kolom = dict(
            session_id=sesi.id,
            frame_seq=frame.frame_seq,
            eye_state=frame.eye_state,
            face_detected=frame.face_detected,
            eye_aspect_ratio=frame.eye_aspect_ratio,
            expression=frame.expression,
            expression_confidence=frame.expression_confidence,
            head_pose=kepala,
            head_pitch=kepala.get("pitch") if kepala else None,
            head_yaw=kepala.get("yaw") if kepala else None,
            head_roll=kepala.get("roll") if kepala else None,
        )
        # Jangan set captured_at=None: itu menimpa server_default dan membuat
        # kolom NULL. Biarkan default server yang mengisi bila klien kosong.
        if captured is not None:
            kolom["captured_at"] = captured
        items.append(DetectionResult(**kolom))

    diterima = _commit_detections(db, items)
    dilewati = len(payload.frames) - diterima
    return {
        "status": "ok",
        "session_id": sesi.id,
        "accepted": diterima,
        "skipped": dilewati,
        "next_frame_seq": max(seqs) + 1,
    }


__all__ = ["router", "submit_mobile_frames"]
