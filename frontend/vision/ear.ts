/**
 * Eye Aspect Ratio (EAR) + kalibrasi baseline adaptif.
 * Acuan: SAD 3.1.4 - ambang default < 0.25 dengan histeresis 2 frame,
 * digantikan ambang adaptif baseline - 20% yang dikalibrasi 5-10 detik
 * di awal sesi.
 *
 * Modul ini murni (tanpa DOM) agar bisa diuji terpisah dari kamera.
 */

import { LANDMARK, type KonfigurasiEar, type Landmark, type StatusMata } from "./types.js";

/** Jarak Euclid 2D antar dua landmark (opsional di ruang isotropik). */
export function jarak2D(a: Landmark, b: Landmark, rasioAspek: number = 1): number {
  const k = rasioAspek > 1e-6 ? rasioAspek : 1;
  const dx = (a.x - b.x) * k;
  const dy = a.y - b.y;
  return Math.hypot(dx, dy);
}

// ---------------------------------------------------------------------------
// Perhitungan EAR
// ---------------------------------------------------------------------------

/**
 * EAR untuk satu mata.
 *
 *   EAR = (|p2 - p6| + |p3 - p5|) / (2 * |p1 - p4|)
 *
 * - p1 / p4 : sudut mata luar dan dalam (sumbu horizontal)
 * - p2 / p6 : kelopak atas dan bawah (sumbu vertikal)
 * - p3 / p5 : kelopak atas dan bawah (sumbu vertikal)
 *
 * EAR tinggi berarti mata terbuka, mendekati 0 berarti mata tertutup.
 *
 * @returns EAR, atau null bila landmark tidak lengkap.
 */
export function hitungEARMata(
  landmark: readonly Landmark[],
  indeks: readonly number[],
  rasioAspek: number = 1
): number | null {
  if (indeks.length < 6) return null;
  const titik = indeks.map((i) => landmark[i]);
  if (titik.some((t) => t === undefined)) return null;

  const [p1, p2, p3, p4, p5, p6] = titik as [Landmark, Landmark, Landmark, Landmark, Landmark, Landmark];

  const vertikal = jarak2D(p2, p6, rasioAspek) + jarak2D(p3, p5, rasioAspek);
  const horizontal = 2 * jarak2D(p1, p4, rasioAspek);
  if (horizontal <= 0) return null;

  return vertikal / horizontal;
}

/**
 * EAR gabungan dari kedua mata.
 * Bila hanya satu mata terlihat, EAR mata tersebut yang dipakai; bila tidak
 * ada mata yang terbaca, mengembalikan null agar pemanggil menandai wajah
 * sebagai tidak terdeteksi.
 */
export function hitungEAR(landmark: readonly Landmark[], rasioAspek: number = 1): number | null {
  const kanan = hitungEARMata(landmark, LANDMARK.MATA_KANAN, rasioAspek);
  const kiri = hitungEARMata(landmark, LANDMARK.MATA_KIRI, rasioAspek);

  if (kanan !== null && kiri !== null) return (kanan + kiri) / 2;
  if (kanan !== null) return kanan;
  if (kiri !== null) return kiri;
  return null;
}

// ---------------------------------------------------------------------------
// Status mata dengan histeresis
// ---------------------------------------------------------------------------

/**
 * State machine status mata berbasis histeresis.
 *
 * Tanpa histeresis, status mata "berkedip" tepat di garis ambang. Aturannya:
 *  --ear <= ambangTutup            -> closed
 *  - ear >= ambangTutup * 1.1      -> open
 *  - di antaranya                   -> squint, atau pertahankan status lama
 *
 * Setiap kandidat harus bertahan `histeresisFrame` frame berturut-turut
 * sebelum dianggap stabil (SAD 3.1.4).
 */
export class KlasifikasiMata {
  private readonly konfigurasi: KonfigurasiEar;
  private histeresisMs: number;
  private kandidat: StatusMata = "open";
  private hitungKandidat = 0;
  private mulaiKandidatMs: number | null = null;
  private stabil: StatusMata = "open";
  private kalibrasiSelesai = false;

  constructor(konfigurasi: KonfigurasiEar, histeresisMs: number = 0) {
    this.konfigurasi = konfigurasi;
    this.histeresisMs = Math.max(0, histeresisMs);
  }

  /** Ubah delay transisi status mata (ms) secara dinamis. */
  aturHisteresisMs(ms: number): void {
    this.histeresisMs = Math.max(0, ms);
  }

  /** Status terakhir yang sudah stabil. */
  get status(): StatusMata {
    return this.stabil;
  }

  /** Selesaikan tahap kalibrasi; dipanggil setelah baseline terkunci. */
  tandaiKalibrasiSelesai(): void {
    this.kalibrasiSelesai = true;
  }

  /** True selama baseline belum terkunci. */
  get sedangKalibrasi(): boolean {
    return !this.kalibrasiSelesai;
  }

  /** Reset ke keadaan awal untuk memulai sesi baru. */
  reset(): void {
    this.kandidat = "open";
    this.hitungKandidat = 0;
    this.mulaiKandidatMs = null;
    this.stabil = "open";
    this.kalibrasiSelesai = false;
  }

  /**
   * Masukkan satu nilai EAR bersama baseline dan ambang sesi.
   * Bila `histeresisMs > 0` dan `waktuMs` diberikan, kandidat harus bertahan
   * minimal `histeresisMs` milidetik (konsisten lintas FPS perangkat).
   * @returns status stabil setelah frame ini diproses.
   */
  proses(
    ear: number,
    baselineEar: number,
    ambangTutup: number,
    waktuMs?: number
  ): StatusMata {
    // Ambang kembali "terbuka" sedikit di atas ambang tutup agar garis
    // batas tidak disentuh berulang kali.
    const ambangBuka = Math.min(this.konfigurasi.earMaksimum, ambangTutup * 1.1);

    let kandidatBaru: StatusMata;
    if (ear <= ambangTutup) {
      kandidatBaru = "closed";
    } else if (baselineEar > 0 && ear < baselineEar * this.konfigurasi.rasioSquint) {
      kandidatBaru = "squint";
    } else if (ear >= ambangBuka) {
      kandidatBaru = "open";
    } else {
      // Zona transisi: pertahankan status sebelumnya supaya tidak bergetar.
      kandidatBaru = this.stabil === "closed" ? "squint" : this.stabil;
    }

    if (kandidatBaru === this.kandidat) {
      this.hitungKandidat += 1;
      if (this.mulaiKandidatMs === null && waktuMs !== undefined) {
        this.mulaiKandidatMs = waktuMs;
      }
    } else {
      this.kandidat = kandidatBaru;
      this.hitungKandidat = 1;
      this.mulaiKandidatMs = waktuMs ?? null;
    }

    const tahanCukupFrame = this.hitungKandidat >= this.konfigurasi.histeresisFrame;
    const tahanCukupWaktu =
      this.histeresisMs > 0 &&
      waktuMs !== undefined &&
      this.mulaiKandidatMs !== null
        ? waktuMs - this.mulaiKandidatMs >= this.histeresisMs
        : true;

    if (tahanCukupFrame && tahanCukupWaktu) {
      this.stabil = this.kandidat;
    }

    return this.stabil;
  }
}

// ---------------------------------------------------------------------------
// Kalibrasi baseline
// ---------------------------------------------------------------------------

/**
 * Akumulator baseline EAR untuk awal sesi.
 *
 * Baseline diambil sebagai median EAR selama jendela kalibrasi, karena median
 * tahan terhadap frame kedip sesaat contrairement rata-rata biasa. Setelah
 * `durasiKalibrasiMs` terpenuhi, nilai dikunci (latch) dan tidak lagi berubah
 * sehingga ambang tidak "mengambang" sepanjang sesi.
 */
export class KalibrasiEar {
  private readonly konfigurasi: KonfigurasiEar;
  private readonly sekarang: () => number;
  private readonly sampel: number[] = [];
  private mulaiMs: number;
  private baselineTerkunci: number | null = null;

  /**
   * @param sekarang sumber waktu, dapat diinjeksi agar pengujian unit
   *        dapat menggeser jendela kalibrasi tanpa menunggu sungguhan.
   */
  constructor(
    konfigurasi: KonfigurasiEar,
    mulaiMs: number = Date.now(),
    sekarang: () => number = Date.now
  ) {
    this.konfigurasi = konfigurasi;
    this.mulaiMs = mulaiMs;
    this.sekarang = sekarang;
  }

  /** True bila baseline sudah terkunci. */
  get selesai(): boolean {
    return this.baselineTerkunci !== null;
  }

  /** Baseline saat ini, atau null selama kalibrasi berjalan. */
  get baseline(): number | null {
    return this.baselineTerkunci;
  }

  /** Rasio durasi kalibrasi yang sudah berjalan (0..1) untuk UI progress. */
  get progres(): number {
    if (this.selesai) return 1;
    const elapsed = this.sekarang() - this.mulaiMs;
    return Math.min(1, elapsed / this.konfigurasi.durasiKalibrasiMs);
  }

  /**
   * Tambahkan sampel EAR.
   * @returns baseline terkunci, atau null selama kalibrasi masih berjalan.
   */
  tambah(ear: number): number | null {
    if (this.baselineTerkunci !== null) return this.baselineTerkunci;

    // Buang sampel di luar rentang wajar agar baseline tidak tercemar frame
    // dengan landmark yang tidak valid.
    if (ear >= this.konfigurasi.earMinimum && ear <= this.konfigurasi.earMaksimum) {
      this.sampel.push(ear);
    }

    if (this.sekarang() - this.mulaiMs < this.konfigurasi.durasiKalibrasiMs) {
      return null;
    }

    if (this.sampel.length === 0) {
      // Tidak ada sampel valid: kunci nilai tengah agar pipeline tetap berjalan
      // alih-alih berhenti.
      this.baselineTerkunci = (this.konfigurasi.earMinimum + this.konfigurasi.earMaksimum) / 2;
      return this.baselineTerkunci;
    }

    const urut = [...this.sampel].sort((a, b) => a - b);
    const tengah = Math.floor(urut.length / 2);
    const median = urut.length % 2 === 0 ? (urut[tengah - 1] + urut[tengah]) / 2 : urut[tengah];

    this.baselineTerkunci = median;
    return this.baselineTerkunci;
  }

  /** Reset untuk sesi berikutnya. */
  reset(mulaiMs: number = this.mulaiMs): void {
    this.sampel.length = 0;
    this.baselineTerkunci = null;
    this.mulaiMs = mulaiMs;
  }
}

/**
 * Hitung ambang tutup dari baseline.
 * SAD 3.1.4: ambang adaptif = baseline - 20% (faktorAmbangTutup = 0.8).
 */
export function hitungAmbangTutup(baselineEar: number, konfigurasi: KonfigurasiEar): number {
  const ambang = baselineEar * konfigurasi.faktorAmbangTutup;
  return Math.max(konfigurasi.earMinimum, ambang);
}
