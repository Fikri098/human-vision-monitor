"""Smoke test untuk aset dashboard dan kontrak transport deteksi.

Modul vision adalah ESM hasil kompilasi, jadi test ini memastikan server benar
menyajikan index.html, modul pipeline, dan berkas vendor MediaPipe. Bila build
frontend belum dijalankan, test di-skip supaya suite Python tetap bisa jalan.
"""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api.main import app

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "frontend" / "dist"

pytestmark = pytest.mark.skipif(
    not (DIST / "vision" / "pipeline.js").exists(),
    reason="frontend belum di-build (npm run build:frontend)",
)

client = TestClient(app)


def test_dashboard_disajikan_tanpa_simulasi() -> None:
    respons = client.get("/")
    assert respons.status_code == 200
    assert "text/html" in respons.headers["content-type"]

    assert respons.status_code == 200

    # Logika aplikasi kini berada di /frontend/app.js (bukan inline).
    app_js = client.get("/frontend/app.js")
    assert app_js.status_code == 200
    assert "terimaHasilDeteksi" in app_js.text
    assert "./dist/vision/pipeline.js" in app_js.text
    assert "type: 'init'" in app_js.text
    assert "type: 'detection'" in app_js.text
    assert "Math.sin" not in app_js.text
    assert "Math.random" not in app_js.text


def test_modul_vision_dan_vendor_terservir() -> None:
    pipeline = client.get("/frontend/dist/vision/pipeline.js")
    assert pipeline.status_code == 200
    assert "class Pipeline" in pipeline.text

    vendor = client.get("/vendor/mediapipe/vision_bundle.mjs")
    assert vendor.status_code == 200

    model = client.get("/vendor/mediapipe/face_landmarker.task")
    assert model.status_code == 200
    assert "application/octet-stream" in model.headers["content-type"]


def test_path_vendor_absolut_di_modul_terkompilasi() -> None:
    modul = client.get("/frontend/dist/vision/faceLandmarker.js")
    assert modul.status_code == 200
    assert '"/vendor/mediapipe/vision_bundle.mjs"' in modul.text
