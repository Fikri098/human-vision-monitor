"""Uji integritas WebSocket: urutan frame, heartbeat, dan timeout sesi.

Menjalankan uvicorn sebagai subprocess, lalu menguji lewat websocket client
sungguhan. Database diarahkan ke file sementara supaya hvm.db tidak tersentuh.

Skenario:
  1. init dengan session_id tidak valid ditolak
  2. JSON yang bukan objek ditolak tanpa mematikan message loop
  3. init_ack memberi expected_seq yang benar
  4. frame_seq naik satu per satu, tiap frame dapat ack
  5. lompatan sequence memberi seq_gap dan tetap disimpan
  6. frame basi (duplikat) ditolak dan tidak tersimpan
  7. buffered batch setelah reconnect diterima, frame basi dilewati
  8. batch melebihi batas dan data campuran ditangani sesuai aturan
  9. batasan unik DB menolak duplikat walau urutan di server bocor
 10. koneksi kedua untuk sesi yang sama ditolak
 11. timeout sesi menutup akses
"""

import contextlib
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

import websockets

AKAR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AKAR))

HOST = "127.0.0.1"


def port_terbuka() -> int:
    with socket.socket() as s:
        s.bind((HOST, 0))
        return s.getsockname()[1]


@contextlib.contextmanager
def direktori_sementara():
    """Direktori sementara dengan pembersihan tahan-lock Windows.

    Uvicorn/SQLite pada Windows kadang masih memegang handle ``ws.db`` sesaat
    setelah subprocess berhenti (antivirus atau flush OS). ``TemporaryDirectory``
    langsung gagal dengan ``WinError 32`` pada kondisi itu, jadi penghapusan
    diulang dengan jeda singkat.
    """
    path = Path(tempfile.mkdtemp())
    try:
        yield str(path)
    finally:
        for percobaan in range(40):
            try:
                shutil.rmtree(path)
                break
            except FileNotFoundError:
                break
            except OSError:
                if percobaan == 39:
                    raise
                time.sleep(0.1)


def http(port: int, path: str, data=None, headers=None, cookies=None):
    url = f"http://{HOST}:{port}{path}"
    body = json.dumps(data).encode() if data is not None else None
    req = urllib.request.Request(url, data=body, method="POST" if body else "GET")
    req.add_header("Content-Type", "application/json")
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    for k, v in (cookies or {}).items():
        req.add_header("Cookie", f"{k}={v}")
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, json.loads(resp.read() or b"{}"), resp.headers
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}"), e.headers


def cookie_dari(headers, nama: str) -> str:
    for bagian in headers.get("Set-Cookie", "").split(","):
        item = bagian.strip().split(";")[0]
        if "=" in item:
            k, v = item.split("=", 1)
            if k.strip() == nama:
                return v
    raise AssertionError(f"cookie {nama} tidak ditemukan")


class Server:
    def __init__(self, db_path: Path, port: int):
        self.db_path = db_path
        self.port = port
        self.proc = None

    def __enter__(self):
        env = dict(os.environ)
        env["DATABASE_URL"] = f"sqlite:///{self.db_path.as_posix()}"
        env["SECRET_KEY"] = "test-secret"
        env["MONITORING_SESSION_TIMEOUT_MINUTES"] = "30"
        env["PYTHONPATH"] = str(AKAR)
        self.proc = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "api.main:app",
                "--host",
                HOST,
                "--port",
                str(self.port),
                "--log-level",
                "warning",
            ],
            cwd=AKAR,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        deadline = time.time() + 30
        while time.time() < deadline:
            if self.proc.poll() is not None:
                out = self.proc.stdout.read().decode(errors="replace")
                raise AssertionError(f"server mati:\n{out}")
            try:
                status, _, _ = http(self.port, "/health")
                if status == 200:
                    return self
            except Exception:
                time.sleep(0.3)
        raise AssertionError("server tidak siap dalam 30 detik")

    def __exit__(self, *exc):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.proc.kill()


async def terima(ws, timeout=6.0):
    """Baca pesan, jawab ping server, dan abaikan ping dari client."""
    import asyncio

    while True:
        raw = await asyncio.wait_for(ws.recv(), timeout=timeout)
        msg = json.loads(raw)
        if msg.get("type") == "ping":
            await ws.send(
                json.dumps({"type": "pong", "timestamp": msg.get("timestamp")})
            )
            continue
        return msg


async def asyncio_wait(ws, timeout):
    import asyncio

    return await asyncio.wait_for(ws.recv(), timeout=timeout)


async def ws_connect(port, token):

    return await websockets.connect(
        f"ws://{HOST}:{port}/ws/detection",
        additional_headers={"Cookie": f"hvm_access_token={token}"},
        open_timeout=10,
    )


def main() -> int:
    import asyncio

    hasil = []

    def cek(nama, ok, ket=""):
        hasil.append((nama, ok, ket))

    with direktori_sementara() as tmp:
        db = Path(tmp) / "ws.db"
        env = dict(os.environ)
        env["DATABASE_URL"] = f"sqlite:///{db.as_posix()}"
        env["PYTHONPATH"] = str(AKAR)

        # Migrasi dulu supaya skema punya batasan unik.
        r = subprocess.run(
            [sys.executable, "-m", "alembic", "upgrade", "head"],
            cwd=AKAR,
            env=env,
            capture_output=True,
            text=True,
        )
        if r.returncode != 0:
            print("FAIL migrasi:", r.stdout, r.stderr)
            return 1

        port = port_terbuka()
        with Server(db, port):
            # --- setup user dan token -----------------------------------
            uname = f"u{int(time.time() * 1000)}"
            status, body, headers = http(
                port,
                "/api/v1/auth/register",
                {
                    "username": uname,
                    "email": f"{uname}@example.com",
                    "password": "password123",
                },
            )
            cek("register mengembalikan 201", status == 201, f"status={status} {body}")

            # Register hanya menerbitkan cookie CSRF; access token didapat
            # lewat login.
            status, body, headers = http(
                port,
                "/api/v1/auth/login",
                {
                    "identifier": uname,
                    "password": "password123",
                },
            )
            cek("login berhasil", status == 200, f"status={status} {body}")
            token = cookie_dari(headers, "hvm_access_token")
            cookies = {"hvm_access_token": token}

            status, body, _ = http(
                port, "/api/v1/sessions", {"title": "seq"}, cookies=cookies
            )
            cek(
                "buat sesi seq berhasil",
                status in (200, 201),
                f"status={status} {body}",
            )
            sid = body.get("id")

            async def jalankan():
                # --- 0. init ditolak kalau session_id tidak valid ------
                for payload, nama in [
                    ({"type": "init"}, "init tanpa session_id"),
                    ({"type": "init", "session_id": 0}, "init session_id 0"),
                    ({"type": "init", "session_id": -3}, "init session_id negatif"),
                    ({"type": "init", "session_id": "abc"}, "init session_id string"),
                ]:
                    try:
                        async with await ws_connect(port, token) as ws:
                            await ws.send(json.dumps(payload))
                            await asyncio_wait(ws, 5.0)
                        cek(f"{nama} ditolak", False, "tidak ada error")
                    except Exception:
                        cek(f"{nama} ditolak", True)

                # --- 0b. JSON non-objek ditolak tanpa mematikan loop --
                async with await ws_connect(port, token) as ws:
                    await ws.send(json.dumps({"type": "init", "session_id": sid}))
                    await terima(ws)
                    await ws.send(json.dumps([1, 2, 3]))
                    resp = await terima(ws)
                    cek(
                        "JSON array ditolak INVALID_PAYLOAD",
                        resp.get("code") == "INVALID_PAYLOAD",
                        str(resp),
                    )
                    # loop harus masih hidup
                    await ws.send(
                        json.dumps(
                            {
                                "type": "detection",
                                "session_id": sid,
                                "frame_seq": 0,
                                "eye_state": "open",
                                "head_pose": {"yaw": 0, "pitch": 0, "roll": 0},
                            }
                        )
                    )
                    resp = await terima(ws)
                    cek(
                        "loop tetap hidup setelah JSON buruk",
                        resp.get("type") == "detection_ack",
                        str(resp),
                    )
                    # bekukan sequence supaya frame 0 tidak dipakai ulang
                    await ws.send(
                        json.dumps(
                            {
                                "type": "detection",
                                "session_id": sid,
                                "frame_seq": 1,
                                "eye_state": "open",
                                "head_pose": {"yaw": 0, "pitch": 0, "roll": 0},
                            }
                        )
                    )
                    await terima(ws)

                # --- 1. init_ack --------------------------------------
                async with await ws_connect(port, token) as ws:
                    await ws.send(json.dumps({"type": "init", "session_id": sid}))
                    ack = await terima(ws)
                    cek("init_ack diterima", ack.get("type") == "init_ack", str(ack))
                    cek(
                        "expected_seq lanjut dari DB",
                        ack.get("expected_seq") == 2,
                        str(ack.get("expected_seq")),
                    )
                    cek(
                        "init_ack bawa session_id",
                        ack.get("session_id") == sid,
                        str(ack),
                    )
                    cek(
                        "init_ack bawa interval ping",
                        ack.get("ping_interval_seconds") == 30,
                        str(ack),
                    )

                    # --- 2. frame berurutan ------------------------------
                    # Frame 0 dan 1 sudah dipakai pada blok 0b, jadi
                    # klien melanjut dari 2.
                    for seq in range(2, 5):
                        await ws.send(
                            json.dumps(
                                {
                                    "type": "detection",
                                    "session_id": sid,
                                    "frame_seq": seq,
                                    "eye_state": "open",
                                    "head_pose": {
                                        "yaw": 1.0,
                                        "pitch": 2.0,
                                        "roll": 3.0,
                                    },
                                }
                            )
                        )
                        resp = await terima(ws)
                        ok = (
                            resp.get("type") == "detection_ack"
                            and resp.get("frame_seq") == seq
                        )
                        cek(f"frame {seq} di-ack", ok, str(resp))

                    # --- 3. lompatan sequence -----------------------------
                    await ws.send(
                        json.dumps(
                            {
                                "type": "detection",
                                "session_id": sid,
                                "frame_seq": 9,
                                "eye_state": "open",
                                "head_pose": {"yaw": 0, "pitch": 0, "roll": 0},
                            }
                        )
                    )
                    resp = await terima(ws)
                    cek(
                        "lompatan memberi seq_gap",
                        resp.get("type") == "seq_gap",
                        str(resp),
                    )
                    cek("seq_gap isi expected 5", resp.get("expected") == 5, str(resp))

                    # --- 4. frame basi ------------------------------------
                    await ws.send(
                        json.dumps(
                            {
                                "type": "detection",
                                "session_id": sid,
                                "frame_seq": 1,
                                "eye_state": "open",
                                "head_pose": {"yaw": 0, "pitch": 0, "roll": 0},
                            }
                        )
                    )
                    resp = await terima(ws)
                    cek(
                        "frame basi ditolak STALE_FRAME",
                        resp.get("type") == "error"
                        and resp.get("code") == "STALE_FRAME",
                        str(resp),
                    )

                    # --- 7. koneksi kedua ditolak ------------------------
                    try:
                        async with await ws_connect(port, token) as ws2:
                            await ws2.send(
                                json.dumps({"type": "init", "session_id": sid})
                            )
                            await asyncio_wait(ws2, 5.0)
                        cek("koneksi kedua ditolak", False, "tidak ada error")
                    except Exception:
                        cek("koneksi kedua ditolak", True)

                # Reconnect lalu kirim buffered batch. Sequence terakhir di DB
                # adalah 9 (frame gap), jadi klien melanjut dari 10.
                async with await ws_connect(port, token) as ws:
                    await ws.send(json.dumps({"type": "init", "session_id": sid}))
                    ack = await terima(ws)
                    cek(
                        "expected_seq pulih dari DB",
                        ack.get("expected_seq") == 10,
                        str(ack),
                    )

                    # --- 5. buffered batch ------------------------------
                    await ws.send(
                        json.dumps(
                            {
                                "type": "buffered_data",
                                "detections": [
                                    {
                                        "frame_seq": 10,
                                        "eye_state": "open",
                                        "head_pose": {"yaw": 1, "pitch": 1, "roll": 1},
                                    },
                                    {
                                        "frame_seq": 11,
                                        "eye_state": "closed",
                                        "head_pose": {"yaw": 2, "pitch": 2, "roll": 2},
                                    },
                                    {
                                        "frame_seq": 5,
                                        "eye_state": "open",
                                        "head_pose": {"yaw": 3, "pitch": 3, "roll": 3},
                                    },
                                ],
                            }
                        )
                    )
                    resp = await terima(ws)
                    cek(
                        "buffered_ack diterima",
                        resp.get("type") == "buffered_ack",
                        str(resp),
                    )
                    cek("buffered menerima 2 frame", resp.get("count") == 2, str(resp))
                    cek(
                        "buffered melewati 1 frame basi",
                        resp.get("skipped") == 1,
                        str(resp),
                    )

                    # --- 5b. batch melebihi batas ditolak ---------------
                    await ws.send(
                        json.dumps(
                            {
                                "type": "buffered_data",
                                "detections": [
                                    {
                                        "frame_seq": 20 + i,
                                        "eye_state": "open",
                                        "head_pose": None,
                                    }
                                    for i in range(501)
                                ],
                            }
                        )
                    )
                    resp = await terima(ws)
                    cek(
                        "batch 501 ditolak BATCH_TOO_LARGE",
                        resp.get("code") == "BATCH_TOO_LARGE",
                        str(resp),
                    )

                    # --- 5c. tipe tidak valid dilewati -------------------
                    await ws.send(
                        json.dumps(
                            {
                                "type": "buffered_data",
                                "detections": [
                                    {
                                        "frame_seq": 30,
                                        "eye_state": "mata_alias",
                                        "head_pose": None,
                                    },
                                    {
                                        "frame_seq": "abc",
                                        "eye_state": "open",
                                        "head_pose": None,
                                    },
                                    {
                                        "frame_seq": -1,
                                        "eye_state": "open",
                                        "head_pose": None,
                                    },
                                    "bukan objek",
                                    {
                                        "frame_seq": 31,
                                        "eye_state": "open",
                                        "head_pose": None,
                                    },
                                ],
                            }
                        )
                    )
                    resp = await terima(ws)
                    cek(
                        "batch dengan data buruk hanya menyimpan yang valid",
                        resp.get("type") == "buffered_ack" and resp.get("count") == 1,
                        str(resp),
                    )
                    cek("4 entri buruk dilewati", resp.get("skipped") == 4, str(resp))

                    # --- 5d. detections bukan list ditolak --------------
                    await ws.send(
                        json.dumps(
                            {
                                "type": "buffered_data",
                                "detections": "bukan list",
                            }
                        )
                    )
                    resp = await terima(ws)
                    cek(
                        "detections bukan list ditolak",
                        resp.get("code") == "INVALID_PAYLOAD",
                        str(resp),
                    )

            asyncio.run(jalankan())

            # --- verifikasi isi database --------------------------------
            import sqlite3

            conn = sqlite3.connect(db)
            try:
                rows = list(
                    conn.execute(
                        "SELECT frame_seq, eye_state FROM detection_results "
                        "WHERE session_id = ? ORDER BY frame_seq",
                        (sid,),
                    )
                )
                # 0,1 dari blok validasi payload; 2,3,4 berurutan; 9 diterima
                # meski ada gap; 10,11 dari buffered; 31 dari batch campuran.
                # Frame 1 (duplikat), 5 (basi), dan 30 (eye_state buruk) tidak
                # tersimpan.
                cek(
                    "database punya 9 frame", len(rows) == 9, f"got {len(rows)}: {rows}"
                )
                cek(
                    "sequence tersimpan 0,1,2,3,4,9,10,11,31",
                    [r[0] for r in rows] == [0, 1, 2, 3, 4, 9, 10, 11, 31],
                    str([r[0] for r in rows]),
                )
                cek(
                    "eye_state frame 11 tersimpan",
                    dict((r[0], r[1]) for r in rows).get(11) == "closed",
                    str(rows),
                )
                # 31 (eye_state valid) tersimpan dari batch campuran; 30
                # (eye_state buruk) dan 20 (batch oversized) tidak boleh masuk.
                seq_akhir = [r[0] for r in rows]
                cek(
                    "frame 31 dari batch campuran tersimpan",
                    31 in seq_akhir,
                    str(seq_akhir),
                )
                cek(
                    "frame 30 (eye_state buruk) tidak tersimpan",
                    30 not in seq_akhir,
                    str(seq_akhir),
                )
                cek(
                    "frame 20 (batch oversized) tidak tersimpan",
                    20 not in seq_akhir,
                    str(seq_akhir),
                )
                cek(
                    "frame 22 (tipe buruk) tidak tersimpan",
                    22 not in seq_akhir,
                    str(seq_akhir),
                )

                # --- 6. batasan unik menolak duplikat ------------------
                try:
                    with conn:
                        conn.execute(
                            "INSERT INTO detection_results (session_id, frame_seq) VALUES (?, 0)",
                            (sid,),
                        )
                    cek("duplikat ditolak DB", False, "insert berhasil")
                except sqlite3.IntegrityError:
                    cek("duplikat ditolak DB", True)
            finally:
                conn.close()

            # --- 8. timeout sesi ------------------------------------------
            # Set start_time 2 jam lalu, lalu coba deteksi: harus ditolak.
            conn = sqlite3.connect(db)
            try:
                import datetime

                lama = (
                    datetime.datetime.now(datetime.timezone.utc)
                    - datetime.timedelta(hours=2)
                ).replace(tzinfo=None)
                conn.execute(
                    "UPDATE sessions SET start_time = ? WHERE id = ?",
                    (lama.isoformat(sep=" "), sid),
                )
                conn.commit()
            finally:
                conn.close()

            status, body, _ = http(port, f"/api/v1/sessions/{sid}", cookies=cookies)
            cek("detail sesi tetap terbaca", status == 200, f"status={status}")
            cek(
                "sesi timeout ditutup end_time",
                body.get("end_time") is not None,
                str(body),
            )

            status, body, _ = http(
                port,
                "/api/v1/detection-results",
                {
                    "session_id": sid,
                    "frame_seq": 200,
                    "eye_state": "open",
                    "head_pose": {"yaw": 0, "pitch": 0, "roll": 0},
                },
                cookies=cookies,
            )
            cek(
                "deteksi ditolak setelah timeout",
                status == 400,
                f"status={status} {body}",
            )

    gagal = 0
    for nama, ok, ket in hasil:
        if ok:
            print(f"OK   {nama}")
        else:
            gagal += 1
            print(f"FAIL {nama} ({ket})")
    print(f"\n{len(hasil) - gagal}/{len(hasil)} lulus")
    return 1 if gagal else 0


def test_skenario_websocket() -> None:
    """Jalankan skenario lengkap juga lewat pytest/CI."""
    assert main() == 0


if __name__ == "__main__":
    raise SystemExit(main())
