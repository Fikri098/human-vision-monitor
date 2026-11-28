"""Pengujian alur tombol Masuk, status peran, dan halaman admin."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from api.main import app
from api.routers import admin as admin_router
from api.routers import auth_register, auth_session
from app.db.database import get_db
from app.db.models import Base, User

ROOT = Path(__file__).resolve().parents[1]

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


@pytest.fixture
def client(monkeypatch):
    # Rate limit login/register/admin sengaja dinonaktifkan agar skenario
    # berikutnya tidak terkena kuota 5 permintaan / 15 menit.
    for modul in (auth_session, auth_register, admin_router):
        monkeypatch.setattr(
            modul, "check_rate_limit", lambda *args, **kwargs: True, raising=False
        )

    sebelumnya = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = db_uji
    uji = TestClient(app)
    uji.cookies.clear()
    yield uji
    uji.cookies.clear()
    if sebelumnya is None:
        app.dependency_overrides.pop(get_db, None)
    else:
        app.dependency_overrides[get_db] = sebelumnya


def daftar(uji: TestClient, nama: str) -> None:
    respons = uji.post(
        "/api/v1/auth/register",
        json={
            "username": nama,
            "email": f"{nama}@example.com",
            "password": "password123",
        },
    )
    assert respons.status_code == 201, respons.text


def masuk(uji: TestClient, nama: str) -> None:
    respons = uji.post(
        "/api/v1/auth/login",
        json={"identifier": nama, "password": "password123"},
    )
    assert respons.status_code == 200, respons.text


def test_tombol_masuk_mengisi_cookie_dan_status(client: TestClient) -> None:
    daftar(client, "masuk_ui_1")
    respons = client.post(
        "/api/v1/auth/login",
        json={"identifier": "masuk_ui_1", "password": "password123"},
    )

    assert respons.status_code == 200, respons.text
    assert respons.json() == {"status": "ok", "username": "masuk_ui_1"}
    for nama_cookie in (
        "hvm_access_token",
        "hvm_refresh_token",
        "hvm_csrf_token",
    ):
        assert client.cookies.get(nama_cookie), nama_cookie

    status = client.get("/api/v1/auth/status")
    assert status.status_code == 200
    assert status.json() == {
        "authenticated": True,
        "username": "masuk_ui_1",
        "is_admin": False,
    }


def test_status_auth_menandai_pengguna_admin(client: TestClient) -> None:
    daftar(client, "masuk_ui_admin")
    db = SessionUji()
    try:
        pengguna = db.query(User).filter(User.username == "masuk_ui_admin").one()
        pengguna.is_admin = True
        db.commit()
    finally:
        db.close()

    masuk(client, "masuk_ui_admin")
    status = client.get("/api/v1/auth/status")
    assert status.json()["is_admin"] is True

    daftar_pengguna = client.get("/api/v1/admin/users")
    assert daftar_pengguna.status_code == 200, daftar_pengguna.text


def test_kredensial_salah_memakai_kontrak_error(client: TestClient) -> None:
    daftar(client, "masuk_ui_salah")
    respons = client.post(
        "/api/v1/auth/login",
        json={"identifier": "masuk_ui_salah", "password": "salahpassword"},
    )

    assert respons.status_code == 401
    badan = respons.json()
    assert badan["code"] == "AUTH_001"
    assert badan["message"] == "Invalid credentials"
    assert client.cookies.get("hvm_access_token") is None


def test_halaman_admin_tersedia(client: TestClient) -> None:
    respons = client.get("/admin")
    assert respons.status_code == 200
    assert "text/html" in respons.headers["content-type"]
    assert "Manajemen Pengguna" in respons.text
    assert "/frontend/admin.js" in respons.text


def test_wiring_frontend_login_dan_admin() -> None:
    index = (ROOT / "index.html").read_text(encoding="utf-8")
    app_js = (ROOT / "frontend" / "app.js").read_text(encoding="utf-8")
    admin_js = (ROOT / "frontend" / "admin.js").read_text(encoding="utf-8")

    assert "openAuthModal('login')" in index
    assert 'id="auth-modal"' in index
    assert "submitAuthForm(event)" in index

    assert "ambilPesanError" in app_js
    assert "x-csrf-token" in app_js
    assert "refreshSesiSekali" in app_js
    assert "is_admin" in app_js
    assert "modal-visible" in app_js

    assert "/api/v1/admin/users" in admin_js
    assert 'credentials: "include"' in admin_js
