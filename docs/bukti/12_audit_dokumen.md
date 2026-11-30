# Audit Konsistensi `.md` ↔ `.docx`

Metode: ekstrak teks `word/document.xml` memakai Python standard library (`zipfile` + regex), lalu bandingkan penanda kunci. Ini audit ringan, bukan review editorial penuh.

| Pasangan | Hasil | Keterangan |
|---|---|---|
| `PRD.docx` ↔ `PRD.md` | **Selaras** pada penanda `HumanVisionMonitor`, `NFR`, `FR` | Panjang teks 23.514 vs 24.216 karakter |
| `SRS.docx` ↔ `SRS.md` | **Selaras** pada `NFR-A01`, `NFR-U03`, `Testing_Strategy` | 37.961 vs 39.105 karakter |
| `Software_Requirement_Specification.docx` ↔ `SRS.md` | **Selaras** pada `NFR-A01`, `NFR-U03` | Dokumen ini lebih pendek (27.653) dan tampaknya versi ringkas; perlu diputuskan apakah akan disatukan |
| `PENGUJIAN_DAN_VALIDASI.docx` ↔ `.md` | **Belum sinkron** | `.docx` tidak memuat `76 passed`, `BLOCKED`, `HTTPS`, `Lighthouse`; `.md` sudah memuatnya |
| `Testing_Strategy.docx` ↔ `PENGUJIAN_DAN_VALIDASI.md` | **Belum sinkron** | `.docx` tidak memuat penanda `R6`; `.md` tidak memuat `5 fps` |

## Tindakan yang disarankan

1. Regenerasi `PENGUJIAN_DAN_VALIDASI.docx` dari `.md` dengan `python scripts/docx_stdlib.py convert PENGUJIAN_DAN_VALIDASI.md PENGUJIAN_DAN_VALIDASI.docx <output.docx>` setelah isi `.md` final.
2. Tambahkan catatan R6/5 fps ke `Testing_Strategy.docx` atau arahkan pembaca ke `research/r6/README.md` sebagai lampiran yang berlaku.
3. Pastikan `Software_Requirement_Specification.docx` bukan duplikat usang dari `SRS.docx`; jika ya, beri penanda versi.

## Status gate

- **G0 (bukti & baseline): PASS** — semua bukti terdaftar di `docs/bukti/README.md` dan `PENGUJIAN_DAN_VALIDASI.md`.
- Sinkronisasi `.docx` **masih terbuka** dan menjadi bagian dari Fase 2 (dokumentasi ilmiah), bukan penghalang Fase 0.
