# R6 — Uji Mekanisme Evaluator & Persiapan Data (2026-11-30)

## A. `scripts/r6_dry_run.py` — eksekusi nyata

Perintah: `/root/hvm-venv/bin/python scripts/r6_dry_run.py` (WSL), exit `0`.

| Field | Nilai |
|---|---|
| `jenis` | `SIMULASI_MEKANISME_EVALUATOR` |
| `data_sintetis` | `true` |
| `boleh_dipakai_sebagai_bukti` | `false` |
| `status_pipeline` | `PASS` |
| `status_r6` | `SIAP — MENUNGGU INPUT` |
| Agreement | `QC_REQUIRED`, 12 item berpasangan, `min_kappa=null`, `min_icc=null` |
| Akurasi | `PASS`, 12 item, `yaw_mae_derajat=1.0` |

Catatan: angka di atas **berasal dari data sintetis** yang dibuat dan dihapus di direktori sementara. `PASS` hanya berarti evaluator masih berjalan. Karena ambang kappa/ICC tidak diarang, agreement tetap `QC_REQUIRED`. **Tidak boleh dikutip sebagai akurasi produk.**

## B. `scripts/r6_prepare.py` — eksekusi nyata

Perintah (WSL): `python scripts/r6_prepare.py --clip-id clip01 --duration-seconds 20 --fps 5 --clip-file "/lokasi/privat/klip.mp4" --output /tmp/hvm_r6_prepare_check`

| Field | Nilai |
|---|---|
| `status` | `DRAFT_SIAP_ANOTASI` |
| `label_diisi` | `0` |
| `klaim_akademik` | `false` |
| `jumlah_item` | `100` (20 detik × 5 fps) |
| `jumlah_baris_independen` | `200` (2 annotator × 100 item) |
| `clip_file` | `klip.mp4` — basename saja, path privat tidak ditulis |
| `file` | `frame_manifest.csv`, `assignment_register.csv`, `independent_labels.csv`, `ground_truth.csv`, `predictions.csv`, `petunjuk.txt` |

Contoh `item_id`: `clip01_t0000000`, `clip01_t0000200` — stabil dan deterministik.

Uji guard: menjalankan perintah yang sama tanpa `--force` menghasilkan exit `2` dan pesan `File sudah ada dan tidak ditimpa: ...`. Ini mencegah anotator menimpa kerja yang sudah ada.

## C. Regresi otomatis

`pytest tests/test_r6_prepare.py tests/test_r6_evaluation.py -q` → **17 passed**.

## Gate

R6 tetap **SIAP — MENUNGGU INPUT**. Jalur mekanis sudah siap; yang kurang murni input nyata: klip beranotasi, consent/etika, dua annotator, dan ambang kappa/ICC resmi. Template kosong ada di `research/r6/templates/consent_and_ethics.md` dan `protocol_decision.md`.
