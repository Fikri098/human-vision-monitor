"""Tests untuk backend rate limiting (memory, Redis, dan pemilihannya)."""

from __future__ import annotations

import pytest

from api import core, rate_limit
from api.rate_limit import (
    KEY_PREFIX,
    InMemoryRateLimiter,
    RedisRateLimiter,
    create_rate_limiter,
)


class FakeRedis:
    """Minimal client: mencatat argumen eval dan mengembalikan skenario tetap."""

    def __init__(self, hasil):
        self.hasil = list(hasil)
        self.panggilan = []

    def eval(self, script, numkeys, key, now, window, limit, member):
        self.panggilan.append((script, numkeys, key, now, window, limit, member))
        return self.hasil.pop(0)


def test_memory_limiter_sliding_window():
    limiter = InMemoryRateLimiter()
    assert limiter.allow("ip:1", max_requests=2, window_seconds=10, now=100) is True
    assert limiter.allow("ip:1", max_requests=2, window_seconds=10, now=101) is True
    assert limiter.allow("ip:1", max_requests=2, window_seconds=10, now=102) is False

    # Entry lama sudah keluar dari jendela.
    assert limiter.allow("ip:1", max_requests=2, window_seconds=10, now=111) is True


def test_memory_limiter_memisahkan_identifier():
    limiter = InMemoryRateLimiter()
    assert limiter.allow("login:a", 1, 60, now=100) is True
    assert limiter.allow("login:b", 1, 60, now=100) is True
    assert limiter.allow("login:a", 1, 60, now=100) is False


def test_redis_limiter_memanggil_script_atomik():
    fake = FakeRedis(hasil=[1, 0])
    limiter = RedisRateLimiter("redis://dummy", client=fake)

    assert limiter.allow("login:10.0.0.1", 5, 900, now=1000.5) is True
    assert limiter.allow("login:10.0.0.1", 5, 900, now=1000.6) is False
    assert len(fake.panggilan) == 2

    script, numkeys, key, now, window, limit, member = fake.panggilan[0]
    assert numkeys == 1
    assert key == f"{KEY_PREFIX}login:10.0.0.1"
    assert now == 1000.5
    assert window == 900
    assert limit == 5
    assert "ZREMRANGEBYSCORE" in script
    assert "ZADD" in script
    assert member.startswith("1000.500000-")


def test_create_limiter_memory_dan_auto_tanpa_redis_url():
    assert isinstance(create_rate_limiter(backend="memory"), InMemoryRateLimiter)
    assert isinstance(
        create_rate_limiter(backend="auto", redis_url=""), InMemoryRateLimiter
    )


def test_create_limiter_auto_fallback_bila_redis_gagal(monkeypatch):
    def gagal(url):
        raise RuntimeError("redis down")

    monkeypatch.setattr(rate_limit, "RedisRateLimiter", gagal)
    assert isinstance(
        create_rate_limiter(backend="auto", redis_url="redis://down"),
        InMemoryRateLimiter,
    )
    with pytest.raises(RuntimeError, match="Gagal terhubung"):
        create_rate_limiter(backend="redis", redis_url="redis://down")


def test_core_check_rate_limit_delegasi(monkeypatch):
    class LimiterPalsu:
        def allow(self, identifier, max_requests, window_seconds):
            return (identifier, max_requests, window_seconds)

    monkeypatch.setattr(core, "rate_limiter", LimiterPalsu())
    assert core.check_rate_limit("register:1.2.3.4") == (
        "register:1.2.3.4",
        core.RATE_LIMIT_MAX_REQUESTS,
        core.RATE_LIMIT_WINDOW_SECONDS,
    )
