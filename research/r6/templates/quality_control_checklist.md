# Quality Control Checklist — R6

Salin ke folder kerja R6 dan centang hanya setelah bukti tersedia. **Jangan menandai checklist tanpa data.**

## Sebelum anotasi
- [ ] Research objective dan intended inference terdokumentasi (`research_brief.md`)
- [ ] Sumber klip, lisensi, consent, dan batas etika sudah dicek dan dicatat
- [ ] Klip mentah dipreservasi di lokasi lokal; working copy diberi versi; tidak masuk repo
- [ ] `item_id` stabil dan manifest siap (target 5 fps, ±3000 item)
- [ ] Unit anotasi didefinisikan (`annotation_guideline.md` §2)
- [ ] Codebook dan guideline versi 0.1 disetujui owner (belum)
- [ ] Pilot 30–50 frame mencakup kasus umum, langka, dan ambigu (belum)
- [ ] Annotator dilatih dan aturan independensi dipahami (belum)
- [ ] Rencana overlap (tepat dua annotator per item) tercatat di `assignment_register.csv` (belum)

## Saat anotasi
- [ ] Label annotator lain tetap tersembunyi hingga submission di-`lock`
- [ ] Metadata submission dan `guideline_version` tercatat
- [ ] Field wajib dan label yang diizinkan tervalidasi
- [ ] Kasus missing/uncertain memakai kode yang didefinisikan (`unknown`, bukan tebakan)
- [ ] Drift dan pola mencurigakan dipantau
- [ ] Pertanyaan dan perubahan guideline dicatat (naikkan versi bila ada perubahan)

## Sebelum analisis
- [ ] Submission independen di-`lock` dan di-snapshot
- [ ] Duplikat `item_id + annotator_id` dicek
- [ ] Kelengkapan dua label per item dicek; jumlah yang tidak lengkap dilaporkan
- [ ] Distribusi kelas dan prevalensi ditinjau
- [ ] Metrik sesuai task, skala, dan desain (Cohen kappa + ICC(2,1))
- [ ] Raw agreement dan prevalensi kelas dilaporkan bersama kappa
- [ ] Ambang kappa/ICC berasal dari protokol resmi, bukan diarang oleh skrip
- [ ] Keterbatasan dan missingness diungkap (satu partisipan, tanpa generalisasi)

## Sebelum ekspor akhir
- [ ] Ketidaksesuaian tercatat di `adjudication_log.csv`
- [ ] Keputusan adjudikasi tersimpan terpisah; label independen immutable
- [ ] Skema dan jumlah baris `ground_truth.csv` / `predictions.csv` tervalidasi
- [ ] `item_id` identik di ground truth dan prediksi
- [ ] Manifest, data dictionary, guideline, dan laporan QC disimpan
- [ ] Pembatasan akses dan privasi ditinjau; tidak ada gambar/video di repo
- [ ] Tidak ada data mentah yang ditimpa
