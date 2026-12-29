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
- **Validasi akurasi CV (R6):** **SIAP — MENUNGGU INPUT** — klip 10 menit beranotasi belum tersedia; protokol/codebook/template dan script evaluasi sudah siap. Target eye state ≥90%, MAE yaw/pitch ≤10° (`research/r6/README.md`).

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
- pytest: 76 passed, 0 skipped (termasuk 8 test regresi P0, 1 test integritas skema drowsiness, 1 test file migrasi tidak terkena `.gitignore`, 2 test alert 5xx, dan 11 test regresi aset R6).
- npm test (web): 46 passed.
- npm test (mobile): 11 passed.
- typecheck: lulus (web & mobile).
- `docker compose config --quiet`: exit 0.
- Migrasi: `alembic upgrade head` → `p1q2r3s4t5u6 (head)`; kolom `ear`/`yaw`/`pitch` dan `started_at` dengan `server_default` terverifikasi; `downgrade -1` mengembalikan skema. Jalur SQLite dan PostgreSQL kini sama-sama didukung.

### Smoke runtime (2026-11-29)
- **Compose + PostgreSQL — PASS:** `hvm_backend` healthy, `GET /health` 200, register 201, mobile login 200 (token ada), buat sesi 200, event drowsiness 200, ACK 200, summary 200 (`total_events=1`).
- **Android (emulator x86_64) — PASS:** login via `POST /api/v1/auth/mobile/login` 200, layar monitor render tanpa redbox worklets, tombol “Mulai monitoring” aktif, 65 frame diproses dan terkirim (`POST /api/v1/mobile/monitoring/frames` 200); tidak ada error `FaceDetector` maupun `Worklets` setelah perbaikan `pixelFormat: "yuv"` dan `scheduleOnRN`.
- **Fail-fast produksi — PASS:** `APP_ENV=production` tanpa konfigurasi valid menaikkan `KonfigurasiProduksiInvalid` dan uvicorn keluar dengan kode 3.

### Smoke lanjutan (2026-11-30)
- **Web cookie (`scripts/smoke_test.py`) — PASS:** dijalankan di dalam container Compose (host Python tidak dapat memuat `pydantic_core` karena kebijakan Application Control). Hasil: `/health` 200, register 201, login web 200, `/auth/me` 200, buat sesi 200, submit deteksi 200, summary 200, ekspor PDF 200 (`application/pdf`, 2376 byte), settings 200, `/api/v1/health` 200.
- **Backup/restore PostgreSQL lokal — PASS:** `pg_dump -Fc` lalu `pg_restore` ke database sementara `hvm_restore_test`. `alembic_version` dan jumlah baris pada 8 tabel identik (`p1q2r3s4t5u6|2|2|1|1|0|0|0`); database sementara dan file dump dihapus setelah verifikasi. Ini menguji prosedur, bukan lingkungan produksi.
- **Lighthouse aksesibilitas — PASS:** skor **100/100** (target SRS NFR-U03 ≥ 80) pada halaman utama yang disajikan server statis lokal dengan Chrome headless.
- **Alert 5xx — PASS (mekanisme):** exception tak terduga kini dicatat dan, bila `ALERT_WEBHOOK_URL` diisi, dikirim sebagai webhook JSON tanpa pesan error/header/body sensitif. Diuji dengan webhook palsu: 500 `SERVER_ERROR` tetap dikirim ke klien dan payload tidak memuat isi rahasia. Checklist produksi tetap unchecked sampai webhook penerima produksi diisi.

### Simulasi konfigurasi produksi lokal (2026-11-30)
- **HTTPS — PASS (simulasi):** backend Compose dijalankan dengan `APP_ENV=production`, `SECRET_KEY` acak unik, `COOKIE_SECURE=true`, `DATABASE_URL` PostgreSQL, sertifikat self-signed `hvm.local`, dan healthcheck HTTPS; fail-fast produksi terpenuhi dan container sehat.
- **Smoke HTTPS — PASS:** `https://hvm.local:8443` (resolver lokal) menghasilkan health 200, register 201, login 200 dengan **3 cookie `Secure`**, `/auth/me` 200, buat sesi 200, submit deteksi 200, summary 200, dan ekspor PDF 200 (`application/pdf`).
- **Alert webhook end-to-end — PASS:** 5xx buatan tetap mengembalikan `SERVER_ERROR` ke klien; webhook menerima payload berisi `method`, `path`, tipe exception, dan timestamp saja—tanpa pesan error rahasia.
- **Catatan:** simulasi ini memakai sertifikat self-signed dan host lokal, bukan deploy produksi sungguhan. APK debug memerlukan Metro; dua warning `Linking scheme` dari Expo bersifat non-fatal. Deploy produksi dan iOS runtime tetap **SIAP — MENUNGGU INPUT** karena memerlukan infrastruktur/perangkat di luar lingkungan smoke lokal.

### Runtime Android ulang (2026-12-07)
- **Emulator Pixel_7 (Android 17, x86_64), APK debug 0.1.0 — PASS (transport/sesi):** aplikasi dipasang via `adb install -r`, login lewat UI 200, tab Monitoring tampil, “Mulai monitoring” membuka kamera depan emulator, 14 batch `POST /api/v1/mobile/monitoring/frames` semuanya 200, lalu “Hentikan sesi” memanggil `POST /api/v1/monitoring/stop` 200.
- **Persistensi — PASS:** UI menampilkan “Frame terkirim: 180”; query DB temporer menunjukkan 180 baris `detection_results`, `frame_seq` unik 0–179 (tanpa duplikat/celah), dan `sessions.end_time` terisi.
- **Batasan:** feed kamera emulator tidak memuat wajah manusia, sehingga `face_detected=0` dan status selalu NORMAL. Uji ini memvalidasi jalur transport/sesi/persistensi, bukan akurasi deteksi kantuk. Memakai APK debug + Metro + SQLite temporer, bukan build release/PostgreSQL/perangkat fisik. Log lengkap: `docs/bukti/17_android_runtime.txt`.

### Paket bukti (2026-11-30)
- Log hasil eksekusi nyata dikumpulkan di `docs/bukti/` dan diindeks di `docs/bukti/README.md`: baseline Git, pytest backend (76 passed), web (46), mobile (11), typecheck, Ruff/Black, smoke Compose, backup/restore, alert webhook, HTTPS smoke, ringkasan Lighthouse 100/100, serta audit `.md` ↔ `.docx`.
- `PENGUJIAN_DAN_VALIDASI.docx` telah diregenerasi dari `.md`, dan `Testing_Strategy.docx` mendapat lampiran R6; keduanya sudah sinkron pada penanda kunci. Rincian audit ada di `docs/bukti/12_audit_dokumen.md`. Keputusan editorial tentang `Software_Requirement_Specification.docx` masih terbuka.
- Android runtime tetap menjadi catatan tertulis dari sesi sebelumnya; tidak ada log emulator baru pada sesi ini. iOS dan deploy produksi sungguhan tetap **SIAP — MENUNGGU INPUT**.
- Regresi akhir setelah penambahan jalur di atas: pytest **82 passed**, web 46 pass, mobile 11 pass, typecheck/Ruff/Black exit 0 — rincian di `docs/bukti/16_regresi_final.md`.

### Kesiapan R6 (2026-11-30)
- **Aset — PASS (siap pakai):** `research/r6/research_brief.md`, `annotation_guideline.md` v0.1, `codebook.csv`, lima template CSV, dan checklist QC dibuat tanpa mengarang klip, annotator, consent, atau ambang kappa/ICC.
- **Script — PASS (smoke):** `scripts/r6_common.py`, `evaluate_r6_agreement.py`, dan `evaluate_r6.py` dijalankan pada fixture sintetis 13 frame (12 wajah + 1 tanpa wajah). Agreement: kappa 1,0 / ICC 1,0 / status `QC_REQUIRED`; akurasi: 100% / MAE yaw-pitch 1,0° / 1 frame dikecualikan / status `PASS`. Fixture ada di luar repo dan bukan data penelitian.
- **Regresi — PASS:** 11 test baru di `tests/test_r6_evaluation.py` mencakup skema CSV, confusion matrix, MAE, pengecualian tanpa wajah, kode keluar 0/1/2, Cohen kappa, dan ICC(2,1).
- **Status akhir R6 — SIAP — MENUNGGU INPUT:** metrik nyata belum bisa dihitung sampai klip beranotasi, identitas/consent annotator, guideline yang disetujui, dan ambang kappa/ICC resmi tersedia. Tidak ada angka akurasi penelitian yang diklaim saat ini.

### Jalan keluar yang dieksekusi (2026-11-30)
- **R6 — jalur mekanis siap, status tetap SIAP — MENUNGGU INPUT:** `scripts/r6_prepare.py` membuat manifest 5 fps dan kerangka CSV tanpa menyalin piksel/path privat klip; `scripts/r6_dry_run.py` menguji evaluator dengan data sintetis yang ditandai `boleh_dipakai_sebagai_bukti=false`; template `consent_and_ethics.md` dan `protocol_decision.md` sengaja kosong. Regresi R6 kini **17 passed**. Lihat `docs/bukti/13_r6_pipeline_dry_run.md`.
- **Produksi — deploy-ready, status tetap SIAP — MENUNGGU INPUT:** `deploy/` berisi override Compose (backend hanya loopback, DB/Redis tidak terekspos), template env tanpa kredensial, konfigurasi Nginx, backup, dan runbook rollback. `docker compose config` exit 0; smoke kini bisa diarahkan ke URL HTTPS sungguhan. Deploy memerlukan host/DNS/CA/webhook pemilik. Lihat `docs/bukti/14_production_config_check.md`.
- **iOS — prebuild PASS, runtime tetap SIAP — MENUNGGU INPUT:** konfigurasi `bundleIdentifier`, izin kamera, dan scheme ditambahkan; proyek iOS berhasil dibuat dari WSL Linux dengan Node Linux. Build/install/uji masih memerlukan macOS/Xcode. Workflow Xcode hanya `workflow_dispatch` dan belum dijalankan. Lihat `docs/bukti/15_ios_prebuild.md` dan `docs/ios_build.md`.

---
*Perbarui setelah setiap perubahan signifikan.*
