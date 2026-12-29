# Paket Bukti — HumanVisionMonitor

Dibuat 2026-11-30 (UTC+07). Semua log di folder ini berasal dari **eksekusi nyata** pada sesi ini, kecuali yang ditandai sebagai artefak sebelumnya. File ini bukan klaim baru: ringkasan status tetap mengikuti `PENGUJIAN_DAN_VALIDASI.md`.

## Indeks

| File | Isi | Hasil | Sumber |
|---|---|---|---|
| `00_baseline_git.txt` | HEAD, `origin/main`, tree, status sebelum perubahan Fase 0 | `local = remote`, tree `2f8c72cf…` | `git` lokal |
| `01_backend_pytest.txt` | `pytest tests -q` via WSL | **76 passed**, 0 failed | eksekusi 2026-11-30 |
| `02_web_test.txt` | `npm test` (web) | **46 pass**, 0 fail | eksekusi 2026-11-30 |
| `03_web_typecheck.txt` | `npm run typecheck` (web) | exit 0 | eksekusi 2026-11-30 |
| `04_mobile_test.txt` | `npm test` (mobile) | **11 pass**, 0 fail | eksekusi 2026-11-30 |
| `05_mobile_typecheck.txt` | `npm run typecheck` (mobile) | exit 0 | eksekusi 2026-11-30 |
| `06_lint_format.txt` | Ruff + Black pada `api`, `app`, `scripts` R6, `tests` | **exit 0** setelah perbaikan 1 baris format di `api/core.py` | eksekusi 2026-11-30 |
| `07_compose_smoke.txt` | `scripts/smoke_test.py` di container Compose + PostgreSQL | health/register/login/me/session/detection/summary/PDF/settings/v1 health → **200**, `SMOKE TEST PASSED` | eksekusi 2026-11-30 |
| `08_backup_restore.txt` | `pg_dump -Fc` → `pg_restore` ke `hvm_restore_test`; 9 tabel dibandingkan | jumlah baris identik, `alembic_version=p1q2r3s4t5u6`, **PASS**; DB sementara & dump dihapus | eksekusi 2026-11-30 |
| `09_alert_webhook.txt` | 5xx buatan + webhook lokal di container | 500 `SERVER_ERROR`; payload hanya `method`, `path`, tipe error, timestamp; **PASS** | eksekusi 2026-11-30 |
| `10_https_smoke.txt` | `https://hvm.local:8443`, sertifikat self-signed, cookie `Secure` | health/register/login/me/session/detection/summary/PDF → 200, **3 cookie Secure**, `HTTPS_SMOKE_PASS` | eksekusi 2026-11-30 |
| `11_lighthouse_accessibility.md` | Ringkasan laporan Lighthouse aksesibilitas | **100/100** (target ≥ 80) | artefak laporan asli 2026-11-30T09:52:04Z |
| `12_audit_dokumen.md` | Audit `.md` ↔ `.docx` | 5 pasangan selaras setelah regenerasi; 1 keputusan editorial terbuka | eksekusi 2026-11-30 |
| `13_r6_pipeline_dry_run.md` | Uji mekanisme evaluator & generator kerangka R6 | `status_pipeline=PASS`, `status_r6=SIAP — MENUNGGU INPUT`, `boleh_dipakai_sebagai_bukti=false`; `r6_prepare` 100 item/20 detik + guard timpa | eksekusi 2026-11-30 |
| `14_production_config_check.md` | Validasi Compose produksi | `config` exit 0, backend hanya loopback, DB/Redis tidak terekspos; deploy sungguhan **SIAP — MENUNGGU INPUT** | eksekusi 2026-11-30 |
| `15_ios_prebuild.md` | Prebuild proyek iOS lewat WSL Linux | exit 0, `Info.plist` memuat izin kamera; build/runtime iOS **SIAP — MENUNGGU INPUT** | eksekusi 2026-11-30 |
| `16_regresi_final.md` | Regresi setelah penambahan jalur R6/deploy/iOS | pytest **82 passed**, web 46, mobile 11, typecheck & lint exit 0 | eksekusi 2026-11-30 |
| `17_android_runtime.txt` | Runtime Android di emulator Pixel_7 (APK debug 0.1.0) + tangkapan layar `17_android_runtime_riwayat.png` | login 200, buat sesi 200, 14× `POST /api/v1/mobile/monitoring/frames` 200, stop 200; DB 180 baris `frame_seq` unik 0–179; `face_detected=0` (feed emulator tanpa wajah) | eksekusi 2026-12-07 |

## Catatan jujur

- **Android runtime:** bukti terbaru ada di `17_android_runtime.txt` — eksekusi nyata di emulator Pixel_7 (Android 17, x86_64): login UI 200, buat sesi 200, 14 batch frame 200, stop 200, dan 180 baris `detection_results` dengan `frame_seq` unik 0–179. Catatan tertulis lama di `PENGUJIAN_DAN_VALIDASI.md` tetap berlaku untuk run sebelumnya (65 frame). Batasan: feed kamera emulator tanpa wajah sehingga `face_detected=0`; bukti ini memvalidasi transport/sesi/persistensi, bukan akurasi deteksi.
- **iOS runtime:** **SIAP — MENUNGGU INPUT** — prebuild sudah berhasil, tetapi build/install/uji butuh macOS/Xcode/perangkat iOS.
- **Deploy produksi sungguhan:** **SIAP — MENUNGGU INPUT** — paket deploy-ready sudah divalidasi, tetapi yang teruji tetap simulasi HTTPS lokal dengan sertifikat self-signed.
- **R6:** jalur persiapan dan uji mekanisme evaluator sudah siap, tetapi metrik produk tetap **SIAP — MENUNGGU INPUT** sampai klip beranotasi, consent, annotator, dan ambang resmi tersedia. Angka pada bukti 13 berasal dari data sintetis dan ditandai bukan bukti akademik.
- Label lama `BLOCKED` / `NOT RUN` pada `00_baseline_git.txt` adalah teks commit historis yang dicatat apa adanya; sengaja tidak diubah. Label status saat ini memakai `SIAP — MENUNGGU INPUT`.
- Artefak sementara (sertifikat, override Compose, webhook, script audit) berada di luar repo; klip mentah dan kredensial tidak pernah disimpan di sini.
