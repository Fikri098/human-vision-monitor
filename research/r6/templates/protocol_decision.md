# Template — Keputusan Protokol R6

**STATUS: BELUM DITETAPKAN.** Evaluator sengaja tidak mengarang ambang kappa/ICC. Isi ini harus berasal dari keputusan protokol/research supervisor yang terdokumentasi, lalu dipakai sebagai argumen `--min-kappa` dan `--min-icc`.

## 1. Ambang kesepakatan annotator

| Metrik | Ambang | Sumber keputusan | Tanggal | Disetujui oleh |
|---|---|---|---|---|
| Cohen kappa (`eye_state`) |  |  |  |  |
| ICC(2,1) yaw |  |  |  |  |
| ICC(2,1) pitch |  |  |  |  |

Alasan pemilihan ambang (wajib diisi, tidak boleh kosong):

> 

## 2. Penandatanganan guideline

| Versi guideline | Tanggal | Disetujui oleh | Perubahan dari versi sebelumnya |
|---|---|---|---|
| 0.1 |  |  |  |

## 3. Kebijakan bila ambang tidak tercapai

- [ ] Ulangi kalibrasi annotator, lalu hitung ulang pada sampel baru.
- [ ] Perbaiki guideline dan naikkan versinya; label lama tidak ditimpa.
- [ ] Laporkan keterbatasan bila hanya raw agreement yang dapat dipakai (kappa null karena tidak ada variasi kelas).

## Gate

Sebelum field di atas terisi, `evaluate_r6_agreement.py` akan tetap mengembalikan `QC_REQUIRED` bila dipanggil tanpa `--min-kappa`/`--min-icc`. Itu **disengaja**, bukan kegagalan skrip, dan bukan alasan untuk mengarang angka.
