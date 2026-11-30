"""Notifikasi ringan untuk error 5xx.

Alert hanya dikirim bila ``ALERT_WEBHOOK_URL`` diisi. Payload sengaja tidak
memuat pesan exception, body, header, maupun kredensial agar log/webhook tidak
menjadi jalur bocornya token atau password.
"""

from __future__ import annotations

import datetime
import logging
import os

import httpx
from fastapi import Request

logger = logging.getLogger("hvm.alerts")


async def kirim_alert_5xx(request: Request, exc: Exception) -> None:
    """Catat exception dan kirim webhook opsional bila dikonfigurasi."""
    logger.exception(
        "Error 5xx pada %s %s", request.method, request.url.path, exc_info=exc
    )

    webhook = os.getenv("ALERT_WEBHOOK_URL", "").strip()
    if not webhook:
        return

    payload = {
        "status": "error",
        "code": "SERVER_ERROR",
        "method": request.method,
        "path": request.url.path,
        "error": type(exc).__name__,
        "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    }
    try:
        async with httpx.AsyncClient(timeout=2.0) as client:
            await client.post(webhook, json=payload)
    except Exception:
        # Alert tidak boleh mengubah respons 5xx yang sudah dikirim ke klien.
        logger.warning("Gagal mengirim alert 5xx ke webhook", exc_info=True)


__all__ = ["kirim_alert_5xx"]
