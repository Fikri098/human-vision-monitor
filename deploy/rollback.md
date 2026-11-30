# Runbook Rollback — HumanVisionMonitor

Status: **tidak pernah dijalankan di produksi**. Ini prosedur yang harus dibaca dan diuji di staging sebelum dipakai.

## data yang harus dicatat saat deploy

| Item | Nilai |
|---|---|
| Commit / image tag yang di-deploy |  |
| Waktu deploy (UTC) |  |
| File backup sebelum deploy |  |
| migrasi Alembic sebelum deploy | `p1q2r3s4t5u6` (baseline terverifikasi) |

## Gejala yang memicu rollback

- `/health` merah lebih dari 2 menit berturut-turut.
- Login 401/500 massal setelah deploy.
- WebSocket `/ws/detection` gagal upgrade melalui proxy.
- Alert 5xx menunjukkan lonjakan error baru.

## Langkah

1. Hentikan traffic baru di reverse proxy (tampilkan halaman maintenance).
2. Amankan kondisi saat ini sebelum mengubah apa pun:
   ```bash
   ENV_FILE=/etc/hvm/hvm.env OUTPUT_DIR=/var/backups/hvm ./deploy/backup.sh
   ```
3. Kembali ke commit/image sebelumnya:
   ```bash
   git checkout <sha-sebelumnya>
   docker compose --env-file /etc/hvm/hvm.env \
     -f docker-compose.yml -f deploy/docker-compose.prod.yml \
     up -d --build backend
   ```
4. Bila skema berubah dan migrasi gagal, pulihkan database dari backup **sebelum deploy**:
   ```bash
   docker compose --env-file /etc/hvm/hvm.env \
     -f docker-compose.yml -f deploy/docker-compose.prod.yml \
     exec -T db dropdb -U "$POSTGRES_USER" --if-exists "$POSTGRES_DB"
   docker compose --env-file /etc/hvm/hvm.env \
     -f docker-compose.yml -f deploy/docker-compose.prod.yml \
     exec -T db createdb -U "$POSTGRES_USER" "$POSTGRES_DB"
   docker compose --env-file /etc/hvm/hvm.env \
     -f docker-compose.yml -f deploy/docker-compose.prod.yml \
     exec -T db sh -c 'pg_restore -Fc -U '"$POSTGRES_USER"' -d '"$POSTGRES_DB" < /backup/hvm_<stamp>.dump'
   ```
   **Perhatian:** perintah penghapusan database bersifat destruktif. Verifikasi path backup dan minta konfirmasi pemilik sebelum menjalankannya.
5. Jalankan ulang smoke:
   ```bash
   python scripts/smoke_test.py https://domain.example
   ```
6. Buka traffic kembali hanya setelah `SMOKE TEST PASSED`.

## Setelah rollback

- Catat waktu, SHA, dan gejala di log insiden.
- Jangan menghapus backup yang dipakai rollback sampai akar masalah ditemukan.
- Ulangi validasi `docs/bukti/` bila rollback mengubah keadaan produksi.
