# Dependensi MediaPipe (vendored)

Berkas di direktori ini adalah dependensi pihak ketiga yang **disalin
verbatim** dari paket npm `@mediapipe/tasks-vision` dan model resmi Google.
Frontend tidak memakai bundler, sehingga modul dan WASM harus disajikan
sebagai file statis oleh server.

## Isi

| Berkas | Asal | Ukuran |
| --- | --- | --- |
| `vision_bundle.mjs` | `@mediapipe/tasks-vision` (npm) | ~152 KB |
| `wasm/vision_wasm_internal.js` + `.wasm` | `@mediapipe/tasks-vision` (npm) | ~11,5 MB |
| `wasm/vision_wasm_nosimd_internal.js` + `.wasm` | `@mediapipe/tasks-vision` (npm) | ~10,5 MB |
| `face_landmarker.task` | `storage.googleapis.com/mediapipe-models` | ~3,7 MB |

Varian `nosimd` wajib disertakan karena `FilesetResolver` memuatnya otomatis
pada browser tanpa dukungan SIMD. `wasm_module_internal.*` tidak disalin
karena tidak dipakai FaceLandmarker.

## Membuat ulang

```bash
npm run vendor:mediapipe
```

Perintah itu memasang paket, menyalin modul dan WASM, lalu mengunduh model.
Untuk mengulang unduhan model saja (jika `npm run vendor:mediapipe` tidak
tersedia di lingkungan tanpa jaringan):

```bash
curl -L -o frontend/vendor/mediapipe/face_landmarker.task \
  https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task
```

## Lisensi

- Kode dan WASM: Apache License 2.0 (Google LLC).
- Model `face_landmarker.task`: dilisensikan di bawah Apache License 2.0.

Wajib menyertakan atribusi Apache 2.0 pada distribusi aplikasi.

## Catatan konfigurasi server

- `.task` harus disajikan dengan `Content-Type: application/octet-stream`.
- `.wasm` harus disajikan dengan `Content-Type: application/wasm` agar
  `WebAssembly.instantiateStreaming` dapat dipakai.
- Tidak ada sumber daya yang boleh dimuat dari CDN pada halaman produksi;
  semuanya harus lokal agar complies dengan CSP `script-src 'self'`.
