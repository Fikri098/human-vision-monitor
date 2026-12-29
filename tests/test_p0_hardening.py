"""Regresi untuk pengamanan P0: cache, CSP, config produksi, dan filter tanggal."""

import datetime
from pathlib import Path

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from api.core import KonfigurasiProduksiInvalid, validasi_konfigurasi_produksi
from api.main import app
from api.routers.reports import validasi_rentang_tanggal

ROOT = Path(__file__).resolve().parents[1]
client = TestClient(app)


def test_service_worker_tidak_menyimpan_response_api() -> None:
    sw = (ROOT / "sw.js").read_text(encoding="utf-8")
    assert 'CACHE_NAME = "hvm-static-v5"' in sw
    assert "url.pathname.startsWith('/api/')" in sw
    assert "no-store|private|no-cache" in sw


def test_csp_membatasi_connect_src_ke_host_sama() -> None:
    respons = client.get("/", headers={"Host": "app.example.com"})
    csp = respons.headers["content-security-policy"]

    assert respons.status_code == 200
    assert "default-src 'self'" in csp
    assert "wss://app.example.com" in csp
    assert "http://*" not in csp
    assert "https://*" not in csp


def test_produksi_menolak_secret_default() -> None:
    with pytest.raises(KonfigurasiProduksiInvalid) as info:
        validasi_konfigurasi_produksi(
            app_env="production",
            secret_key="super-secret-development-key-32bytes-min",
            cookie_secure=True,
            database_url="postgresql://user:pass@db/hvm",
        )
    assert "SECRET_KEY" in str(info.value)


def test_produksi_menolak_cookie_tidak_secure_dan_sqlite() -> None:
    with pytest.raises(KonfigurasiProduksiInvalid) as info:
        validasi_konfigurasi_produksi(
            app_env="production",
            secret_key="x" * 32,
            cookie_secure=False,
            database_url="sqlite:///./hvm.db",
        )
    assert "COOKIE_SECURE" in str(info.value)
    assert "DATABASE_URL" in str(info.value)


def test_development_tidak_diblokir_konfigurasi_lokal() -> None:
    validasi_konfigurasi_produksi(
        app_env="development",
        secret_key="dev",
        cookie_secure=False,
        database_url="sqlite:///./hvm.db",
    )


def test_filter_tanggal_terbalik_ditolak() -> None:
    with pytest.raises(HTTPException) as info:
        validasi_rentang_tanggal("2026-02-01", "2026-01-31")
    assert info.value.status_code == 400
    assert "Tanggal mulai" in str(info.value.detail)


def test_filter_format_tanggal_salah_ditolak() -> None:
    with pytest.raises(HTTPException) as info:
        validasi_rentang_tanggal("01/02/2026", "2026-02-03")
    assert info.value.status_code == 400
    assert "YYYY-MM-DD" in str(info.value.detail)


def test_filter_satu_tanggal_diperbolehkan() -> None:
    assert validasi_rentang_tanggal("2026-02-01", None) == (
        datetime.date(2026, 2, 1),
        None,
    )
    assert validasi_rentang_tanggal(None, "2026-02-28") == (
        None,
        datetime.date(2026, 2, 28),
    )
