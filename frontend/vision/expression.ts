/**
 * Klasifikasi ekspresi rule-based.
 *
 * Acuan SAD 3.1.5: pendekatan rule-based menjadi default, dengan opsi model
 * klasifikasi ringan bila akurasi belum memadai. Ekspresi yang diklasifikasi:
 *
 *  - smile     : mulut melebar DAN sudut mulut terangkat
 *  - surprised : alis terangkat, mulut sedikit terbuka
 *  - angry     : alis turun ke mata, mulut tertekan/menutup
 *  - neutral  : tidak ada aturan yang terpenuhi
 *
 * Semua aturan membandingkan metrik mulut saat ini terhadap baseline netral
 * pengguna, sehingga tidak bergantung pada bentuk morfologi wajah antarpengguna.
 * Karena itu modul memerlukan tahap kalibrasi seperti modul EAR.
 */

import {
  LANDMARK,
  type Ekspresi,
  type KonfigurasiEkspresi,
  type Landmark,
} from "./types.js";

// ---------------------------------------------------------------------------
// Metrik ekspresi
// ---------------------------------------------------------------------------

/** Metrik geometrik mulut dan alis untuk satu frame. */
export interface MetrikEkspresi {
  /** Lebar mulut relatif lebar wajah. */
  lebarMulut: number;
  /** Ketinggian celah bibir atas-bawah relatif lebar wajah. */
  tinggiMulut: number;
  /** Kenaikan sudut mulut relatif baseline (positif = terangkat). */
  angkatMulut: number;
  /** Kenaikan alis relatif posisi alis netral (positif = terangkat). */
  angkatAlis: number;
  /** Kenaikan alis bagian dalam (positif = terangkat, indikator sedih/takut). */
  angkatAlisDalam?: number;
  /** Penurunan sudut mulut (positif = turun, indikator sedih). */
  turunMulut?: number;
  /** Keterbukaan mata relatif baseline (positif = lebih terbuka, indikator takut). */
  bukaMata?: number;
  /** Kerutan hidung (positif = mengerut, indikator jijik). */
  kerutHidung?: number;
}

const INDEKS_EKSPRESI = [
  LANDMARK.MULUT_KIRI,
  LANDMARK.MULUT_KANAN,
  LANDMARK.MULUT_ATAS,
  LANDMARK.MULUT_BAWAH,
  LANDMARK.ALIS_KIRI_1,
  LANDMARK.ALIS_KIRI_2,
  LANDMARK.ALIS_KANAN_1,
  LANDMARK.ALIS_KANAN_2,
  LANDMARK.MATA_KANAN_UJUNG,
  LANDMARK.MATA_KIRI_UJUNG,
  LANDMARK.HIDUNG,
] as const;

function jarak2D(a: { x: number; y: number }, b: { x: number; y: number }): number {
  return Math.hypot(a.x - b.x, a.y - b.y);
}

/**
 * Hitung metrik ekspresi.
 *
 * @param rasioAspek lebar frame dibagi tinggi frame, agar jarak terukur
 *        secara isotropik.
 * @returns null bila landmark ekspresi tidak lengkap.
 */
export function hitungMetrikEkspresi(
  landmark: readonly Landmark[],
  rasioAspek: number
): MetrikEkspresi | null {
  for (const idx of INDEKS_EKSPRESI) {
    if (landmark[idx] === undefined) return null;
  }

  // Ruang persegi: kalikan x dengan rasio aspek.
  const k = rasioAspek > 1e-6 ? rasioAspek : 1;
  const P = (i: number) => ({ x: landmark[i].x * k, y: landmark[i].y });

  const mulutKiri = P(LANDMARK.MULUT_KIRI);
  const mulutKanan = P(LANDMARK.MULUT_KANAN);
  const mulutAtas = P(LANDMARK.MULUT_ATAS);
  const mulutBawah = P(LANDMARK.MULUT_BAWAH);
  const alisKiri = P(LANDMARK.ALIS_KIRI_1);
  const alisKanan = P(LANDMARK.ALIS_KANAN_1);
  const mataKanan = P(LANDMARK.MATA_KANAN_UJUNG);
  const mataKiri = P(LANDMARK.MATA_KIRI_UJUNG);
  const hidung = P(LANDMARK.HIDUNG);

  // Skala: jarak kedua sudut mata, stabil terhadap jarak wajah ke kamera.
  const skalaMata = jarak2D(mataKanan, mataKiri);
  if (skalaMata < 1e-4) return null;

  const lebarMulut = jarak2D(mulutKiri, mulutKanan) / skalaMata;
  const tinggiMulut = jarak2D(mulutAtas, mulutBawah) / skalaMata;

  // Sudut elevating sudut mulut: seberapa jauh kedua ujung mulut naik
  // dibanding garis yang menghubungkan kedua sudut mata.
  const yMata = (mataKanan.y + mataKiri.y) / 2;
  const angkatMulut =
    (Math.min(mulutKiri.y, mulutKanan.y) - yMata) / skalaMata;

  // Alis: jarak vertikal alis ke ujung mata sepadan.
  const alisTinggi =
    (Math.min(alisKiri.y, alisKanan.y) - Math.min(mataKanan.y, mataKiri.y)) / skalaMata;

  // --- Metrik tambahan (opsional, bergantung landmark yang tersedia) ---
  let angkatAlisDalam: number | undefined;
  const alisDalamKiri = landmark[LANDMARK.ALIS_KIRI_2];
  const alisDalamKanan = landmark[LANDMARK.ALIS_KANAN_2];
  if (alisDalamKiri && alisDalamKanan) {
    const alisDalamTinggi =
      (Math.min(alisDalamKiri.y, alisDalamKanan.y) -
        Math.min(mataKanan.y, mataKiri.y)) /
      skalaMata;
    angkatAlisDalam = alisDalamTinggi;
  }

  const turunMulut = (Math.max(mulutKiri.y, mulutKanan.y) - yMata) / skalaMata;

  let bukaMata: number | undefined;
  if (landmark[159] && landmark[145]) {
    bukaMata = jarak2D(P(159), P(145)) / skalaMata;
  }

  let kerutHidung: number | undefined;
  if (landmark[LANDMARK.HIDUNG_UJUNG]) {
    kerutHidung = (P(LANDMARK.HIDUNG_UJUNG).y - hidung.y) / skalaMata;
  }

  return {
    lebarMulut,
    tinggiMulut,
    angkatMulut,
    angkatAlis: alisTinggi,
    angkatAlisDalam,
    turunMulut,
    bukaMata,
    kerutHidung,
  };
}

// ---------------------------------------------------------------------------
// Baseline ekspresi
// ---------------------------------------------------------------------------

/** Baseline geometri mulut dan alis saat ekspresi netral. */
interface BaselineEkspresi {
  lebarMulut: number;
  angkatMulut: number;
  angkatAlis: number;
  angkatAlisDalam: number;
  turunMulut: number;
  bukaMata: number;
  kerutHidung: number;
}

/**
 * Klasifikasi ekspresi dengan baseline netral adaptif.
 *
 * Baseline diambil dari median beberapa frame pertama sehingga pengguna
 * dengan bentuk mulut berbeda tetap terkalibrasi.
 */
export class KlasifikasiEkspresi {
  private readonly konfigurasi: KonfigurasiEkspresi;
  private readonly durasiKalibrasiMs: number;
  private readonly sekarang: () => number;
  private mulaiKalibrasiMs: number;
  private readonly sampel: Array<[number, number, number, number, number, number, number]> = [];
  private baseline: BaselineEkspresi | null = null;

  /**
   * @param sekarang sumber waktu, dapat diinjeksi agar pengujian unit dapat
   *        menggeser jendela kalibrasi tanpa menunggu sungguhan.
   */
  constructor(
    konfigurasi: KonfigurasiEkspresi,
    durasiKalibrasiMs: number = 7000,
    mulaiKalibrasiMs: number = Date.now(),
    sekarang: () => number = Date.now
  ) {
    this.konfigurasi = konfigurasi;
    this.durasiKalibrasiMs = durasiKalibrasiMs;
    this.mulaiKalibrasiMs = mulaiKalibrasiMs;
    this.sekarang = sekarang;
  }

  /** True selama baseline belum terkunci. */
  get sedangKalibrasi(): boolean {
    return this.baseline === null;
  }

  /** Reset untuk sesi berikutnya. */
  reset(mulaiKalibrasiMs: number = this.mulaiKalibrasiMs): void {
    this.sampel.length = 0;
    this.baseline = null;
    this._confidenceTerakhir = 0.5;
    this.mulaiKalibrasiMs = mulaiKalibrasiMs;
  }

  /**
   * Klasifikasi satu frame.
   *
   * @returns ekspresi, atau null bila metrik tidak valid.
   *          Selama kalibrasi, selalu mengembalikan "neutral".
   */
  private _klasifikasi(metrik: MetrikEkspresi): { ekspresi: Ekspresi; confidence: number } {
    const b = this.baseline as BaselineEkspresi;

    // --- Senyum: mulut melebar dan sudut mulut terangkat. ---
    const rasioLebarMulut =
      b.lebarMulut > 1e-6 ? metrik.lebarMulut / b.lebarMulut : 1;
    const deltaMulut = metrik.angkatMulut - b.angkatMulut;
    const senyum =
      rasioLebarMulut >= this.konfigurasi.ambangSenyum && deltaMulut > 0.005;
    const confSenyum = senyum
      ? Math.min(1, 0.5 + (rasioLebarMulut - this.konfigurasi.ambangSenyum) + deltaMulut * 10)
      : 0;

    // --- Terkejut: alis terangkat, mulut sedikit terbuka. ---
    const deltaAlisNaik = metrik.angkatAlis - b.angkatAlis;
    const deltaAlisDalam = (metrik.angkatAlisDalam ?? b.angkatAlisDalam) - b.angkatAlisDalam;
    const terkejut =
      deltaAlisNaik >= this.konfigurasi.ambangAlisNaik &&
      metrik.tinggiMulut > b.lebarMulut * 0.05;
    const confTerkejut = terkejut
      ? Math.min(1, 0.5 + (deltaAlisNaik - this.konfigurasi.ambangAlisNaik) * 5 + metrik.tinggiMulut * 2)
      : 0;

    // --- Kesal: alis turun ke mata, mulut tertekan/menutup. ---
    const kesal =
      deltaAlisNaik <= this.konfigurasi.ambangAlisTurun &&
      metrik.tinggiMulut <= b.lebarMulut * this.konfigurasi.ambangMulutTertutup;
    const confKesal = kesal
      ? Math.min(1, 0.5 + (this.konfigurasi.ambangAlisTurun - deltaAlisNaik) * 5)
      : 0;

    // --- Sedih: sudut mulut turun, alis dalam terangkat. ---
    const turunMulut = metrik.turunMulut ?? b.turunMulut;
    const deltaTurun = turunMulut - b.turunMulut;
    const sedih =
      deltaTurun > 0.005 && deltaAlisDalam >= this.konfigurasi.ambangAlisNaik * 0.5;
    const confSedih = sedih ? Math.min(1, 0.5 + deltaTurun * 10 + deltaAlisDalam * 5) : 0;

    // --- Takut: mata terbuka lebar, mulut terbuka, alis terangkat. ---
    const bukaMata = metrik.bukaMata ?? b.bukaMata;
    const fearMouth = metrik.tinggiMulut > b.lebarMulut * 0.08;
    const takut =
      bukaMata > b.bukaMata * 1.15 &&
      fearMouth &&
      deltaAlisNaik >= this.konfigurasi.ambangAlisNaik * 0.8;
    const confTakut = takut
      ? Math.min(1, 0.5 + (bukaMata / Math.max(b.bukaMata, 1e-6) - 1) * 2)
      : 0;

    // --- Jijik: kerutan hidung. ---
    const kerut = metrik.kerutHidung ?? b.kerutHidung;
    const jijik = kerut > b.kerutHidung + 0.02;
    const confJijik = jijik ? Math.min(1, 0.5 + (kerut - b.kerutHidung) * 10) : 0;

    // Urutan prioritas: ekspresi kuat menang.
    const kandidat: Array<{ e: Ekspresi; c: number }> = [];
    if (senyum) kandidat.push({ e: "smile", c: confSenyum });
    if (terkejut) kandidat.push({ e: "surprised", c: confTerkejut });
    if (kesal) kandidat.push({ e: "angry", c: confKesal });
    if (sedih) kandidat.push({ e: "sad", c: confSedih });
    if (takut) kandidat.push({ e: "fear", c: confTakut });
    if (jijik) kandidat.push({ e: "disgust", c: confJijik });

    if (kandidat.length === 0) {
      return { ekspresi: "neutral", confidence: 0.9 };
    }
    // pilih confidence tertinggi
    kandidat.sort((a, b) => b.c - a.c);
    return { ekspresi: kandidat[0].e, confidence: Math.max(0.5, kandidat[0].c) };
  }

  klasifikasi(metrik: MetrikEkspresi | null): Ekspresi | null {
    if (metrik === null) return null;
    if (this.baseline === null) {
      this.sampel.push([
        metrik.lebarMulut,
        metrik.angkatMulut,
        metrik.angkatAlis,
        metrik.angkatAlisDalam ?? metrik.angkatAlis,
        metrik.turunMulut ?? metrik.angkatMulut,
        metrik.bukaMata ?? 0.3,
        metrik.kerutHidung ?? 0,
      ]);
      if (this.sekarang() - this.mulaiKalibrasiMs >= this.durasiKalibrasiMs) {
        this.kunciBaseline();
      }
      return "neutral";
    }
    const hasil = this._klasifikasi(metrik);
    this.confidenceTerakhir = hasil.confidence;
    return hasil.ekspresi;
  }

  /** Klasifikasi dengan confidence (0..1). */
  klasifikasiDenganConfidence(metrik: MetrikEkspresi | null): { ekspresi: Ekspresi; confidence: number } | null {
    if (metrik === null) return null;
    if (this.baseline === null) {
      this.sampel.push([
        metrik.lebarMulut,
        metrik.angkatMulut,
        metrik.angkatAlis,
        metrik.angkatAlisDalam ?? metrik.angkatAlis,
        metrik.turunMulut ?? metrik.angkatMulut,
        metrik.bukaMata ?? 0.3,
        metrik.kerutHidung ?? 0,
      ]);
      if (this.sekarang() - this.mulaiKalibrasiMs >= this.durasiKalibrasiMs) {
        this.kunciBaseline();
      }
      return { ekspresi: "neutral", confidence: 0.5 };
    }
    const hasil = this._klasifikasi(metrik);
    this.confidenceTerakhir = hasil.confidence;
    return hasil;
  }

  /** Confidence hasil klasifikasi terakhir. */
  get confidenceTerakhir(): number {
    return this._confidenceTerakhir ?? 0.5;
  }
  private _confidenceTerakhir: number = 0.5;
  set confidenceTerakhir(v: number) {
    this._confidenceTerakhir = v;
  }

  /** Kunci baseline dari median sampel. */
  private kunciBaseline(): void {
    if (this.sampel.length === 0) {
      this.baseline = {
        lebarMulut: 0.45,
        angkatMulut: 0.25,
        angkatAlis: 0.12,
        angkatAlisDalam: 0.12,
        turunMulut: 0.25,
        bukaMata: 0.3,
        kerutHidung: 0,
      };
      return;
    }

    const median = (ke: number): number => {
      const urut = this.sampel.map((s) => s[ke]).sort((a, b) => a - b);
      const tengah = Math.floor(urut.length / 2);
      return urut.length % 2 === 0
        ? (urut[tengah - 1] + urut[tengah]) / 2
        : urut[tengah];
    };

    this.baseline = {
      lebarMulut: median(0),
      angkatMulut: median(1),
      angkatAlis: median(2),
      angkatAlisDalam: median(3),
      turunMulut: median(4),
      bukaMata: median(5),
      kerutHidung: median(6),
    };
  }
}

/** Bentuk minimal kategori blendshape ARKit dari MediaPipe FaceLandmarker. */
export interface SkorBlendshape {
  categoryName: string;
  score: number;
}

/**
 * Klasifikasi ekspresi langsung dari skor blendshape ARKit MediaPipe.
 * Lebih tahan rotasi kepala & perbedaan morfologi dibanding aturan 2D.
 * Mengembalikan null bila daftar blendshape kosong.
 */
export function klasifikasiDariBlendshapes(
  blendshapes: readonly SkorBlendshape[] | null | undefined
): { ekspresi: Ekspresi; confidence: number } | null {
  if (!blendshapes || blendshapes.length === 0) return null;

  const peta = new Map<string, number>();
  for (const item of blendshapes) {
    peta.set(item.categoryName, item.score);
  }
  const s = (nama: string): number => peta.get(nama) ?? 0;

  const senyum = (s("mouthSmileLeft") + s("mouthSmileRight")) / 2;
  const rahangBuka = s("jawOpen");
  const alisDalamNaik = s("browInnerUp");
  const alisTurun = (s("browDownLeft") + s("browDownRight")) / 2;
  const mulutTurun = (s("mouthFrownLeft") + s("mouthFrownRight")) / 2;
  const mataLebar = (s("eyeWideLeft") + s("eyeWideRight")) / 2;
  const kerutHidung = (s("noseSneerLeft") + s("noseSneerRight")) / 2;

  const kandidat: Array<{ ekspresi: Ekspresi; confidence: number }> = [];
  if (senyum >= 0.45) {
    kandidat.push({ ekspresi: "smile", confidence: Math.min(1, 0.5 + senyum * 0.5) });
  }
  if (rahangBuka >= 0.4 && alisDalamNaik >= 0.35) {
    const skor = (rahangBuka + alisDalamNaik) / 2;
    kandidat.push({ ekspresi: "surprised", confidence: Math.min(1, 0.5 + skor * 0.5) });
  }
  if (alisTurun >= 0.45 && rahangBuka < 0.25) {
    kandidat.push({ ekspresi: "angry", confidence: Math.min(1, 0.5 + alisTurun * 0.5) });
  }
  if (mulutTurun >= 0.4 && alisDalamNaik >= 0.25) {
    const skor = (mulutTurun + alisDalamNaik) / 2;
    kandidat.push({ ekspresi: "sad", confidence: Math.min(1, 0.5 + skor * 0.5) });
  }
  if (mataLebar >= 0.4 && rahangBuka >= 0.3 && alisDalamNaik >= 0.3) {
    const skor = (mataLebar + rahangBuka + alisDalamNaik) / 3;
    kandidat.push({ ekspresi: "fear", confidence: Math.min(1, 0.5 + skor * 0.5) });
  }
  if (kerutHidung >= 0.45) {
    kandidat.push({ ekspresi: "disgust", confidence: Math.min(1, 0.5 + kerutHidung * 0.5) });
  }

  if (kandidat.length === 0) {
    return { ekspresi: "neutral", confidence: 0.85 };
  }
  kandidat.sort((a, b) => b.confidence - a.confidence);
  return kandidat[0];
}
