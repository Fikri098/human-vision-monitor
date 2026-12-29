"""Real-time detection pipeline: WebSocket transport, buffering dan heartbeat.

Modul ini menjadi fasad (facade) yang menggabungkan:
- ``api.connection_manager`` (manajemen koneksi & heartbeat)
- ``api.detection_buffer`` (buffer & bulk insert)
- logika pemrosesan pesan dan endpoint WebSocket di modul ini.

Semua simbol lama tetap diekspor dari sini agar kompatibel dengan
``api.main`` dan test yang mengimport dari ``api.realtime``.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from typing import Any, NamedTuple, Optional
from urllib.parse import urlsplit

import jwt
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy import func
from sqlalchemy.orm import Session as OrmSession

from app.db.database import SessionLocal, get_db
from app.db.models import DetectionResult, Session, User

logger = logging.getLogger("hvm.realtime")

from .connection_manager import ConnectionManager
from .core import ALGORITHM, SECRET_KEY, expire_session_if_needed, token_is_revoked
from .detection_buffer import (
    DetectionBuffer,
    FLUSH_INTERVAL_SECONDS,
    _commit_detections,
)

# ---------------------------------------------------------------------------
# Konstanta
# ---------------------------------------------------------------------------
WS_PING_INTERVAL_SECONDS = 30
WS_PONG_TIMEOUT_SECONDS = 60

VALID_EYE_STATES = ("open", "closed", "squint")

MAX_BUFFERED_BATCH = 500

# ---------------------------------------------------------------------------
# Instance global
# ---------------------------------------------------------------------------
manager = ConnectionManager()
detection_buffer = DetectionBuffer()


async def _periodic_flush():
    while True:
        await asyncio.sleep(FLUSH_INTERVAL_SECONDS)
        db_gen = get_db()
        db = next(db_gen)
        try:
            detection_buffer.flush_all(db)
        except Exception:
            db.rollback()
            logger.exception("Periodic flush detections gagal")
        finally:
            db.close()


# ---------------------------------------------------------------------------
# Message processing helpers
# ---------------------------------------------------------------------------
async def kirim(session_id: int, message: dict) -> bool:
    return await manager.send_personal_message(session_id, message)


class HasilProses(NamedTuple):
    kirim: Optional[dict]
    lanjut: bool = True


def parse_head_pose(head_pose: Any) -> Optional[dict]:
    if not isinstance(head_pose, dict):
        return None
    hasil: dict[str, float] = {}
    for kunci in ("yaw", "pitch", "roll"):
        nilai = head_pose.get(kunci, 0.0)
        if not isinstance(nilai, (int, float)) or isinstance(nilai, bool):
            continue
        hasil[kunci] = float(nilai)
    return hasil or None


def proses_detection(
    db: Optional[OrmSession],
    session_id: int,
    message: dict,
    mgr: ConnectionManager,
) -> HasilProses:
    # Frame individual di-buffer di memori dan baru ditulis oleh flusher,
    # jadi jalur ini tidak membutuhkan sesi database.
    del db
    frame_seq = message.get("frame_seq")
    eye_state = message.get("eye_state")

    if not isinstance(frame_seq, int) or isinstance(frame_seq, bool) or frame_seq < 0:
        return HasilProses(
            {
                "type": "error",
                "code": "INVALID_PAYLOAD",
                "message": "frame_seq must be a non-negative integer",
            }
        )
    if eye_state not in VALID_EYE_STATES:
        return HasilProses(
            {
                "type": "error",
                "code": "INVALID_EYE_STATE",
                "message": f"Invalid eye_state. Must be one of: {list(VALID_EYE_STATES)}",
            }
        )

    expected_sebelum = mgr.expected_seq(session_id)
    hasil_seq = mgr.observe_seq(session_id, frame_seq)
    if hasil_seq == "stale":
        return HasilProses(
            {
                "type": "error",
                "code": "STALE_FRAME",
                "message": (
                    f"Frame {frame_seq} sudah pernah diproses; "
                    f"expected {mgr.expected_seq(session_id)}"
                ),
            }
        )

    hp = parse_head_pose(message.get("head_pose"))
    detection_buffer.add(
        session_id,
        DetectionResult(
            session_id=session_id,
            frame_seq=frame_seq,
            eye_state=eye_state,
            eye_aspect_ratio=message.get("eye_aspect_ratio"),
            expression=message.get("expression"),
            expression_confidence=message.get("expression_confidence"),
            face_detected=message.get("face_detected", True),
            head_pose=hp,
            head_pitch=hp.get("pitch") if hp else None,
            head_yaw=hp.get("yaw") if hp else None,
            head_roll=hp.get("roll") if hp else None,
        ),
    )

    if hasil_seq == "gap":
        return HasilProses(
            {
                "type": "seq_gap",
                "expected": expected_sebelum,
                "received": frame_seq,
                "message": (f"Frame {expected_sebelum} sampai {frame_seq - 1} hilang"),
            }
        )

    return HasilProses(
        {
            "type": "detection_ack",
            "frame_seq": frame_seq,
            "server_timestamp": time.time(),
        }
    )


def proses_buffered(
    db: OrmSession,
    session_id: int,
    message: dict,
    mgr: ConnectionManager,
) -> HasilProses:
    detections = message.get("detections")
    if not isinstance(detections, list):
        return HasilProses(
            {
                "type": "error",
                "code": "INVALID_PAYLOAD",
                "message": "detections must be a list",
            }
        )
    if len(detections) > MAX_BUFFERED_BATCH:
        return HasilProses(
            {
                "type": "error",
                "code": "BATCH_TOO_LARGE",
                "message": f"At most {MAX_BUFFERED_BATCH} buffered frames per message",
            }
        )

    diterima = 0
    dilewati = 0
    for det in detections:
        if not isinstance(det, dict):
            dilewati += 1
            continue
        frame_seq = det.get("frame_seq")
        eye_state = det.get("eye_state")
        if (
            not isinstance(frame_seq, int)
            or isinstance(frame_seq, bool)
            or frame_seq < 0
        ):
            dilewati += 1
            continue
        if eye_state not in VALID_EYE_STATES:
            dilewati += 1
            continue
        if mgr.observe_seq(session_id, frame_seq) == "stale":
            dilewati += 1
            continue
        hp = parse_head_pose(det.get("head_pose"))
        db.add(
            DetectionResult(
                session_id=session_id,
                frame_seq=frame_seq,
                eye_state=eye_state,
                eye_aspect_ratio=det.get("eye_aspect_ratio"),
                expression=det.get("expression"),
                expression_confidence=det.get("expression_confidence"),
                face_detected=det.get("face_detected", True),
                head_pose=hp,
                head_pitch=hp.get("pitch") if hp else None,
                head_yaw=hp.get("yaw") if hp else None,
                head_roll=hp.get("roll") if hp else None,
            )
        )
        diterima += 1

    db.commit()
    return HasilProses({"type": "buffered_ack", "count": diterima, "skipped": dilewati})


async def verify_ws_token(websocket: WebSocket) -> Optional[str]:
    cookie_header = websocket.headers.get("cookie", "")
    cookies = {}
    for part in cookie_header.split(";"):
        if "=" in part:
            k, v = part.strip().split("=", 1)
            cookies[k] = v

    token = cookies.get("hvm_access_token")
    if not token:
        return None

    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username = payload.get("sub")
    except jwt.PyJWTError:
        return None

    if not username:
        return None

    # Token yang sudah dicabut (logout/rotasi) tidak boleh membuka WebSocket.
    db = SessionLocal()
    try:
        if token_is_revoked(db, payload.get("jti")):
            return None
    except Exception:
        logger.exception("Gagal memeriksa revoked_tokens pada WebSocket")
    finally:
        db.close()
    return username


ws_router = APIRouter()


@ws_router.websocket("/ws/detection")
async def websocket_detection(websocket: WebSocket):
    origin = websocket.headers.get("origin")
    host = websocket.headers.get("host")
    if origin and host and urlsplit(origin).netloc.lower() != host.lower():
        await websocket.close(code=4003, reason="Origin mismatch")
        return

    username = await verify_ws_token(websocket)
    if not username:
        await websocket.close(code=4001, reason="Authentication required")
        return

    await websocket.accept()

    session_id: int | None = None

    # Fase inisialisasi memakai sesi DB singkat. Setelah init selesai, koneksi
    # dikembalikan ke pool agar tidak tertahan selama umur koneksi WebSocket.
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.username == username).first()
        if not user or not user.is_active:
            await websocket.close(code=4002, reason="User not found or deactivated")
            return

        init_message = await websocket.receive_json()
        if not isinstance(init_message, dict) or init_message.get("type") != "init":
            await websocket.close(code=4003, reason="Expected init message")
            return

        session_id = init_message.get("session_id")
        if (
            not isinstance(session_id, int)
            or isinstance(session_id, bool)
            or session_id <= 0
        ):
            await websocket.close(code=4004, reason="Missing or invalid session_id")
            return

        session = (
            db.query(Session)
            .filter(
                Session.id == session_id,
                Session.owner_id == user.id,
                Session.end_time.is_(None),
            )
            .first()
        )
        if not session:
            await websocket.close(code=4005, reason="Session not found or ended")
            return

        if expire_session_if_needed(db, session):
            await websocket.close(code=4005, reason="Session not found or ended")
            return

        if manager.is_connected(session_id):
            await websocket.close(code=4009, reason="Session already connected")
            return

        last_seq_row = (
            db.query(func.max(DetectionResult.frame_seq))
            .filter(DetectionResult.session_id == session_id)
            .scalar()
        )
        last_seq_db = int(last_seq_row) if last_seq_row is not None else -1
        last_seq = max(
            last_seq_db,
            manager.last_seq(session_id),
            detection_buffer.max_seq(session_id),
        )

        await manager.connect(websocket, session_id, user.id, last_seq)

        await websocket.send_json(
            {
                "type": "init_ack",
                "session_id": session_id,
                "expected_seq": manager.expected_seq(session_id),
                "ping_interval_seconds": WS_PING_INTERVAL_SECONDS,
            }
        )
    finally:
        db.close()

    try:
        while True:
            try:
                message = await websocket.receive_json()
            except WebSocketDisconnect:
                break
            except json.JSONDecodeError:
                await manager.send_personal_message(
                    session_id,
                    {
                        "type": "error",
                        "code": "INVALID_JSON",
                        "message": "Invalid JSON",
                    },
                )
                continue

            if not isinstance(message, dict):
                if not await kirim(
                    session_id,
                    {
                        "type": "error",
                        "code": "INVALID_PAYLOAD",
                        "message": "Message must be a JSON object",
                    },
                ):
                    break
                continue

            msg_type = message.get("type")

            if msg_type == "pong":
                manager.touch_pong(session_id)
                continue

            if msg_type == "detection":
                aksi = proses_detection(None, session_id, message, manager)
                if aksi.kirim is not None and not await kirim(session_id, aksi.kirim):
                    break
                if aksi.lanjut is False:
                    break

            elif msg_type == "buffered_data":
                msg_db = SessionLocal()
                try:
                    aksi = proses_buffered(msg_db, session_id, message, manager)
                except Exception:
                    msg_db.rollback()
                    logger.exception(
                        "Gagal menyimpan buffered_data sesi %s", session_id
                    )
                    aksi = HasilProses(
                        {
                            "type": "error",
                            "code": "DB_ERROR",
                            "message": "Failed to persist buffered data",
                        },
                        lanjut=False,
                    )
                finally:
                    msg_db.close()
                if aksi.kirim is not None and not await kirim(session_id, aksi.kirim):
                    break
                if aksi.lanjut is False:
                    break

            elif msg_type == "camera_status":
                if not await kirim(
                    session_id,
                    {
                        "type": "camera_status",
                        "status": message.get("status"),
                        "timestamp": time.time(),
                    },
                ):
                    break

            else:
                if not await kirim(
                    session_id,
                    {
                        "type": "error",
                        "code": "UNKNOWN_MESSAGE_TYPE",
                        "message": f"Unknown message type: {msg_type}",
                    },
                ):
                    break
    finally:
        if session_id is not None:
            cleanup_db = SessionLocal()
            try:
                detection_buffer.flush(session_id, cleanup_db)
            except Exception:
                cleanup_db.rollback()
                logger.exception(
                    "Gagal flush buffer saat disconnect sesi %s", session_id
                )
            finally:
                cleanup_db.close()
            await manager.disconnect(session_id)


__all__ = [
    "WS_PING_INTERVAL_SECONDS",
    "WS_PONG_TIMEOUT_SECONDS",
    "VALID_EYE_STATES",
    "MAX_BUFFERED_BATCH",
    "FLUSH_INTERVAL_SECONDS",
    "ConnectionManager",
    "manager",
    "DetectionBuffer",
    "detection_buffer",
    "_commit_detections",
    "_periodic_flush",
    "kirim",
    "HasilProses",
    "parse_head_pose",
    "proses_detection",
    "proses_buffered",
    "verify_ws_token",
    "websocket_detection",
    "ws_router",
]
