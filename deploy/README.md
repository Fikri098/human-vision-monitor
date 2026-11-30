# Paket Deploy-Ready — HumanVisionMonitor

**Status: SIAP DENGAN KONFIGURASI, BELUM DI-DEPLOY.** Folder ini berisi konfigurasi yang dapat dipakai begitu pemilik menyediakan host, DNS, sertifikat CA, dan webhook. Tidak ada kredensial sungguhan di sini; semua nilai memakai variabel lingkungan.

Yang sudah terverifikasi di sesi ini (simulasi lokal, **bukan** produksi): HTTPS self-signed `hvm.local:8443`, 3 cookie `Secure`, smoke endpoint 200 — lihat `docs/bukti/10_https_smoke.txt`.

## Yang masih harus disediakan pemilik

| Item | Bentuk | Mengapa wajib |
|---|---|---|
| Host + DNS | IP publik dan nama domain yang sudah resolving | Nginx & cookie `Secure` butuh nama host nyata |
| Sertifikat CA | Let's Encrypt atau CA internal + chain | Self-signed hanya untuk simulasi |
| `SECRET_KEY` | ≥32 byte acak, disimpan di `/etc/hvm/hvm.env` | `APP_ENV=production` menolak nilai default |
| `ALERT_WEBHOOK_URL` | URL penerima alert 5xx internal | Observability produksi |
| `TRUSTED_PROXIES` | CIDR reverse proxy | Rate limit tidak boleh percaya `X-Forwarded-For` sembarangan |
| Akses backup | cron pada host & ruang simpan terenkripsi | `deploy/backup.sh` |

## Urutan deploy

1. Salin `deploy/env.production.example` ke lokasi privat di host, isi nilai sungguhan. **Jangan commit.**
2. Salin `deploy/nginx.conf.example` ke `/etc/nginx/sites-available/hvm`, ganti `server_name` dan path sertifikat.
3. Jalankan validasi komposisi (tidak menyentuh layanan):
   ```bash
   docker compose -f docker-compose.yml -f deploy/docker-compose.prod.yml config --quiet
   ```
4. Start layanan:
   ```bash
   docker compose --env-file /etc/hvm/hvm.env \
     -f docker-compose.yml -f deploy/docker-compose.prod.yml up -d --build
   ```
5. Tunggu `backend` sehat, lalu smoke ke domain sungguhan:
   ```bash
   python scripts/smoke_test.py https://domain.example
   ```
6. Pasang cron backup dan simpan hasilnya di lokasi terenkripsi:
   ```bash
   0 2 * * * /opt/hvm/deploy/backup.sh >> /var/log/hvm-backup.log 2>&1
   ```
7. Catat SHA commit yang di-deploy ke `deploy/rollback.md`.

## Gate sebelum dinyatakan PASS

- [ ] `python scripts/smoke_test.py https://<domain>` → `SMOKE TEST PASSED`
- [ ] `/health` hijau melalui HTTPS CA (bukan self-signed)
- [ ] Cookie login bertanda `Secure`
- [ ] WebSocket `/ws/detection` berhasil upgrade melalui proxy
- [ ] Ekspor PDF/JSON berfungsi
- [ ] Webhook 5xx menerima payload tanpa pesan error sensitif
- [ ] Backup/restore teruji di host produksi

Sebelum gate ini terpenuhi, status produksi tetap **SIAP — MENUNGGU INPUT**. Lihat `deploy/rollback.md` untuk prosedur mundur.
