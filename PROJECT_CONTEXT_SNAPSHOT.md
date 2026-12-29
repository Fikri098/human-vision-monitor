# PROJECT CONTEXT SNAPSHOT — HumanVisionMonitor

**Dibuat**: 30 November 2026
**Status pemulihan konteks**: `PASS`
**Tujuan dokumen**: acuan sesi berikutnya setelah master prompt skripsi ABSA BSI yang ditempelkan secara tidak sengaja diabaikan.
**Sifat pembuatan**: file baru. Tidak ada source code, database, konfigurasi, dependency, branch, commit, atau artefak lain yang diubah selama pemulihan.

**Sumber bukti yang dipakai**: `README.md`, `PRD.md` v1.3, `SRS.md` v1.3, `Project_Charter.docx`, `LAPORAN_KOREKSI_BLUEPRINT.md`, `PENGUJIAN_DAN_VALIDASI.md`, `docs/bukti/README.md`, `docs/ios_build.md`, `deploy/README.md`, `research/r6/README.md`, `package.json`, `requirements.txt`, `.env.example`, `docker-compose.yml`, `api/openapi.yaml`, `mobile/package.json`, `mobile/app.json`, serta `git status`/`git log` lokal.

---

## 1. Project Identity

| Aspek | Nilai |
|---|---|
| Nama proyek | HumanVisionMonitor |
| Direktori kerja aktif | `C:\fikri\BLUEPRINT HumanVisionMonitor` |
| Identifier paket | `com.blueprint.humanvisionmonitor` (Android dan iOS) |
| Versi aplikasi mobile | `0.1.0` |
| Jenis proyek | Tugas akhir berbasis produk TI (web + Android) |
| Tujuan utama | Platform monitoring perilaku manusia berbasis sensor visual real-time dengan prinsip *Privacy by Design*: citra diproses di sisi klien, hanya metrik turunan yang dikirim ke backend. |
| Target pengguna | Pengguna browser modern (dashboard web) dan pengguna perangkat Android (MVP), untuk pemantauan fokus, status mata, head pose, ekspresi, dan kantuk/Mode Pengemudi. |
| Ruang lingkup aktif | Web penuh + Android MVP selesai dan terverifikasi; iOS, admin/PDF mobile, uji runtime perangkat, validasi akurasi R6, dan deploy produksi masih terbuka. |

---

## 2. Project Objectives, Scope, dan Constraints

**Objectives**
- Mendeteksi EAR dan status mata (`open`, `closed`, `squint`) dengan kalibrasi baseline adaptif per sesi.
- Mengestimasi head pose (`yaw`, `pitch`, `roll`) dan mengklasifikasikan ekspresi berbasis geometri landmark.
- Menghitung skor atensi dan menjalankan state machine PERCLOS untuk peringatan kantuk.
- Menyediakan autentikasi aman, penyimpanan metrik, pelaporan PDF, dan streaming real-time.
- Memenuhi kebutuhan validasi akademik melalui protokol R6 terhadap ground truth beranotasi.

**Constraints**
- Tidak ada gambar/video mentah yang dikirim atau disimpan; hanya metrik turunan (SRS NF-027).
- Tidak ada klaim akurasi, kappa, PASS, deploy produksi, atau runtime iOS tanpa bukti nyata.
- Android memakai ML Kit yang tidak menyediakan 6 landmark mata, sehingga `eye_aspect_ratio = null`.
- Build lokal tanpa EAS; versi Expo dipin demi reproducibility.
- Windows memerlukan workaround path panjang dan AAPT2.
- Single-instance dianggap cukup untuk tugas akhir; Redis bersifat opsional.
- Kredensial produksi dan klip mentah tidak disimpan di repositori.

---

## 3. Technical Architecture

### Lapisan klien
- **Web:** TypeScript, MediaPipe Tasks Vision (WASM + `face_landmarker.task`), Tailwind CSS CDN, modul di `frontend/vision/` (`ear.ts`, `headpose.ts`, `expression.ts`, `pipeline.ts`, `faceLandmarker.ts`, `types.ts`).
- **Android:** Expo SDK 58 + React Native 0.88.1 + React 19.3 + TypeScript; Expo Router; `react-native-vision-camera` dan `react-native-vision-camera-face-detector` (ML Kit) dengan worklet; `expo-secure-store`; UI dark glass, bottom tab, target sentuh ≥48 dp, reduced motion.

### Lapisan server
- Python 3.10+, FastAPI 0.141.1, Uvicorn, Pydantic 2, SQLAlchemy 2.1, Alembic 1.20, PyJWT, bcrypt, Redis opsional, reportlab, pytest/httpx.
- SQLite untuk pengembangan (`sqlite:///./hvm.db`), PostgreSQL 15 untuk Docker Compose.
- Router Utama: `auth`, `auth_mobile`, `auth_register`, `auth_profile`, `auth_session`, `sessions`, `detections`, `drowsiness`, `reports`, `settings`, `admin`, `mobile_monitoring`.
- Kontrak: `api/openapi.yaml` (OpenAPI 3.0.3, `HumanVisionMonitor API`, `v1.0.0`).

### Komunikasi dan autentikasi
- Web: JWT pada cookie `HttpOnly; SameSite=Lax`, refresh token dengan rotasi dan deteksi reuse, validasi Origin untuk CSRF.
- Mobile: Bearer `client=hvm-mobile` pada header `Authorization`, tanpa fallback cookie; refresh `single-flight`; token di `expo-secure-store`.
- Real-time: WebSocket `/ws/detection` dengan heartbeat 30 detik, deteksi gap sequence, dan buffered reconnect; fallback HTTP 1 fps.
- Batch Android: `POST /api/v1/mobile/monitoring/frames`, antrean 25 frame per batch (batas server 500).

### Aturan deteksi kantuk
- PERCLOS jendela 30 detik; WARN bila ≥35% **dan** mata tertutup ≥1,5 detik; ALARM bila ≥50% **atau** tertutup ≥2,5 detik; cooldown 5 detik; eskalasi WARN→ALARM langsung.

### Deployment dan konfigurasi
- `docker-compose.yml`: Redis, PostgreSQL 15, backend FastAPI; `Dockerfile`; template Nginx dan backup di `deploy/`.
- `.env.example`: `APP_ENV`, `SECRET_KEY`, `ALGORITHM=HS256`, `ACCESS_TOKEN_EXPIRE_MINUTES=30`, `REFRESH_TOKEN_EXPIRE_MINUTES=1440`, `COOKIE_SECURE`, `TRUSTED_PROXIES` kosong default, `ALERT_WEBHOOK_URL`, `RETENTION_DAYS=30`, `RATE_LIMIT_BACKEND=auto`.
- CI: `.github/workflows/ci.yml`; iOS: `.github/workflows/ios-build.yml` (`workflow_dispatch`, belum dijalankan).

---

## 4. Directory Structure (ringkas)

```text
C:\fikri\BLUEPRINT HumanVisionMonitor\
├── alembic/versions/        # migrasi skema (termasuk merge head drowsiness)
├── api/                     # FastAPI: main.py, core.py, routers/, openapi.yaml
├── app/db/                  # database.py, models.py
├── frontend/                # dashboard, vendor MediaPipe, vision/ TypeScript
├── mobile/                  # Expo Android/iOS: src/, plugins/, tools/, app.json
├── bridge/                  # base/, overlays/
├── deploy/                  # Compose produksi, Nginx, backup, rollback
├── docs/                    # ios_build.md, docs/bukti/ (16 artefak bukti)
├── research/r6/             # research_brief, codebook, guideline, templates
├── scripts/                 # retention.py, docx_stdlib.py, evaluator R6, smoke tests
├── tests/                   # pytest API/migrasi/WS/heartbeat, vision.test.ts
├── PRD.md, SRS.md, Project_Charter.docx, SAD, SRS.docx, Testing_Strategy.docx
├── PENGUJIAN_DAN_VALIDASI.md, DEPLOYMENT_PRODUCTION.md, README.md
├── docker-compose.yml, Dockerfile, requirements.txt, package.json, .env.example
└── PROJECT_CONTEXT_SNAPSHOT.md   # dokumen ini
```

---

## 5. Implemented Features

**Web**
- Dashboard dengan pipeline MediaPipe nyata, kalibrasi EAR per sesi, status kamera, WebSocket, reconnect buffer, dan fallback HTTP.
- Login/daftar fungsional, refresh otomatis pada 401, halaman `/admin`, ekspor PDF, pengaturan ambang kantuk, daftar sesi, health check.
- Laporan PDF memuat metrik, distribusi status mata/ekspresi, dan insiden ketertutupan mata.
- Label bahasa Indonesia, Mode Pengemudi, state machine kantuk, service worker `hvm-static-v4`.

**Backend**
- Autentikasi web dan mobile terpisah, manajemen pengguna admin, rate limiting (memory/Redis), TRUSTED_PROXIES, retensi data dan cleanup token.
- Endpoint deteksi, sesi, laporan, pengaturan, drowsiness, admin audit log, dan health.
- Migrasi Alembic dengan merge revision untuk cabang drowsiness.

**Android MVP**
- Login/refresh/logout Bearer, engine ML Kit/VisionCamera di worklet, PERCLOS WARN/ALARM, alarm getar + overlay acknowledgment, batch metrik, riwayat ringkas, UI responsif 360–840 dp.

**Dokumentasi dan pengujian**
- 10 dokumen blueprint sudah melewati putaran koreksi 2; 55 pemeriksaan string lolos; 10/10 DOCX valid.
- `docs/bukti/README.md` memuat 16 artefak bukti eksekusi nyata 30 November 2026.

---

## 6. Current Progress (Last Valid State)

| Item | Status |
|---|---|
| Git | `## main...origin/main`; HEAD = `origin/main` = `17a051dc4397653918bfe6379459223c59758ce6`; working tree bersih |
| Commit terakhir | `Ganti label status menjadi SIAP — MENUNGGU INPUT` |
| Regresi akhir | pytest **82 passed**; web **46 pass**; mobile **11 pass**; typecheck web/mobile dan lint exit 0 |
| Angka lama | **76 passed** hanya smoke awal, bukan angka terkini |
| Integrasi | Compose smoke PASS; backup/restore 9 tabel identik; webhook 5xx PASS; HTTPS lokal self-signed PASS dengan 3 cookie `Secure` |
| UI/aksesibilitas | Lighthouse aksesibilitas **100/100** |
| Android build | `assembleDebug` sukses untuk `arm64-v8a`, `armeabi-v7a`, `x86`, `x86_64` |
| Android runtime | Bukti tertulis lama (login 200, 65 frame, batch 200); tidak ada log emulator baru pada sesi terakhir |
| iOS | Prebuild exit 0, `Info.plist` memuat izin kamera; build/install/runtime belum |
| Deploy | Paket deploy-ready tervalidasi (`docker compose config` exit 0, backend loopback, DB/Redis tidak terekspos); deploy sungguhan belum |
| R6 | Protokol, codebook, template, dan evaluator siap; metrik produk belum ada |
| Label status resmi | `SIAP — MENUNGGU INPUT` untuk R6, iOS runtime, dan deploy produksi |

---

## 7. Previous Decisions Preserved

- Status `SIAP — MENUNGGU INPUT` dipakai secara konsisten; teks historis `BLOCKED`/`NOT RUN` pada baseline git sengaja dipertahankan sebagai catatan lama.
- Tidak boleh mengklaim PASS, angka akurasi/kappa, deploy produksi, atau runtime iOS tanpa bukti aktual.
- *Privacy by Design*: tidak menyimpan/mengirim gambar/video mentah; tidak ada path absolut atau piksel klip di repo.
- Autentikasi web memakai cookie HttpOnly + SameSite + CSRF Origin; mobile memakai Bearer tanpa cookie fallback.
- `eye_aspect_ratio = null` di Android; status mata dari probabilitas ML Kit + histeresis.
- Ambang PERCLOS dan state machine kantuk mengikuti nilai yang sudah ditetapkan di SRS/PRD.
- Versi Expo dipin (`expo@58.0.26`, `expo-router@58.0.32`); upgrade dipisah sebagai tugas rebuild tersendiri.
- Build Android lokal dengan ninja 1.12.1 vendored dan override AAPT2 SDK untuk Windows.
- `TRUSTED_PROXIES` kosong secara default; Redis hanya bila diperlukan multi-instance.
- R6: ambang kappa/ICC tidak dikarang; `r6_dry_run.py` memakai data sintetis dan ditandai bukan bukti akademik.
- Paket deploy memakai template tanpa kredensial nyata; gate produksi baru boleh terpenuhi setelah host, DNS, CA, dan webhook tersedia.
- Sinkronisasi `.md` ↔ `.docx` sudah dilakukan; satu keputusan editorial tentang `Software_Requirement_Specification.docx` masih terbuka.

---

## 8. Known Issues

1. **R6 adalah gap akademik terbesar.** Klip 10 menit beranotasi, consent/etika, dua annotator, dan ambang kappa/ICC resmi belum ada.
2. **Bukti runtime Android lemah secara dokumenter.** Hanya catatan tertulis, bukan log tereksekusi baru.
3. **Drift dokumen perencanaan.** Changelog PRD/SRS berhenti di v1.3 (28 November), belum mencatat pekerjaan 30 November (R6, deploy, iOS prebuild, regresi 82 passed).
4. **OI-12 di SRS tampak usang.** Pytest kini terbukti 82 passed via WSL, tetapi catatan kendala Application Control masih terbuka.
5. **Duplikat SRS belum diputuskan.** `Software_Requirement_Specification.docx` lebih pendek dan tampak sebagai versi ringkas.
6. **Tiga item roadmap “menyusul” belum punya prioritas/kriteria selesai:** uji runtime perangkat, iOS, admin & PDF di mobile.
7. **Deploy produksi dan iOS runtime menunggu input eksternal:** host/DNS/CA/webhook serta macOS/Xcode/perangkat.

---

## 9. Pending Tasks

**P0 — sebelum sidang**
- Selesaikan R6: sediakan klip 10 menit + consent + dua annotator + ambang kappa/ICC; jalankan `r6_prepare`, anotasi, `evaluate_r6_agreement.py`, dan `evaluate_r6.py`.
- Ulangi uji runtime Android dengan log tersimpan, atau beri label eksplisit sebagai bukti historis.

**P1 — kerapian perencanaan**
- Tambahkan catatan/changelog v1.4 di PRD dan SRS untuk pekerjaan 30 November.
- Tutup atau klarifikasi OI-12.
- Putuskan status `Software_Requirement_Specification.docx`.
- Ubah tiga item “menyusul” menjadi milestone dengan kriteria selesai terukur.

**P2 — setelah cakupan skripsi dikunci**
- Deploy produksi sungguhan sesuai 7 gate di `deploy/README.md`.
- Build dan uji runtime iOS di macOS/Xcode.
- Admin dan ekspor PDF di mobile.

---

## 10. Next Recommended Action

Setelah snapshot ini disetujui, lanjutkan dengan **P0**: tuntaskan input R6 dan perbarui bukti runtime Android. Jangan kembali ke workflow penyusunan skripsi ABSA BSI.

---

## 11. Explicit Instructions That Must Be Preserved

- Master prompt skripsi ABSA BSI yang ditempelkan secara tidak sengaja **bukan** instruksi proyek ini dan harus diabaikan.
- Proyek aktif **bukan** proyek penelitian BSI Mobile; jangan mencampurkan file, dataset, codebook, metodologi, atau dokumentasi BSI ke dalam HumanVisionMonitor.
- Dua file audit yang dibuat selama kesalahan tersebut berada di direktori proyek BSI (`docs/pedoman_penulisan_audit.md`, `docs/research_source_audit.md`) dan sengaja **tidak dihapus**; keduanya bukan bagian dari state HVM.
- Jangan menghapus riwayat percakapan, file, artefak, branch, atau keputusan proyek yang sudah dibuat.
- Perubahan kode, perbaikan, dan `git commit` lokal diperbolehkan atas izin pengguna (diberikan 29 Desember 2026); `git push`, `git reset` destruktif, migrasi produksi, dan penghapusan riwayat/artefak tetap memerlukan konfirmasi eksplisit.
- Jangan mengarang angka hasil, kappa, akurasi, atau status PASS.
- Pertahankan label status `SIAP — MENUNGGU INPUT` sampai bukti nyata tersedia.
- Jika ada konflik konteks di sesi berikutnya, laporkan dan minta klarifikasi sebelum bertindak.
