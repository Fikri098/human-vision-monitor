# Paket Deploy-Ready — Validasi Konfigurasi (2026-11-30)

## Yang dijalankan

```bash
docker compose --env-file deploy/env.production.example \
  -f docker-compose.yml -f deploy/docker-compose.prod.yml config
```

Hasil: **exit `0`**. Konfigurasi tergabung valid, dengan nilai penting:

| Service | Hasil render |
|---|---|
| `backend` | `APP_ENV=production`, `COOKIE_SECURE=true`, `RATE_LIMIT_BACKEND=redis`, `REDIS_URL=redis://redis:6379/0` |
| `backend.ports` | `host_ip=127.0.0.1`, `target=8000`, `published=8000` (hanya loopback) |
| `db.ports`, `redis.ports` | tidak dirender — port host dihapus dengan `!reset []` |
| `SECRET_KEY`, `TRUSTED_PROXIES` | dibaca dari file env, tidak ditulis di repo |

`deploy/env.production.example` memuat **placeholder**, bukan kredensial sungguhan.

## Skrip pendukung

- `python -m py_compile scripts/smoke_test.py scripts/r6_prepare.py scripts/r6_dry_run.py` → exit `0`.
- `sh -n deploy/backup.sh` → exit `0`.
- `scripts/smoke_test.py` kini menerima base URL: `python scripts/smoke_test.py https://<domain>`.

## Yang belum dijalankan

- Deploy ke host/publik: **SIAP — MENUNGGU INPUT** — belum ada host, DNS, sertifikat CA, dan webhook produksi asli.
- Validasi `nginx -t` terhadap `deploy/nginx.conf.example`: **belum** karena nginx tidak berjalan di lingkungan ini; path sertifikat masih placeholder.
- Backup produksi via `deploy/backup.sh`: **belum**; hanya sintaks shell yang diperiksa. Gambaran nyata backup/restore ada di `docs/bukti/08_backup_restore.txt` (Compose + PostgreSQL lokal).

Status produksi tetap **SIAP — MENUNGGU INPUT** sampai gate di `deploy/README.md` terpenuhi.
