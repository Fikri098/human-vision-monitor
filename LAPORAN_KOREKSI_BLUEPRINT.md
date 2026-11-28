# LAPORAN KOREKSI BLUEPRINT — HumanVisionMonitor

Tanggal: 21 Agustus 2026
Scope: 10 dokumen blueprint DOCX di folder ini.
Backup asli: `C:\Users\fikri\AppData\Local\Temp\opencode\hvm_backup` (jangan dihapus sebelum proyek selesai).

## Keputusan Standar Lintas Dokumen

| Aspek | Keputusan |
|---|---|
| Autentikasi REST | JWT access token (30 menit) di **HttpOnly cookie** (`hvm_access_token`), atribut `Secure; SameSite=Lax`. Bukan Bearer header. |
| Refresh token | Cookie terpisah, masa berlaku 1440 menit, endpoint `POST /api/v1/auth/refresh`. |
| Autentikasi WebSocket | Cookie JWT divalidasi saat **handshake** (otomatis oleh browser). Bukan query param, bukan pesan auth pertama. |
| CSRF | `SameSite=Lax` + validasi header Origin pada request state-changing. |
| Versi platform | Python 3.10+, Node.js 18+, PostgreSQL 15 (production), SQLite 3.40 (dev). |
| Prefix API | `/api/v1/...` konsisten di semua contoh endpoint. |
| Error codes baru | `VAL_001` (422 validation), `RATE_001` (429 rate limit). |
| Manajemen pengguna admin | Di luar scope v1 (Charter & UI/UX disesuaikan). |
| face_mesh_data | Simpan ringkas/nilai turunan saja (opsional v1) — hindari ±10–17 GB/bulan bila landmark penuh disimpan. |
| FK policy | users→sessions `ON DELETE RESTRICT`; sessions→detection_results `ON DELETE CASCADE`. |

## Perubahan per File

### Project_Charter.docx
- Typo judul tidak ada (title block sudah benar dengan line-break).
- Hapus baris duplikat "TINDAK LANJUT" pada tabel stakeholder.
- Tanggung jawab admin: "Mengelola sistem dan data pengguna" → "Mengelola sistem dan pengaturan sistem" (selaras scope v1).

### Product_Breakdown_Structure.docx
- Rename submodul: "Eye State Visualizer" → "Eye State Detector"; "Head Direction Visualizer" → "Head Direction Analyzer" (nama harus mencerminkan logika deteksi, bukan visualisasi).
- Timeline 12+ minggu dibangun ulang menjadi **8 minggu** (Analisis → Perancangan → Foundation → WebSocket+Camera → Vision Engine → Backend Complete → Frontend Complete → Integrasi+Testing).

### Software_Requirement_Specification.docx
- Python 3.8 → 3.10; Node.js 16 → 18; PostgreSQL 14/SQLite 3.40 → PostgreSQL 15/SQLite 3.40.

### Software_Architecture_Document.docx
- Versi platform disamakan dengan SRS (3.10+/18+/PG15).
- Semua contoh path `/api/...` → `/api/v1/...`.
- Typo "amana dari XSS" → "aman dari XSS".
- JWT: tambah masa berlaku 30 menit + refresh via `/api/v1/auth/refresh`.
- Tambah bullet **CSRF Protection** setelah CORS Policy.
- Expression Detector: dicatat sebagai pendekatan rule-based + opsi model klasifikasi ringan bila akurasi kurang.
- Tabel istilah: baris OpenCV.js diperbaiki (definisi terpisah digabung ke baris yang benar).

### Database_Design.docx
- Catatan efisiensi penyimpanan untuk face_mesh_data (468 titik).
- `JSONB` → `JSONB/JSON` (SQLite dev tidak punya JSONB).
- FK: tambah `ON DELETE RESTRICT` (users) dan `ON DELETE CASCADE` (sessions).

### API_Specification.docx
- Mekanisme auth: Bearer header → HttpOnly cookie (contoh header: `Cookie: hvm_access_token=<jwt>`); 6 sel tabel "Ya (Bearer Token)" → "Ya (HttpOnly cookie JWT)".
- Register conflict: 400 → **409 Conflict**.
- Respons login: `access_token`/`token_type` dihapus dari body (token via Set-Cookie) + catatan refresh.
- WS auth: paragraf "pesan JSON pertama" ditulis ulang → cookie handshake; hapus contoh pesan `type: auth`.
- Query params history: tambah `duration_min`, `duration_max`.
- Error codes: tambah `VAL_001`, `RATE_001`.
- **Bagian baru**: 2.5 Refresh Token; 3.5 Detail Sesi; 3.6 Hapus Sesi; 5.3.4 Status Sistem (`/ws/status`); BAB VI (6.1 Ringkasan Laporan, 6.2 Ekspor PDF, 6.3 Pengaturan GET/PUT, 6.4 Health Check).

### UI_UX_Design.docx
- Journey Admin: langkah "Mengelola pengguna" dihapus (out of scope v1); langkah 4→3, 5→4 dinomori ulang. Journey Operator (Langkah 5: Menghentikan sesi monitoring) tetap sah.
- Komponen tabel: "History, User list" → "History".
- Display settings diberi catatan opsional.

### Testing_Strategy.docx
- Bagian "3.2 Mock Strategy untuk Vision Engine" (duplikat/kosong) dihapus; penomoran 3.x dinomori ulang (3.2 Mock Camera, 3.3 Struktur Test Frontend, 3.4 Test Scenarios).
- conftest: `?token={token}` → cookie handshake; DB test → `sqlite:///:memory:`.
- E2E: "Camera feed" → "(mock stream)" agar realistis di CI.
- Scope: diperjelas bahwa NF-001/NF-002 diukur dasar pada Acceptance Criteria, bukan load test.
- Kasus uji WS: "token valid/expired/tanpa token" → "cookie JWT".

### Error_Handling_Resilience_Guide.docx
- Estimasi volume data: ditambah caveat ukuran JSONB bila landmark penuh disimpan.
- `datetime.utcnow()` (deprecated) → `datetime.now(timezone.utc)` (2 lokasi).

### Development_Deployment_Guide.docx
- Pre-commit: tambah `tsc --noEmit` (type-check) di samping eslint.
- PostgreSQL 14+ → 15+.
- `.env.example` + tabel env: tambah `REFRESH_TOKEN_EXPIRE_MINUTES=1440`.

## Catatan Manual (tidak diubah otomatis)
1. Versi eksplisit FastAPI/React di dokumen biarkan apa adanya; pastikan implementasi memakai versi yang konsisten dengan lockfile.
2. NF-005 (limit penyimpanan 500 MB) bersifat opsional — putuskan saat implementasi retention policy.
3. Indikator sukses "Berhasil" pada beberapa kriteria masih lemah — pertajam saat menyusun bab pengujian skripsi.

## Verifikasi
- 100 pemeriksaan string (hadir/hilang/exact) di semua file: **lulus semua**.
- Integritas file: 10/10 terbuka normal di Microsoft Word.

---

# PUTARAN 2 — REVIEW AHLI & SENSOR (23 Agustus 2026)

Review menyeluruh dari sudut pandang arsitek real-time, CV/sensor engineer, database engineer, security/privacy (OWASP/NIST-aligned), dan QA. Fokus: konsistensi internal, kelengkapan spesifikasi, kelayakan sidang skripsi.

## A. Konsistensi & Kelengkapan Spesifikasi

### API_Specification.docx
- **Perbaikan format**: heading BAB VI yang terpecah menjadi dua paragraf Heading 1 digabung menjadi satu ("BAB VI" + line break + judul bab).
- **Baru 5.2.3 `buffered_data`**: pesan client→server setelah reconnect, array deteksi ter-buffer dengan field `seq` asli (selaras Error Guide 3.3).
- **Heartbeat**: ping/pong tiap 30 detik, timeout 60 detik — didokumentasikan di intro 5.2.
- **Timestamp server-authoritative**: waktu penyimpanan memakai jam server; timestamp client hanya metadata.
- **Field baru `seq`** pada `detection_data`: nomor urut frame per sesi untuk deteksi frame hilang.
- **Error codes**: tambah `MON_003` (409, sesi aktif berkonflik) + catatan konflik di 3.1; spesifikasi RATE_001 = login/register maks. 5 percobaan / 15 menit / IP.

### Database_Design.docx
- **ERD dikoreksi**: "Users (1)↔(N) Monitoring Logs" → "Sessions (1)↔(N)" (FK-nya monitoring_logs.session_id → sessions.id; sebelumnya kontradiksi dengan tabel relasi).
- **Index baru**: `idx_sessions_start_time` (filter tanggal riwayat) dan `idx_detection_session_ts` komposit `(session_id, timestamp)` (detail sesi terurut waktu).
- **Caveat SQLite**: stored procedures tidak didukung SQLite dev → implementasi setara di level aplikasi.

### Software_Requirement_Specification.docx
- **FR-010** Session Timeout: nilai idle ditetapkan **30 menit**.
- **FR-050 Refresh Token** (baru): cookie HttpOnly 1440 menit, rotasi + deteksi penggunaan ulang.
- **NF-027 Privacy by Design** (baru): tidak menyimpan gambar/video mentah; hanya data turunan JSON; akses kamera setelah persetujuan pengguna.

### Software_Architecture_Document.docx
- **EAR**: ambang default <0.25 + histeresis 2 frame; kalibrasi baseline 5–10 dtk awal sesi, ambang adaptif baseline −20%.
- **Head pose**: ambang yaw ±15°, pitch +15°/−10°, roll metadata; semua adjustable via settings.

### Testing_Strategy.docx
- **Bug sintaks diperbaiki**: fixture `ws_url` (string tak tertutup akibat putaran 1).
- **Ekspektasi login diperbarui**: "access_token returned" → "cookie hvm_access_token ter-set (HttpOnly)".
- **Hitungan disinkronkan**: 49→50 FR, 26→27 NF, acceptance "Semua FR (1-50)".
- **Subbab baru 3.5 Validasi Akurasi Detektor (CV Validation)**: klip referensi 10 menit beranotasi; target eye state ≥90% (confusion matrix), MAE yaw/pitch ≤10°; + baris Acceptance Criteria.

### Error_Handling_Resilience_Guide.docx
- **Penomoran dikoreksi**: "2.4 Data Buffering" (nyasar di BAB III) → **3.3**; "3.3 Exception Handlers" → **3.4**.
- **Baris baru tabel WS error**: kamera hilang mid-session → retry getUserMedia 3× backoff → event `CAMERA_LOST`.

### UI_UX_Design.docx
- Monitor Page: status izin kamera/CAMERA_LOST, banner reconnect, panduan pencahayaan (redup/backlight).
- Register Page: petunjuk validasi password min. 8 karakter.
- **Wireframe Report View (5.1.6)** ditambahkan (sebelumnya satu-satunya halaman tanpa wireframe).

### Project_Charter.docx
- Roadmap 1.14: tahap **PBS** ditambahkan (sebelumnya melompat Charter → SRS, kontradiksi dengan alur PBS).
- Deliverables: tambah "Paket deployment (Docker Compose)".

### Development_Deployment_Guide.docx
- docker-compose backend: tambah `SECRET_KEY: ${SECRET_KEY}` (tanpa ini container gagal boot) + `REFRESH_TOKEN_EXPIRE_MINUTES: 1440`.
- Production checklist: pencahayaan ruang ≥200 lux/hindari backlight; notifikasi privasi kamera (WAJIB, rujuk NF-027).

## B. Temuan Sensor Profesional yang Diakomodasi
1. Tab throttling (`requestAnimationFrame` = 0 fps saat tab non-aktif) → grab frame via Web Worker/OffscreenCanvas + handler `visibilitychange` (SAD 3.1.1).
2. Spesifikasi sensor minimum: ≥720p @30fps, jarak 50–70 cm, kamera sejajar mata (SAD 3.1.1).
3. Kalibrasi EAR adaptif per sesi menggantikan ambang absolut (SAD 3.1.4).
4. Validasi akurasi detektor terhadap ground truth — gap terbesar untuk sidang (Testing 3.5).
5. Kegagalan kamera mid-session tertangani eksplisit (Error Guide + SAD).
6. Integritas aliran data via `seq` (API) dan rekonsiliasi buffer reconnect.

## Verifikasi Putaran 2
- Ekstraksi ulang 10 dokumen + **55 pemeriksaan string**: **lulus semua**.
- Integritas: **10/10 valid** via Microsoft Word COM.
