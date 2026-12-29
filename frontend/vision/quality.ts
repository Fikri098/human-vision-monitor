/**
 * Analisis kualitas sinyal visual (kecerahan/luminansi) tanpa menyimpan citra.
 * Hanya menghitung rata-rata luminansi relatif Rec. 709 di memori lalu membuang
 * sampel piksel seketika (selaras dengan prinsip Privacy by Design).
 */

export type LevelKualitasCahaya =
  | "TERLALU_GELAP"
  | "REDUP"
  | "BAIK"
  | "TERLALU_TERANG";

export interface KualitasSinyal {
  /** Rata-rata luminansi relatif 0..255. */
  luminansi: number;
  level: LevelKualitasCahaya;
  pesan: string;
}

/**
 * Hitung rata-rata luminansi relatif (Rec. 709) dari buffer RGBA.
 * @returns nilai 0..255, atau 0 bila buffer kosong.
 */
export function hitungLuminansiRataRata(rgba: ArrayLike<number>): number {
  const jumlahPiksel = Math.floor(rgba.length / 4);
  if (jumlahPiksel <= 0) return 0;

  let total = 0;
  for (let i = 0; i < jumlahPiksel * 4; i += 4) {
    total += 0.2126 * rgba[i] + 0.7152 * rgba[i + 1] + 0.0722 * rgba[i + 2];
  }
  return Math.round((total / jumlahPiksel) * 10) / 10;
}

/** Evaluasi kelayakan pencahayaan untuk deteksi wajah real-time. */
export function evaluasiKualitasSinyal(luminansi: number): KualitasSinyal {
  const l = Math.max(0, Math.min(255, Math.round(luminansi * 10) / 10));
  if (l < 35) {
    return {
      luminansi: l,
      level: "TERLALU_GELAP",
      pesan: "Pencahayaan terlalu gelap; akurasi deteksi dapat menurun.",
    };
  }
  if (l < 70) {
    return {
      luminansi: l,
      level: "REDUP",
      pesan: "Pencahayaan cukup redup; disarankan menambah cahaya depan.",
    };
  }
  if (l > 235) {
    return {
      luminansi: l,
      level: "TERLALU_TERANG",
      pesan: "Pencahayaan terlalu terang (overexposed); kurangi silau lampu.",
    };
  }
  return {
    luminansi: l,
    level: "BAIK",
    pesan: "Pencahayaan baik untuk deteksi wajah.",
  };
}
