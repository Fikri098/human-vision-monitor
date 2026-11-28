"""Server helper untuk tests/test_heartbeat.py.

Menjalankan uvicorn dengan konstanta heartbeat diperpendek supaya timeout
bisa diuji dalam hitungan detik. Dipanggil sebagai:

    python tests/_heartbeat_server.py <port>
"""

import sys
from pathlib import Path

AKAR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AKAR))

import api.main as api  # noqa: E402
import api.realtime as realtime  # noqa: E402

# Patch sebelum app menerima koneksi. Nilai produksi tetap 20/60 detik.
# `api.main` masih di-patch untuk kompatibilitas, tetapi nilai yang benar-benar
# dipakai heartbeat berada di modul `api.realtime`.
api.WS_PING_INTERVAL_SECONDS = 1
api.WS_PONG_TIMEOUT_SECONDS = 3
realtime.WS_PING_INTERVAL_SECONDS = 1
realtime.WS_PONG_TIMEOUT_SECONDS = 3

import uvicorn  # noqa: E402

if __name__ == "__main__":
    port = int(sys.argv[1])
    uvicorn.run(
        api.app,
        host="127.0.0.1",
        port=port,
        log_level="warning",
    )
