# R6 — Validasi Akurasi Sensor Visual

**Status: SIAP — MENUNGGU INPUT.** Protokol, codebook, template, dan script evaluasi sudah siap. Eksekusi metrik menunggu klip 10 menit beranotasi yang belum tersedia di repositori.

## 1. Ruang lingkup dan asumsi

- Tujuan: menguji NFR-A01/A02 — akurasi `eye_state` ≥ 90% dan MAE yaw/pitch ≤ 10°.
- Unit analisis: frame tersampel pada **5 fps** dari klip 10 menit (target ±3000 item).
- Input deteksi: `eye_state` (`open|closed|squint`), `yaw_deg`, `pitch_deg`, `face_detected`.
- Dua skrip evaluasi memakai Python standard library saja; tidak ada dependency baru.
- Sertifikat/kredensial produksi tidak terlibat; klip mentah **tidak disimpan di repo**.

## 2. Inventori data saat ini

| Item | Status |
|---|---|
| Klip video 10 menit beranotasi | Tidak ada di repo — blocker utama |
| `research/r6/annotation_guideline.md` | Tersedia (v0.1) |
| `research/r6/codebook.csv` | Tersedia (v0.1) |
| Template CSV | Tersedia di `research/r6/templates/` |
| `scripts/evaluate_r6_agreement.py` | Tersedia |
| `scripts/evaluate_r6.py` | Tersedia |
| `scripts/r6_prepare.py` | Tersedia — membuat manifest & kerangka CSV tanpa menyalin video |
| `scripts/r6_dry_run.py` | Tersedia — uji mekanisme evaluator dengan data sintetis |
| `templates/consent_and_ethics.md` | Template **belum diisi**, bukan bukti consent |
| `templates/protocol_decision.md` | Template **belum ditetapkan**, bukan ambang resmi |

## 3. Struktur file

```text
research/r6/
├── README.md                    # ini
├── research_brief.md            # ringkasan desain penelitian
├── annotation_guideline.md      # panduan anotasi versi 0.1
├── codebook.csv                 # definisi label mesin-readable
└── templates/
    ├── assignment_register.csv
    ├── independent_labels.csv
    ├── adjudication_log.csv
    ├── ground_truth.csv
    └── predictions.csv
scripts/
├── r6_common.py                 # helper validasi CSV
├── evaluate_r6_agreement.py     # Cohen kappa + ICC(2,1)
├── evaluate_r6.py               # akurasi, confusion matrix, MAE
├── r6_prepare.py                # manifest 5 fps + kerangka CSV (tanpa piksel)
└── r6_dry_run.py                # uji alur evaluator dengan data sintetis
```

## 4. Alur kerja

1. **Pilot:** 2 annotator independen mengerjakan 30–50 frame campuran (umum, langka, ambigu). Hitung kesepakatan, perbaiki guideline bila perlu.
2. **Kalibrasi ulang:** setelah revisi guideline, ulangi pada sampel baru sebelum produksi.
3. **Produksi:** beri `assignment_id`, sembunyikan label annotator lain hingga submission di-`lock`.
4. **QC + agreement:** jalankan `evaluate_r6_agreement.py` pada file independen.
5. **Adjudikasi:** catat keputusan di `adjudication_log.csv`; label independen tidak diubah.
6. **Ekstraksi prediksi:** jalankan pipeline web, ekspor `predictions.csv` dengan `item_id` yang sama.
7. **Evaluasi akhir:** jalankan `evaluate_r6.py`; simpan JSON hasil sebagai bukti sidang.

## 5. Skema CSV

### `independent_labels.csv`
```text
item_id,annotator_id,eye_state,yaw_deg,pitch_deg,face_visible,confidence,rationale,annotated_at,guideline_version,status
```
`status` = `draft` atau `locked`. Hanya `locked` dan `face_visible=true` yang dianalisis; baris tanpa wajah memakai `eye_state=unknown`, yaw/pitch kosong, dan dikecualikan dari metrik.

### `ground_truth.csv` (final, setelah adjudikasi)
```text
item_id,clip_id,time_ms,eye_state,yaw_deg,pitch_deg,face_visible,adjudicator_id,adjudicated_at,guideline_version,notes
```
`face_visible=false` → dikecualikan dari metrik. `eye_state` tidak boleh kosong pada row yang dievaluasi.

### `predictions.csv`
```text
item_id,eye_state,yaw_deg,pitch_deg,face_detected,source
```
Jika `face_detected=false`, `eye_state=not_detected` wajib dan yaw/pitch boleh kosong.

### `adjudication_log.csv`
```text
project_id,item_id,unit_id,independent_labels,adjudicated_label,decision_rationale,adjudicator_id,adjudicated_at,guideline_version,requires_reannotation
```

`item_id` harus stabil, unik, dan identik di semua file. Contoh: `clip01_t0002000` (menit 00, detik 02, 5 fps).

## 6. Perintah

```bash
# Kesepakatan annotator (belum ada ambang baku → status QC_REQUIRED)
python scripts/evaluate_r6_agreement.py research/r6/labels_independent.csv \
  --output research/r6/agreement_report.json

# Bila protokol menetapkan ambang, misalnya kappa ≥ 0,80 dan ICC ≥ 0,80
python scripts/evaluate_r6_agreement.py research/r6/labels_independent.csv \
  --min-kappa 0.80 --min-icc 0.80 --output research/r6/agreement_report.json

# Akurasi detektor
python scripts/evaluate_r6.py research/r6/ground_truth.csv \
  research/r6/predictions.csv --output research/r6/accuracy_report.json
```

Kode keluar `evaluate_r6.py`: `0` = PASS, `1` = ambang gagal, `2` = data tidak valid.

## 7. Privasi dan keamanan

- Klip mentah mengandung wajah → data sensitif. Simpan lokal, batasi akses, jangan unggah ke layanan eksternal tanpa izin eksplisit.
- Repo hanya menerima CSV turunan tanpa gambar/video.
- `annotator_id` memakai kode pseudonim (mis. `ANN-01`), bukan nama.
- Hapus klip mentah hanya setelah laporan akhir dan template audit disimpan—dan hanya dengan persetujuan pemilik data.

## 8. Kriteria selesai

- [ ] Klip dan izin/etika tersedia.
- [ ] Pilot + kalibrasi selesai, guideline versi final ditandatangani.
- [ ] QC dan agreement dilaporkan (raw agreement + kappa/ICC + prevalensi).
- [ ] Adjudikasi tercatat; original label immutable.
- [ ] `evaluate_r6.py` menghasilkan `PASS` dengan bukti JSON.
- [ ] Bab pengujian skripsi diperbarui.

## 9. Jalan keluar mekanis (2026-11-30)

Status tetap **SIAP — MENUNGGU INPUT**, tetapi hambatan *teknis*-nya sudah disingkirkan. Label ini berarti mekanisme siap, **bukan PASS**. Yang tersisa adalah hambatan **data dan keputusan**, yang tidak boleh dikarang.

### 9.1 Bila klip sudah tersedia di lokasi privat

```bash
python scripts/r6_prepare.py \
  --clip-id clip01 \
  --duration-seconds 600 \
  --clip-file "/lokasi/privat/klip.mp4" \
  --output ./r6_work/clip01
```

Perintah ini menghasilkan `frame_manifest.csv` (±3000 `item_id` stabil pada 5 fps), `assignment_register.csv`, dan kerangka `independent_labels.csv` / `ground_truth.csv` / `predictions.csv`. **Semua label masih kosong dan berstatus `draft`.** Hanya basename klip yang disimpan; path absolut dan piksel tidak pernah masuk repo. File yang sudah ada tidak ditimpa kecuali `--force`.

### 9.2 Isi governance sebelum metrik diklaim

- `research/r6/templates/consent_and_ethics.md` — consent, sumber, akses, retensi.
- `research/r6/templates/protocol_decision.md` — ambang kappa/ICC dan tanda tangan guideline.

Keduanya sengaja dikirim kosong. Mengisinya dengan angka rekaan akan mengubah `r6_dry_run.py` menjadi bukti palsu; itu dilarang.

### 9.3 Uji bahwa evaluator masih bekerja

```bash
python scripts/r6_dry_run.py
```

Laporan berubah menjadi `status_pipeline: PASS` hanya jika kedua evaluator merespons seperti yang diharapkan pada data sintetis. Laporan itu memuat `data_sintetis: true` dan `boleh_dipakai_sebagai_bukti: false`, dan file CSV-nya dibuat di direktori sementara lalu dihapus. Ini **bukan** pengganti R6.

## 10. Belum terselesaikan (butuh input nyata)

- Klip 10 menit beranotasi dan sumber/izinnya — tidak ditemukan di repo maupun folder lokal yang diperiksa.
- Dua annotator, kualifikasi, dan status etika/consent yang ditandatangani.
- Penetapan ambang kappa/ICC oleh protokol (script sengaja tidak mengarangnya).
- Pemilik penandatangan guideline v0.1.

Tidak ada angka akurasi, kappa, atau ICC produk yang boleh diklaim sebelum keempat item di atas terpenuhi.
