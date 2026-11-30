# Checklist Deployment Production — HumanVisionMonitor

## 1. Secrets & Konfigurasi
- [ ] Set `APP_ENV=production` agar konfigurasi tidak aman ditolak saat startup.
- [ ] Set `SECRET_KEY` kuat (min 32 bytes acak), jangan default.
- [ ] Set `COOKIE_SECURE=true` (HTTPS).
- [ ] Set `DATABASE_URL` ke PostgreSQL production.
- [ ] Set `TRUSTED_PROXIES` sesuai reverse proxy (kosongkan jika tidak ada).
- [ ] Set `RATE_LIMIT_BACKEND=redis` + `REDIS_URL` untuk multi-instance.
- [ ] Set `RETENTION_DAYS` dan `CLEANUP_INTERVAL_SECONDS`.

## 2. Database
- [ ] Jalankan `alembic upgrade head` (otomatis di container CMD).
- [ ] Backup DB terjadwal.
- [ ] Verifikasi migrasi termasuk `admin_audit_logs`.

## 3. Keamanan
- [ ] HTTPS aktif (reverse proxy / load balancer).
- [ ] CSP diperiksa (unsafe-eval diperlukan MediaPipe; dokumentasikan).
- [ ] Rate limit aktif (login/register/admin).
- [ ] Admin user dibuat via `scripts/make_admin.py`.
- [ ] Audit log admin tersedia (`admin_audit_logs`).

## 4. Observability
- [ ] Health check `/health` dipantau.
- [ ] Log tidak memuat token/password.
- [ ] Alert untuk error 5xx (set `ALERT_WEBHOOK_URL` ke webhook penerima).

## 5. Performance
- [ ] Cache model MediaPipe (service worker).
- [ ] CDN untuk aset statis (opsional).
- [ ] Uji load (k6/locust) pada endpoint deteksi.

## 6. Verifikasi Pasca-Deploy
- [ ] Login/register berfungsi.
- [ ] Monitoring sesi + WS streaming berfungsi.
- [ ] Ekspor JSON/PDF berfungsi.
- [ ] Admin panel berfungsi.
- [ ] Health check hijau.

---
*Gunakan dokumen ini sebagai gate sebelum release production.*