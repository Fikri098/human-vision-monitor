/**
 * Tipe inti Vision Engine — HumanVisionMonitor.
 * Acuan: Software_Architecture_Document.docx (3.1 pipeline sensor,
 * 3.1.4 EAR adaptif, head pose) dan Error_Handling_Resilience_Guide.docx.
 *
 * Konvensi koordinat:
 *  - Landmark MediaPipe normalisasi [0..1] terhadap lebar/tinggi video.
 *  - Sumbu z negatif = menjauh dari kamera (MediaPipe mengonvensi ini).
 */

// ---------------------------------------------------------------------------
// Landmark
// ---------------------------------------------------------------------------

/** Satu titik landmark facial: x,y ternormalisasi + z relatif. */
export interface Landmark {
  x: number;
  y: number;
  z: number;
}

/** Indeks landmark MediaPipe FaceMesh yang dipakai modul ini. */
export const LANDMARK = {
  // Mata
  MATA_KANAN: [33, 160, 158, 133, 153, 144] as const,
  MATA_KIRI: [362, 385, 387, 263, 373, 380] as const,

  // Ujung sudut mata (untuk orientasi kepala / roll)
  MATA_KANAN_UJUNG: 33,
  MATA_KIRI_UJUNG: 263,

  // Nasal & wajah
  HIDUNG: 1,
  HIDUNG_UJUNG: 2,
  DAGU: 152,
  DAHI: 10,
  PIPI_KIRI: 234,
  PIPI_KANAN: 454,
  MULUT_KIRI: 61,
  MULUT_KANAN: 291,
  MULUT_ATAS: 13,
  MULUT_BAWAH: 14,

  // Alis (untuk ekspresi)
  ALIS_KIRI_1: 46,
  ALIS_KIRI_2: 53,
  ALIS_KANAN_1: 276,
  ALIS_KANAN_2: 283,
} as const;

// ---------------------------------------------------------------------------
// Hasil deteksi per frame
// ---------------------------------------------------------------------------

/** Status mata sesuai enum OpenAPI (api/openapi.yaml). */
export type StatusMata = "open" | "closed" | "squint";

/**
 * Ekspresi rule-based; `neutral` dipakai saat ambang tidak terpenuhi.
 * Label memakai bahasa Inggris agar identik dengan kontrak API/OpenAPI
 * (`neutral | smile | surprised | angry`).
 */
export type Ekspresi =
  | "neutral"
  | "smile"
  | "surprised"
  | "angry"
  | "sad"
  | "fear"
  | "disgust";

/** Orientasi kepala dalam derajat. */
export interface OrientasiKepala {
  yaw: number;
  pitch: number;
  roll: number;
}

/** Satu titik landmark tubuh (MediaPipe Pose 33 titik). */
export interface LandmarkPose extends Landmark {
  visibility?: number;
}

/** Mode fokus sensor berdasarkan apa yang terlihat kamera. */
export type ModeSensor = "WAJAH_SAJA" | "SELURUH_BADAN";

/** Klasifikasi aktivitas tubuh saat mode seluruh badan aktif. */
export type AktivitasTubuh =
  | "diam"
  | "berdiri"
  | "duduk"
  | "jongkok"
  | "berjalan"
  | "melambai"
  | "angkat_tangan"
  | "membungkuk"
  | "berbaring";

/** Paket data turunan satu frame — inilah yang dikirim ke backend. */
export interface HasilDeteksi {
  /** Nomor urut frame dalam sesi; mendeteksi frame hilang (lihat API spec 5.2). */
  seq: number;
  /** Waktu lokal klien saat frame diambil — hanya metadata, jam server yang otoritatif. */
  clientTimestamp: number;
  statusMata: StatusMata;
  /** EAR mentah frame ini (sebelum hysteresis). */
  ear: number;
  /** Baseline EAR hasil kalibrasi sesi; null selama masa kalibrasi. */
  baselineEar: number | null;
  /** Ambang tertutup yang sedang berlaku (baseline x faktor). */
  ambangTutup: number;
  orientasi: OrientasiKepala;
  ekspresi: Ekspresi;
  /** Keyakinan klasifikasi ekspresi (0..1). */
  confidenceEkspresi: number;
  /** false bila landmark tidak ditemukan (wajah keluar frame). */
  wajahTerdeteksi: boolean;
  /** Mode fokus sensor: wajah saja (emosi/mata) atau seluruh badan (aktivitas). */
  modeSensor?: ModeSensor;
  /** Aktivitas tubuh terdeteksi saat mode SELURUH_BADAN aktif. */
  aktivitasTubuh?: AktivitasTubuh | null;
}

// ---------------------------------------------------------------------------
// Konfigurasi ambang
// ---------------------------------------------------------------------------

/** Konfigurasi detektor mata. Default mengikuti ambang SAD 3.1.4. */
export interface KonfigurasiEar {
  /** Panjang kalibrasi baseline di awal sesi (ms). Rekomendasi 5–10 detik. */
  durasiKalibrasiMs: number;
  /**
   * Faktor ambang tertutup relatif terhadap baseline.
   * SAD 3.1.4: ambang adaptif = baseline - 20%.
   */
  faktorAmbangTutup: number;
  /** Histeresis: jumlah frame berturut-turut sebelum status mata berubah. */
  histeresisFrame: number;
  /** Histeresis berbasis waktu (ms) agar stabil lintas FPS perangkat. */
  histeresisMs?: number;
  /** Batas bawah/d atas EAR agar ambang tidak divergen pada baseline buruk. */
  earMinimum: number;
  earMaksimum: number;
  /** Batas rasio EAR terhadap baseline agar 'squint' tidak memicu terlalu cepat. */
  rasioSquint: number;
}

/** Konfigurasi orientasi kepala. Default: yaw ±15°, pitch +15°/−10°. */
export interface KonfigurasiKepala {
  ambangYaw: number;
  ambangPitchAtas: number;
  ambangPitchBawah: number;
  /** Roll hanya dilaporkan sebagai metadata, tidak dipakai untuk alarm. */
  ambangRoll: number;
}

/** Konfigurasi ekspresi rule-based. */
export interface KonfigurasiEkspresi {
  /** Rasio lebar mulut terhadap baseline untuk menandai senyum. */
  ambangSenyum: number;
  /** Kenaikan alis terhadap baseline untuk menandai terkejut. */
  ambangAlisNaik: number;
  /** Penutupan mulut relatif baseline + alis turun untuk menandai kesal. */
  ambangMulutTertutup: number;
  ambangAlisTurun: number;
}

/** Konfigurasi deteksi aktivitas tubuh penuh & delay gerak. */
export interface KonfigurasiAktivitas {
  /** Delay (ms) sebelum perubahan aktivitas tubuh dianggap stabil. */
  delayAktivitasMs: number;
  /** Batas minimum visibilitas landmark pose (0..1). */
  minVisibilitas: number;
  /** Ambang perubahan posisi horizontal pergelangan tangan untuk deteksi melambai. */
  ambangGerakMelambai: number;
  /** Ambang gerak pergelangan kaki untuk deteksi berjalan. */
  ambangGerakBerjalan: number;
}

export interface KonfigurasiDeteksi {
  ear: KonfigurasiEar;
  kepala: KonfigurasiKepala;
  ekspresi: KonfigurasiEkspresi;
  aktivitas?: KonfigurasiAktivitas;
}

/** Nilai default — semua dapat diubah lewat Settings (BAB VI 6.3). */
export const KONFIGURASI_DEFAULT: KonfigurasiDeteksi = {
  ear: {
    durasiKalibrasiMs: 7000,
    faktorAmbangTutup: 0.8,
    histeresisFrame: 2,
    histeresisMs: 150,
    earMinimum: 0.05,
    earMaksimum: 0.45,
    rasioSquint: 0.9,
  },
  kepala: {
    ambangYaw: 15,
    ambangPitchAtas: 15,
    ambangPitchBawah: -10,
    ambangRoll: 20,
  },
  ekspresi: {
    ambangSenyum: 1.25,
    ambangAlisNaik: 0.012,
    ambangMulutTertutup: 0.6,
    ambangAlisTurun: -0.006,
  },
  aktivitas: {
    delayAktivitasMs: 350,
    minVisibilitas: 0.5,
    ambangGerakMelambai: 0.04,
    ambangGerakBerjalan: 0.035,
  },
};
