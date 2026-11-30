# Annotation Guideline — R6 Eye State & Head Pose

## Document control

- **Project:** HumanVisionMonitor — validasi akurasi sensor visual (R6)
- **Guideline version:** 0.1 (draf, belum disetujui owner)
- **Effective date:** belum berlaku; gunakan hanya untuk pilot setelah disetujui
- **Owner:** belum ditentukan
- **Change summary:** draf awal — definisi operasional `open`, `closed`, `squint`, konvensi yaw/pitch, aturan independent labeling, QC, dan adjudikasi

## 1. Purpose and scope

Panduan ini dipakai untuk membuat ground truth pada frame tersampel dari klip 10 menit, agar akurasi `eye_state`, yaw, dan pitch pipeline dapat diuji secara objektif.

Di luar lingkup: pelatihan model, penilaian kantuk klinis, generalisasi ke banyak partisipan, dan anotasi ekspresi wajah.

## 2. Unit of annotation

Satu baris = **satu frame pada timestamp tertentu** dari klip, dinomori `item_id` stabil, misalnya `clip01_t0002000` (clip 01, 00:02.000, sampel 5 fps). Satu frame hanya dinilai sekali per annotator. Frame tanpa wajah tetap dicatat dengan `face_visible=false` agar audit trail lengkap, tetapi tidak masuk metrik akurasi.

## 3. Task instructions

1. Buka frame pada `item_id` yang ditugaskan; jangan lihat label annotator lain.
2. Tentukan `face_visible`: `true` bila wajah terlihat dan setidaknya kedua mata dapat dinilai; jika tidak, `false`.
3. Jika `face_visible=false`, isi `eye_state=unknown`, `yaw_deg` dan `pitch_deg` kosong, sertakan alasan di `rationale`, lalu lanjut frame berikutnya.
4. Jika `face_visible=true`, tentukan `eye_state` menurut §4.
5. Perkirakan yaw dan pitch dalam derajat menurut §4.3–§4.4, satu desimal.
6. Isi `confidence` (`high|medium|low`) dan `rationale` bila borderline.
7. Simpan sebagai `draft` selama masih diedit. Setelah yakin, ubah menjadi `locked`; label terkunci tidak boleh diubah tanpa mencatat revisi di `adjudication_log.csv`.

## 4. Label schema

### 4.1 `open` — mata terbuka

- **Operational definition:** kelopak atas dan bawah terpisah sehingga sclera/pupil terlihat jelas pada kedua mata.
- **Inclusion:** celah mata ≥ setengah tinggi mata normal partisipan pada kalibrasi netral.
- **Exclusion:** kelopak menyentuh/saling menutup; pupil tertutup kelopak.
- **Precedence:** bila kedua mata berbeda, pakai kondisi mata yang **lebih terbuka**, dan catat di `rationale`.
- **Positive example:** pandangan lurus ke kamera dengan sclera terlihat.
- **Borderline:** mata hampir tertutup namun pupil masih terlihat → `squint`, bukan `open`.

### 4.2 `closed` — mata tertutup

- **Operational definition:** kelopak atas dan bawah bertemu; pupil tidak terlihat pada kedua mata.
- **Inclusion:** tidak ada celah mata yang terlihat.
- **Exclusion:** ada celah kecil masih terlihat → `squint`.
- **Precedence:** bila satu mata tertutup dan lain terbuka, pakai `squint` dan catat.
- **Positive example:** kedua kelopak menyatu, hanya garis kelopak tampak.
- **Borderline:** berkedip sangat cepat → nilai frame tersebut apa yang terlihat pada frame itu, jangan menebak Frame berikutnya.

### 4.3 `squint` — mata menyipit

- **Operational definition:** celah mata tampak lebih sempit dari netral, sebagian pupil tertutup, tetapi masih ada celah terlihat.
- **Inclusion:** celah > 0 dan < setengah tinggi netral; pupil sebagian tertutup.
- **Exclusion:** pupil sama sekali tidak terlihat (`closed`); celah ≥ setengah netral (`open`).
- **Precedence:** `squint` dipakai bila kedua mata tidak konsisten (satu `open`, satu `closed`).
- **Positive example:** menyipit karena cahaya terang dengan celah sempit.
- **Borderline:** satu mata `closed`, satu `open` → `squint` + `rationale`.

### 4.4 `yaw_deg` dan `pitch_deg`

- **Satuan:** derajat, satu desimal, mengikuti konvensi `frontend/vision/headpose.ts`.
- **`yaw_deg`:** **positif = kepala menoleh ke kanan gambar**; negatif = ke kiri. Netral ≈ 0°.
- **`pitch_deg`:** **positif = mendongak**; negatif = menunduk. Netral ≈ 0° setelah offset kalibrasi.
- **Inclusion:** wajah terlihat; perkiraan berdasarkan posisi hidung relatif terhadap garis mata dan pipi.
- **Exclusion:** wajah terlalu miring/oklusi > 50% → `face_visible=false`.
- **Precedence:** gunakan posisi netral hasil kalibrasi awal sesi sebagai 0°, bukan posisi kamera.
- **Positive example:** hidung bergeser ke kanan pipi → yaw positif.
- **Borderline:** ragu antara +5° dan +7° → pilih nilai tengah, tandai `confidence=low`.

## 5. Missing and uncertain cases

| Kode | Arti | Perlakuan |
|---|---|---|
| `unknown` | Tidak dapat menentukan `eye_state` setelah pemeriksaan | Hanya untuk `face_visible=false`; tidak masuk metrik |
| `not_detected` | Khusus **prediksi pipeline** saat wajah tidak terdeteksi | Tidak dipakai sebagai label annotator |
| kosong | `yaw_deg`/`pitch_deg` tidak tersedia | Wajib bila `face_visible=false`; dilarang bila `face_visible=true` |

Abstention: bila ragu, jangan menebak—tandai `confidence=low`, isi `flag_for_review=true`, dan ajukan ke sesi kalibrasi. Jangan melihat label annotator lain untuk “memutuskan”.

## 6. Evidence and rationale

- `rationale` wajib untuk `confidence=low`, `squint`, ketidaksesuaian kedua mata, dan semua `face_visible=false`.
- `timestamp`/`item_id` wajib agar keputusan dapat ditelusuri ke frame.
- Tidak ada potongan gambar/video yang disalin ke repo; bukti tetap di klip lokal.

## 7. Confidence

- `high`: definisi memenuhi kriteria dengan jelas.
- `medium`: borderline ringan namun keputusan stabil.
- `low`: oklusi, cahaya, atau kedip cepat; wajib `rationale` dan review.

Confidence bukan pengganti bukti dan tidak mengubah label.

## 8. Independence and QC

- Setiap item diberikan kepada **tepat dua annotator** (full overlap) dengan `assignment_id` berbeda.
- Label annotator lain baru terlihat setelah kedua submission di-`lock`.
- Pilot 30–50 frame (umum, langka, ambigu) → hitung kesepakatan → revisi guideline bila perlu → kalibrasi ulang pada sampel baru sebelum produksi.
- Sebelum analisis: cek duplikat `item_id + annotator_id`, kelengkapan dua label per item, dan distribusi kelas.
- Metrik: Cohen kappa + raw agreement + prevalensi untuk `eye_state`; ICC(2,1) absolute agreement untuk yaw/pitch. Ambang kappa/ICC **belum ditetapkan** dan tidak boleh diarang.

## 9. Adjudication

- Ketidaksesuaian dicatat di `adjudication_log.csv` dengan `independent_labels`, `adjudicated_label`, `decision_rationale`, `adjudicator_id`, `adjudicated_at`, `guideline_version`, `requires_reannotation`.
- Label independen original **immutable**; `ground_truth.csv` adalah turunan final yang sudah deadjudikasi.
- Bila guideline berubah, naikkan versi dan ulangi pilot—jangan menimpa data lama.

## 10. Privacy

- Gunakan `ANN-01`, `ANN-02`, … sebagai `annotator_id` (pseudonim).
- Klip mentah tidak masuk repo dan tidak diunggah tanpa izin eksplisit.
- Hapus klip hanya setelah laporan akhir tersimpan dan pemilik data menyetujui.
