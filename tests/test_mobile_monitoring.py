"""Batch metrik mobile dan kepemilikan event drowsiness."""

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


def mobile_login(nama: str) -> str:
    respons = client.post(
        "/api/v1/auth/mobile/login",
        json={"identifier": nama, "password": "password123"},
    )
    assert respons.status_code == 200, respons.text
    return respons.json()["access_token"]


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def buat_sesi(token: str, nama: str) -> int:
    respons = client.post(
        "/api/v1/sessions",
        headers=bearer(token),
        json={"title": nama},
    )
    assert respons.status_code == 200, respons.text
    return respons.json()["id"]


def frame(seq: int, eye_state: str = "open") -> dict:
    return {
        "frame_seq": seq,
        "eye_state": eye_state,
        "face_detected": True,
        "head_pose": {"yaw": 1.0, "pitch": -2.0, "roll": 0.5},
        "expression": "neutral",
        "expression_confidence": 0.8,
        "eye_aspect_ratio": None,
        "captured_at": "2026-11-26T10:00:00Z",
    }


def kirim_batch(token: str, session_id: int, frames: list[dict]):
    return client.post(
        "/api/v1/mobile/monitoring/frames",
        headers=bearer(token),
        json={"session_id": session_id, "frames": frames},
    )


def test_batch_metric_disimpan_dan_retry_tidak_menduplikasi() -> None:
    daftar("mobile_batch_ok")
    token = mobile_login("mobile_batch_ok")
    session_id = buat_sesi(token, "Sesi Batch")

    respons = kirim_batch(token, session_id, [frame(0), frame(1, "closed"), frame(2)])
    assert respons.status_code == 200, respons.text
    assert respons.json() == {
        "status": "ok",
        "session_id": session_id,
        "accepted": 3,
        "skipped": 0,
        "next_frame_seq": 3,
    }

    ulang = kirim_batch(token, session_id, [frame(0), frame(1, "closed"), frame(2)])
    assert ulang.status_code == 200
    assert ulang.json()["accepted"] == 0
    assert ulang.json()["skipped"] == 3

    deteksi = client.get(
        "/api/v1/detection-results",
        headers=bearer(token),
        params={"session_id": session_id},
    )
    assert deteksi.status_code == 200, deteksi.text
    assert len(deteksi.json()["results"]) == 3


def test_batch_menolak_sesi_milik_pengguna_lain() -> None:
    daftar("mobile_batch_pemilik")
    daftar("mobile_batch_orang")
    token = mobile_login("mobile_batch_pemilik")
    token_orang = mobile_login("mobile_batch_orang")
    session_id = buat_sesi(token, "Sesi Pemilik")

    respons = kirim_batch(token_orang, session_id, [frame(0)])
    assert respons.status_code == 404
    assert respons.json()["code"] == "NOT_FOUND"


def test_batch_memvalidasi_payload() -> None:
    daftar("mobile_batch_validasi")
    token = mobile_login("mobile_batch_validasi")
    session_id = buat_sesi(token, "Sesi Validasi")

    salah_state = kirim_batch(token, session_id, [frame(0, "tertuutup")])
    assert salah_state.status_code == 422
    assert salah_state.json()["code"] == "VAL_001"

    duplikat = kirim_batch(token, session_id, [frame(0), frame(0)])
    assert duplikat.status_code == 422

    terlalu_banyak = kirim_batch(token, session_id, [frame(i) for i in range(501)])
    assert terlalu_banyak.status_code == 422

    rusak = kirim_batch(token, session_id, [{**frame(0), "captured_at": "kemarin"}])
    assert rusak.status_code == 422


def test_event_drowsiness_bearer_dan_acknowledge_milik_pengguna() -> None:
    daftar("mobile_drowsiness")
    token = mobile_login("mobile_drowsiness")
    session_id = buat_sesi(token, "Sesi Kantuk")

    respons = client.post(
        "/api/v1/drowsiness/events",
        headers=bearer(token),
        params={
            "session_id": session_id,
            "event_type": "WARN",
            "level": "WARN",
            "ear": 0.18,
        },
    )
    assert respons.status_code == 200, respons.text
    event_id = respons.json()["id"]

    ack = client.post(
        "/api/v1/drowsiness/acknowledge",
        headers=bearer(token),
        params={"event_id": event_id},
    )
    assert ack.status_code == 200, ack.text
    assert ack.json()["acknowledged"] is True

    ringkasan = client.get(
        "/api/v1/drowsiness/summary",
        headers=bearer(token),
        params={"session_id": session_id},
    )
    assert ringkasan.status_code == 200, ringkasan.text
    assert ringkasan.json()["total_events"] == 1
    assert ringkasan.json()["level_counts"]["WARN"] == 1


def test_event_drowsiness_menolak_sesi_orang_lain() -> None:
    daftar("mobile_drowsiness_pemilik")
    daftar("mobile_drowsiness_orang")
    token = mobile_login("mobile_drowsiness_pemilik")
    token_orang = mobile_login("mobile_drowsiness_orang")
    session_id = buat_sesi(token, "Sesi Privat")

    respons = client.post(
        "/api/v1/drowsiness/events",
        headers=bearer(token_orang),
        params={
            "session_id": session_id,
            "event_type": "ALARM",
            "level": "ALARM",
        },
    )
    assert respons.status_code == 404
