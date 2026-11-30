# Research and Annotation Brief — R6

**Versi dokumen:** 0.1  
**Status:** Draf protokol — **belum disetujui**, eksekusi menunggu klip beranotasi.  
**Tanggal disusun:** 2026-11-30

## Identitas penelitian

| Field | Nilai |
|---|---|
| Project title | Validasi akurasi sensor visual HumanVisionMonitor (R6) |
| Research question/objective | Seberapa akurat pipeline deteksi `eye_state`, yaw, dan pitch dibanding anotasi independen manusia pada klip 10 menit? |
| Intended inference/use of labels | Ground truth untuk menguji NFR-A01 (akurasi `eye_state` ≥ 90%) dan NFR-A02 (MAE yaw/pitch ≤ 10°) pada Testing_Strategy 3.5. Label **tidak** dipakai untuk melatih model. |
| Dataset name/version | `hvm-r6-groundtruth` v0.1 (rencana) |
| Data source and acquisition date | **Belum tersedia.** Rencana: satu klip 10 menit, pencahayaan ≥200 lux, jarak 50–70 cm, satu wajah, sadar dan memberikan consent tertulis. |
| License/permission/ethics status | **Belum ditentukan.** Pemilik data dan persetujuan etika/consent wajib dicatat sebelum akuisisi. |
| Modality and file format | Video (rencana `.mp4`), dianotasi per frame tersampel; turunan berupa CSV. |
| Language(s) | Bahasa Indonesia untuk guideline dan laporan; kode label dalam bahasa Inggris sesuai kontrak API. |
| Population/sampling frame | Satu partisipan, satu sesi, satu wajah. Tidak ada klaim generalisasi populasi. |
| Inclusion criteria | Wajah terlihat penuh; pencahayaan ≥200 lux; jarak 50–70 cm; partisipan memberikan consent. |
| Exclusion criteria | Wajah tidak terlihat/terpotong;lebih dari satu wajah; occult/oklusi >50%; gambar buram sehingga landmark tidak dapat dinilai; tanpa consent. |
| Dataset size and unit of analysis | Target ±3000 frame pada 5 fps dari klip 10 menit. Unit analisis = satu frame tersampel dengan `item_id` stabil. |
| Annotation unit | Satu frame → satu `eye_state`, satu `yaw_deg`, satu `pitch_deg`, satu `face_visible`. |
| Task type | Nominal 3 kelas (`eye_state`) + dua pengukuran kontinu (yaw, pitch). |
| Annotator number and qualifications | **Belum ditentukan.** Desain evaluasi saat ini mengasumsikan **tepat 2 annotator per item** (full overlap) agar Cohen kappa dan ICC(2,1) terhitung. Jumlah/kualifikasi final menunggu keputusan owner. |
| Independence/conflict-of-interest safeguards | Label annotator lain disembunyikan hingga submission di-`lock`; tidak ada consensus pra-publish; kode `ANN-xx` pseudonim; adjudikator tidak mengubah label independen. |
| Full or partial overlap | Rencana: **full overlap**, tepat dua annotator pada semua item yang dianalisis. Item dengan bukan dua label terkunci tidak masuk metrik dan dilaporkan terpisah. |
| Sensitive data/privacy constraints | Video mengandung wajah → data sensitif. Klip mentah disimpan lokal, tidak masuk repo, tidak diunggah ke layanan eksternal tanpa izin. Repo hanya menerima CSV turunan. |
| Expected outputs | `assignment_register.csv`, `independent_labels.csv`, `adjudication_log.csv`, `ground_truth.csv`, `predictions.csv`, `agreement_report.json`, `accuracy_report.json`. |
| Timeline/resources | **Belum ditentukan.** Bergantung pada ketersediaan klip, annotator, dan reviewer. |
| Known risks and limitations | Satu partisipan → tidak ada generalisasi; kappa sensitif prevalensi (raw agreement + prevalensi tetap dilaporkan); pitch memakai offset kalibrasi sehingga konvensi tanda harus konsisten; tidak ada klip = metrik tidak bisa dijalankan. |
| Open decisions | Sumber klip, consent/etika, jumlah & kualifikasi annotator, owner penandatangan guideline, ambang kappa/ICC resmi. |
| Approval owner/date | **Belum ditentukan.** |

## Konvensi pengukuran

Berdasarkan `frontend/vision/headpose.ts`:

- `yaw_deg`: derivasi `atan(metrik)` dari asimetri hidung. **Positif = menoleh ke kanan gambar**; negatif = ke kiri.
- `pitch_deg`: `-(pitchPosisi - offsetKalibrasi) * GAIN_PITCH`. **Positif = mendongak**; negatif = menunduk.
- Kedua sudut dalam derajat, dibulatkan satu desimal oleh pipeline. Ground truth harus memakai konvensi dan satuan yang sama.
- Ambang referensi (`headpose.ts`): yaw ±15°, pitch +15°/−10°. Ambang ini adalah konfigurasi deteksi, **bukan** ambang akurasi R6.

## Aturan pelaporan yang jujur

- Jika klip tidak ada, status R6 tetap **SIAP — MENUNGGU INPUT**; tidak ada angka akurasi/kappa yang dipublikasikan.
- Script tidak mengarang ambang kappa/ICC. `--min-kappa` dan `--min-icc` hanya diisi setelah protokol menetapkannya.
- Metrik dihitung hanya dari data yang benar-benar tersedia; jumlah item yang dikecualikan selalu dilaporkan.
