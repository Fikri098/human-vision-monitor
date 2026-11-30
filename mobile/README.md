# HumanVisionMonitor Android (MVP)

Aplikasi Android berbasis Expo/React Native untuk monitoring kantuk real-time.
Web app tetap berjalan terpisah dan memakai cookie; aplikasi ini memakai
**Bearer token** khusus klien mobile.

## Yang sudah ada

- Login Bearer (`/api/v1/auth/mobile/login`), refresh dengan rotasi, logout yang
  mencabut refresh token. Token disimpan di `expo-secure-store`.
- Kamera depan + ML Kit lewat `react-native-vision-camera` dan
  `react-native-vision-camera-face-detector`. Frame diproses di worklet;
  hanya metrik turunan yang dikirim.
- Status mata dari `leftEyeOpenProbability` / `rightEyeOpenProbability` dengan
  histeresis. ML Kit tidak menyediakan 6 landmark mata, jadi `eye_aspect_ratio`
  dikirim `null`.
- PERCLOS jendela 30 detik: WARN pada ≥35% **dan** mata tertutup ≥1,5 detik;
  ALARM pada ≥50% **atau** tertutup terus ≥2,5 detik; cooldown 5 detik.
- Sesi, antrean batch maksimal 25 frame (batas server 500), retry otomatis
  saat 401 sekali dengan refresh single-flight.
- Riwayat ringkas, filter periode untuk tampilan, alarm getar + overlay,
  target sentuh ≥48 dp, teks dapat diskalakan, dan reduced motion.

## Prasyarat

- Node 24+, npm 11+, JDK/Android SDK (Android Studio).
- **Development build diperlukan** — Expo Go tidak mendukung VisionCamera.
- Perangkat/emulator Android dengan kamera depan (minSdk 24).

## Versi dipin

`expo@58.0.26` dan `expo-router@58.0.32` sengaja dipin karena konfigurasi
native (plugin Windows, Gradle, ABI) sudah terverifikasi pada versi ini.
`npx expo install --check` hanya melaporkan rekomendasi `~58.1.0` /
`~58.0.33`; jangan mengupgrade tanpa prebuild + rebuild 4 ABI + verifikasi
ulang workaround ninja/AAPT2. Versi lain yang terpasang: React Native 0.88.1,
VisionCamera 5.2.5, face-detector 2.1.0.

## Menjalankan

```bash
cd mobile
npm install
cp .env.example .env   # sesuaikan EXPO_PUBLIC_API_URL
npx expo install --check   # hanya rekomendasi; versi dipin (lihat atas)
npm test               # unit test logika visi (murni TypeScript)
npm run typecheck
npx expo run:android   # build lokal; tidak memakai EAS/cloud
```

Server API harus berjalan dan reachable dari perangkat. `127.0.0.1` di
perangkat fisik **bukan** komputer host. Untuk emulator Android,
`http://10.0.2.2:8000` adalah alamat host. Cleartext hanya untuk development;
produksi wajib HTTPS.

## Catatan Windows: path workspace panjang

CMake 3.22 di Android SDK membundel ninja 1.10.2 yang tidak long-path-aware.
Bila direktori workspace bertingkat panjang, object path CMake dapat melebihi
batas 260 karakter dan build gagal dengan `mkdir(...): No such file or
directory` atau `Filename longer than 260 characters`.

Project menyertakan `tools/ninja.exe` (ninja 1.12.1) dan config plugin
`plugins/withLongPathNinja.js`. Saat prebuild, plugin menyuntik argumen CMake
di dua tempat: `android/build.gradle` untuk modul library dan
`android/app/build.gradle` untuk modul `:app` (modul ini sudah `evaluated`
lebih awal, sehingga hook di root terlambat). Tidak ada download maupun
layanan cloud. Jika binary tidak ada, ninja bawaan SDK tetap dipakai.

Pada Windows dengan Application Control yang memblokir `aapt2.exe` dari cache
Gradle, plugin `plugins/withSdkAapt2.js` menambahkan
`android.aapt2FromMavenOverride` ke `android/gradle.properties` sehingga AGP
memakai `aapt2.exe` dari Android SDK build-tools. Plugin hanya aktif di Windows
dan tidak mengubah mesin lain.

Untuk verifikasi cepat satu ABI:

```bash
cd android
gradlew assembleDebug -PreactNativeArchitectures=arm64-v8a
```

Verifikasi singkat: `CMAKE_MAKE_PROGRAM` di
`android/app/.cxx/Debug/*/arm64-v8a/CMakeCache.txt` harus menunjuk ke
`mobile/tools/ninja.exe`, dan `aapt2 dump badging` pada APK harus mencantumkan
izin `CAMERA`, `INTERNET`, serta ABI yang diinginkan.

## Status verifikasi terakhir

- ✅ `npm test` — **11/11 lulus** (engine 3, eye state 3, PERCLOS 5).
- ✅ `npm run typecheck` — lulus.
- ✅ `npx expo prebuild` — manifest memuat `CAMERA`/`INTERNET`; cleartext hanya debug; `expo-system-ui` terpasang.
- ✅ `gradlew assembleDebug --no-daemon --no-parallel` — **BUILD SUCCESSFUL in 20m 26s**, `EXIT_CODE=0` (log: `mobile/build-all-abis.log`).
- ✅ APK: `com.blueprint.humanvisionmonitor`, versionCode 1 / versionName 0.1.0, minSdk 24, targetSdk 36, compileSdk 37, `native-code: 'arm64-v8a' 'armeabi-v7a' 'x86' 'x86_64'`, 315.261.789 byte.
- ✅ **Uji runtime emulator (2026-11-29)** — login `POST /api/v1/auth/mobile/login` 200, 65 frame diproses/terkirim, `POST /api/v1/mobile/monitoring/frames` 200. Catatan tertulis ada di `PENGUJIAN_DAN_VALIDASI.md`; tidak ada log emulator baru pada sesi berikutnya.

## iOS (menyusul)

Konfigurasi iOS (`bundleIdentifier`, izin kamera, URL scheme) sudah ditambahkan di `app.json` dan proyek native berhasil di-prebuild dari WSL Linux. Build dan runtime iOS tetap **SIAP — MENUNGGU INPUT** karena memerlukan macOS/Xcode/perangkat. Prosedur lengkap ada di `docs/ios_build.md`.

## Cakupan berikutnya

- Admin dan ekspor PDF sudah tersedia di web; iOS menyusul sesuai `docs/ios_build.md`.
- Dokumen `README.md`, `PRD.md`, `SRS.md`, `PRD.docx`, `SRS.docx`, dan
  `Software_Architecture_Document.docx` telah diselaraskan dengan hasil final.
