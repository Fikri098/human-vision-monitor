// Terjemahan label ekspresi & status mata ke Bahasa Indonesia.
// Konteks: frontend/app.js dan dashboard menampilkan nilai ini ke pengguna.
// Nilai kunci di bawah ini SEPATUHnya identik dengan kontrak API/OpenAPI
// (neutral | smile | surprised | angry | sad | fear | disgust) agar data historis
// dan laporan tetap tidak rusak.
export const EKSPRESI_LABEL = {
  neutral: "Netral",
  smile: "Senyum",
  surprised: "Terkejut",
  angry: "Marah",
  sad: "Sedih",
  fear: "Takut",
  disgust: "Jijik",
};

// Terjemahan status mata
export const STATUS_MATA_LABEL = {
  open: "Terbuka",
  closed: "Tertutup",
  squint: "Menyipit",
};

// Konfigurasi alarm kantuk (rule-of-thumb, bisa di-settings UI kemudian)
export const KANTUK_CONFIG = {
  // Abaikan selama kalibrasi berlangsung (ms)
  ignoreDuringCalibrasiMs: 7000,
  // Mata tertutup minimal (ms) sebelum memicu peringatan awal
  minimalTertutupMs: 1500,
  // Cooldown antar peringatan (ms) agar tidak berbunyi terus
  cooldownMs: 5000,
  // PERCLOS ambang (persentase frame tertutup di jendela 30 detik)
  percclosAmbang: 0.35,
};