/**
 * Klasifikasi aktivitas tubuh penuh berbasis landmark MediaPipe Pose (33 titik).
 *
 * Modul ini murni (tanpa DOM) sehingga dapat diuji terpisah dari kamera.
 * Prinsip mode adaptif:
 *  - Bila hanya wajah yang terlihat -> mode `WAJAH_SAJA` (fokus emosi/mata/pose kepala).
 *  - Bila tubuh atas + bawah terlihat -> mode `SELURUH_BADAN` (fokus postur & gerak:
 *    berdiri, duduk, jongkok, berjalan, melambai, angkat tangan, membungkuk, berbaring).
 */

import type {
  AktivitasTubuh,
  KonfigurasiAktivitas,
  LandmarkPose,
  ModeSensor,
} from "./types.js";

/** Indeks landmark standar MediaPipe PoseLandmarker (33 titik). */
export const POSE_LANDMARK = {
  HIDUNG: 0,
  BAHU_KIRI: 11,
  BAHU_KANAN: 12,
  SIKU_KIRI: 13,
  SIKU_KANAN: 14,
  PERGELANGAN_KIRI: 15,
  PERGELANGAN_KANAN: 16,
  PINGGUL_KIRI: 23,
  PINGGUL_KANAN: 24,
  LUTUT_KIRI: 25,
  LUTUT_KANAN: 26,
  KAKI_KIRI: 27,
  KAKI_KANAN: 28,
} as const;

export const KONFIGURASI_AKTIVITAS_DEFAULT: KonfigurasiAktivitas = {
  delayAktivitasMs: 350,
  minVisibilitas: 0.5,
  ambangGerakMelambai: 0.04,
  ambangGerakBerjalan: 0.035,
};

export interface HasilAktivitasTubuh {
  mode: ModeSensor;
  aktivitas: AktivitasTubuh;
  confidence: number;
}

interface SampelGerak {
  t: number;
  tanganKiriX: number;
  tanganKananX: number;
  kakiKiriX: number;
  kakiKananX: number;
  kakiKiriY: number;
  kakiKananY: number;
}

function terlihat(p: LandmarkPose | undefined, minVis: number): p is LandmarkPose {
  if (!p) return false;
  return (p.visibility ?? 1) >= minVis;
}

/**
 * Tentukan mode fokus sensor secara otomatis:
 * - `SELURUH_BADAN` bila bahu, pinggul, dan lutut keduanya cukup terlihat.
 * - `WAJAH_SAJA` selain itu.
 */
export function tentukanModeSensor(
  pose: readonly LandmarkPose[] | null | undefined,
  minVisibilitas: number = KONFIGURASI_AKTIVITAS_DEFAULT.minVisibilitas
): ModeSensor {
  if (!pose || pose.length <= POSE_LANDMARK.LUTUT_KANAN) {
    return "WAJAH_SAJA";
  }

  const bahuOk =
    terlihat(pose[POSE_LANDMARK.BAHU_KIRI], minVisibilitas) &&
    terlihat(pose[POSE_LANDMARK.BAHU_KANAN], minVisibilitas);
  const pinggulOk =
    terlihat(pose[POSE_LANDMARK.PINGGUL_KIRI], minVisibilitas) &&
    terlihat(pose[POSE_LANDMARK.PINGGUL_KANAN], minVisibilitas);
  const lututOk =
    terlihat(pose[POSE_LANDMARK.LUTUT_KIRI], minVisibilitas) &&
    terlihat(pose[POSE_LANDMARK.LUTUT_KANAN], minVisibilitas);

  return bahuOk && pinggulOk && lututOk ? "SELURUH_BADAN" : "WAJAH_SAJA";
}

function rentang(nilai: readonly number[]): number {
  if (nilai.length < 2) return 0;
  let min = nilai[0];
  let max = nilai[0];
  for (let i = 1; i < nilai.length; i++) {
    if (nilai[i] < min) min = nilai[i];
    if (nilai[i] > max) max = nilai[i];
  }
  return max - min;
}

/** Hitung jumlah perubahan arah gerak pada deret posisi 1D (untuk deteksi lambaian). */
function jumlahBalikArah(nilai: readonly number[], eps: number = 0.008): number {
  let arahSebelumnya = 0;
  let balik = 0;
  for (let i = 1; i < nilai.length; i++) {
    const delta = nilai[i] - nilai[i - 1];
    if (Math.abs(delta) < eps) continue;
    const arah = delta > 0 ? 1 : -1;
    if (arahSebelumnya !== 0 && arah !== arahSebelumnya) {
      balik += 1;
    }
    arahSebelumnya = arah;
  }
  return balik;
}

/**
 * Classifier aktivitas tubuh penuh dengan buffer riwayat gerak dan
 * delay stabilisasi berbasis waktu (`delayAktivitasMs`) agar label tidak
 * berkedip akibat noise sesaat.
 */
export class KlasifikasiAktivitasTubuh {
  private konfigurasi: KonfigurasiAktivitas;
  private readonly riwayat: SampelGerak[] = [];
  private readonly jendelaRiwayatMs = 1200;
  private kandidat: AktivitasTubuh = "diam";
  private mulaiKandidatMs: number | null = null;
  private stabil: AktivitasTubuh = "diam";

  constructor(konfigurasi: KonfigurasiAktivitas = KONFIGURASI_AKTIVITAS_DEFAULT) {
    this.konfigurasi = { ...konfigurasi };
  }

  /** Ubah delay gerak / ambang secara dinamis sebelum atau saat sesi berjalan. */
  aturKonfigurasi(parsial: Partial<KonfigurasiAktivitas>): void {
    this.konfigurasi = {
      ...this.konfigurasi,
      ...parsial,
      delayAktivitasMs: Math.max(
        0,
        parsial.delayAktivitasMs ?? this.konfigurasi.delayAktivitasMs
      ),
    };
  }

  get delayAktivitasMs(): number {
    return this.konfigurasi.delayAktivitasMs;
  }

  get aktivitas(): AktivitasTubuh {
    return this.stabil;
  }

  reset(): void {
    this.riwayat.length = 0;
    this.kandidat = "diam";
    this.mulaiKandidatMs = null;
    this.stabil = "diam";
  }

  proses(
    pose: readonly LandmarkPose[] | null | undefined,
    waktuMs: number = Date.now()
  ): HasilAktivitasTubuh {
    const mode = tentukanModeSensor(pose, this.konfigurasi.minVisibilitas);
    if (mode === "WAJAH_SAJA" || !pose) {
      return { mode: "WAJAH_SAJA", aktivitas: "diam", confidence: 0 };
    }

    const bahuKiri = pose[POSE_LANDMARK.BAHU_KIRI];
    const bahuKanan = pose[POSE_LANDMARK.BAHU_KANAN];
    const pinggulKiri = pose[POSE_LANDMARK.PINGGUL_KIRI];
    const pinggulKanan = pose[POSE_LANDMARK.PINGGUL_KANAN];
    const lututKiri = pose[POSE_LANDMARK.LUTUT_KIRI];
    const lututKanan = pose[POSE_LANDMARK.LUTUT_KANAN];
    const tanganKiri = pose[POSE_LANDMARK.PERGELANGAN_KIRI];
    const tanganKanan = pose[POSE_LANDMARK.PERGELANGAN_KANAN];
    const kakiKiri = pose[POSE_LANDMARK.KAKI_KIRI];
    const kakiKanan = pose[POSE_LANDMARK.KAKI_KANAN];

    this.riwayat.push({
      t: waktuMs,
      tanganKiriX: tanganKiri?.x ?? 0.5,
      tanganKananX: tanganKanan?.x ?? 0.5,
      kakiKiriX: kakiKiri?.x ?? 0.5,
      kakiKananX: kakiKanan?.x ?? 0.5,
      kakiKiriY: kakiKiri?.y ?? 0.5,
      kakiKananY: kakiKanan?.y ?? 0.5,
    });
    while (
      this.riwayat.length > 0 &&
      waktuMs - this.riwayat[0].t > this.jendelaRiwayatMs
    ) {
      this.riwayat.shift();
    }

    const midBahuX = (bahuKiri.x + bahuKanan.x) / 2;
    const midBahuY = (bahuKiri.y + bahuKanan.y) / 2;
    const midPinggulX = (pinggulKiri.x + pinggulKanan.x) / 2;
    const midPinggulY = (pinggulKiri.y + pinggulKanan.y) / 2;
    const midLututY = (lututKiri.y + lututKanan.y) / 2;

    const dxTorso = Math.abs(midBahuX - midPinggulX);
    const dyTorso = Math.abs(midPinggulY - midBahuY);
    const panjangTorso = Math.max(0.05, Math.hypot(dxTorso, dyTorso));
    const jarakPinggulLututY = midLututY - midPinggulY;

    const kiriDiAtasBahu =
      terlihat(tanganKiri, this.konfigurasi.minVisibilitas) &&
      tanganKiri.y < bahuKiri.y - 0.03;
    const kananDiAtasBahu =
      terlihat(tanganKanan, this.konfigurasi.minVisibilitas) &&
      tanganKanan.y < bahuKanan.y - 0.03;

    const riwayatTanganKiriX = this.riwayat.map((s) => s.tanganKiriX);
    const riwayatTanganKananX = this.riwayat.map((s) => s.tanganKananX);
    const melambaiKiri =
      kiriDiAtasBahu &&
      rentang(riwayatTanganKiriX) >= this.konfigurasi.ambangGerakMelambai &&
      jumlahBalikArah(riwayatTanganKiriX) >= 1;
    const melambaiKanan =
      kananDiAtasBahu &&
      rentang(riwayatTanganKananX) >= this.konfigurasi.ambangGerakMelambai &&
      jumlahBalikArah(riwayatTanganKananX) >= 1;

    const gerakKaki = Math.max(
      rentang(this.riwayat.map((s) => s.kakiKiriX)),
      rentang(this.riwayat.map((s) => s.kakiKananX)),
      rentang(this.riwayat.map((s) => s.kakiKiriY)),
      rentang(this.riwayat.map((s) => s.kakiKananY))
    );

    // Klasifikasi kandidat frame ini (urutan prioritas dari gerak spesifik -> postur).
    let kandidatBaru: AktivitasTubuh = "berdiri";
    let confidence = 0.75;

    if (melambaiKiri || melambaiKanan) {
      kandidatBaru = "melambai";
      confidence = 0.9;
    } else if (dxTorso > dyTorso * 1.15) {
      kandidatBaru = "berbaring";
      confidence = 0.85;
    } else if (dxTorso > dyTorso * 0.55) {
      kandidatBaru = "membungkuk";
      confidence = 0.8;
    } else if (kiriDiAtasBahu || kananDiAtasBahu) {
      kandidatBaru = "angkat_tangan";
      confidence = 0.85;
    } else if (gerakKaki >= this.konfigurasi.ambangGerakBerjalan && this.riwayat.length >= 4) {
      kandidatBaru = "berjalan";
      confidence = 0.82;
    } else if (jarakPinggulLututY < panjangTorso * 0.25) {
      kandidatBaru = "jongkok";
      confidence = 0.82;
    } else if (jarakPinggulLututY < panjangTorso * 0.55) {
      kandidatBaru = "duduk";
      confidence = 0.8;
    } else {
      kandidatBaru = "berdiri";
      confidence = 0.8;
    }

    // Terapkan delay stabilisasi gerak (histeresis berbasis waktu).
    if (kandidatBaru === this.kandidat) {
      if (this.mulaiKandidatMs === null) {
        this.mulaiKandidatMs = waktuMs;
      }
    } else {
      this.kandidat = kandidatBaru;
      this.mulaiKandidatMs = waktuMs;
    }

    if (
      this.mulaiKandidatMs !== null &&
      waktuMs - this.mulaiKandidatMs >= this.konfigurasi.delayAktivitasMs
    ) {
      this.stabil = this.kandidat;
    }

    return { mode: "SELURUH_BADAN", aktivitas: this.stabil, confidence };
  }
}
