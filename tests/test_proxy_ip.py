"""IP klien untuk rate limiting hanya boleh diatur oleh proxy terpercaya."""

from starlette.requests import Request

from api import core


def buat_request(host: str, headers: dict[str, str] | None = None) -> Request:
    scope = {
        "type": "http",
        "client": (host, 12345),
        "headers": [
            (k.lower().encode("latin-1"), v.encode("latin-1"))
            for k, v in (headers or {}).items()
        ],
    }
    return Request(scope)


def test_xff_diabaikan_secara_default() -> None:
    """Default kosong mencegah klien lokal memilih IP rate-limit sendiri."""
    req = buat_request("127.0.0.1", {"X-Forwarded-For": "1.2.3.4"})
    assert core.get_client_ip(req) == "127.0.0.1"


def test_xff_dipakai_bila_proxy_dikonfigurasi(monkeypatch) -> None:
    monkeypatch.setattr(core, "TRUSTED_PROXIES", ("127.0.0.1", "172.17.0.0/16"))

    req = buat_request("127.0.0.1", {"X-Forwarded-For": "1.2.3.4, 10.0.0.1"})
    assert core.get_client_ip(req) == "1.2.3.4"

    proxy = buat_request("172.17.0.5", {"X-Real-IP": "5.6.7.8"})
    assert core.get_client_ip(proxy) == "5.6.7.8"

    # Host yang tidak terdaftar tetap tidak dipercaya.
    asing = buat_request("192.168.1.10", {"X-Forwarded-For": "9.9.9.9"})
    assert core.get_client_ip(asing) == "192.168.1.10"
