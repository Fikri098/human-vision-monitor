"""Endpoint hasil deteksi dan status WebSocket."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as OrmSession

from app.db.database import get_db
from app.db.models import DetectionResult, Session

from ..core import _as_utc, expire_session_if_needed, get_user_db
from ..schemas import (
    DetectionResultResponse,
    ListDetectionResultsResponse,
    SubmitDetectionPayload,
)

router = APIRouter()


def _detection_response(detection: DetectionResult) -> DetectionResultResponse:
    captured = _as_utc(detection.captured_at)
    return DetectionResultResponse(
        id=detection.id,
        session_id=detection.session_id,
        frame_seq=detection.frame_seq,
        eye_state=detection.eye_state,
        eye_aspect_ratio=detection.eye_aspect_ratio,
        expression=detection.expression,
        expression_confidence=detection.expression_confidence,
        head_pose=detection.head_pose,
        head_pitch=detection.head_pitch,
        head_yaw=detection.head_yaw,
        head_roll=detection.head_roll,
        face_detected=detection.face_detected,
        captured_at=captured.isoformat() if captured else "",
    )


@router.post("/api/v1/detection-results", response_model=DetectionResultResponse)
def submit_detection(
    request: Request, payload: SubmitDetectionPayload, db: OrmSession = Depends(get_db)
):
    user = getattr(request.state, "user", None)
    if not user:
        raise HTTPException(status_code=401, detail="Authentication required")

    db_user = get_user_db(user, db)

    # Verify session belongs to user and is active
    session = (
        db.query(Session)
        .filter(Session.id == payload.session_id, Session.owner_id == db_user.id)
        .first()
    )
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    if session.end_time is not None:
        raise HTTPException(status_code=400, detail="Session has ended")
    # Sesi yang sudah lewat batas durasi diperlakukan sama dengan sesi
    # yang berakhir normal, agar penulisan berhenti otomatis.
    if expire_session_if_needed(db, session):
        raise HTTPException(status_code=400, detail="Session has ended")

    # Validate eye_state
    valid_eye_states = ["open", "closed", "squint"]
    if payload.eye_state not in valid_eye_states:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid eye_state. Must be one of: {valid_eye_states}",
        )

    # Validate frame_seq: must be non-negative integer
    if not isinstance(payload.frame_seq, int) or isinstance(payload.frame_seq, bool) or payload.frame_seq < 0:
        raise HTTPException(
            status_code=422,
            detail="Invalid frame_seq. Must be a non-negative integer",
        )

    # Validate head_pose if provided
    head_pose_dict = None
    hp_pitch = None
    hp_yaw = None
    hp_roll = None
    if payload.head_pose:
        hp_pitch = payload.head_pose.pitch
        hp_yaw = payload.head_pose.yaw
        hp_roll = payload.head_pose.roll
        head_pose_dict = {"yaw": hp_yaw, "pitch": hp_pitch, "roll": hp_roll}

    # Cek duplikat frame_seq di dalam sesi ini
    duplikat = db.query(DetectionResult).filter(
        DetectionResult.session_id == payload.session_id,
        DetectionResult.frame_seq == payload.frame_seq,
    ).first()
    if duplikat:
        raise HTTPException(
            status_code=409,
            detail=f"Duplicate frame_seq {payload.frame_seq} for session {payload.session_id}",
        )

    detection = DetectionResult(
        session_id=payload.session_id,
        frame_seq=payload.frame_seq,
        eye_state=payload.eye_state,
        eye_aspect_ratio=payload.eye_aspect_ratio,
        expression=payload.expression,
        expression_confidence=payload.expression_confidence,
        face_detected=(
            payload.face_detected if payload.face_detected is not None else True
        ),
        head_pose=head_pose_dict,
        head_pitch=hp_pitch,
        head_yaw=hp_yaw,
        head_roll=hp_roll,
    )
    db.add(detection)
    try:
        db.commit()
    except IntegrityError:
        # Dua request paralel dengan frame_seq sama: constraint DB menang.
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail=(
                f"Duplicate frame_seq {payload.frame_seq} "
                f"for session {payload.session_id}"
            ),
        )
    db.refresh(detection)

    return _detection_response(detection)


@router.get("/api/v1/detection-results", response_model=ListDetectionResultsResponse)
def list_detections(
    request: Request, session_id: int, db: OrmSession = Depends(get_db)
):
    user = getattr(request.state, "user", None)
    if not user:
        raise HTTPException(status_code=401, detail="Authentication required")

    db_user = get_user_db(user, db)

    # Verify session belongs to user
    session = (
        db.query(Session)
        .filter(Session.id == session_id, Session.owner_id == db_user.id)
        .first()
    )
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    detections = (
        db.query(DetectionResult)
        .filter(DetectionResult.session_id == session_id)
        .order_by(DetectionResult.frame_seq)
        .all()
    )

    return ListDetectionResultsResponse(
        results=[_detection_response(d) for d in detections]
    )


@router.get("/ws/status")
def ws_status():
    return {"status": "online", "camera": "available"}


__all__ = ["router", "submit_detection", "list_detections", "ws_status"]
