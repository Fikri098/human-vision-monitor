# Product Requirements Document (PRD)

**Produk:** HumanVisionMonitor — Platform Monitoring Perilaku Manusia Berbasis Sensor Visual Real-Time (Web & Android)
**Versi:** 1.3
**Tanggal:** 28 November 2026
**Penulis:** Rahmad Vicry (ZF230705227) — Program Studi Teknologi Informasi, UIN Ar-Raniry
**Status:** Draft untuk tugas akhir (skripsi) — Web terverifikasi sebelum pembatasan C extension Windows; Android MVP build terverifikasi, uji runtime perangkat tertunda
**Referensi:** Project_Charter, PBS, SRS, SAD, Database_Design, API_Specification, UI_UX_Design, Testing_Strategy

---

## 1. Ringkasan Eksekutif

HumanVisionMonitor (HVM) memanfaatkan kamera pengguna sebagai **sensor visual real-time** untuk memantau perilaku manusia (fokus/atensi, kondisi mata, orientasi kepala, ekspresi wajah, kantuk) selama sesi monitoring. Seluruh pemrosesan Computer Vision dilakukan **di sisi klien**: browser memakai Google MediaPipe, aplikasi Android memakai ML Kit melalui VisionCamera. Tidak ada gambar/video mentah yang dikirim atau disimpan — hanya data turunan (metrik). Web mengirim deteksi lewat WebSocket (fallback HTTP), sedangkan Android mengirim batch metrik lewat REST Bearer. Backend FastAPI menyimpan, menganalisis, dan menyajikan hasilnya pada dashboard.

Android hadir sebagai **MVP monitoring + drowsiness** dengan autentikasi Bearer terpisah dari cookie web; web tetap dipertahankan penuh. iOS direncanakan menyusul setelah Android. Dokumen ini mendefinisikan **kebutuhan produk** (apa yang dibangun dan mengapa). Spesifikasi teknis detail terdapat pada `SRS.md`.

## 2. Latar Belakang & Masalah

### 2.1 Latar Belakang
Monitoring perilaku (fokus, kantuk, arah pandang) saat belajar/bekerja umumnya dilakukan manual atau dengan perangkat keras khusus yang mahal. Browser modern sudah memiliki akses kamera + akselerasi WASM/WebGL, sehingga sensor visual dapat diimplementasikan sepenuhnya berbasis web tanpa instalasi native.

### 2.2 Masalah yang Diselesaikan
1. **Tidak ada pengukuran objektif** tingkat fokus/kantuk selama sesi belajar/bekerja.
2. **Privasi:** solusi berbasis kamera sering menyimpan video mentah.
3. **Biaya & instalasi:** perangkat monitoring dedicated mahal dan tidak portabel.
4. **Real-time feedback:** pengguna tidak mendapat umpan balik instan terhadap perilakunya.

### 2.3 Peluang
Memanfaatkan MediaPipe Face Landmarker (468 landmark) di browser untuk menghitung EAR, head pose, dan ekspresi secara real-time, dengan backend ringan (FastAPI + SQLite/PostgreSQL) untuk persistensi dan laporan.

## 3. Visi & Tujuan Produk

### 3.1 Visi
Menjadi platform monitoring perilaku yang **privacy-first**, ringan, dan dapat diakses dari browser modern maupun perangkat Android, dengan perluasan ke iOS pada tahap berikutnya.

### 3.2 Tujuan Bisnis/Akademik
- Menyediakan bukti implementasi sensor visual berbasis web yang dapat diuji dan dievaluasi (tugas akhir).
- Menunjukkan penerapan real-time WebSocket (web), batch REST (Android), autentikasi aman, dan database lifecycle.
- Menghasilkan laporan analitik per sesi yang dapat diekspor (web).
- Membuktikan deteksi kantuk berjalan on-device di Android tanpa mengirim citra mentah.

### 3.3 Tujuan Pengguna
- Memantau fokus/kantuk secara real-time dari browser atau perangkat Android.
- Menerima umpan balik visual instan (skor atensi, status mata, arah kepala, peringatan kantuk).
- Menyimpan riwayat dan mengekspor laporan (web).

## 4. Target Pengguna & Persona

| Persona | Deskripsi | Kebutuhan Utama |
|---|---|---|
| **Pengguna (Operator)** | Mahasiswa/pekerja yang memantau dirinya sendiri saat belajar/bekerja | Monitoring real-time, feedback instan, riwayat sesi |
| **Peneliti/Akademisi** | Pengguna yang mengevaluasi akurasi sensor visual | Data mentah turunan, ekspor, pengaturan ambang |
| **Administrator Sistem** | Pengelola deployment & manajemen pengguna web | Konfigurasi, retensi, health check |
| **Pengguna Android (Pengemudi)** | Pengguna mobile yang memantau kantuk saat berkendara/belajar | Login Bearer, alarm getar, riwayat ringkas di perangkat |

**Karakteristik pengguna:** memiliki laptop dengan webcam berfungsi dan browser modern (Chrome/Edge/Firefox) untuk web, atau perangkat Android dengan kamera depan (minSdk 24) untuk mobile; pencahayaan memadai, koneksi LAN/internet.

## 5. Ruang Lingkup

### 5.1 In Scope (v1)
- Autentikasi pengguna (register/login/logout/refresh) via HttpOnly cookie JWT, dengan tombol **Masuk/Daftar** yang berfungsi penuh di UI, pesan error terstruktur, CSRF header, dan pemulihan sesi otomatis lewat refresh.
- Halaman admin (`/admin`) untuk list/tambah/ubah/hapus pengguna, ditampilkan hanya untuk akun dengan `is_admin = true`.
- Akses kamera & pipeline vision (MediaPipe Face Landmarker) di browser.
- Deteksi: keberadaan wajah, EAR & status mata (open/closed/squint), head pose (yaw/pitch/roll), ekspresi rule-based 7 kelas (neutral/smile/surprised/angry/sad/fear/disgust) + `confidence` 0–1.
- Skor atensi/fokus real-time di UI.
- **Mode Pengemudi** — state machine deteksi kantuk sisi klien (PERCLOS ≥35% / jendela 30 detik, durasi mata tertutup ≥1,5 detik, cooldown 5 detik) dengan level NORMAL/WARN/ALARM, alarm audio, dan pencatatan event ke database.
- Streaming deteksi real-time via WebSocket + fallback HTTP (1 fps).
- Persistensi sesi & hasil deteksi (frame_seq, EAR, pose, ekspresi).
- Riwayat sesi, detail sesi, hapus sesi.
- Dashboard analitik (total sesi/frame, rata-rata atensi/EAR, distribusi mata & ekspresi).
- Laporan ringkasan & ekspor JSON **dan PDF** (PDF mencakup bagian "Insiden Ketertutupan Mata").
- Pengaturan ambang (EAR, yaw, pitch, timeout sesi) **+ ambang kantuk: PERCLOS, durasi minimal tertutup, cooldown**.
- Endpoint API drowsiness: `POST /api/v1/drowsiness/events`, `GET /api/v1/drowsiness/summary`, `POST /api/v1/drowsiness/acknowledge`.
- Retensi data (30 hari default) & cleanup token.
- Health check & status WebSocket.
- Manajemen pengguna admin (list/create/update/delete) — web.
- **Android MVP:** login/refresh/logout Bearer (`client=hvm-mobile`), kamera depan + ML Kit/VisionCamera, status mata dengan histeresis, PERCLOS 30 detik + WARN/ALARM, batch metrik REST, riwayat ringkas, alarm getar + overlay, UI dark glass dengan bottom tab, target sentuh ≥48 dp, teks dapat diskalakan, dan reduced motion.

### 5.2 Out of Scope (v1)
- Identifikasi identitas (Face Recognition).
- Deteksi pose tubuh (body pose) — disebut di SRS awal namun ditandai *future work*.
- Multi-orang dalam satu frame (hanya 1 wajah per sesi).
- Model AI baru (web: MediaPipe; Android: ML Kit bawaan).
- **iOS** — direncanakan menyusul setelah Android.
- **Cakupan mobile yang ditunda:** admin, ekspor PDF, WebSocket `/ws/detection` (tetap cookie-only untuk web), EAR enam landmark (ML Kit tidak menyediakan).

### 5.3 Asumsi
- Web: webcam ≥720p @30fps, jarak 50–70 cm, kamera sejajar mata; browser mendukung `getUserMedia`, WASM, WebSocket.
- Android: perangkat minSdk 24 dengan kamera depan; API reachable (emulator `http://10.0.2.2:8000`, perangkat fisik memakai IP LAN; produksi HTTPS).
- Pencahayaan ≥200 lux, hindari backlight.
- Satu sesi per pengguna aktif pada satu waktu (MON_003).
- Development build Android dipakai (Expo Go tidak mendukung VisionCamera); tidak memakai EAS/cloud build.

## 6. Fitur Utama & Prioritas (MoSCoW)

### Must Have
- M1. Autentikasi aman (JWT HttpOnly cookie, refresh rotation, CSRF).
- M2. Pipeline vision real-time (EAR, head pose, ekspresi) di browser.
- M3. Sesi monitoring (start/stop, timeout 30 menit).
- M4. Streaming WebSocket dengan heartbeat & reconnect buffer.
- M5. Persistensi & riwayat deteksi.
- M6. Dashboard analitik & laporan.
- M7. **Android MVP:** autentikasi Bearer, deteksi kantuk on-device, batch metrik, alarm & riwayat.

### Should Have
- S1. Kalibrasi baseline adaptif per sesi (EAR, pitch).
- S2. Deteksi gap sequence & buffered reconnect.
- S3. Fallback HTTP saat WS tidak tersedia.
- S4. Pengaturan ambang via UI (termasuk ambang kantuk).
- S5. Retensi data otomatis.
- S6. **Mode Pengemudi** — deteksi kantuk real-time dengan alarm & pencatatan event.
- S7. **Ekspor PDF laporan** dengan bagian insiden ketertutupan mata.

### Could Have
- C1. Deteksi ekspresi 7 kelas + confidence (rule-based).
- C2. Notifikasi kamera hilang (CAMERA_LOST) dengan retry.
- C3. Web Worker/OffscreenCanvas untuk tab throttling.
- C4. Filter periode laporan web hanya mengubah tampilan; ekspor tetap seluruh data.

### Won't Have (v1)
- W1. Face recognition, body pose, multi-face.
- W2. iOS, admin & ekspor PDF di mobile, WebSocket mobile — masuk roadmap berikutnya.

## 7. User Stories

1. Sebagai pengguna, saya ingin mendaftar & masuk agar data monitoring saya tersimpan aman.
2. Sebagai pengguna, saya ingin menyalakan kamera dan melihat status deteksi real-time (mata, kepala, ekspresi).
3. Sebagai pengguna, saya ingin memulai sesi monitoring agar frame tercatat ke riwayat.
4. Sebagai pengguna, saya ingin melihat skor fokus instan agar dapat menyesuaikan perilaku.
5. Sebagai pengguna, saya ingin menghentikan sesi dan melihat ringkasan (total frame, distribusi mata/ekspresi, rata-rata EAR).
6. Sebagai pengguna, saya ingin mengekspor laporan sesi dalam JSON.
7. Sebagai pengguna, saya ingin mengatur ambang deteksi (EAR, yaw, timeout) sesuai preferensi.
8. Sebagai peneliti, saya ingin data deteksi per frame (EAR, pose, ekspresi) untuk evaluasi akurasi.
9. Sebagai sistem, saya ingin heartbeat 30 detik untuk mendeteksi koneksi putus.
10. Sebagai sistem, saya ingin tidak menyimpan gambar/video mentah (privacy by design).
11. Sebagai pengguna (pengemudi), saya ingin mengaktifkan **Mode Pengemudi** agar saya diberi peringatan saat mata tertutup terlalu lama.
12. Sebagai pengguna, saya ingin mengatur sensitivitas deteksi kantuk (PERCLOS, durasi minimal, cooldown) melalui halaman Pengaturan.
13. Sebagai peneliti, saya ingin melihat ringkasan insiden kantuk di laporan PDF untuk evaluasi.
14. Sebagai admin, saya ingin mengelola akun pengguna (tambah, aktif/nonaktif, peran, hapus) melalui halaman khusus yang hanya dapat diakses oleh admin.
15. Sebagai pengguna Android, saya ingin login dengan Bearer agar sesi mobile terpisah dari cookie web.
16. Sebagai pengguna Android, saya ingin mendapat peringatan getar saat kantuk terdeteksi tanpa kamera saya diunggah.
17. Sebagai pengguna Android, saya ingin riwayat sesi ringkas dengan filter periode yang tidak mengubah data ekspor.
18. Sebagai pengembang, saya ingin build Android lokal tanpa layanan cloud agar proses dapat direproduksi di lingkungan kampus.

## 8. Alur Pengguna (User Flows)

### Flow A — Monitoring Sesi
1. Pengguna login → halaman Monitor.
2. Nyalakan kamera → izin browser → model dimuat → status AKTIF.
3. Kalibrasi baseline EAR & pitch (5–10 detik) berjalan, progress ditampilkan.
4. Masukkan judul sesi → "Mulai Sesi" → WS dibuka → init_ack.
5. Per frame (30 fps): pipeline hitung deteksi → UI diperbarui → WS kirim detection → ack.
6. Tab tidak aktif → pipeline tetap timer, tidak kirim ke server.
7. "Hentikan Sesi" → WS ditutup → sesi ditandai end_time → ringkasan tersedia.
8. Dashboard/Riwayat menampilkan sesi.

### Flow B — Reconnect setelah putus
1. WS putus → klien buffer frame di memori.
2. Reconnect → init → buffered_data (≤500 frame) → buffered_ack.
3. Server rekonsiliasi seq; frame duplikat diabaikan (unique constraint).

### Flow C — Mode Pengemudi (Deteksi Kantuk)
1. Pengguna menekan tombol **Mode** di bar kontrol → badge "AKTIF" muncul.
2. Setiap frame, status mata dicatat ke registri PERCLOS (jendela 30 detik ≈ 900 sampel).
3. Bila rasio mata tertutup ≥ ambang (default 35%) **dan** durasi tertutup ≥ 1,5 detik → level naik ke **WARN** (badge amber).
4. Bila kondisi memburuk dan tidak dalam cooldown → level **ALARM** (badge merah + 3 beep 880 Hz).
5. Cooldown 5 detik mencegah alarm beruntun; status kembali NORMAL saat mata terbuka.
6. Event kantuk dapat dicatat ke backend via `POST /api/v1/drowsiness/events` dan dilihat di `GET /api/v1/drowsiness/summary`.
7. Tombol ditekan lagi → mode nonaktif, level direset ke NORMAL.

### Flow D — Monitoring Android (MVP)
1. Pengguna membuka aplikasi → login Bearer → token disimpan di `expo-secure-store`.
2. Aplikasi meminta izin kamera depan; frame diproses di worklet oleh ML Kit.
3. Engine menghitung status mata (histeresis), head pose, dan PERCLOS; `eye_aspect_ratio = null`.
4. Klien mengantre maksimal 25 metrik per batch dan mengirim ke `/api/v1/mobile/monitoring/frames`; 401 memicu refresh sekali lalu retry, tanpa fallback cookie.
5. WARN/ALARM memicu overlay + getar; acknowledgment menandai event yang sedang aktif.
6. Riwayat menampilkan sesi; filter periode hanya menyaring tampilan.
7. Logout mencabut refresh token di server dan menghapus token lokal.

## 9. Metrik Keberhasilan (KPI)

| Metrik | Target |
|---|---|
| Latensi end-to-end frame → ack (LAN) | < 100 ms |
| Throughput deteksi | ≥ 30 fps (klien), ≥ 1 fps persisten (server) |
| Akurasi eye state vs ground truth | ≥ 90% (confusion matrix) |
| MAE yaw/pitch | ≤ 10° |
| Ketersediaan (uptime) | ≥ 99% (single instance) |
| Waktu muat model pertama | < 5 s pada jaringan normal |
| Keberhasilan reconnect | 100% tanpa kehilangan > 500 frame |
| Privasi | 0 gambar/video mentah tersimpan |
| Android: unit test logika visi | 11/11 lulus |
| Android: build lokal | `assembleDebug` sukses untuk 4 ABI, tanpa EAS/cloud |
| Android: uji runtime perangkat | Tertunda — belum ada device/emulator terhubung |

## 10. Analisis Expert (Website & Sensor Berbasis Web)

### 10.1 Temuan Positif
- **Privacy by Design:** tidak ada gambar/video mentah; hanya data turunan (EAR, pose, ekspresi) → selaras NF-027.
- **Sensor real-time robust:** kalibrasi baseline adaptif per sesi (median, tahan kedip sesaat), histeresis 2 frame, ambang adaptif baseline −20%.
- **Tab throttling ditangani:** `setInterval` + `visibilitychange` reset timestamp, mencegah MediaPipe menolak timestamp tidak maju.
- **Resilience data:** seq per frame, deteksi gap, buffered reconnect, unique constraint DB, bulk insert + fallback per-baris.
- **Keamanan modern:** JWT HttpOnly/SameSite=Lax, refresh rotation + reuse detection, CSRF Origin validation, rate limit, trusted proxy.
- **Database lifecycle:** Alembic migration, indeks komposit, retensi + VACUUM.
- **Android privacy-first:** hanya metrik turunan yang dikirim; tidak ada frame/video mentah yang diunggah atau disimpan.
- **Pemisahan model auth:** Bearer mobile dan cookie web tidak saling jatuh kembali (*no fallback*), sehingga kontrol akses tetap eksplisit.

### 10.2 Temuan & Status Tindak Lanjut (pasca Fase 0–2)
1. **Skor atensi** — ✅ **resolved**: UI memakai rasio frame fokus selama sesi aktif (selaras laporan server, FR-020); di luar sesi menampilkan indikator instan 100/0.
2. **Expression confidence** — ✅ **resolved**: diimplementasikan rule-based 7 kelas (`neutral/smile/surprised/angry/sad/fear/disgust`) + `confidence` 0–1; label Indonesia via `frontend/labels.id.js` (Fase 1).
3. **Body pose** — ✅ **resolved**: ditandai *future work* / out of scope v1 (FR-019).
4. **Attention score di laporan** — ✅ **resolved**: server dan UI kini memakai definisi yang sama (wajah terdeteksi + mata open + yaw ≤15° + pitch −10..+15°).
5. **Aksesibilitas (a11y)** — 🟡 **sebagian**: animasi kini menghormati `prefers-reduced-motion`; kontras/keyboard nav/screen reader masih target lighthouse lanjutan.
6. **Responsif mobile** — ✅ **sebagian**: bottom-nav duplikat dihapus (Fase 0), padding safe-area ditambahkan pada `<main>`; uji lighthouse menyisakan.
7. **Performa model** — ✅ **resolved**: service worker `hvm-static-v4` dengan cleanup cache lama + handler fetch network-first (Fase 0).
8. **Offline** — tetap ada degradasi gracefully: WS putus → fallback HTTP 1 fps; mode offline penuh bukan target v1.
9. **Akurasi belum tervalidasi** — ⏳ **open**: perlu dataset ground truth (Testing_Strategy 3.5) untuk sidang.
10. **Satu wajah per frame** — ✅ **didokumentasikan** di CB-02 / C-05.
11. **Kamera minimum spec** — ✅ **didokumentasikan** (≥720p@30fps, ≥200 lux); ambang waktu adaptif masih future work.
12. **CSP `unsafe-eval`** — ✅ **didokumentasikan** sebagai risiko yang diperlukan MediaPipe; origin dibatasi.
13. **Tombol "Masuk"** — ✅ **resolved**: modal login/register terhubung ke API, pesan error memakai `message` dari kontrak error, CSRF dikirim pada mutasi, refresh sekali saat 401, menu admin muncul sesuai `is_admin`, dan halaman `/admin` berfungsi.
14. **Android MVP** — ✅ **build terverifikasi / ⏳ runtime tertunda**: 11 unit test & typecheck lulus, `assembleDebug` 4 ABI sukses, APK memuat izin `CAMERA`/`INTERNET`. Belum ada device/emulator untuk menguji login, kamera, deteksi, upload, alarm, dan riwayat secara end-to-end.
15. **Versi Expo** — ✅ **dipin & didokumentasikan**: `expo@58.0.26` / `expo-router@58.0.32` dipertahankan karena build sukses; `npx expo install --check` hanya rekomendasi upgrade.

### 10.3 Rekomendasi Prioritas & Status Eksekusi
- R1. ✅ Unifikasi skor atensi (klien & server) berbasis definisi frame fokus.
- R2. ✅ Confidence ekspresi diimplementasikan rule-based 7 kelas + confidence 0–1.
- R3. ✅ Body pose ditandai future work / out of scope v1.
- R4. 🟡 Uji a11y & responsif — sebagian (`prefers-reduced-motion`, safe-area); lighthouse menyisakan.
- R5. ✅ Service worker untuk cache model MediaPipe (`hvm-static-v4`).
- R6. ⏳ Validasi akurasi dengan klip 10 menit beranotasi (≥90% eye state, MAE ≤10°) — untuk sidang.
- R7. ✅ Batasan satu-wajah & kondisi pencahayaan didokumentasikan.
- R8. ✅ Deteksi kantuk (Mode Pengemudi) + endpoint API + tabel `drowsiness_events` dieksekusi di Fase 2.
- R9. ✅ Ekspor PDF dengan bagian insiden ketertutupan mata dieksekusi di Fase 2.
- R10. ✅ Android MVP dieksekusi: Bearer, ML Kit, PERCLOS/WARN/ALARM, batch metrik, UI dark glass; build terverifikasi, uji perangkat menyusul.
- R11. ✅ Versi native dipin & didokumentasikan untuk reproducibility; upgrade dibuat sebagai task terpisah.

## 11. Kendala & Asumsi
- Kendala teknis: browser policy (izin kamera), tab throttling, CORS/Origin, cookie Secure pada HTTPS.
- Kendala Android: Expo Go tidak mendukung VisionCamera → development build; rute API fisik harus IP LAN, produksi HTTPS.
- Kendala Windows: path panjang dan Application Control memblokir ninja bawaan serta `aapt2.exe` cache Gradle → plugin vendored ninja + override AAPT2 SDK.
- Kendala akademik: waktu pengembangan 8 minggu (PBS), evaluasi akurasi membutuhkan dataset anotasi.
- Asumsi: infrastruktur single-instance cukup untuk tugas akhir; multi-instance opsional via Redis. Versi Expo dipin demi reproducibility.

## 12. Risiko & Mitigasi

| Risiko | Dampak | Mitigasi |
|---|---|---|
| Akurasi head pose rendah pada kondisi nyata | Tinggi | Kalibrasi offset per sesi, validasi klip anotasi, gain pitch adjustable |
| Tab throttling menyebabkan gap frame | Sedang | setInterval + visibilitychange, seq gap detection |
| Kehilangan data saat reconnect | Sedang | Buffered reconnect ≤500 frame, unique constraint |
| Beban DB akibat frame 30 fps | Tinggi | Buffer 3 detik + bulk insert; retensi 30 hari |
| Privasi bocor via log | Tinggi | Privacy by design, tidak simpan gambar; audit log |
| Browser tidak mendukung WASM | Sedang | Pesan "TIDAK_DIDUKUNG", fallback graceful |
| Secret key lemah di dev | Tinggi | .env, checklist production, SECRET_KEY wajib |
| Token mobile bocor dari perangkat | Tinggi | `expo-secure-store`, 401 tanpa fallback cookie, rotasi + pencabutan jti |
| ML Kit tidak menghasilkan EAR 6 landmark | Sedang | Status mata dari probabilitas + histeresis; `eye_aspect_ratio = null` dan didokumentasikan |
| Build Android gagal karena path panjang/AAPT2 diblokir | Sedang | Plugin ninja 1.12.1 vendored + override AAPT2 SDK (Windows), build terverifikasi |
| Upgrade Expo merusak konfigurasi native | Sedang | Versi dipin; upgrade dicatat sebagai task + rebuild + verifikasi ulang |
| Uji runtime perangkat belum tersedia | Sedang | Catat status eksplisit; jangan klaim release-ready sebelum uji end-to-end |

## 13. Roadmap & Milestone (8 minggu)
1. Analisis & Perancangan (minggu 1–2)
2. Foundation: auth, DB, migration (minggu 3)
3. WebSocket + Camera (minggu 4)
4. Vision Engine (minggu 5)
5. Backend Complete (minggu 6)
6. Frontend Complete (minggu 7)
7. Integrasi + Testing (minggu 8)
8. Android MVP (selesai pada tahap pasca-Fase 2): Bearer, ML Kit, batch metrik, alarm, UI; build terverifikasi.
9. Menyusul: uji runtime perangkat, iOS, admin & PDF di mobile.

**Kriteria selesai untuk item “menyusul”:**
- Uji runtime perangkat: log dari emulator/perangkat nyata yang merekam login Bearer 200, sesi aktif, frame terkirim ke `/api/v1/mobile/monitoring/frames` 200, alarm WARN/ALARM, dan riwayat terbaca; bukan hanya catatan naratif.
- iOS: build/install berhasil di macOS/Xcode dan uji kamera + alur monitoring tercatat; prebuild saja belum memenuhi kriteria.
- Admin & PDF di mobile: endpoint admin dan ekspor PDF dapat diakses dari aplikasi mobile dengan bukti respons dan tampilan, bukan hanya tersedia di web.

## 14. Dependensi
- Google MediaPipe Tasks Vision (WASM + model face_landmarker.task)
- FastAPI, SQLAlchemy, Alembic, PostgreSQL/SQLite
- Tailwind CSS (CDN), Inter font
- Node.js 18+, Python 3.10+, Docker Compose
- Android: Expo SDK 58 (`expo@58.0.26`, `expo-router@58.0.32`), React Native 0.88, TypeScript
- Android: `react-native-vision-camera`, `react-native-vision-camera-face-detector` (ML Kit), `expo-secure-store`, Expo Router
- Build lokal: Gradle/AGP dengan ninja 1.12.1 vendored & AAPT2 Android SDK (Windows)

## 15. Open Questions
- OQ1. ✅ **Resolved** — skor atensi dihitung konsisten antara klien & server (FR-020).
- OQ2. ✅ **Resolved** — expression confidence diimplementasikan rule-based 7 kelas + confidence 0–1.
- OQ3. ✅ **Resolved** — ekspor PDF diimplementasikan (FR-052/FR-072), termasuk insiden kantuk.
- OQ4. ✅ **Resolved** — mode multi-wajah tidak diperlukan v1 (CB-02).
- OQ5. ⏳ Terbuka — retensi 30 hari default; konfigurasi admin masih future work.
- OQ6. ✅ **Resolved** — tombol "Masuk"/"Daftar" difungsionalkan lengkap dengan status auth, refresh, dan halaman admin.
- OQ7. ⏳ Terbuka — uji runtime Android pada perangkat/emulator (login, kamera, deteksi, upload, alarm, riwayat).
- OQ8. ✅ **Resolved** — model auth mobile diputuskan Bearer dengan `client=hvm-mobile`, tanpa cookie fallback.
- OQ9. ⏳ Terbuka — iOS, admin, dan ekspor PDF di mobile direncanakan menyusul.

## 16. Glosarium
- **EAR (Eye Aspect Ratio):** rasio bukaan mata; tinggi = terbuka, mendekati 0 = tertutup.
- **Head pose (yaw/pitch/roll):** orientasi kepala menoleh/mendongak/miring.
- **Frame seq:** nomor urut frame per sesi untuk integritas aliran.
- **Privacy by Design:** tidak menyimpan gambar/video mentah.
- **Heartbeat:** ping/pong 30 detik untuk deteksi koneksi putus.
- **PERCLOS:** *Percentage of Eye Closure* — rasio frame mata tertutup dalam jendela waktu tertentu (default 35% / 30 detik).
- **Drowsiness Event:** catatan level NORMAL/WARN/ALARM beserta durasi & status acknowledgment pada tabel `drowsiness_events`.
- **Mode Pengemudi:** mode monitoring yang mengaktifkan state machine deteksi kantuk + alarm.
- **ML Kit:** library vision Google pada Android; tidak menyediakan 6 landmark mata, sehingga EAR dikirim `null`.
- **Bearer mobile:** skema autentikasi klien Android via header `Authorization`, bukan cookie.
- **Worklet:** fungsi yang berjalan di thread kamera pada VisionCamera untuk memproses frame tanpa mengirim citra ke JS.

---

## 17. Changelog

| Versi | Tanggal | Perubahan |
|---|---|---|
| 1.0 | 24 Nov 2026 | Draft awal PRD sebelum eksekusi. |
| 1.1 | 25 Nov 2026 | Fase 0 (stabilitas UI: bottom-nav, safe-area, toggleCamera, service worker v3, favicon); Fase 1 (label Indonesia, Mode Pengemudi + state machine kantuk, alarm); Fase 2 (tabel `drowsiness_events`, endpoint API drowsiness, integrasi PDF insiden kantuk, settings ambang kantuk, merge migrasi Alembic). Perbaikan inkonsistensi PDF & expression confidence. |
| 1.2 | 25 Nov 2026 | Fungsionalisasi penuh tombol "Masuk"/"Daftar": parser error kontrak blueprint, CSRF header, refresh sekali pada 401, modal & tombol state, `is_admin` pada status auth, halaman `/admin` + `frontend/admin.js`, kontrak TS `AuthStatus`, service worker `hvm-static-v4` + perbaikan cleanup cache, dan 5 test baru (total 39 passed). |
| 1.3 | 28 Nov 2026 | Android MVP: autentikasi Bearer (`client=hvm-mobile`), endpoint batch metrik, engine ML Kit/VisionCamera, PERCLOS WARN/ALARM, UI dark glass + alarm getar; versi Expo dipin; 11 unit test & typecheck lulus; `assembleDebug` 4 ABI sukses. Uji runtime perangkat dicatat tertunda; admin/PDF/iOS masuk roadmap berikutnya. |
| 1.4 | 1 Des 2026 | Mencatat pekerjaan 30 Nov 2026: jalur mekanis R6 (`r6_prepare`, `r6_dry_run`, evaluator), paket deploy produksi tervalidasi, prebuild iOS sukses, dan regresi akhir 82 passed. Status R6, iOS runtime, dan deploy produksi tetap `SIAP — MENUNGGU INPUT`. |

*Dokumen ini disusun sebelum eksekusi lebih lanjut; perubahan harus dicatat di changelog.*
