"""Alert 5xx: webhook opsional dan payload tanpa data sensitif."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

import api.alerts as alerts
from api.main import blueprint_generic_exception_handler


def _app_dengan_boom() -> FastAPI:
    aplikasi = FastAPI()
    aplikasi.add_exception_handler(Exception, blueprint_generic_exception_handler)

    @aplikasi.get("/boom")
    def boom():
        raise RuntimeError("rahasia-terminal")

    return aplikasi


def test_alert_5xx_dikirim_tanpa_isi_sensitif(monkeypatch) -> None:
    terkirim: list[tuple[str, dict]] = []

    class KlienPalsu:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args) -> None:
            return None

        async def post(self, url: str, json: dict) -> None:
            terkirim.append((url, json))

    monkeypatch.setenv("ALERT_WEBHOOK_URL", "https://alert.example/hook")
    monkeypatch.setattr(alerts.httpx, "AsyncClient", lambda *a, **k: KlienPalsu())

    respons = TestClient(_app_dengan_boom(), raise_server_exceptions=False).get("/boom")

    assert respons.status_code == 500
    assert respons.json()["code"] == "SERVER_ERROR"
    assert len(terkirim) == 1
    url, payload = terkirim[0]
    assert url == "https://alert.example/hook"
    assert payload["code"] == "SERVER_ERROR"
    assert payload["path"] == "/boom"
    assert "rahasia-terminal" not in str(payload)
    assert "timestamp" in payload


def test_tanpa_webhook_tidak_mengirim_alert(monkeypatch) -> None:
    dipanggil = False

    class KlienPalsu:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args) -> None:
            return None

        async def post(self, *_args, **_kwargs) -> None:
            nonlocal dipanggil
            dipanggil = True

    monkeypatch.setenv("ALERT_WEBHOOK_URL", "")
    monkeypatch.setattr(alerts.httpx, "AsyncClient", lambda *a, **k: KlienPalsu())

    respons = TestClient(_app_dengan_boom(), raise_server_exceptions=False).get("/boom")

    assert respons.status_code == 500
    assert dipanggil is False
