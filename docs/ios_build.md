# Panduan Build & Uji iOS — HumanVisionMonitor

**Status iOS: SIAP — MENUNGGU INPUT.** Build, install, dan uji kamera belum dijalankan; tidak ada klaim runtime sampai panduan ini dijalankan pada mesin macOS.

## Mengapa belum bisa dijalankan

- Lingkungan pengembangan berbasis Windows; Xcode dan simulator iOS hanya tersedia di macOS.
- `npx expo prebuild --platform ios` yang dijalankan lewat `npx` Windows menolak: *"Skipping generating the iOS native project files. Run npx expo prebuild again from macOS or Linux"*.
- EAS/cloud build dan layanan berbayar tidak dipakai tanpa izin eksplisit.

## Jalan keluar yang sudah dikerjakan (2026-11-30)

1. Konfigurasi iOS ditambahkan di `mobile/app.json`:
   - `bundleIdentifier`: `com.blueprint.humanvisionmonitor` (sama dengan package Android),
   - `NSCameraUsageDescription` dalam bahasa Indonesia, menyatakan tidak menyimpan/mengirim gambar,
   - `scheme`: `hvm`, `supportsTablet`: true.
2. Proyek native iOS **berhasil di-prebuild** dari WSL Linux memakai Node Linux:
   ```bash
   cd mobile
   EXPO_NO_TELEMETRY=1 node node_modules/expo/bin/cli prebuild --platform ios --no-install
   ```
   Hasil: direktori `mobile/ios/` dengan `Podfile`, `project.pbxproj`, `Info.plist`, dan `AppDelegate.swift`. `Info.plist` memuat izin kamera dan URL scheme `hvm`. Build/runtime **tidak** dijalankan.
3. `mobile/ios/` sengaja tetap diabaikan oleh `mobile/.gitignore` sesuai kebiasaan Expo; proyek harus dibuat ulang di mesin macOS.

Bukti eksekusi: `docs/bukti/15_ios_prebuild.md`.

## Langkah pada macOS (belum dijalankan)

```bash
cd mobile
npm install
npx expo prebuild --platform ios --no-install
cd ios && pod install && cd ..
npx expo run:ios --device        # atau buka ios/*.xcworkspace di Xcode
```

Untuk build kompilasi tanpa perangkat (tanpa penandatanganan):

```bash
xcodebuild -workspace ios/HumanVisionMonitor.xcworkspace \
  -scheme HumanVisionMonitor -configuration Debug \
  -sdk iphonesimulator -destination 'generic/platform=iOS Simulator' \
  CODE_SIGNING_ALLOWED=NO build
```

## Gate sebelum status iOS berubah menjadi PASS

- [ ] `npm install` dan `pod install` sukses di macOS.
- [ ] `xcodebuild` / `expo run:ios` sukses (kompilasi saja **tidak** cukup untuk runtime).
- [ ] Aplikasi terpasang di perangkat/simulator dan permintaan izin kamera muncul.
- [ ] Login `POST /api/v1/auth/mobile/login` → 200 dengan Bearer.
- [ ] Kamera depan aktif, frame diproses, `POST /api/v1/mobile/monitoring/frames` → 200.
- [ ] Alarm/ack dan riwayat tampil sesuai perilaku Android.
- [ ] Tidak ada gambar/video mentah yang dikirim atau disimpan.

Workflow `.github/workflows/ios-build.yml` disediakan hanya sebagai `workflow_dispatch` dan **belum pernah di-trigger**; menjalankannya memerlukan izin eksplisit karena memakai runner macOS.
