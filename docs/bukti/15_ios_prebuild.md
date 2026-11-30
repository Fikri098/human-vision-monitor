# iOS — Prebuild di Lingkungan Windows/WSL (2026-11-30)

## Percobaan yang gagal (dan alasannya)

`npx expo prebuild --platform ios --no-install` dari WSL memanggil `npx` Windows (`/mnt/c/Program Files/nodejs/npx`), sehingga Expo mendeteksi `win32` dan menolak:

> Skipping generating the iOS native project files. Run npx expo prebuild again from macOS or Linux to generate the iOS project.

## Eksekusi yang berhasil

Memakai Node Linux (`/usr/bin/node`, v22.22.1) langsung ke CLI Expo:

```bash
cd mobile
EXPO_NO_TELEMETRY=1 node node_modules/expo/bin/cli prebuild --platform ios --no-install
```

Output:

```text
- Creating native directory (./ios)
✔ Created native directory
- Updating package.json
✔ Updated package.json | no changes
- Running prebuild
✔ Finished prebuild
```

Exit `0`.

## Hasil yang diverifikasi

| Item | Hasil |
|---|---|
| `mobile/ios/Podfile`, `project.pbxproj`, `AppDelegate.swift`, `Info.plist` | Ada (18 file) |
| `mobile/ios/.../Info.plist` → `NSCameraUsageDescription` | Ada, bahasa Indonesia, menyatakan tidak menyimpan/mengirim gambar |
| URL scheme | `hvm` dan `com.blueprint.humanvisionmonitor` |
| Konfigurasi `mobile/app.json` | `bundleIdentifier`, `supportsTablet`, izin kamera, scheme ditambahkan |
| `mobile/ios/` | Tetap diabaikan oleh `mobile/.gitignore` baris 9 → harus dibuat ulang di macOS |

## Batasan jujur

- **Tidak ada build Xcode, `pod install`, install perangkat, atau uji runtime iOS** pada sesi ini.
- Status iOS tetap **SIAP — MENUNGGU INPUT**; prebuild hanya menyisihkan hambatan persiapan proyek.
- Workflow `.github/workflows/ios-build.yml` hanya `workflow_dispatch` dan **belum pernah di-trigger**; menjalankannya butuh izin eksplisit karena memakai runner macOS.

Prosedur dan gate lengkap: `docs/ios_build.md`.
