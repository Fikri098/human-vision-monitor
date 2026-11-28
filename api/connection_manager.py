"""Manajemen koneksi WebSocket dan status urutan frame per sesi."""

from __future__ import annotations

import asyncio
import time
from typing import Any, Dict

from fastapi import WebSocket


class ConnectionManager:
    """Manajemen koneksi WebSocket dan status urutan frame per sesi.

    Dua hal yang sengaja dipisahkan:
    1. Koneksi (socket, user, task heartbeat) bersifat sementara dan hilang
       saat disconnect.
    2. Status urutan frame bertahan di ``_last_seq`` dan sengaja TIDAK dihapus
       saat disconnect, sehingga klien yang menyambung ulang melanjutkan
       penomoran yang sama.
    """

    def __init__(self) -> None:
        self._connections: Dict[int, Dict[str, Any]] = {}
        self._last_seq: Dict[int, int] = {}
        self._lock = asyncio.Lock()

    async def connect(
        self,
        websocket: WebSocket,
        session_id: int,
        user_id: int,
        last_seq: int,
    ) -> None:
        async with self._lock:
            self._connections[session_id] = {
                "websocket": websocket,
                "user_id": user_id,
                "send_lock": asyncio.Lock(),
                "pong_at": time.monotonic(),
                "ping_sent_at": None,
            }
            self._last_seq[session_id] = last_seq
            task = asyncio.create_task(self._heartbeat(session_id))
            self._connections[session_id]["heartbeat"] = task

    async def disconnect(self, session_id: int) -> None:
        async with self._lock:
            conn = self._connections.pop(session_id, None)
        if conn is None:
            return
        task = conn.get("heartbeat")
        if task is not None and task is not asyncio.current_task():
            task.cancel()
            try:
                await task
            except (asyncio.CancelledError, Exception):
                pass

    def is_connected(self, session_id: int) -> bool:
        return session_id in self._connections

    async def reset_sequence(self, session_id: int) -> None:
        async with self._lock:
            self._last_seq.pop(session_id, None)

    async def send_personal_message(self, session_id: int, message: dict) -> bool:
        conn = self._connections.get(session_id)
        if conn is None:
            return False
        try:
            async with conn["send_lock"]:
                await conn["websocket"].send_json(message)
            return True
        except Exception:
            await self.disconnect(session_id)
            return False

    def touch_pong(self, session_id: int) -> None:
        conn = self._connections.get(session_id)
        if conn is not None:
            conn["pong_at"] = time.monotonic()
            conn["ping_sent_at"] = None

    async def _heartbeat(self, session_id: int) -> None:
        from .realtime import (  # local import to avoid circular
            WS_PING_INTERVAL_SECONDS,
            WS_PONG_TIMEOUT_SECONDS,
        )

        try:
            while True:
                await asyncio.sleep(WS_PING_INTERVAL_SECONDS)
                conn = self._connections.get(session_id)
                if conn is None:
                    return

                conn["ping_sent_at"] = time.monotonic()
                if not await self.send_personal_message(
                    session_id, {"type": "ping", "timestamp": time.time()}
                ):
                    return

                if (
                    conn.get("ping_sent_at") is not None
                    and time.monotonic() - conn["pong_at"] > WS_PONG_TIMEOUT_SECONDS
                ):
                    await self.send_personal_message(
                        session_id,
                        {
                            "type": "error",
                            "code": "WS_HEARTBEAT_TIMEOUT",
                            "message": "Heartbeat timeout",
                        },
                    )
                    try:
                        await conn["websocket"].close(
                            code=4008, reason="Heartbeat timeout"
                        )
                    except Exception:
                        pass
                    await self.disconnect(session_id)
                    return
        except asyncio.CancelledError:
            raise
        except Exception:
            await self.disconnect(session_id)

    def expected_seq(self, session_id: int) -> int:
        return self.last_seq(session_id) + 1

    def last_seq(self, session_id: int) -> int:
        return self._last_seq.get(session_id, -1)

    def observe_seq(self, session_id: int, frame_seq: int) -> str:
        expected = self.expected_seq(session_id)
        if frame_seq < expected:
            return "stale"
        self._last_seq[session_id] = frame_seq
        return "ok" if frame_seq == expected else "gap"


__all__ = ["ConnectionManager"]
