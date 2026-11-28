/** Konfigurasi runtime klien Android. */

const DEFAULT_API_URL = "http://10.0.2.2:8000";

/** Alamat API. Untuk perangkat fisik, set EXPO_PUBLIC_API_URL ke IP LAN yang reachable. */
export const API_URL = (
  process.env.EXPO_PUBLIC_API_URL ?? DEFAULT_API_URL
).replace(/\/+$/, "");

export const APP_VERSION = "0.1.0";

/** Jumlah frame per batch saat upload metrik. Batas server: 500 frame. */
export const BATCH_SIZE = 25;

/** Target frekuensi sampling deteksi (bukan fps kamera mentah). */
export const TARGET_SAMPLE_MS = 200;

/** Timeout permintaan jaringan dalam milidetik. */
export const REQUEST_TIMEOUT_MS = 15_000;
