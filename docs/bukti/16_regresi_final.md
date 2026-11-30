# Regresi Final Setelah Jalur R6/Deploy/iOS (2026-11-30)

| Perintah | Hasil |
|---|---|
| `/root/hvm-venv/bin/python -m pytest tests -q` (WSL) | **82 passed**, 3 warnings, exit 0 |
| `npm test` (web) | **46 pass**, 0 fail, exit 0 |
| `npm run typecheck` (web) | exit 0 |
| `npm test` (mobile) | **11 pass**, 0 fail, exit 0 |
| `npm run typecheck` (mobile) | exit 0 |
| Ruff pada `api`, `app` (`--select E4,E7,E9,F`) | `All checks passed!` |
| Ruff pada seluruh script R6, `smoke_test.py`, dan test R6 | `All checks passed!` |
| Black pada `api`, `app`, `tests`, script R6, `smoke_test.py` | 54 file unchanged, exit 0 |
| `docker compose --env-file deploy/env.production.example -f docker-compose.yml -f deploy/docker-compose.prod.yml config` | exit 0 |

Perubahan test count dari 76 menjadi 82 berasal dari 6 test baru di
`tests/test_r6_prepare.py` (manifest deterministik, header template, tidak ada
label/path privat, skeleton belum bisa dievaluasi, guard timpa & jumlah
annotator, penanda simulasi dry-run).

`PENGUJIAN_DAN_VALIDASI.docx` diregenerasi ulang dari `.md` setelah perubahan
ini; integritas ZIP terverifikasi.
