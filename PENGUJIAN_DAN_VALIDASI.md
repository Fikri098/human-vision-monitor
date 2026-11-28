# Ringkasan Pengujian & Validasi — HumanVisionMonitor

Dokumen pendukung sidang tugas akhir. Memuat strategi pengujian, perintah, cakupan, dan kriteria penerimaan.

## 1. Jenis Pengujian
- **Unit (TS):** `tests/vision.test.ts` — EAR, kalibrasi, histeresis, head pose, ekspresi (44 test).
- **Unit/Integration (Python):** `tests/test_api_suite.py` — auth, sesi, deteksi, laporan, settings (5 suite).
- **Migrasi DB:** `tests/test_migrations.py` — upgrade/downgrade Alembic, batasan unik.
- **Sesi timeout:** `tests/test_session_timeout.py`.
- **WebSocket:** `tests/test_websocket_integration.py`, `tests/test_heartbeat.py`.
- **Rate limit & proxy IP:** `tests/test_rate_limit.py`, `tests/test_proxy_ip.py`.
- **Token refresh:** `tests/test_refresh_token.py`.
- **Kontrak error:** `tests/test_error_contract.py`.
- **Aset frontend:** `tests/test_frontend_assets.py`.
- **Validasi akurasi CV (R6):** klip 10 menit beranotasi; target eye state ≥90%, MAE yaw/pitch ≤10° (prosedur di README).

## 2. Perintah
```bash
# TypeScript unit
npm test
# Type-check
npm run typecheck
# Backend (pytest)
npm run test:pytest   # atau pytest tests -q
# Lint/format
ruff check api app --select E4,E7,E9,F
black --check api app tests
```

## 3. Cakupan (target ≥70% backend)
- Backend: auth, sesi, deteksi, laporan, settings, migrasi, WS, rate limit.
- Frontend vision: 46 test lulus; mobile vision/kantuk: 11 test lulus.

## 4. Kriteria Penerimaan (SRS §8)
- Semua FR Must terimplementasi & lulus test.
- Akurasi CV memenuhi NFR-A01/A02.
- Laporan summary konsisten dengan data (test_sessions_detection_and_reporting).
- Privasi: tidak ada gambar/video mentah tersimpan.

## 5. Hasil Terakhir
- pytest: 61 passed, 0 skipped (termasuk 8 test regresi P0).
- npm test (web): 46 passed.
- npm test (mobile): 11 passed.
- typecheck: lulus (web & mobile).

---
*Perbarui setelah setiap perubahan signifikan.*
