"""Rotasi refresh token, deteksi reuse, dan pencabutan saat logout."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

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


app.dependency_overrides[get_db] = db_uji
client = TestClient(app)


def daftar_dan_login(nama: str) -> None:
    respons = client.post(
        "/api/v1/auth/register",
        json={
            "username": nama,
            "email": f"{nama}@example.com",
            "password": "password123",
        },
    )
    assert respons.status_code == 201, respons.text
    respons = client.post(
        "/api/v1/auth/login",
        json={"identifier": nama, "password": "password123"},
    )
    assert respons.status_code == 200, respons.text
    assert client.cookies.get("hvm_refresh_token")


def test_rotasi_tolak_penggunaan_ulang() -> None:
    daftar_dan_login("pemakai_ulang")
    lama = client.cookies.get("hvm_refresh_token")

    respons = client.post("/api/v1/auth/refresh")
    assert respons.status_code == 200, respons.text
    baru = client.cookies.get("hvm_refresh_token")
    assert baru and baru != lama, "refresh token tidak dirotasi"

    # Kembalikan token lama: harus ditolak karena sudah dicabut.
    client.cookies.set("hvm_refresh_token", lama)
    respons = client.post("/api/v1/auth/refresh")
    assert respons.status_code == 401
    assert "reuse" in respons.json()["message"]


def test_logout_mencabut_refresh_token() -> None:
    daftar_dan_login("pemakai_logout")
    token = client.cookies.get("hvm_refresh_token")

    respons = client.post("/api/v1/auth/logout")
    assert respons.status_code == 200, respons.text

    client.cookies.set("hvm_refresh_token", token)
    respons = client.post("/api/v1/auth/refresh")
    assert respons.status_code == 401
    assert "reuse" in respons.json()["message"]


def test_status_auth_menampilkan_pengguna_saat_login() -> None:
    daftar_dan_login("status_auth")

    respons = client.get("/api/v1/auth/status")

    assert respons.status_code == 200
    assert respons.json() == {
        "authenticated": True,
        "username": "status_auth",
        "is_admin": False,
    }


@pytest.fixture(autouse=True)
def bersihkan_cookie():
    client.cookies.clear()
    yield
    client.cookies.clear()
