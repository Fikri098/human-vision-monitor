# Software Requirements Specification (SRS)

**Produk:** HumanVisionMonitor — Platform Monitoring Perilaku Manusia Berbasis Sensor Visual Real-Time (Web & Android)
**Versi:** 1.3
**Tanggal:** 28 November 2026
**Penulis:** Rahmad Vicry (ZF230705227)
**Standar acuan:** IEEE 830-1998
**Status:** Draft — Web: 53 test pernah lulus (koleksi pytest saat ini terblokir kebijakan Windows, bukan cacat kode); Android: 11 test, typecheck, dan build 4 ABI terverifikasi; uji runtime perangkat tertunda

---

## 1. Pendahuluan

### 1.1 Tujuan
Dokumen SRS ini mendefinisikan kebutuhan fungsional dan non-fungsional HumanVisionMonitor secara lengkap, terukur, dan dapat diverifikasi. Dokumen ini menjadi acuan pengembangan, pengujian, dan evaluasi (sidang tugas akhir).

### 1.2 Ruang Lingkup
Sistem mencakup dua klien yang memakai backend dan database yang sama: (1) aplikasi web client-server dengan kamera browser + MediaPipe, WebSocket/REST cookie, dashboard, laporan, dan admin; (2) aplikasi Android (MVP) dengan kamera depan + ML Kit/VisionCamera, autentikasi Bearer, batch metrik REST, deteksi kantuk, alarm, dan riwayat ringkas. Implementasi mencakup fitur pada PRD §5.1. iOS, admin/PDF mobile menyusul.

### 1.3 Definisi, Akronim, Singkatan
- **HVM:** HumanVisionMonitor.
- **EAR:** Eye Aspect Ratio.
- **WS:** WebSocket.
- **JWT:** JSON Web Token.
- **MediaPipe:** framework ML Google untuk landmark wajah.
- **Frame seq:** nomor urut frame per sesi.
- **Privacy by Design:** tidak menyimpan gambar/video mentah.
- **PERCLOS:** *Percentage of Eye Closure*, rasio frame mata tertutup dalam jendela waktu (default 35% / 30 detik).
- **Drowsiness Event:** entitas catatan level NORMAL/WARN/ALARM + durasi & acknowledgment.
- **ML Kit:** library vision Google pada Android; tidak menyediakan 6 landmark mata.
- **VisionCamera:** kamera native React Native yang memproses frame melalui worklet.
- **Bearer mobile:** autentikasi klien Android via header `Authorization: Bearer`, bukan cookie; klaim `client=hvm-mobile`.
- **Batch:** kelompok metrik turunan (maks. 500 per request; klien mengantre 25) yang dikirim via REST.

### 1.4 Referensi
- Project_Charter, PBS, SRS (docx), SAD, Database_Design, API_Specification, UI_UX_Design, Testing_Strategy.
- IEEE 830-1998.
- PRD.md (dokumen pasangan).

### 1.5 Gambaran Umum Dokumen
Bab 2 deskripsi umum; Bab 3 kebutuhan fungsional; Bab 4 antarmuka eksternal; Bab 5 non-fungsional; Bab 6 data; Bab 7 batasan; Bab 8 kriteria penerimaan; Bab 9 traceability.

---

## 2. Deskripsi Umum

### 2.1 Perspektif Produk
Web: aplikasi single-page dengan backend REST + WebSocket; frontend HTML/TS di browser. Android: aplikasi Expo/React Native dengan Expo Router, klien HTTP Bearer, dan engine visi on-device. Keduanya memakai backend FastAPI (auth, sesi, deteksi, laporan, settings) serta database SQLite (dev) / PostgreSQL (prod).

### 2.2 Fungsi Produk
Lihat PRD §5.1 dan §6. Ringkas: autentikasi web (cookie) & mobile (Bearer), akses kamera, pipeline vision (MediaPipe/ML Kit), sesi monitoring, streaming WebSocket (web) / batch REST (mobile), persistensi, riwayat, laporan JSON/PDF (web), pengaturan, retensi, **deteksi kantuk (Mode Pengemudi) + endpoint drowsiness**.

### 2.3 Kelas Pengguna
- **Pengguna web terautentikasi:** monitoring diri sendiri, riwayat, laporan, pengaturan, admin bila `is_admin`.
- **Pengguna Android terautentikasi:** monitoring kantuk, alarm, riwayat ringkas; tidak mendapat panel admin/PDF pada MVP.
- **Pengguna anonim:** hanya health check & halaman landing (login/register).
- **Administrator deployment:** konfigurasi env, retensi, manajemen pengguna web.

### 2.4 Lingkungan Operasi
- Web: browser modern (Chrome/Edge/Firefox ≥ versi 2 tahun terakhir) dengan `getUserMedia`, WASM, WebSocket.
- Android: perangkat/emulator minSdk 24 (targetSdk 36), kamera depan, development build (Expo Go tidak mendukung VisionCamera).
- Server: Python 3.10+, FastAPI, Uvicorn; SQLite 3.40 (dev) / PostgreSQL 15 (prod).
- Jaringan: LAN/Internet; HTTPS untuk production (cookie Secure web & Bearer mobile). Emulator memakai `http://10.0.2.2:8000`; perangkat fisik memakai IP LAN host.

### 2.5 Batasan Desain & Implementasi
- CB-01: CV diproses di klien; server tidak menerima gambar/video.
- CB-02: Satu wajah per frame; multi-wajah tidak didukung.
- CB-03: Satu sesi aktif per pengguna (MON_003).
- CB-04: Autentikasi WS via cookie JWT handshake (bukan query param / pesan auth); WebSocket hanya untuk web.
- CB-05: REST web memakai HttpOnly cookie + CSRF; REST mobile memakai Bearer (CB-09).
- CB-06: Prefix API `/api/v1/...`.
- CB-07: Tidak membuat model AI baru; web memakai MediaPipe, Android memakai ML Kit.
- CB-08: Penyimpanan data turunan saja (NF-027); landmark penuh opsional & tidak default.
- CB-09: Token mobile memakai `type=access|refresh` dan `client=hvm-mobile`; refresh rotation + pencabutan jti.
- CB-10: Bearer invalid menghasilkan 401 tanpa fallback cookie; CSRF dilewati untuk permintaan Bearer.
- CB-11: ML Kit tidak menyediakan 6 landmark mata → `eye_aspect_ratio = null`; status mata dari probabilitas + histeresis.
- CB-12: Android MVP tidak mencakup admin, ekspor PDF, dan iOS.
- CB-13: Versi native dipin (`expo@58.0.26`, `expo-router@58.0.32`); `npx expo install --check` hanya rekomendasi.
- CB-14: Build Android lokal via Gradle/`npx expo run:android`; tidak memakai EAS/cloud build.
- CB-15: Windows memerlukan ninja 1.12.1 vendored + override AAPT2 SDK karena path panjang dan Application Control.

### 2.6 Asumsi & Dependensi
- AD-01: Pengguna memiliki webcam berfungsi ≥720p@30fps.
- AD-02: Pencahayaan memadai (≥200 lux), hindari backlight.
- AD-03: Koneksi jaringan tersedia & stabil.
- DEP-01: MediaPipe Tasks Vision (WASM + face_landmarker.task).
- DEP-02: FastAPI, SQLAlchemy, Alembic, PyJWT, bcrypt, python-dotenv.
- DEP-03: Node.js 18+, TypeScript 5+, Tailwind (CDN).
- AD-04: Perangkat Android memiliki kamera depan dan API reachable; produksi HTTPS.
- DEP-04: Expo SDK 58 (dipin), React Native 0.88, Expo Router, `expo-secure-store`.
- DEP-05: `react-native-vision-camera`, `react-native-vision-camera-face-detector` (ML Kit), `react-native-worklets`.
- DEP-06: Ninja 1.12.1 vendored & AAPT2 Android SDK build-tools (khusus Windows).

---

## 3. Kebutuhan Fungsional

Format: **FR-XXX** (prioritas: Must/Should/Could). Setiap FR memiliki deskripsi, input, output, acceptance criteria.

### 3.1 Autentikasi & Sesi Pengguna

**FR-001 (Must) Registrasi Pengguna**
- Deskripsi: Sistem menyediakan registrasi dengan username (3–50), email valid, password ≥8.
- Input: `RegisterPayload`.
- Output: 201 Created; 409 Conflict bila username/email duplikat.
- AC: password di-hash bcrypt; email unik; rate limit 5/15 menit/IP.

**FR-002 (Must) Login**
- Deskripsi: Login dengan identifier (username/email) + password.
- Output: 200 + Set-Cookie `hvm_access_token` (HttpOnly, 30 menit) & `hvm_refresh_token` (1440 menit) & `hvm_csrf_token`; body `{status, username}`.
- AC: 401 bila kredensial salah; rate limit 5/15 menit/IP.

**FR-003 (Must) Refresh Token**
- Deskripsi: `POST /api/v1/auth/refresh` memperbarui access token; rotasi refresh token; deteksi reuse (revoke semua token pengguna).
- AC: refresh token lama di-revoke; reuse → 401 + revoke seluruh sesi.

**FR-004 (Must) Logout**
- Deskripsi: `POST /api/v1/auth/logout` menghapus cookie & revoke token.
- AC: cookie dihapus; token masuk revoked_tokens.

**FR-005 (Must) Profil Pengguna**
- Deskripsi: `GET /api/v1/auth/me` mengembalikan username, email, is_active, is_admin, created_at.
- AC: 401 bila tidak terautentikasi.

**FR-005a (Must) Status Autentikasi untuk UI**
- Deskripsi: `GET /api/v1/auth/status` mengembalikan `{authenticated: false}` untuk anonim, atau `{authenticated: true, username, is_admin}` untuk pengguna sah.
- AC: selalu 200; frontend memakai `is_admin` untuk menampilkan menu admin; test `test_login_ui.py` memverifikasi kedua kondisi.

**FR-006 (Must) Timeout Sesi Monitoring**
- Deskripsi: Sesi otomatis ditutup setelah 30 menit idle (MONITORING_SESSION_TIMEOUT_MINUTES).
- AC: `session_is_timed_out` true; endpoint menolak sesi expired; WS ditutup.

**FR-007 (Must) Satu Sesi Aktif per Pengguna**
- Deskripsi: Membuat sesi baru saat sudah ada sesi aktif → 409 MON_003.
- AC: test `test_sessions_detection_and_reporting` lulus.

### 3.2 Sensor Visual & Vision Engine (Web)

**FR-010 (Must) Akses Kamera**
- Deskripsi: Sistem meminta izin kamera (`getUserMedia`, 1280×720 ideal, 30 fps, facingMode user).
- Output: stream ke `<video>`; status kamera (IDLE/MENYIAPKAN/AKTIF/TERHIDUP/IZIN_DITOLAK/TIDAK_DIDUKUNG/GAGAL).
- AC: penolakan izin → status IZIN_DITOLAK + pesan; browser tanpa getUserMedia → TIDAK_DIDUKUNG.

**FR-011 (Must) Muat Model MediaPipe**
- Deskripsi: Muat Face Landmarker (WASM + model) sebelum kamera; gagal → GAGAL.
- AC: model dimuat sekali; tidak meminta kamera jika model gagal.

**FR-012 (Must) Deteksi Wajah**
- Deskripsi: Per frame, deteksi keberadaan wajah; bila tidak ada → `wajahTerdeteksi=false`, hasil netral default.
- AC: UI menampilkan "NO FACE".

**FR-013 (Must) Analisis Face Mesh (468 landmark)**
- Deskripsi: Ekstrak landmark ternormalisasi untuk EAR, pose, ekspresi.
- AC: landmark tidak lengkap → metrik null, frame tetap diproses dengan default.

**FR-014 (Must) Deteksi Kondisi Mata (EAR)**
- Deskripsi: Hitung EAR gabungan (rata-rata 2 mata; fallback satu mata); klasifikasi open/closed/squint dengan histeresis 2 frame; ambang adaptif baseline −20% (min 0.20 default).
- AC: unit test vision.test.ts lulus.

**FR-015 (Must) Kalibrasi Baseline EAR**
- Deskripsi: Median EAR selama 5–10 detik awal sesi, terkunci (latch); progress 0..1 ke UI.
- AC: baseline tidak berubah setelah terkunci.

**FR-016 (Must) Deteksi Arah Kepala (Head Pose)**
- Deskripsi: Estimasi yaw (±15°), pitch (+15°/−10°), roll (metadata) dari landmark; kalibrasi offset pitch per sesi.
- AC: MAE ≤10° pada klip anotasi (Testing 3.5).

**FR-017 (Must) Deteksi Ekspresi Wajah**
- Deskripsi: Klasifikasi rule-based 7 kelas: `neutral/smile/surprised/angry/sad/fear/disgust` berbasis metrik geometri relatif baseline netral, disertai `confidence` 0–1.
- AC: unit test vision.test.ts lulus; UI menampilkan label Indonesia via `frontend/labels.id.js` (Fase 1), fallback ke kunci API.

**FR-018 (Should) Kalibrasi Baseline Ekspresi**
- Deskripsi: Median metrik mulut/alis selama jendela kalibrasi; selama kalibrasi kembalikan "neutral".

**FR-019 (Could) Deteksi Pose Tubuh**
- Status: Out of scope v1 (future work). Jika diimplementasi, gunakan MediaPipe Pose.

**FR-020 (Must) Skor Atensi/Fokus**
- Deskripsi: Frame dianggap fokus bila wajah terdeteksi, mata open, dan kepala netral (yaw ≤15°, pitch −10..+15°). Skor sesi = rasio frame fokus × 100.
- AC: laporan `attention_score` = (frame open & netral / total) × 100; UI menampilkan skor konsisten dengan definisi ini (R1).

**FR-021 (Must) Tab Throttling Handling**
- Deskripsi: Loop inferensi memakai `setInterval` (bukan rAF); saat tab tersembunyi, tidak mengirim ke server; `visibilitychange` reset timestamp.
- AC: tidak ada error MediaPipe timestamp saat tab kembali aktif.

**FR-022 (Should) Kamera Hilang Mid-Session**
- Deskripsi: Bila video berhenti mengalir → status TERHIDUP; retry `getUserMedia` 3× backoff; event CAMERA_LOST ke server.
- AC: pesan terkirim ke WS (`camera_status`).

**FR-023 (Should) Mode Pengemudi — Toggle**
- Deskripsi: Tombol "Mode" di bar kontrol mengaktifkan/nonaktifkan state machine deteksi kantuk; badge "AKTIF" ditampilkan saat aktif.
- Input: klik tombol `#btn-mode-pengemudi`.
- Output: toast konfirmasi; badge status; reset level ke NORMAL saat nonaktif.
- AC: `toggleModePengemudi()` mengubah state & feedback visual (Fase 1).

**FR-024 (Should) State Machine Deteksi Kantuk**
- Deskripsi: Registri status mata per frame (jendela 30 detik ≈ 900 sampel). Level NORMAL → WARN bila PERCLOS ≥ ambang (default 0,35) **dan** durasi mata tertutup ≥ 1.500 ms; WARN → ALARM bila kondisi memburuk & tidak dalam cooldown (default 5.000 ms); kembali NORMAL saat mata terbuka.
- AC: `catatFrameEyeState()` dipanggil dari `terimaHasilDeteksi()`; badge warna (hijau/amber/merah) & bar fokus mengikuti level.

**FR-025 (Should) Alarm Audio Kantuk**
- Deskripsi: Saat level ALARM, browsers memainkan 3 beep 880 Hz (400 ms) via Web Audio API.
- AC: audio hanya berbunyi setelah user gesture (browser autoplay policy); `prefers-reduced-motion` tetap dihormati untuk animasi.

**FR-026 (Should) Konfigurasi Ambang Kantuk via UI**
- Deskripsi: Halaman Pengaturan menyediakan field `perclos_threshold`, `minimal_tertutup_ms`, `cooldown_peringatan_ms`; nilai dibaca dari `/api/v1/settings` & langsung diterapkan ke `KANTUK_CFG` saat disimpan.
- AC: perubahan berlaku tanpa reload halaman (Fase 2).

### 3.3 Monitoring Sesi & Deteksi Real-time

**FR-030 (Must) Buat Sesi Monitoring**
- Deskripsi: `POST /api/v1/sessions` dengan title/description; cegah sesi aktif ganda (409 MON_003).
- Output: `SessionResponse` dengan id.

**FR-031 (Must) Daftar & Detail Sesi**
- Deskripsi: `GET /api/v1/sessions` (milik user), `GET /api/v1/sessions/{id}` (detail + end_time).

**FR-032 (Must) Hapus/Akhiri Sesi**
- Deskripsi: `DELETE /api/v1/sessions/{id}` menandai end_time.

**FR-033 (Must) Streaming WebSocket**
- Deskripsi: Endpoint `/ws/detection` dengan auth cookie handshake; protokol init/detection/buffered_data/pong/camera_status; ack detection_ack/seq_gap/buffered_ack.
- AC: heartbeat ping 30 detik, timeout 60 detik; Origin validation.

**FR-034 (Must) Integritas Aliran (seq)**
- Deskripsi: Setiap frame punya `frame_seq` per sesi; server mendeteksi gap/stale; reconnect memulihkan seq dari DB/buffer.
- AC: gap → pesan seq_gap; stale → ditolak.

**FR-035 (Must) Buffered Reconnect**
- Deskripsi: Klien dapat mengirim `buffered_data` (≤500 frame) setelah reconnect; server dedup via unique constraint.
- AC: `buffered_ack {count, skipped}`.

**FR-036 (Must) Fallback HTTP**
- Deskripsi: Bila WS tidak tersedia, kirim detection via `POST /api/v1/detection-results` (dibatasi 1 fps).
- AC: data tetap tersimpan.

**FR-037 (Must) Submit Detection (REST)**
- Deskripsi: `POST /api/v1/detection-results` menyimpan frame (session_id, frame_seq, eye_state, pose, ekspresi, EAR, face_detected).
- AC: validasi eye_state ∈ {open,closed,squint}; 422 VAL_001 bila invalid.

**FR-038 (Must) Daftar Deteksi per Sesi**
- Deskripsi: `GET /api/v1/sessions/{id}/detections` dengan filter durasi (duration_min/max) opsional.

**FR-039 (Must) Status Kamera ke Server**
- Deskripsi: Klien mengirim `camera_status` (available/lost) selama sesi aktif; server broadcast ke WS.

### 3.4 Penyimpanan & Riwayat

**FR-040 (Must) Persistensi Deteksi**
- Deskripsi: Setiap frame valid disimpan (batch flush tiap 3 detik); unique (session_id, frame_seq).

**FR-041 (Must) Riwayat Sesi**
- Deskripsi: Pengguna melihat daftar sesi (id, judul, waktu mulai/berakhir, status).

**FR-042 (Must) Detail Sesi**
- Deskripsi: Detail sesi + agregat (jumlah frame, distribusi).

### 3.5 Laporan & Analitik

**FR-050 (Must) Ringkasan Laporan**
- Deskripsi: `GET /api/v1/report/summary` (opsional session_id) → total_sessions, total_frames, attention_score, average_ear, eye_percentages, expression_percentages, head_pose_avg, **drowsiness_events (total, level_counts, acknowledged)**, sessions list.

**FR-051 (Must) Ekspor Laporan**
- Deskripsi: `GET /api/v1/report/export` → JSON dengan metadata + summary + data sesi. Filter periode hanya mengubah tampilan dashboard; ekspor tetap menyertakan seluruh data.

**FR-052 (Should) Ekspor PDF**
- Deskripsi: `GET /api/v1/report/export?format=pdf` → file PDF (A4, reportlab) berisi tabel metrik, distribusi status mata, distribusi ekspresi, dan **bagian "Insiden Ketertutupan Mata"** (tabel level NORMAL/WARN/ALARM, total event, jumlah diawasi).
- AC: content-type `application/pdf`; header `Content-Disposition: attachment; filename=HVM_Report.pdf`; 501 bila reportlab tidak tersedia.

### 3.6 Pengaturan Sistem

**FR-060 (Must) Baca Pengaturan**
- Deskripsi: `GET /api/v1/settings` → map settings (ear_threshold, yaw_threshold, pitch_threshold_up/down, session_timeout_minutes, save_interval_ms, **perclos_threshold, minimal_tertutup_ms, cooldown_peringatan_ms**, custom).

**FR-061 (Must) Ubah Pengaturan**
- Deskripsi: `PUT /api/v1/settings` upsert key-value.

**FR-062 (Should) Default Ambang Kantuk**
- Deskripsi: `DEFAULT_SYSTEM_SETTINGS` memuat `perclos_threshold="0.35"`, `minimal_tertutup_ms="1500"`, `cooldown_peringatan_ms="5000"`.

**FR-063 (Should) Form Pengaturan Kantuk**
- Deskripsi: UI Pengaturan memuat 3 field bertipe number dengan validasi rentang (PERCLOS 0,05–0,95; durasi 500–10.000 ms; cooldown 0–60.000 ms).

**FR-064 (Should) Penerapan Instan**
- Deskripsi: `saveSettingsForm()` mengirim ke backend lalu memperbarui `KANTUK_CFG` tanpa reload; `loadSettingsForm()` memulihkan nilai dari backend saat halaman dibuka.

### 3.7 Health & Status

**FR-070 (Must) Health Check**
- Deskripsi: `GET /health` & `GET /api/v1/health` → `{status: "ok"}`.

**FR-071 (Must) Status WebSocket**
- Deskripsi: `GET /api/v1/ws/status` → status koneksi & kamera.

**FR-072 (Should) Ekspor PDF — tergabung ke FR-052**
- Status: ✅ **resolved**. FR-052 kini mencakup ekspor PDF lengkap (termasuk insiden kantuk); nomor FR-072 dipertahankan untuk kompatibilitas traceability.

### 3.8 Manajemen Pengguna (Admin)

**FR-080 (Must) Daftar Pengguna (Admin)**
- Deskripsi: `GET /api/v1/admin/users` → daftar semua pengguna (admin only).

**FR-081 (Must) Buat Pengguna (Admin)**
- Deskripsi: `POST /api/v1/admin/users` → buat pengguna baru, opsi admin.

**FR-082 (Must) Ubah Pengguna (Admin)**
- Deskripsi: `PUT /api/v1/admin/users/{id}` → ubah status aktif, peran admin, password.

**FR-083 (Must) Hapus Pengguna (Admin)**
- Deskripsi: `DELETE /api/v1/admin/users/{id}` → hapus pengguna; cegah hapus diri sendiri.

### 3.9 Endpoint Drowsiness (Fase 2)

**FR-090 (Should) Catat Event Kantuk**
- Deskripsi: `POST /api/v1/drowsiness/events` dengan `session_id`, `event_type`, `level`, opsional `ear/yaw/pitch/acknowledged`.
- AC: 401 bila tidak terautentikasi; 404 bila sesi bukan milik pengguna; 400 bila sesi sudah berakhir; 422 bila `event_type`/`level` bukan `NORMAL|WARN|ALARM`; dedup event aktif (update bila `ended_at is None`).
- Router: `api/routers/drowsiness.py` (alias `drowsiness_router` di `api/main.py`).

**FR-091 (Should) Ringkasan Event Kantuk**
- Deskripsi: `GET /api/v1/drowsiness/summary?session_id=...` → `total_events`, `level_counts`, `type_counts`, `total_duration_ms`, `acknowledged_count`, `last_alarm`, `sessions_covered`.
- AC: hanya sesi milik pengguna yang dihitung; 401 bila tidak terautentikasi.

**FR-092 (Should) Acknowledge Event**
- Deskripsi: `POST /api/v1/drowsiness/acknowledge?event_id=...` menandai event sudah diawasi.
- AC: 404 bila event tidak ditemukan atau bukan milik pengguna; response `{status, acknowledged, event_id}`.

### 3.10 Antarmuka Login & Administrasi (Fase 3)

**FR-093 (Must) Tombol Masuk / Daftar**
- Deskripsi: Tombol "Masuk" membuka modal login; tombol "Daftar" membuka modal registrasi. Form mengirim `POST /api/v1/auth/login` dan `POST /api/v1/auth/register` dengan `credentials: 'include'` serta header `x-csrf-token` bila cookie CSRF tersedia.
- AC: kredensial benar → cookie access/refresh/CSRF terisi, modal tertutup, toast "Login berhasil!", header menampilkan username; kredensial salah → pesan `message` dari kontrak error blueprint tampil di modal (bukan `detail` generik).

**FR-094 (Must) Pemulihan Sesi Otomatis**
- Deskripsi: Bila request non-auth mendapat 401, klien memanggil `POST /api/v1/auth/refresh` sekali (deduplikasi 2 detik) lalu mengulang request; bila gagal, status UI direset dan modal login dibuka hanya bila pengguna sebelumnya memang login.
- AC: tidak ada loop refresh; endpoint `/api/v1/auth/*` tidak memicu handler ini (mencegah 401 login salah memunculkan prompt sesi).

**FR-095 (Must) Halaman Manajemen Admin**
- Deskripsi: `GET /admin` menyajikan `admin.html` + `frontend/admin.js`; hanya akun `is_admin = true` yang melihat panel. Fitur: daftar pengguna, tambah pengguna, ubah `is_active`/`is_admin`, hapus pengguna.
- AC: pengguna non-admin mendapat pesan "tidak memiliki hak admin" tanpa panel; seluruh data pengguna dirender dengan `textContent` (tanpa `innerHTML` dari data pengguna); endpoint tetap divalidasi ulang oleh backend (`admin.py`).

### 3.11 Autentikasi & Monitoring Android (MVP)

**FR-100 (Must) Login Bearer Mobile**
- Deskripsi: `POST /api/v1/auth/mobile/login` menerima identifier/password dan mengembalikan `access_token`, `refresh_token`, `username`, `is_admin`. Token bertanda `type=access|refresh`, `client=hvm-mobile`.
- AC: 401 bila kredensial salah/akun nonaktif; 429 setelah 5 percobaan/15 menit/IP; token disimpan di `expo-secure-store`, bukan `localStorage`/cookie.

**FR-101 (Must) Refresh Token Mobile**
- Deskripsi: `POST /api/v1/auth/mobile/refresh` memverifikasi `client=hvm-mobile`, mencabut jti lama, dan menerbitkan pasangan baru (rotasi).
- AC: jti yang sudah dicabut → 401 reuse; klien melakukan refresh *single-flight* dan retry 401 tepat satu kali; tidak ada fallback cookie.

**FR-102 (Must) Logout Mobile**
- Deskripsi: `POST /api/v1/auth/mobile/logout` mencabut refresh token milik pengguna yang sedang terautentikasi Bearer lalu menghapus token lokal.
- AC: 401 tanpa Bearer; 403 bila refresh token milik pengguna lain; logout idempotent untuk token yang sudah dicabut.

**FR-103 (Must) Kamera & Engine Visi Android**
- Deskripsi: aplikasi meminta izin kamera depan, memproses frame di worklet VisionCamera dengan ML Kit, dan menghasilkan metrik turunan (status mata, head pose, flag wajah, waktu tangkap).
- AC: tidak ada gambar/video mentah yang dikirim/disimpan; `eye_aspect_ratio = null` karena ML Kit tidak memiliki 6 landmark mata; status mata memakai probabilitas minimum kedua mata + histeresis.

**FR-104 (Must) State Machine Kantuk Android**
- Deskripsi: PERCLOS jendela 30 detik dengan WARN pada ≥35% **dan** mata tertutup ≥1,5 detik; ALARM pada ≥50% **atau** mata tertutup ≥2,5 detik; cooldown 5 detik.
- AC: eskalasi WARN→ALARM tidak menunggu cooldown; state dapat direset; unit test `perClos.test.ts` (5 kasus) lulus.

**FR-105 (Must) Batch Metrik Mobile**
- Deskripsi: `POST /api/v1/mobile/monitoring/frames` menerima maksimal 500 frame per request; klien mengantre 25 frame.
- AC: 401 bila Bearer tidak sah; 404 bila sesi bukan milik pengguna; 400 bila sesi berakhir; 422 bila `frame_seq` duplikat dalam batch; respons memuat `accepted`, `skipped`, `next_frame_seq`.

**FR-106 (Should) Event Drowsiness dari Android**
- Deskripsi: klien memanggil `POST /api/v1/drowsiness/events`, `POST /api/v1/drowsiness/acknowledge`, dan `GET /api/v1/drowsiness/summary` dengan Bearer.
- AC: event aktif dideduplikasi (update bila `ended_at is None`); acknowledgment mengubah status event milik pengguna; latch alarm UI mengikuti event yang belum diakui.

**FR-107 (Should) Riwayat Android**
- Deskripsi: daftar sesi milik pengguna ditampilkan ringkas dengan filter periode.
- AC: filter hanya menyaring tampilan, tidak mengubah data yang dikirim/ekspor server; admin & PDF tidak tersedia di mobile MVP.

**FR-108 (Should) UI Android & Aksesibilitas**
- Deskripsi: tema dark glass dengan navigasi bottom tab, responsif 360–840 dp.
- AC: target sentuh ≥48 dp; teks dapat diskalakan; animasi menghormati `prefers-reduced-motion`; bahasa Indonesia.

**FR-109 (Should) Alarm Android**
- Deskripsi: level WARN/ALARM menampilkan overlay dan getar; pengguna dapat mengakui alarm.
- AC: acknowledge menandai event di server; alarm tidak muncul ulang saat cooldown; perilaku latch diuji lewat state hook.

---

## 4. Kebutuhan Antarmuka Eksternal

### 4.1 User Interface
- UI berbasis web, dark theme (hybrid dark glass), Tailwind CSS.
- Tab: Live Monitor, Dashboard & Analitik, Riwayat Sesi, Pengaturan, Blueprint Docs.
- Navigasi: sidebar desktop, rail/tablet, bottom-nav mobile (Fase 0: bottom-nav duplikat dihapus).
- Real-time gauge: EAR, threshold, yaw/pitch/roll, ekspresi (label Indonesia), skor atensi, kalibrasi progress.
- **Autentikasi:** tombol Masuk/Daftar → modal; pesan error dari `message` kontrak blueprint; refresh otomatis pada 401; menu Admin hanya untuk `is_admin`.
- **Halaman `/admin`:** tabel pengguna + form tambah + aksi aktivasi/peran/hapus.
- **Mode Pengemudi:** tombol toggle + badge "AKTIF", badge level NORMAL/WARN/ALARM (hijau/amber/merah), alarm audio.
- **Pengaturan:** EAR, yaw, timeout sesi + PERCLOS, durasi minimal tertutup, cooldown peringatan.
- Responsif (desktop-first); mobile web dengan `padding-bottom: calc(env(safe-area-inset-bottom) + 3.5rem)` pada `<main>`.
- Animasi menghormati `prefers-reduced-motion`; bahasa: Indonesia.
- **Android:** dark glass, bottom tab, rentang lebar 360–840 dp, target sentuh ≥48 dp, teks dapat diskalakan, overlay alarm + getar; tidak memakai WebView untuk engine visi.

### 4.2 Hardware Interface
- Webcam (sensor visual) ≥720p@30fps, jarak 50–70 cm, sejajar mata.
- CPU/GPU untuk WASM inferensi (web).
- Android: kamera depan perangkat minSdk 24; getar untuk alarm.

### 4.3 Software Interface
- Web: MediaPipe Tasks Vision (WASM + model), `getUserMedia`, WebSocket, Fetch, DOM.
- Android: Expo SDK 58 (dipin), React Native, Expo Router, VisionCamera + ML Kit face detector, `expo-secure-store`, worklets.
- Backend: FastAPI/SQLAlchemy/Alembic/PostgreSQL/SQLite.

### 4.4 Communication Interface
- REST HTTPS/HTTP JSON (`/api/v1/...`).
- Web: cookie `hvm_access_token`, `hvm_refresh_token`, `hvm_csrf_token` + CSRF header; WebSocket `ws(s)://host/ws/detection` (cookie-only).
- Android: header `Authorization: Bearer <access_token>`; endpoint `/api/v1/auth/mobile/{login,refresh,logout}`, `/api/v1/mobile/monitoring/frames`, dan endpoint drowsiness. CSRF tidak dipakai untuk Bearer.

---

## 5. Kebutuhan Non-Fungsional

### 5.1 Performa
- **NFR-P01:** Inferensi klien ≥ 30 fps pada perangkat referensi (laptop mid-range).
- **NFR-P02:** Latensi frame→ack (LAN) < 100 ms.
- **NFR-P03:** Persistensi server minimal 1 fps (fallback) hingga 30 fps (WS).
- **NFR-P04:** Muat model pertama < 5 s pada jaringan normal.
- **NFR-P05:** Flush buffer tiap 3 detik; bulk insert.
- **NFR-P06:** Query riwayat < 1 s untuk 1000 sesi.
- **NFR-P07:** ✅ Service worker `hvm-static-v4` dengan cleanup cache lama & handler fetch network-first (Fase 0).
- **NFR-P08:** Android mengantre maksimal 25 metrik per batch (batas server 500) agar tidak membuka WebSocket.
- **NFR-P09:** ✅ Build `assembleDebug` sukses untuk 4 ABI; APK debug terverifikasi (minSdk 24, targetSdk 36, izin `CAMERA`/`INTERNET`).

### 5.2 Keamanan & Privasi
- **NFR-S01:** JWT access 30 menit di HttpOnly; SameSite=Lax; Secure pada HTTPS.
- **NFR-S02:** Refresh token 1440 menit; rotasi + reuse detection.
- **NFR-S03:** CSRF: validasi Origin pada state-changing; header X-CSRF-Token wajib untuk cross-origin.
- **NFR-S04:** Rate limit login/register 5/15 menit/IP.
- **NFR-S05:** Trusted proxy default kosong; X-Forwarded-For hanya dipercaya dari proxy terdaftar.
- **NFR-S06:** Password di-hash bcrypt (cost default).
- **NFR-S07:** Security headers (CSP, HSTS, X-Frame-Options, nosniff, COOP/CORP, Referrer-Policy).
- **NFR-S08:** Privacy by Design: tidak menyimpan gambar/video mentah; hanya data turunan (NF-027).
- **NFR-S09:** Akses kamera hanya setelah persetujuan pengguna; indikator status kamera.
- **NFR-S10:** Token dicabut (revoked_tokens) + cleanup berkala.
- **NFR-S11:** Token mobile disimpan di `expo-secure-store`; tidak ada di `localStorage`, cookie, atau log.
- **NFR-S12:** Bearer invalid/expired ditolak 401 lebih awal, tanpa fallback ke cookie; CSRF dilewati hanya untuk Bearer.
- **NFR-S13:** Refresh mobile memakai rotasi jti + deteksi reuse; logout mencabut refresh token.

### 5.3 Usability & Aksesibilitas
- **NFR-U01:** UI intuitif; status kamera/sesi jelas.
- **NFR-U02:** Pesan error bermakna (kode error standar).
- **NFR-U03:** (Target) Lighthouse accessibility ≥ 80 (Could v1).
- **NFR-U04:** Dukungan keyboard navigation (Could v1).
- **NFR-U05:** ✅ `prefers-reduced-motion` — diimplementasikan pada animasi parallax & transisi (Fase 0/1).
- **NFR-U06:** ✅ Label Indonesia untuk status mata & ekspresi dengan fallback kunci API (`frontend/labels.id.js`, Fase 1).
- **NFR-U07:** UI Android memakai target sentuh ≥48 dp, teks dapat diskalakan, bottom tab, dan reduced motion.
- **NFR-U08:** Filter periode laporan web hanya mengubah tampilan; ekspor tetap seluruh data.

### 5.4 Reliability & Resilience
- **NFR-R01:** Reconnect otomatis; buffered data ≤500 frame; dedup DB.
- **NFR-R02:** Heartbeat 30/60 detik mendeteksi koneksi putus.
- **NFR-R03:** Tab throttling tidak menyebabkan crash.
- **NFR-R04:** Kamera hilang ditangani (retry 3× backoff).
- **NFR-R05:** Graceful degradation ke HTTP 1 fps.
- **NFR-R06:** Uptime target ≥ 99% single instance.
- **NFR-R07:** Klien Android melakukan retry 401 sekali dengan refresh *single-flight*; kegagalan refresh menghapus token lokal dan mengembalikan pengguna ke login.

### 5.5 Maintainability
- **NFR-M01:** Kode termodular (api/, frontend/vision/, tests/).
- **NFR-M02:** Lint (ruff, black) & type-check (tsc) di CI.
- **NFR-M03:** Test coverage ≥ 70% backend (target).
- **NFR-M04:** Migrasi DB via Alembic (upgrade/downgrade).
- **NFR-M05:** Modul visi Android murni TypeScript dapat diuji tanpa perangkat (`mobile/src/vision/__tests__`); ✅ 11 test lulus.

### 5.6 Portability
- **NFR-PO01:** Berjalan di Windows/Linux/macOS (Python + Node).
- **NFR-PO02:** Docker Compose (backend + PostgreSQL 15).
- **NFR-PO03:** SQLite untuk dev, PostgreSQL untuk prod.
- **NFR-PO04:** Android 7+ (API 24) hingga targetSdk 36; iOS direncanakan menyusul.
- **NFR-PO05:** Build Android dapat direproduksi lokal tanpa EAS/cloud; workaround Windows terdokumentasi di `mobile/README.md`.

### 5.7 Akurasi Sensor (CV Validation)
- **NFR-A01:** Eye state accuracy ≥ 90% (confusion matrix) pada klip 10 menit beranotasi.
- **NFR-A02:** MAE yaw ≤ 10°, MAE pitch ≤ 10°.
- **NFR-A03:** Kalibrasi per sesi (EAR & pitch) untuk adaptasi pengguna.
- **NFR-A04:** Histeresis 2 frame mengurangi flicker (web) dan histeresis probabilitas mata (Android).
- **NFR-A05:** Validasi akurasi Android (status mata vs ground truth) masih terbuka karena uji perangkat belum tersedia; `eye_aspect_ratio` tidak dipakai sebagai metrik akurasi di Android.

---

## 6. Kebutuhan Data

### 6.1 Entitas
- **User:** id, username (unik), email (unik), hashed_password, is_active, created_at.
- **Session:** id, title, description, start_time, end_time, owner_id (FK RESTRICT).
- **DetectionResult:** id, session_id (FK CASCADE), frame_seq, face_detected, eye_state, EAR, expression, expression_confidence, head_pose (JSON), head_pitch/yaw/roll, captured_at; unique (session_id, frame_seq); index (session_id, captured_at).
- **MonitoringLog:** id, session_id, timestamp, data (JSON).
- **SystemSetting:** id, setting_key (unik), setting_value, setting_type, description, updated_at.
- **RevokedToken:** id, token_jti (unik), revoked_at, expires_at.
- **DrowsinessEvent:** id, session_id (FK CASCADE), event_type (`NORMAL|WARN|ALARM`), level (`NORMAL|WARN|ALARM`), started_at, ended_at, duration_ms, ear, ear_min, yaw, pitch, acknowledged, created_at; index (session_id), (started_at). Migration: `7x8y9z0a1b2c`; merge: `m9n0o1p2q3r4`.

### 6.2 Retensi
- Data deteksi > RETENTION_DAYS (default 30) dihapus; VACUUM SQLite.
- Revoked token expired dibersihkan.

### 6.3 Privasi Data
- Tidak ada kolom gambar/video; landmark penuh tidak disimpan default.
- Batch Android menulis `DetectionResult` yang sama dengan web; `eye_aspect_ratio` bernilai `null` untuk frame ML Kit dan tetap tercatat sebagai metrik turunan, bukan citra.

---

## 7. Batasan (Constraints)
- C-01: Single user per sesi aktif.
- C-02: Tidak ada face recognition.
- C-03: Body pose out of scope v1 (*future work*).
- C-04: ✅ Admin user management **telah diimplementasi** (FR-080..083).
- C-05: Satu wajah per frame.
- C-06: Browser modern wajib (`getUserMedia`, WASM, WebSocket).
- C-07: ✅ Ekspor PDF **telah diimplementasi** (FR-052).
- C-08: ✅ Tombol "Masuk"/"Daftar" telah difungsionalkan penuh (FR-093/094); tidak ada token yang disimpan di localStorage.
- C-09: Alarm audio memerlukan user gesture (browser autoplay policy).
- C-10: Halaman admin bergantung pada `is_admin` dari status auth; otorisasi tetap diverifikasi backend.
- C-11: Mobile memakai Bearer, bukan cookie; WebSocket dan CSRF tetap khusus web.
- C-12: ML Kit tidak menyediakan EAR 6 landmark → `eye_aspect_ratio = null`.
- C-13: Build Android dipin pada Expo SDK 58 versi tertentu dan tidak memakai EAS/cloud.
- C-14: iOS, admin, dan ekspor PDF tidak termasuk MVP Android.
- C-15: Uji runtime Android tertunda sampai device/emulator tersedia; build sukses bukan jaminan fungsi runtime.

---

## 8. Kriteria Penerimaan & Verifikasi
- Semua FR Must terimplementasi & lulus test.
- ✅ **Test suite Python:** 39 passed pada Fase 3, kemudian diperluas menjadi **53 passed** sebelum kebijakan Application Control Windows memblokir C extension (`_pydantic_core`, `_collections_cy`). Saat ini `python -m pytest tests -q` gagal saat koleksi karena kebijakan mesin, bukan karena kegagalan test; ulangi bila kebijakan diubah.
- ✅ `ruff check api app tests --select E4,E7,E9,F` — all checks passed (eksekusi sebelumnya).
- ✅ `black --check api app tests` — 39 files unchanged (eksekusi sebelumnya).
- ✅ `npm run typecheck` (web) — lulus; `node --check frontend/app.js`, `frontend/admin.js` & `sw.js` — OK.
- ✅ Server lokal `http://127.0.0.1:8000` → 200 OK; `/admin` → 200 OK.
- ✅ **Android:** `npm test` 11/11 lulus; `npm run typecheck` lulus; `assembleDebug` 4 ABI `BUILD SUCCESSFUL`, `EXIT_CODE=0`; APK 315.261.789 byte dengan izin `CAMERA`/`INTERNET`.
- ⏳ **Android runtime:** login Bearer, izin kamera, deteksi, upload batch, alarm/ack, dan riwayat belum diuji pada device/emulator (`adb devices` kosong). Belum ada klaim release-ready.
- ⏳ Akurasi CV memenuhi NFR-A01/A02 (klip anotasi) — untuk sidang.
- ✅ Laporan summary konsisten dengan data tersimpan (test `test_sessions_detection_and_reporting`).
- ✅ Privacy: audit tidak ada gambar/video tersimpan.

---

## 9. Traceability (FR/NFR → Test)

| Req | Test / Bukti |
|---|---|
| FR-001..005, FR-005a | test_api_suite: test_auth_and_user; test_login_ui.py (status + is_admin) |
| FR-006 | test_session_timeout.py |
| FR-007 | test_api_suite: 409 MON_003 |
| FR-014..017 | tests/vision.test.ts (FR-017: 7 kelas + confidence) |
| FR-023..026 | Verifikasi browser: toggle Mode Pengemudi, badge level, alarm, field settings |
| FR-033 | test_websocket_integration.py, test_heartbeat.py |
| FR-034/035 | test_websocket_integration.py |
| FR-040 | test_migrations.py (unique seq) |
| FR-050/051 | test_api_suite: report_summary/export |
| FR-052, FR-072 | `GET /api/v1/report/export?format=pdf` — PDF + insiden kantuk |
| FR-060/061 | test_api_suite: test_settings_crud |
| FR-062..064 | Verifikasi browser: field kantuk & penerapan instan `KANTUK_CFG` |
| FR-090..092 | `api/routers/drowsiness.py` — endpoint events/summary/acknowledge |
| FR-093..095 | `tests/test_login_ui.py` — alur login, error 401, status admin, `/admin`, wiring frontend |
| FR-100..102 | `api/routers/auth_mobile.py`, middleware Bearer di `api/main.py`, `mobile/src/api/http.ts` |
| FR-103 | `mobile/src/vision/engine.ts`, `eyeState.ts`, `headPose.ts`, plugin VisionCamera |
| FR-104 | `mobile/src/vision/perClos.test.ts` (5 test), `useMonitoringSession.ts` |
| FR-105 | `api/routers/mobile_monitoring.py`, `mobile/src/api/monitoring.ts`, `mobile/src/hooks/useMonitoringSession.ts` |
| FR-106 | `mobile/src/api/drowsiness.ts` + endpoint `drowsiness` dengan kepemilikan pengguna |
| FR-107/108 | `mobile/app/(tabs)/history.tsx`, `mobile/src/theme.ts`, komponen UI & `useReducedMotion.ts` |
| FR-109 | `mobile/src/components/AlarmOverlay.tsx`, latch `alarmAktif` di `useMonitoringSession.ts` |
| NFR-P08/P09, NFR-S11..S13 | `mobile/README.md`, `mobile/build-all-abis.log`, `aapt2 dump badging` |
| NFR-P07 | `sw.js` cache `hvm-static-v4` |
| NFR-U05/06 | `prefers-reduced-motion`, `frontend/labels.id.js` |
| NFR-S (rate limit) | test_rate_limit.py, test_proxy_ip.py |
| NFR (error contract) | test_error_contract.py |
| NFR (frontend assets) | test_frontend_assets.py |
| NFR (migrations) | test_migrations.py |

---

## 10. Open Issues
- OI-01: ✅ **Resolved** — unifikasi skor atensi klien/server (FR-020).
- OI-02: ✅ **Resolved** — expression confidence diimplementasikan rule-based 7 kelas + confidence 0–1 (FR-017).
- OI-03: ✅ **Resolved** — ekspor PDF diimplementasikan beserta insiden kantuk (FR-052).
- OI-04: 🟡 **Sebagian** — aksesibilitas & responsif mobile; `prefers-reduced-motion` & safe-area sudah, lighthouse menyisakan.
- OI-05: ✅ **Resolved** — caching model MediaPipe via service worker `hvm-static-v4` (NFR-P07).
- OI-06: ⏳ **Open** — validasi akurasi dengan dataset anotasi (untuk sidang).
- OI-07: ✅ **Resolved** — tombol "Masuk"/"Daftar" difungsionalkan (FR-093), refresh otomatis (FR-094), halaman admin (FR-095).
- OI-08: ✅ **Resolved** — struktur cabang Alembic disatukan via merge revision `m9n0o1p2q3r4`; `alembic upgrade head` lulus.
- OI-09: ⏳ **Open** — uji runtime Android (login, kamera, deteksi, upload, alarm, riwayat) menunggu device/emulator.
- OI-10: ✅ **Resolved** — pin versi Expo dicatat; upgrade dipisah sebagai task rebuild.
- OI-11: ⏳ **Open** — iOS, admin & PDF di mobile masuk roadmap berikutnya.
- OI-12: ✅ **Resolved** — pytest regresi akhir **82 passed** tercatat di `docs/bukti/16_regresi_final.md`; kendala Application Control tidak lagi menghalang eksekusi regresi terakhir.

---

## Lampiran A — Glosarium
(Sama dengan PRD §16.)

## Lampiran B — Error Codes
- AUTH_001 (401), AUTH_003 (403 CSRF), VAL_001 (422), RATE_001 (429), MON_003 (409), BAD_REQUEST (400), NOT_FOUND (404), CONFLICT (409), SERVER_ERROR (500), WS_HEARTBEAT_TIMEOUT, INVALID_PAYLOAD, INVALID_EYE_STATE, STALE_FRAME, BATCH_TOO_LARGE, UNKNOWN_MESSAGE_TYPE, INVALID_JSON.

## Lampiran C — Changelog

| Versi | Tanggal | Perubahan |
|---|---|---|
| 1.0 | 24 Nov 2026 | Draft awal SRS (IEEE 830-1998). |
| 1.1 | 25 Nov 2026 | Fase 0–2: FR-023..026 (Mode Pengemudi & state machine kantuk), FR-052 (PDF + insiden kantuk), FR-062..064 (settings kantuk), FR-090..092 (endpoint drowsiness), entitas `DrowsinessEvent`, NFR-P07/NFR-U05/06, merge Alembic `m9n0o1p2q3r4`, 34 test lulus. Perbaikan inkonsistensi FR-017 & FR-072. |
| 1.2 | 25 Nov 2026 | Fungsionalisasi login: FR-005a (status + is_admin), FR-093..095 (modal login, refresh 401, halaman admin); `admin.html` + `frontend/admin.js`; rute `GET /admin`; kontrak TS `AuthStatus`; service worker `hvm-static-v4` + perbaikan cleanup cache; 39 test lulus. |
| 1.3 | 28 Nov 2026 | Android MVP: FR-100..109, CB-09..15, DEP-04..06, NFR-P08/P09, NFR-S11..S13, NFR-U07/U08, NFR-R07, NFR-M05, NFR-PO04/05, NFR-A05; versi Expo dipin; 11 test mobile + typecheck lulus; build 4 ABI terverifikasi; uji runtime perangkat dan iOS/PDF/admin mobile dicatat tertunda. |
| 1.4 | 1 Des 2026 | Mencatat jalur mekanis R6, paket deploy produksi, prebuild iOS, dan regresi akhir 82 passed (OI-12 ditutup). Status R6, iOS runtime, dan deploy produksi tetap `SIAP — MENUNGGU INPUT`. |

---

*Akhir dokumen.*
