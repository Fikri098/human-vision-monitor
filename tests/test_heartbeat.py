"""Uji siklus hidup heartbeat WebSocket.

Menjalankan server dengan interval heartbeat diperpendek lewat monkeypatch
sehingga timeout bisa diuji dalam hitungan detik, bukan menit.

Skenario:
  1. pong menjaga koneksi tetap hidup melewati beberapa siklus ping
  2. klien yang diam-diam tidak menjawab pong akhirnya diputus
  3. disconnect() dari luar menutup koneksi dengan rapi
"""

import asyncio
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
HOST = "127.0.0.1"


def port_terbuka() -> int:
    with socket.socket() as s:
        s.bind((HOST, 0))
        return s.getsockname()[1]


@contextlib.contextmanager
def direktori_sementara():
    """Direktori sementara dengan pembersihan tahan-lock Windows.

    Server subprocess atau antivirus dapat memegang handle ``hb.db`` sesaat
    setelah proses berhenti, membuat ``TemporaryDirectory`` gagal dengan
    ``WinError 32``. Penghapusan diulang dengan jeda singkat.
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


def http(port, path, data=None, cookies=None):
    url = f"http://{HOST}:{port}{path}"
    body = json.dumps(data).encode() if data is not None else None
    req = urllib.request.Request(url, data=body, method="POST" if body else "GET")
    req.add_header("Content-Type", "application/json")
    for k, v in (cookies or {}).items():
        req.add_header("Cookie", f"{k}={v}")
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, json.loads(resp.read() or b"{}"), resp.headers
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}"), e.headers


def cookie_dari(headers, nama):
    for bagian in headers.get("Set-Cookie", "").split(","):
        item = bagian.strip().split(";")[0]
        if "=" in item:
            k, v = item.split("=", 1)
            if k.strip() == nama:
                return v
    raise AssertionError(f"cookie {nama} tidak ditemukan")


async def ws_connect(port, token):
    return await websockets.connect(
        f"ws://{HOST}:{port}/ws/detection",
        additional_headers={"Cookie": f"hvm_access_token={token}"},
        open_timeout=10,
    )


def main() -> int:
    hasil = []

    def cek(nama, ok, ket=""):
        hasil.append((nama, ok, ket))

    with direktori_sementara() as tmp:
        db = Path(tmp) / "hb.db"
        env = dict(os.environ)
        env["DATABASE_URL"] = f"sqlite:///{db.as_posix()}"
        env["SECRET_KEY"] = "test-secret"
        env["PYTHONPATH"] = str(AKAR)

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

        # Helper dijalankan sebagai server agar bisa mengoverride konstanta
        # heartbeat lewat patch sebelum app import.
        port = port_terbuka()
        proc = subprocess.Popen(
            [sys.executable, str(AKAR / "tests" / "_heartbeat_server.py"), str(port)],
            cwd=AKAR,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        try:
            deadline = time.time() + 30
            siap = False
            while time.time() < deadline:
                if proc.poll() is not None:
                    print("FAIL server:", proc.stdout.read().decode(errors="replace"))
                    return 1
                try:
                    if http(port, "/health")[0] == 200:
                        siap = True
                        break
                except Exception:
                    time.sleep(0.3)
            if not siap:
                print("FAIL server tidak siap")
                return 1

            uname = f"hb{int(time.time() * 1000)}"
            http(
                port,
                "/api/v1/auth/register",
                {
                    "username": uname,
                    "email": f"{uname}@example.com",
                    "password": "password123",
                },
            )
            status, body, headers = http(
                port,
                "/api/v1/auth/login",
                {
                    "identifier": uname,
                    "password": "password123",
                },
            )
            cek("login berhasil", status == 200, f"status={status}")
            token = cookie_dari(headers, "hvm_access_token")
            cookies = {"hvm_access_token": token}

            status, body, _ = http(
                port, "/api/v1/sessions", {"title": "hb"}, cookies=cookies
            )
            sid = body.get("id")
            cek(
                "sesi dibuat",
                status in (200, 201) and sid is not None,
                f"status={status}",
            )

            async def jalankan():
                # --- 1. pong menjaga koneksi hidup ---------------------
                async with await ws_connect(port, token) as ws:
                    await ws.send(json.dumps({"type": "init", "session_id": sid}))
                    ack = json.loads(await asyncio.wait_for(ws.recv(), timeout=6))
                    cek("init_ack diterima", ack.get("type") == "init_ack", str(ack))
                    interval = ack.get("ping_interval_seconds")
                    cek(
                        "interval ping diperpendek",
                        interval == 1,
                        f"interval={interval}",
                    )

                    # jawab pong selama 4 siklus: koneksi harus tetap hidup
                    for _ in range(4):
                        msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=6))
                        if msg.get("type") != "ping":
                            cek("hanya ping yang diterima", False, str(msg))
                            break
                        await ws.send(
                            json.dumps(
                                {"type": "pong", "timestamp": msg.get("timestamp")}
                            )
                        )
                    else:
                        cek("pong menjaga koneksi hidup", True)

                    # --- 3. disconnect dari luar -----------------------
                    # Mengirim frame terakhir memastikan loop masih aktif,
                    # lalu server menutup socket.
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
                    # sebelum menutup, pastikan ack sampai
                    while True:
                        msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=6))
                        if msg.get("type") == "detection_ack":
                            break
                        if msg.get("type") == "ping":
                            await ws.send(
                                json.dumps(
                                    {"type": "pong", "timestamp": msg.get("timestamp")}
                                )
                            )
                    cek("ack diterima sebelum disconnect", True)

                # --- 2. klien tanpa pong diputus -----------------------
                ws = await ws_connect(port, token)
                try:
                    await ws.send(json.dumps({"type": "init", "session_id": sid}))
                    # hanya terima, tidak pernah jawab pong
                    close_code = None
                    deadline = time.time() + 12
                    while time.time() < deadline:
                        try:
                            msg = json.loads(
                                await asyncio.wait_for(ws.recv(), timeout=3)
                            )
                        except asyncio.TimeoutError:
                            continue
                        except websockets.ConnectionClosed as e:
                            close_code = e.code
                            break
                        if msg.get("type") == "ping":
                            # sengaja diam: biarkan heartbeat timeout
                            continue
                    cek(
                        "tanpa pong koneksi diputus",
                        close_code is not None,
                        f"code={close_code}",
                    )
                    cek(
                        "kode tutup 4008 (heartbeat timeout)",
                        close_code == 4008,
                        f"code={close_code}",
                    )
                finally:
                    await ws.close()

            asyncio.run(jalankan())
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    proc.kill()

    gagal = 0
    for nama, ok, ket in hasil:
        if ok:
            print(f"OK   {nama}")
        else:
            gagal += 1
            print(f"FAIL {nama} ({ket})")
    print(f"\n{len(hasil) - gagal}/{len(hasil)} lulus")
    return 1 if gagal else 0


def test_skenario_heartbeat() -> None:
    """Jalankan skenario lengkap juga lewat pytest/CI."""
    assert main() == 0


if __name__ == "__main__":
    raise SystemExit(main())
