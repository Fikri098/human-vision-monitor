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

## Catatan jujur

- **Android runtime:** bukti berupa catatan tertulis di `PENGUJIAN_DAN_VALIDASI.md` (login 200, 65 frame diproses/terkirim, `POST /api/v1/mobile/monitoring/frames` 200). Sesi ini **tidak** menjalankan ulang emulator, jadi tidak ada log emulator baru di folder ini.
- **iOS runtime:** **NOT RUN** — memerlukan macOS/Xcode/perangkat iOS.
- **Deploy produksi sungguhan:** **NOT RUN** — yang ada hanyalah simulasi HTTPS lokal dengan sertifikat self-signed.
- **R6:** protokol dan evaluator siap, tetapi metriknya **BLOCKED** sampai klip beranotasi tersedia. Tidak ada angka akurasi/kappa di paket ini.
- Artefak sementara (sertifikat, override Compose, webhook, script audit) berada di luar repo; klip mentah dan kredensial tidak pernah disimpan di sini.
