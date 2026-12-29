# Audit Konsistensi `.md` ↔ `.docx`

Metode: ekstrak teks `word/document.xml` memakai Python standard library (`zipfile` + regex), lalu bandingkan penanda kunci. Ini audit ringan, bukan review editorial penuh.

| Pasangan | Hasil | Keterangan |
|---|---|---|
| `PRD.docx` ↔ `PRD.md` | **Selaras** pada penanda `HumanVisionMonitor`, `NFR`, `FR` | Panjang teks 23.514 vs 24.216 karakter |
| `SRS.docx` ↔ `SRS.md` | **Selaras** pada `NFR-A01`, `NFR-U03`, `Testing_Strategy` | 37.961 vs 39.105 karakter |
| `Software_Requirement_Specification.docx` ↔ `SRS.md` | **Selaras** pada `NFR-A01`, `NFR-U03` | Dokumen ini lebih pendek (27.653) dan tampaknya versi ringkas; perlu diputuskan apakah akan disatukan |
| `PENGUJIAN_DAN_VALIDASI.docx` ↔ `.md` | **Sinkron (2026-11-30, diulang setelah relabel)** | Regenerasi dari `.md` memakai template lama; `76 passed` (smoke awal, dipakai sebagai penanda audit), `SIAP — MENUNGGU INPUT`, `HTTPS`, `Lighthouse` ada di keduanya (8.625 vs 8.779 karakter). Dokumen juga memuat `82 passed` untuk regresi akhir |
| `Testing_Strategy.docx` ↔ `PENGUJIAN_DAN_VALIDASI.md` | **Sinkron untuk R6 (2026-11-30)** | Lampiran R6 ditambahkan dari template backup; penanda `R6` dan `5 fps` kini ada di `.docx` (10.417 vs 8.779 karakter). `.md` sengaja tidak diduplikasi detail 5 fps karena merujuk ke `research/r6/README.md` |

## Tindakan

1. **Selesai (diulang setelah relabel):** `PENGUJIAN_DAN_VALIDASI.docx` diregenerasi dengan `python scripts/docx_stdlib.py convert PENGUJIAN_DAN_VALIDASI.md PENGUJIAN_DAN_VALIDASI.docx PENGUJIAN_DAN_VALIDASI.docx`.
2. **Selesai (regenerasi dari template backup):** lampiran R6/5 fps ditambahkan ke `Testing_Strategy.docx` dengan mode `append`; isi lengkap tetap di `research/r6/README.md`.
3. **Masih terbuka (butuh keputusan pemilik):** pastikan `Software_Requirement_Specification.docx` bukan duplikat usang dari `SRS.docx`; jika ya, beri penanda versi. Saya tidak mengubahnya tanpa konfirmasi.
4. **Selesai (2026-12-07):** `PENGUJIAN_DAN_VALIDASI.docx` diregenerasi ulang setelah penambahan bagian "Runtime Android ulang (2026-12-07)" (`python scripts/docx_stdlib.py convert ...`); penanda `180`, `Pixel_7`, dan `17_android_runtime` terverifikasi ada di `.docx` hasil regenerasi.

## Status gate

- **G0 (bukti & baseline): PASS** — semua bukti terdaftar di `docs/bukti/README.md` dan `PENGUJIAN_DAN_VALIDASI.md`.
- Sinkronisasi `.docx` untuk R6 **selesai**. Satu keputusan editorial (`Software_Requirement_Specification.docx`) masih terbuka.
