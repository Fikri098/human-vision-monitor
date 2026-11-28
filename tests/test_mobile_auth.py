"""Autentikasi Bearer mobile: login, refresh rotation, logout, dan isolasi cookie."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from api.core import rate_limit_store
from api.main import app
from app.db.database import get_db
from app.db.models import Base

engine = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
Base.metadata.create_all(bind=engine)
SessionUji = sessionmaker(bind=engine, autocommit=False, autoflush=False)


def db_uji():
    db = SessionUji()
    try:
        yield db
    finally:
        db.close()


client = TestClient(app)


@pytest.fixture(autouse=True)
def lingkungan_uji():
    sebelumnya = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = db_uji
    rate_limit_store.clear()
    client.cookies.clear()
    yield
    if sebelumnya is None:
        app.dependency_overrides.pop(get_db, None)
    else:
        app.dependency_overrides[get_db] = sebelumnya
    client.cookies.clear()
    rate_limit_store.clear()


def daftar(nama: str) -> None:
    respons = client.post(
        "/api/v1/auth/register",
        json={
            "username": nama,
            "email": f"{nama}@example.com",
            "password": "password123",
        },
    )
    assert respons.status_code == 201, respons.text


def mobile_login(nama: str) -> dict:
    respons = client.post(
        "/api/v1/auth/mobile/login",
        json={"identifier": nama, "password": "password123"},
    )
    assert respons.status_code == 200, respons.text
    return respons.json()


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_mobile_login_menghasilkan_token_bearer_yang_dipakai_api() -> None:
    daftar("mobile_login_ok")
    data = mobile_login("mobile_login_ok")

    assert data["status"] == "ok"
    assert data["username"] == "mobile_login_ok"
    assert data["token_type"] == "Bearer"
    assert data["access_token"] and data["refresh_token"]
    assert data["expires_in"] == 1800

    respons = client.get("/api/v1/auth/status", headers=bearer(data["access_token"]))
    assert respons.status_code == 200
    assert respons.json() == {
        "authenticated": True,
        "username": "mobile_login_ok",
        "is_admin": False,
    }
    assert "hvm_access_token" not in client.cookies


def test_mobile_login_menolak_kredensial_salah() -> None:
    daftar("mobile_login_gagal")
    respons = client.post(
        "/api/v1/auth/mobile/login",
        json={"identifier": "mobile_login_gagal", "password": "salah"},
    )
    assert respons.status_code == 401
    assert respons.json()["code"] == "AUTH_001"


def test_mobile_login_terkena_rate_limit() -> None:
    daftar("mobile_rate")
    status = [
        client.post(
            "/api/v1/auth/mobile/login",
            json={"identifier": "mobile_rate", "password": "password123"},
        ).status_code
        for _ in range(6)
    ]
    assert status == [200, 200, 200, 200, 200, 429]


def test_mobile_refresh_merotasi_dan_menolak_reuse() -> None:
    daftar("mobile_refresh")
    awal = mobile_login("mobile_refresh")
    lama = awal["refresh_token"]

    respons = client.post("/api/v1/auth/mobile/refresh", json={"refresh_token": lama})
    assert respons.status_code == 200, respons.text
    baru = respons.json()
    assert baru["refresh_token"] != lama
    assert baru["access_token"] != awal["access_token"]

    reuse = client.post("/api/v1/auth/mobile/refresh", json={"refresh_token": lama})
    assert reuse.status_code == 401
    assert "reuse" in reuse.json()["message"]


def test_mobile_logout_mencabut_refresh_dan_idempotent() -> None:
    daftar("mobile_logout")
    data = mobile_login("mobile_logout")

    respons = client.post(
        "/api/v1/auth/mobile/logout",
        headers=bearer(data["access_token"]),
        json={"refresh_token": data["refresh_token"]},
    )
    assert respons.status_code == 200, respons.text

    ulang = client.post(
        "/api/v1/auth/mobile/logout",
        headers=bearer(data["access_token"]),
        json={"refresh_token": data["refresh_token"]},
    )
    assert ulang.status_code == 200

    refresh = client.post(
        "/api/v1/auth/mobile/refresh",
        json={"refresh_token": data["refresh_token"]},
    )
    assert refresh.status_code == 401
    assert "reuse" in refresh.json()["message"]


def test_refresh_token_tidak_bisa_dipakai_sebagai_access() -> None:
    daftar("mobile_salah_jenis")
    data = mobile_login("mobile_salah_jenis")

    respons = client.get("/api/v1/auth/status", headers=bearer(data["refresh_token"]))
    assert respons.status_code == 401


def test_access_token_tidak_bisa_dipakai_sebagai_refresh() -> None:
    daftar("mobile_salah_jenis_2")
    data = mobile_login("mobile_salah_jenis_2")

    respons = client.post(
        "/api/v1/auth/mobile/refresh",
        json={"refresh_token": data["access_token"]},
    )
    assert respons.status_code == 401


def test_bearer_invalid_tidak_jatuh_ke_cookie_web() -> None:
    daftar("mobile_fallback")
    client.post(
        "/api/v1/auth/login",
        json={"identifier": "mobile_fallback", "password": "password123"},
    )
    assert client.cookies.get("hvm_access_token")

    respons = client.get(
        "/api/v1/auth/status", headers={"Authorization": "Bearer token-rusak"}
    )
    assert respons.status_code == 401
    assert respons.headers["www-authenticate"] == "Bearer"


def test_bearer_tidak_memerlukan_csrf_header() -> None:
    daftar("mobile_csrf")
    data = mobile_login("mobile_csrf")

    respons = client.post(
        "/api/v1/sessions",
        headers=bearer(data["access_token"]),
        json={"title": "Sesi Android"},
    )
    assert respons.status_code == 200, respons.text
    assert respons.json()["title"] == "Sesi Android"
