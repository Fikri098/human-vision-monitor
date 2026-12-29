/**
 * Estimasi orientasi kepala (yaw / pitch / roll) dari landmark FaceMesh.
 *
 * Pendekatan: landmark 2D ternormalisasi dibaca sebagai proyeksi geometris
 * dari model wajah kaku. Rumus diturunkan dari model silinder sehingga tidak
 * memerlukan matriks kamera atau SolvePnP (tidak tersedia di browser tanpa
 * kalibrasi intrinsik).
 *
 *  - Roll   : sudut garis kedua sudut mata terhadap horizontal. Tidak perlu
 *             kalibrasi dan eksak untuk landmark yang konsisten, karena hanya
 *             memakai dua titik mata. Batasnya: pada model silinder yaw
 *             mencampur koordinat x ke z, sehingga ketika yaw dan pitch
 *             digabung kedua ujung mata tergeser berbeda besar dan roll
 *             apparent tergeser. Karena itu roll hanya dilaporkan sebagai
 *             metadata dan tidak dipakai sebagai alarm (lihat ambangRoll).
 *  - Yaw    : dari asimetri jarak ujung hidung ke kedua pipi. Untuk model
 *             silinder, metrik = tan(yaw), sehingga yaw = atan(metrik) dan
 *             terikat pada rentang -90..+90 derajat. Tanda positif berarti
 *             hidung bergerak ke arah +x (menoleh ke kanan gambar).
 *  - Pitch  : posisi vertikal ujung hidung relatif terhadap garis mata dan
 *             dagu. Offset "netral" dikalibrasi di awal sesi, lalu gain
 *             empiris diterapkan. Tanda positif berarti mendongak: hidung
 *             naik sehingga posisinya terhadap garis mata mengecil.
 *
 * Semua landmark dinormalisasi terhadap lebar dan tinggi frame secara
 * terpisah, sehingga jarak harus dihitung dalam ruang "persegi" memakai
 * rasio aspek. Kesalahan mengabaikan ini akan merusak sudut roll.
 *
 * Acuan: SAD 3.1.3 - ambang yaw +/-15 derajat, pitch +15/-10 derajat,
 * roll hanya dilaporkan sebagai metadata.
 */

import {
  LANDMARK,
  type KonfigurasiKepala,
  type Landmark,
  type OrientasiKepala,
} from "./types.js";

/**
 * Gain pitch: rasio derajat pitch terhadap perubahan normalisasi posisi
 * hidung. Nilai ini konstanta empiris yang divalidasi pada bab pengujian CV
 * (Testing_Strategy 3.5, target MAE pitch <= 10 derajat) dan dapat diubah
 * lewat Settings (BAB VI 6.3).
 */
const GAIN_PITCH = 120;

/** Rentang rasio lebar-tinggi video yang dianggap wajar, untuk menjaga dari
 * nilai tidak valid saat video belum siap. */
const RASIO_ASPEK_MIN = 0.1;
const RASIO_ASPEK_MAKS = 10;

const DERAJAT = 180 / Math.PI;

function clamp(n: number, min: number, max: number): number {
  return n < min ? min : n > max ? max : n;
}

function round1(n: number): number {
  return Math.round(n * 10) / 10 || 0;
}

// ---------------------------------------------------------------------------
// Konversi ke ruang persegi
// ---------------------------------------------------------------------------

/**
 * Ubah landmark ternormalisasi ke ruang metric isotropic.
 * @param rasioAspek lebar frame dibagi tinggi frame.
 */
export function keRuangPersegi(landmark: readonly Landmark[], rasioAspek: number): Array<[number, number]> {
  const k = clamp(rasioAspek, RASIO_ASPEK_MIN, RASIO_ASPEK_MAKS);
  const hasil: Array<[number, number]> = new Array(landmark.length);
  for (let i = 0; i < landmark.length; i++) {
    const p = landmark[i];
    hasil[i] = [p.x * k, p.y];
  }
  return hasil;
}

// ---------------------------------------------------------------------------
// Ekstraktor metrik
// ---------------------------------------------------------------------------

/** Metrik geometris per frame, dipakai untuk pengujian dan UI debug. */
export interface MetrikKepala {
  /** Sudut garis mata terhadap horizontal, derajat. */
  roll: number;
  /** Metrik asimetri hidung, idealnya -tan(yaw) pada rentang -1..1. */
  yawMetrik: number;
  /** Posisi vertikal hidung dalam kotak wajah, 0 = garis mata, 1 = dagu. */
  pitchPosisi: number;
  /** Panjang garis pipi-ke-pipi, dipakai sebagai ukuran skala wajah. */
  lebarWajah: number;
}

const INDEKS_WAJAH_SYARAT = [
  LANDMARK.MATA_KANAN_UJUNG,
  LANDMARK.MATA_KIRI_UJUNG,
  LANDMARK.HIDUNG,
  LANDMARK.DAGU,
  LANDMARK.PIPI_KIRI,
  LANDMARK.PIPI_KANAN,
] as const;

/**
 * Hitung metrik kepala mentah.
 * @returns null bila landmark wajib tidak lengkap atau wajah terlalu kecil.
 */
export function hitungMetrik(
  landmark: readonly Landmark[],
  rasioAspek: number
): MetrikKepala | null {
  for (const idx of INDEKS_WAJAH_SYARAT) {
    if (landmark[idx] === undefined) return null;
  }

  const ruang = keRuangPersegi(landmark, rasioAspek);
  const mataKanan = ruang[LANDMARK.MATA_KANAN_UJUNG];
  const mataKiri = ruang[LANDMARK.MATA_KIRI_UJUNG];
  const hidung = ruang[LANDMARK.HIDUNG];
  const dagu = ruang[LANDMARK.DAGU];
  const pipiKiri = ruang[LANDMARK.PIPI_KIRI];
  const pipiKanan = ruang[LANDMARK.PIPI_KANAN];

  const roll = Math.atan2(mataKiri[1] - mataKanan[1], mataKiri[0] - mataKanan[0]) * DERAJAT;

  const dKeKiri = Math.hypot(
    hidung[0] - pipiKiri[0],
    hidung[1] - pipiKiri[1]
  );
  const dKeKanan = Math.hypot(
    hidung[0] - pipiKanan[0],
    hidung[1] - pipiKanan[1]
  );
  const jumlah = dKeKiri + dKeKanan;
  const yawMetrik = jumlah > 1e-6 ? (dKeKanan - dKeKiri) / jumlah : 0;

  const yMata = (mataKanan[1] + mataKiri[1]) / 2;
  const tinggiWajah = dagu[1] - yMata;
  // Tinggi wajah non-positif berarti landmark tidak masuk akal (wajah miring
  // ekstrem atau parse gagal). Abaikan metrik pitch pada kondisi itu.
  const pitchPosisi = tinggiWajah > 1e-6 ? (hidung[1] - yMata) / tinggiWajah : 0;

  const lebarWajah = Math.hypot(
    pipiKiri[0] - pipiKanan[0],
    pipiKiri[1] - pipiKanan[1]
  );
  if (lebarWajah < 1e-4) return null;

  return { roll, yawMetrik, pitchPosisi, lebarWajah };
}

// ---------------------------------------------------------------------------
// Estimator
// ---------------------------------------------------------------------------

/**
 * Estimator orientasi kepala dengan kalibrasi offset netral di awal sesi.
 *
 * Pendekatan offset ini sengaja: pengguna boleh menyandarkan kepala, memakai
 * kacamata, atau kamera tidak persis setinggi mata. Tanpa offset, ambang 15
 * derajat akan salah klasifikasi secara sistematis.
 */
export class EstimatorKepala {
  private readonly konfigurasi: KonfigurasiKepala;
  private readonly sampelKalibrasi: number[] = [];
  private readonly sampelRoll: number[] = [];
  private readonly durasiKalibrasiMs: number;
  private readonly sekarang: () => number;
  private mulaiKalibrasiMs: number;
  private offsetPitchTerkunci: number | null = null;

  /**
   * @param sekarang sumber waktu, dapat diinjeksi agar pengujian unit dapat
   *        menggeser jendela kalibrasi tanpa menunggu sungguhan.
   */
  constructor(
    konfigurasi: KonfigurasiKepala,
    durasiKalibrasiMs: number = 7000,
    mulaiKalibrasiMs: number = Date.now(),
    sekarang: () => number = Date.now
  ) {
    this.konfigurasi = konfigurasi;
    this.durasiKalibrasiMs = durasiKalibrasiMs;
    this.mulaiKalibrasiMs = mulaiKalibrasiMs;
    this.sekarang = sekarang;
  }

  /** True selama kalibrasi offset pitch belum terkunci. */
  get sedangKalibrasi(): boolean {
    return this.offsetPitchTerkunci === null;
  }

  /** Rasio durasi kalibrasi (0..1) untuk UI progress. */
  get progres(): number {
    if (this.offsetPitchTerkunci !== null) return 1;
    return Math.min(1, (this.sekarang() - this.mulaiKalibrasiMs) / this.durasiKalibrasiMs);
  }

  /** Kunci offset netral setelah jendela kalibrasi terpenuhi. */
  private kunciOffset(): void {
    if (this.sampelKalibrasi.length === 0) {
      // Tidak ada sampel valid: pakai posisi netral geometris model silinder
      // (hidung y=0.05, dagu y=1.1, mata y=0) agar pitch keluar 0 saat netral
      // dan pipeline tetap berjalan.
      this.offsetPitchTerkunci = 0.05 / 1.1;
      return;
    }
    const urut = [...this.sampelKalibrasi].sort((a, b) => a - b);
    const tengah = Math.floor(urut.length / 2);
    this.offsetPitchTerkunci =
      urut.length % 2 === 0 ? (urut[tengah - 1] + urut[tengah]) / 2 : urut[tengah];
  }

  /** Reset untuk sesi berikutnya. */
  reset(mulaiKalibrasiMs: number = this.mulaiKalibrasiMs): void {
    this.sampelKalibrasi.length = 0;
    this.sampelRoll.length = 0;
    this.offsetPitchTerkunci = null;
    this.mulaiKalibrasiMs = mulaiKalibrasiMs;
  }

  /**
   * Estimasi orientasi kepala untuk satu frame.
   *
   * @param landmark 468 landmark FaceMesh ternormalisasi.
   * @param rasioAspek lebar frame dibagi tinggi frame.
   * @returns sudut dalam derajat, atau null bila landmark tidak valid.
   */
  estimasi(landmark: readonly Landmark[], rasioAspek: number): OrientasiKepala | null {
    const metrik = hitungMetrik(landmark, rasioAspek);
    if (metrik === null) return null;

    // --- Roll: rata-rata bergerak agar derau landmark tidak membuat tampilan
    //         digital yaw/roll ikut bergetar. ---
    this.sampelRoll.push(metrik.roll);
    if (this.sampelRoll.length > 15) this.sampelRoll.shift();
    const roll = rataRata(this.sampelRoll);

    // --- Yaw: metrik = tan(yaw) pada model silinder. Tanda positif = ke kanan
    //     gambar, konsisten dengan arah "+x" pada generator landmark. ---
    const yaw = Math.atan(clamp(metrik.yawMetrik, -1, 1)) * DERAJAT;

    // --- Pitch: mendongak membuat posisi hidung terhadap garis mata mengecil,
    //     jadi tanda dibalik agar positif = mendongak (sesuai ambangPitchAtas). ---
    if (this.offsetPitchTerkunci === null) {
      this.sampelKalibrasi.push(metrik.pitchPosisi);
      if (this.sekarang() - this.mulaiKalibrasiMs >= this.durasiKalibrasiMs) {
        this.kunciOffset();
      }
    }
    const offset = this.offsetPitchTerkunci;
    const pitch = offset === null ? 0 : -(metrik.pitchPosisi - offset) * GAIN_PITCH;

    return { yaw: round1(yaw), pitch: round1(pitch), roll: round1(roll) };
  }

  /** Kategori orientasi untuk UI dan alert. */
  ringkasan(o: OrientasiKepala): "netral" | "menoleh" | "menunduk" | "mendongak" {
    if (Math.abs(o.yaw) >= this.konfigurasi.ambangYaw) return "menoleh";
    if (o.pitch >= this.konfigurasi.ambangPitchAtas) return "mendongak";
    if (o.pitch <= this.konfigurasi.ambangPitchBawah) return "menunduk";
    return "netral";
  }

  /** True bila orientasi melewati salah satu ambang yang dikonfigurasi. */
  diLuarAmbang(o: OrientasiKepala): boolean {
    return this.ringkasan(o) !== "netral";
  }

  /**
   * Arah menoleh untuk Laporan Ringkasan. Nilai positif = ke arah +x pada
   * landmark, yaitu ke kanan gambar (searah mata yang terlihat di kanan).
   */
  arahMenoleh(o: OrientasiKepala): "kiri" | "kanan" | null {
    if (Math.abs(o.yaw) < this.konfigurasi.ambangYaw) return null;
    return o.yaw > 0 ? "kanan" : "kiri";
  }
}

/**
 * Ekstrak orientasi kepala 3D (yaw, pitch, roll dalam derajat) dari matriks
 * transformasi wajah 4x4 column-major milik MediaPipe FaceLandmarker.
 *
 * Lebih akurat daripada aproksimasi silinder 2D karena tidak mengalami
 * kopling yaw+pitch pada sudut roll.
 */
export function ekstrakPoseDariMatriks(matrix: ArrayLike<number>): OrientasiKepala | null {
  if (!matrix || matrix.length < 16) return null;

  // Matriks column-major 4x4: indeks r + c * 4.
  const r00 = matrix[0];
  const r10 = matrix[1];
  const r20 = matrix[2];
  const r11 = matrix[5];
  const r21 = matrix[6];
  const r22 = matrix[10];

  const sy = Math.hypot(r00, r10);
  const singular = sy < 1e-6;

  let pitchRad: number;
  let yawRad: number;
  let rollRad: number;

  if (!singular) {
    pitchRad = Math.atan2(r21, r22);
    yawRad = Math.atan2(-r20, sy);
    rollRad = Math.atan2(r10, r00);
  } else {
    pitchRad = Math.atan2(-matrix[9], r11);
    yawRad = Math.atan2(-r20, sy);
    rollRad = 0;
  }

  return {
    yaw: round1(yawRad * DERAJAT),
    pitch: round1(pitchRad * DERAJAT),
    roll: round1(rollRad * DERAJAT),
  };
}

function rataRata(nilai: readonly number[]): number {
  if (nilai.length === 0) return 0;
  let total = 0;
  for (const n of nilai) total += n;
  return total / nilai.length;
}

// ---------------------------------------------------------------------------
// Generator landmark sintetis (untuk pengujian tanpa kamera)
// ---------------------------------------------------------------------------

/**
 * Bangun landmark yang konsisten dengan satu pose tertentu, dalam ruang
 * landmark ternormalisasi. Landmark di luar titik Solver diisi pada posisi
 * tengah supaya modul lain tidak melihat data tak terdefinisi.
 *
 * `rasioAspek` harus sesuai dengan ruang landmark keluaran, agar
 * `keRuangPersegi` membatalkan faktor penskalaan.
 */
export function buatLandmarkSynthet(
  yawDeg: number,
  pitchDeg: number,
  rollDeg: number,
  ukuranWajah: number = 0.3,
  rasioAspek: number = 4 / 3
): Landmark[] {
  const landmarks: Landmark[] = new Array(468);
  for (let i = 0; i < landmarks.length; i++) {
    landmarks[i] = { x: 0.5, y: 0.5, z: 0 };
  }

  const yaw = (yawDeg * Math.PI) / 180;
  const pitch = (pitchDeg * Math.PI) / 180;
  const roll = (rollDeg * Math.PI) / 180;

  // Model silinder: radius 1, pusat mata berada di bidang depan.
  const R = 1;
  const model: Array<{ idx: number; p: [number, number, number] }> = [
    { idx: LANDMARK.MATA_KANAN_UJUNG, p: [-R * 0.5, 0, R * 0.4] },
    { idx: LANDMARK.MATA_KIRI_UJUNG, p: [R * 0.5, 0, R * 0.4] },
    { idx: LANDMARK.HIDUNG, p: [0, 0.05, R] },
    { idx: LANDMARK.DAGU, p: [0, 1.1, R * 0.1] },
    { idx: LANDMARK.PIPI_KIRI, p: [R, 0.3, 0] },
    { idx: LANDMARK.PIPI_KANAN, p: [-R, 0.3, 0] },
  ];

  for (const { idx, p } of model) {
    // Yaw lalu pitch lalu roll.
    const x1 = Math.cos(yaw) * p[0] + Math.sin(yaw) * p[2];
    const z1 = -Math.sin(yaw) * p[0] + Math.cos(yaw) * p[2];
    const y2 = Math.cos(pitch) * p[1] - Math.sin(pitch) * z1;
    const z2 = Math.sin(pitch) * p[1] + Math.cos(pitch) * z1;
    const x3 = Math.cos(roll) * x1 - Math.sin(roll) * y2;
    const y3 = Math.sin(roll) * x1 + Math.cos(roll) * y2;

    landmarks[idx] = {
      // Balik ke ruang ternormalisasi: x dibagi rasio aspek.
      x: 0.5 + (x3 * ukuranWajah) / (2 * rasioAspek),
      y: 0.5 + (y3 * ukuranWajah) / 2,
      z: z2 * ukuranWajah,
    };
  }

  return landmarks;
}
