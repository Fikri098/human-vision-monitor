# HumanVisionMonitor

Platform Monitoring Perilaku Manusia Berbasis Sensor Visual Real-Time — **Web & Android**.

Sistem ini dirancang untuk memantau perilaku pengguna melalui kamera secara real-time tanpa menyimpan gambar atau rekaman video mentah (*Privacy by Design* / SRS NF-027). Seluruh pemrosesan wajah dilakukan di sisi klien: browser memakai Google MediaPipe, sedangkan aplikasi Android memakai ML Kit lewat VisionCamera. Hanya **metrik turunan** (status mata, head pose, ekspresi, skor atensi, event kantuk) yang dikirim ke backend melalui REST/WebSocket atau batch REST mobile.

---

## Fitur Utama

### Web (browser)
- **Eye State Detection & EAR (Eye Aspect Ratio)**: Deteksi mata terbuka, tertutup (kantuk), dan menyipit (*squint*) dengan kalibrasi baseline adaptif per sesi.
- **Head Pose Estimation**: Estimasi sudut *yaw* (menoleh kiri/kanan), *pitch* (mendongak/menunduk), dan *roll* (miring) untuk evaluasi fokus pengguna.
- **Expression Classifier**: Klasifikasi ekspresi wajah (*neutral, smile, surprised, angry*) berbasis geometri landmark dan ambang batas adaptif.
- **Attention & Focus Score**: Skor atensi otomatis berbasis rasio frame dengan orientasi kepala netral dan mata terbuka.
- **Real-Time WebSocket Streaming**: Komunikasi duplex berlatensi rendah dengan *heartbeat* 30 detik, deteksi *gap sequence*, dan pemulihan data buffer (*buffered reconnect*).
- **Keamanan Tingkat Tinggi**: Autentikasi JWT dalam `HttpOnly; SameSite=Lax` cookie, rotasi refresh token dengan deteksi *reuse*, dan perlindungan validasi Origin CSRF.
- **Database Lifecycle & Retention**: Migrasi skema database terkelola via Alembic, batasan unik per frame, dan kebijakan retensi pembersihan otomatis data lama.

### Android (MVP)
- **Deteksi kantuk on-device**: ML Kit + VisionCamera memproses frame di worklet; status mata dari probabilitas buka mata dengan histeresis. Karena ML Kit tidak menyediakan 6 landmark mata, `eye_aspect_ratio` dikirim `null`.
- **State machine kantuk**: PERCLOS jendela 30 detik → WARN pada ≥35% **dan** mata tertutup ≥1,5 detik; ALARM pada ≥50% **atau** tertutup ≥2,5 detik; cooldown 5 detik; eskalasi WARN→ALARM langsung.
- **Autentikasi Bearer khusus mobile**: `/api/v1/auth/mobile/login|refresh|logout`, token `type=access|refresh` + `client=hvm-mobile`, disimpan di `expo-secure-store`. Token invalid menghasilkan 401 tanpa fallback cookie; CSRF dilewati untuk Bearer.
- **Sinkronisasi ringan**: antrean 25 frame per batch ke `POST /api/v1/mobile/monitoring/frames` (batas server 500 frame), retry 401 sekali dengan refresh *single-flight*.
- **UI dark glass**: bottom tab, responsif 360–840 dp, target sentuh ≥48 dp, teks dapat diskalakan, menghormati *reduced motion*, alarm getar + overlay acknowledgment.
- **Privasi**: tidak ada gambar/video mentah yang dikirim atau disimpan; hanya metrik turunan yang masuk database yang sama dengan web.

---

## Struktur Repositori

```text
├── alembic/                # Skrip migrasi skema database (Alembic)
├── api/
│   ├── main.py             # Aplikasi FastAPI, router, WebSocket manager & middleware
│   ├── core.py             # Konfigurasi, JWT (web + mobile), rate limit, auth helpers
│   ├── routers/            # auth, auth_mobile, sessions, mobile_monitoring, detections, dll.
│   ├── client.py           # Python API Client untuk HumanVisionMonitor
│   └── openapi.yaml        # Spesifikasi OpenAPI 3.0 resmi
├── app/
│   └── db/
│       ├── database.py     # Koneksi SQLAlchemy engine & session factory
│       └── models.py       # Definisi model tabel User, Session, DetectionResult, SystemSetting
├── frontend/
│   ├── vision/             # Algoritma MediaPipe (ear.ts, headpose.ts, expression.ts, pipeline.ts)
│   ├── vendor/mediapipe/   # Binary wasm dan model face_landmarker.task
│   ├── api.ts              # TypeScript API Client dengan proteksi CSRF otomatis
│   └── types.ts            # Tipe data TypeScript sesuai kontrak OpenAPI
├── mobile/                 # Aplikasi Android (Expo SDK 58 + React Native)
│   ├── src/vision/         # Engine visi murni + test (eyeState, perClos, engine)
│   ├── src/api/            # Klien Bearer, refresh single-flight, endpoint mobile
│   ├── src/hooks/          # useMonitoringSession (batch, event, latch alarm)
│   ├── plugins/            # Workaround Windows: ninja long-path & AAPT2 SDK
│   ├── tools/ninja.exe     # Ninja 1.12.1 vendored (long-path aware)
│   └── README.md           # Prosedur build lokal & status verifikasi
├── scripts/
│   ├── retention.py        # Pembersihan rekaman lama & VACUUM SQLite
│   ├── docx_stdlib.py      # Konversi/append DOCX tanpa python-docx
│   ├── vendor-mediapipe.js # Skrip download aset vendor MediaPipe
│   └── manual_tests/       # Skrip pengujian manual ad-hoc
├── tests/
│   ├── test_api_suite.py   # Unit & integration test suite FastAPI (in-memory SQLite)
│   ├── test_migrations.py  # Verifikasi upgrade/downgrade Alembic & batasan unik
│   ├── test_session_timeout.py # Pengujian otomatis batas waktu sesi
│   └── vision.test.ts      # Pengujian algoritma computer vision (EAR, pose, ekspresi)
├── docker-compose.yml      # Orkestrasi Docker (FastAPI backend + PostgreSQL 15)
├── Dockerfile              # Container image untuk backend
├── requirements.txt        # Dependensi Python
└── package.json            # Skrip Node.js / TypeScript test runner
```

---

## Panduan Memulai Cepat

### 1. Prasyarat
- Python 3.10+
- Node.js 18+ & npm (Node 24+ disarankan untuk modul Android)
- Opsional Android: JDK/Android Studio + perangkat/emulator dengan kamera depan

### 2. Setup Backend Python
```bash
# Buat virtual environment (opsional namun disarankan)
python -m venv .venv
source .venv/bin/activate  # Linux/Mac
# .venv\Scripts\activate   # Windows

# Instal dependensi
pip install -r requirements.txt

# Siapkan environment variables
cp .env.example .env

# Jalankan migrasi database
alembic upgrade head

# Jalankan server pengembangan
uvicorn api.main:app --host 127.0.0.1 --port 8000 --reload
```
Buka dokumentasi interaktif Swagger UI di: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

> Untuk deployment HTTPS, set `COOKIE_SECURE=true` agar cookie JWT membawa atribut `Secure`.
> Secara default nilai ini `false` hanya untuk pengembangan lokal di `http://localhost`.

### Struktur modul backend
- `api/main.py` — perakitan app, middleware, exception handler, dan re-export kompatibilitas.
- `api/core.py` — konfigurasi serta helper auth/session/proxy.
- `api/rate_limit.py` — backend rate limiter (`memory` atau Redis sorted set yang atomik).
- `api/schemas.py` — model Pydantic bersama.
- `api/routers/` — endpoint HTTP per domain (auth, sessions, detections, settings, reports).
- `api/realtime.py` — WebSocket, heartbeat, dan buffer deteksi.
- `api/maintenance.py` — retensi data dan cleanup token dicabut (interval default 24 jam, diatur lewat `RETENTION_DAYS` / `CLEANUP_INTERVAL_SECONDS`).

Untuk deployment multi-instance, set `RATE_LIMIT_BACKEND=redis` dan `REDIS_URL`.
Tanpa `REDIS_URL`, mode `auto` memakai limiter in-memory per proses.

`TRUSTED_PROXIES` **kosong secara default**. Hanya isi dengan IP/CIDR reverse
proxy yang Anda kendalikan bila aplikasi berada di belakang proxy; kalau tidak,
klien dapat memalsukan `X-Forwarded-For` untuk memilih sendiri kunci rate-limit.

### 3. Frontend Dashboard & Vision Engine

Dashboard di `/` memakai pipeline MediaPipe nyata (bukan simulasi). Modul
TypeScript harus dikompilasi sekali sebelum menjalankan server lokal:

```bash
npm install                 # sekali saat setup
npm run vendor:mediapipe    # hanya bila frontend/vendor belum ada
npm run build:frontend      # menghasilkan frontend/dist (ESM untuk browser)
```

Server FastAPI menyajikan `index.html` di `/`, modul hasil build di
`/frontend/dist`, dan WASM/model MediaPipe di `/vendor`. Docker Compose
melakukan build frontend otomatis di stage Node, jadi langkah di atas tidak
diperlukan di dalam container.

Alur deteksi: `Pipeline` menghasilkan `HasilDeteksi` per frame → UI diperbarui
→ frame dikirim lewat WebSocket `/ws/detection` (fallback HTTP POST 1 fps bila
WS belum tersedia). Kalibrasi baseline EAR otomatis diulang tiap sesi.

### 4. Aplikasi Android (MVP)

Modul `mobile/` memakai **Expo SDK 58 + React Native + TypeScript** dengan
`react-native-vision-camera` dan `react-native-vision-camera-face-detector`
(ML Kit). Versi sengaja dipin pada `expo@58.0.26` dan `expo-router@58.0.32`
karena konfigurasi native sudah terverifikasi pada versi tersebut;
`npx expo install --check` hanya rekomendasi (`~58.1.0` / `~58.0.33`) dan
bukan keharusan. Upgrade sebaiknya dilakukan bersama prebuild + rebuild ulang.

```bash
cd mobile
npm install
cp .env.example .env        # EXPO_PUBLIC_API_URL, mis. http://10.0.2.2:8000
npm test                    # 11 unit test logika visi
npm run typecheck
npx expo run:android        # development build lokal; Expo Go tidak didukung
```

Untuk perangkat fisik, gunakan IP LAN host yang dapat dijangkau perangkat;
`127.0.0.1` di perangkat bukan komputer host. Cleartext hanya untuk development,
produksi wajib HTTPS. Build tidak memakai EAS/cloud service.

**Status verifikasi saat ini:** unit test Android **11/11 lulus**,
`npm run typecheck` lulus, dan `assembleDebug` sukses untuk **4 ABI**
(`arm64-v8a`, `armeabi-v7a`, `x86`, `x86_64`) dengan izin `CAMERA` + `INTERNET`.
APK debug terverifikasi: `com.blueprint.humanvisionmonitor`, versionName 0.1.0,
minSdk 24, targetSdk 36. Uji runtime emulator sudah PASS (login Bearer, 65 frame
terkirim, upload batch 200); rincian ada di `PENGUJIAN_DAN_VALIDASI.md`.

Pada Windows dengan workspace ber-path panjang/Application Control, plugin
`mobile/plugins/withLongPathNinja.js` dan `withSdkAapt2.js` menyuntik ninja
1.12.1 vendored serta mengarahkan AGP ke `aapt2.exe` Android SDK. Detail ada di
`mobile/README.md`. Admin dan ekspor PDF tersedia di web; iOS menyusul —
konfigurasi dan prebuild sudah siap, build/runtime menunggu macOS/Xcode
(`docs/ios_build.md`).

### 5. Pengujian Otomatis

Jalankan seluruh rangkaian tes:
```bash
# 1. Tes algoritma Computer Vision (TypeScript / Node.js test runner)
npm test

# 2. Type-check TypeScript (web)
npm run typecheck

# 3. Tes Backend Python (API Suite, Migrasi, Session Timeout, WS, Heartbeat)
npm run test:py

# 4. Tes pytest + coverage (sama seperti CI)
npm run test:pytest

# 5. Tes & type-check modul Android
cd mobile && npm test && npm run typecheck
```

Untuk menjalankan lint/format/coverage seperti CI:
```bash
pip install -r requirements-dev.txt
ruff check api app --select E4,E7,E9,F
black --check api app tests
pytest tests -q
```

### Manajemen Pengguna Admin
Promosikan user menjadi admin:
```bash
python scripts/make_admin.py <username>
```

Setelah itu, buka `http://127.0.0.1:8000/admin` dan masuk dengan akun tersebut. Menu **Admin** di dashboard hanya muncul bila `/api/v1/auth/status` mengembalikan `is_admin: true`. Halaman admin dapat melihat/menambah/mengubah/menghapus pengguna; seluruh aksi tetap diverifikasi oleh endpoint `/api/v1/admin/users`.

### Masuk / Daftar di Dashboard
Tombol **Masuk** dan **Daftar** pada bagian kanan atas sudah terhubung ke API. Cookie auth disimpan HttpOnly oleh server; klien tidak menyimpan token di `localStorage`. Bila access token kedaluwarsa, klien mencoba `POST /api/v1/auth/refresh` sekali sebelum meminta login ulang. Pesan galat ditampilkan dari field `message` kontrak error API.

### Validasi Akurasi Sensor (CV) — R6

**Status: SIAP — MENUNGGU INPUT.** Protokol, codebook, template CSV, dan script evaluasi sudah siap; metrik akhir menunggu klip 10 menit beranotasi yang belum tersedia. Label ini berarti mekanisme siap, **bukan PASS**: tidak ada angka akurasi/kappa produk yang dipublikasikan sebelum data ada.

Aset tersedia di `research/r6/` (`research_brief.md`, `annotation_guideline.md`, `codebook.csv`, `templates/`) dan `scripts/` (`r6_common.py`, `evaluate_r6_agreement.py`, `evaluate_r6.py`).

Prosedur (Testing_Strategy 3.5):
1. Rekam klip 10 menit dengan pencahayaan ≥200 lux, jarak 50–70 cm, satu wajah, dengan consent/etika tercatat.
2. Pilot 30–50 frame oleh 2 annotator independen → hitung kesepakatan → revisi guideline → kalibrasi ulang sebelum produksi.
3. Anotasi ground truth: `eye_state` (open/closed/squint), yaw, pitch per frame (sampel 5 fps). Dua annotator per item, label independen immutable; adjudikasi dicatat terpisah.
4. Jalankan pipeline, ekspor prediksi dengan `item_id` identik, lalu bandingkan:
   - Eye state accuracy ≥ 90% (confusion matrix).
   - MAE yaw ≤ 10°, MAE pitch ≤ 10°.
5. Dokumentasikan hasil pada bab pengujian skripsi.

Konvensi sudut mengikuti `frontend/vision/headpose.ts`: yaw positif = menoleh ke kanan gambar; pitch positif = mendongak. Keduanya dalam derajat.

```bash
# Kesepakatan annotator (tanpa ambang → QC_REQUIRED; ambang harus dari protokol resmi)
python scripts/evaluate_r6_agreement.py research/r6/labels_independent.csv \
  --output research/r6/agreement_report.json

# Akurasi detektor
python scripts/evaluate_r6.py research/r6/ground_truth.csv \
  research/r6/predictions.csv --output research/r6/accuracy_report.json
```

Kedua script memakai Python standard library. `evaluate_r6.py`: exit `0` PASS, `1` ambang gagal, `2` data tidak valid. Kode `not_detected` hanya untuk prediksi; `unknown` hanya untuk frame tanpa wajah. Klip mentah tidak disimpan di repo. Detail lengkap: `research/r6/README.md`.

Jalur persiapan tersedia: `python scripts/r6_prepare.py --clip-id clip01 --output ./r6_work/clip01` membuat manifest 5 fps dan kerangka CSV tanpa label; `python scripts/r6_dry_run.py` menguji evaluator dengan data sintetis yang ditandai bukan bukti akademik. Template consent dan keputusan ambang ada di `research/r6/templates/` dan sengaja kosong.

---

## Deployment Menggunakan Docker Compose

Sistem menyediakan konfigurasi multi-kontainer dengan PostgreSQL 15. Untuk
deploy produksi (belum dijalankan), paket siap ada di `deploy/README.md` —
override Compose, template env, Nginx, backup, dan rollback:

```bash
# Build dan jalankan seluruh layanan
docker compose up -d --build

# Periksa status kontainer
docker compose ps

# Log backend
docker compose logs -f backend
```

Layanan yang aktif:
- **FastAPI Backend & WebSocket**: [http://localhost:8000](http://localhost:8000)
- **PostgreSQL Database**: `localhost:5432`
- **Health Check Endpoint**: [http://localhost:8000/health](http://localhost:8000/health)
