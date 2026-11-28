"""Kontrak respons error sesuai API Specification.

Kode VAL_001 (422), RATE_001 (429), dan AUTH_003 (403) harus benar-benar
terkembalikan oleh runtime, bukan hanya tercantum di openapi.yaml. Semua error
juga memakai satu format: status/code/message/details/timestamp.
"""

import pytest
from fastapi.testclient import TestClient

from api.main import app

client = TestClient(app)


def test_validation_error_memakai_format_blueprint() -> None:
    respons = client.post("/api/v1/auth/login", json={})
    assert respons.status_code == 422

    body = respons.json()
    assert body["status"] == "error"
    assert body["code"] == "VAL_001"
    assert body["message"]
    assert isinstance(body["details"], list)
    assert body["details"]
    assert "loc" in body["details"][0]
    assert "timestamp" in body


def test_status_auth_anonim_tidak_memunculkan_401() -> None:
    respons = client.get("/api/v1/auth/status")

    assert respons.status_code == 200
    assert respons.json() == {"authenticated": False}
    assert client.get("/api/v1/auth/me").status_code == 401


def test_favicon_tersedia() -> None:
    respons = client.get("/favicon.ico")

    assert respons.status_code == 200
    assert respons.headers["content-type"] == "image/svg+xml"
    assert "<svg" in respons.text


def test_rate_limit_memakai_kode_rate_001(monkeypatch: pytest.MonkeyPatch) -> None:
    import api.routers.auth_session as auth_session

    monkeypatch.setattr(auth_session, "check_rate_limit", lambda *a, **k: False)
    respons = client.post(
        "/api/v1/auth/login", json={"identifier": "u1", "password": "pw"}
    )
    assert respons.status_code == 429

    body = respons.json()
    assert body["status"] == "error"
    assert body["code"] == "RATE_001"
    assert "timestamp" in body


def test_csrf_ditolak_memakai_format_blueprint() -> None:
    respons = client.post(
        "/api/v1/auth/logout", headers={"Origin": "https://evil.example"}
    )
    assert respons.status_code == 403

    body = respons.json()
    assert body["status"] == "error"
    assert body["code"] == "AUTH_003"
    assert body["message"] == "CSRF token missing or mismatched"
    assert respons.headers["www-authenticate"] == 'csrf="verify origin"'


def test_csrf_ditolak_sebelum_handler_berjalan() -> None:
    """Handler logout menghapus cookie; jika tetap dipanggil, ada Set-Cookie.

    Penolakan CSRF harus terjadi sebelum call_next, otherwise efek samping
    request cross-site (INSERT/DELETE/UPDATE) tetap terjadi walau balasannya
    403.
    """
    respons = client.post(
        "/api/v1/auth/logout",
        headers={
            "Origin": "https://evil.example",
            "Cookie": "hvm_csrf_token=token-dari-cookie",
        },
    )
    assert respons.status_code == 403
    assert "set-cookie" not in respons.headers
