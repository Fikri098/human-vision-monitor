"""Backend rate limiter: in-memory untuk dev, Redis untuk multi-instance.

Kunci dan jendela waktu disimpan sebagai sorted set Redis sehingga semua
instance API berbagi kuota yang sama. Operasi dilakukan dalam satu script
Lua agar atomik (race-safe) tanpa perlu transaksi multi-langkah.
"""

from __future__ import annotations

import logging
import os
import threading
import time
import uuid
from collections import defaultdict
from typing import Protocol

logger = logging.getLogger(__name__)

KEY_PREFIX = "hvm:ratelimit:"

# Satu eval atomik: buang entry lama, hitung, lalu tambahkan bila masih boleh.
_LUA_ALLOW = """
local key = KEYS[1]
local now = tonumber(ARGV[1])
local window = tonumber(ARGV[2])
local limit = tonumber(ARGV[3])
local member = ARGV[4]

redis.call('ZREMRANGEBYSCORE', key, '-inf', now - window)
local count = redis.call('ZCARD', key)
if count >= limit then
    redis.call('PEXPIRE', key, window * 1000)
    return 0
end
redis.call('ZADD', key, now, member)
redis.call('PEXPIRE', key, window * 1000)
return 1
"""


class RateLimiter(Protocol):
    """Kontrak minimal yang dipakai `core.check_rate_limit`."""

    name: str

    def allow(
        self,
        identifier: str,
        max_requests: int,
        window_seconds: int,
        now: float | None = None,
    ) -> bool:
        """True bila request diizinkan, False bila kuota habis."""
        ...


class InMemoryRateLimiter:
    """Limiter berbasis dict, cocok untuk satu proses / pengembangan."""

    name = "memory"

    def __init__(self, store: dict[str, list[float]] | None = None):
        self._store = store if store is not None else defaultdict(list)
        self._lock = threading.Lock()

    def allow(
        self,
        identifier: str,
        max_requests: int,
        window_seconds: int,
        now: float | None = None,
    ) -> bool:
        saat = time.time() if now is None else now
        batas = saat - window_seconds
        with self._lock:
            entri = [ts for ts in self._store[identifier] if ts > batas]
            if len(entri) >= max_requests:
                self._store[identifier] = entri
                return False
            entri.append(saat)
            self._store[identifier] = entri
            return True


class RedisRateLimiter:
    """Limiter bersama lintas instance memakai Redis sorted set."""

    name = "redis"

    def __init__(self, redis_url: str, client=None):
        """Buat koneksi baru, atau pakai `client` (berguna untuk testing)."""
        if client is not None:
            self._client = client
        else:
            try:
                import redis  # type: ignore[import-not-found]
            except ImportError as exc:  # pragma: no cover - tergantung environment
                raise RuntimeError(
                    "Package 'redis' diperlukan untuk RATE_LIMIT_BACKEND=redis"
                ) from exc
            self._client = redis.Redis.from_url(
                redis_url,
                decode_responses=True,
                socket_connect_timeout=0.2,
                socket_timeout=0.2,
            )
            # Fail fast bila backend wajib Redis tidak tersedia.
            self._client.ping()

    def allow(
        self,
        identifier: str,
        max_requests: int,
        window_seconds: int,
        now: float | None = None,
    ) -> bool:
        saat = time.time() if now is None else now
        member = f"{saat:.6f}-{uuid.uuid4().hex}"
        hasil = self._client.eval(
            _LUA_ALLOW,
            1,
            f"{KEY_PREFIX}{identifier}",
            saat,
            window_seconds,
            max_requests,
            member,
        )
        return int(hasil) == 1


def create_rate_limiter(
    backend: str | None = None,
    redis_url: str | None = None,
    store: dict[str, list[float]] | None = None,
) -> RateLimiter:
    """Pilih backend sesuai environment, dengan fallback aman ke memory."""
    pilihan = (backend or os.getenv("RATE_LIMIT_BACKEND", "auto")).lower()
    url = redis_url if redis_url is not None else os.getenv("REDIS_URL", "")

    if pilihan == "memory":
        return InMemoryRateLimiter(store)
    if pilihan in {"redis", "auto"} and url:
        try:
            return RedisRateLimiter(url)
        except Exception as exc:
            if pilihan == "redis":
                raise RuntimeError(f"Gagal terhubung ke Redis: {exc}") from exc
            logger.warning(
                "Redis tidak tersedia (%s); rate limiter jatuh ke mode memory", exc
            )

    return InMemoryRateLimiter(store)


__all__ = [
    "KEY_PREFIX",
    "RateLimiter",
    "InMemoryRateLimiter",
    "RedisRateLimiter",
    "create_rate_limiter",
]
