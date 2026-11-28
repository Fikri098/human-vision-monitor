/** Turunan status mata dari probabilitas ML Kit, bukan dari EAR. */

import type { EyeState } from "../types";

export interface EyeThreshold {
  closeBelow: number;
  openAtOrAbove: number;
}

export const DEFAULT_EYE_THRESHOLD: EyeThreshold = {
  closeBelow: 0.25,
  openAtOrAbove: 0.4,
};

/** Ambil probabilitas terkecil dari dua mata; null bila tidak ada data valid. */
export function eyeOpenness(left?: number, right?: number): number | null {
  const kandidat = [left, right].filter(
    (nilai): nilai is number =>
      typeof nilai === "number" && Number.isFinite(nilai) && nilai >= 0 && nilai <= 1,
  );
  if (kandidat.length === 0) return null;
  return Math.min(...kandidat);
}

/**
 * Histeresis: butuh nilai lebih rendah untuk masuk 'closed' dan nilai lebih
 * tinggi untuk keluar dari 'closed', sehingga kedipan tidak menggoyang status.
 */
export function nextEyeState(
  previous: EyeState,
  openness: number | null,
  threshold: EyeThreshold = DEFAULT_EYE_THRESHOLD,
): EyeState {
  if (openness === null) return previous;

  const tengah = (threshold.closeBelow + threshold.openAtOrAbove) / 2;
  if (previous === "closed") {
    if (openness >= threshold.openAtOrAbove) return "open";
    return openness >= tengah ? "squint" : "closed";
  }
  if (openness < threshold.closeBelow) return "closed";
  if (openness < threshold.openAtOrAbove) return "squint";
  return "open";
}
