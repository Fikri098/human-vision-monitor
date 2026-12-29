#!/usr/bin/env node
/**
 * Skrip vendor dependensi MediaPipe untuk frontend tanpa bundler.
 *
 * Menyalin modul ESM dan WASM dari paket npm, lalu mengunduh model
 * FaceLandmarker. Aman diulang: berkas yang sudah ada tidak diunduh ulang
 * kecuali FORCE=1 diset.
 */

"use strict";

const fs = require("node:fs");
const path = require("node:path");
const { spawnSync } = require("node:child_process");

const DI_WINDOWS = process.platform === "win32";

/**
 * Jalankan perintah eksternal.
 *
 * Node >= 18.20.2 / 20.12.2 memblokir spawn tanpa `shell` terhadap berkas
 * `.cmd` di Windows (perbaikan CVE-2024-27980), sehingga `npm.cmd` gagal
 * dengan EINVAL. Karena itu di Windows perintah dijalankan lewat shell.
 */
function jalankan(executable, args, opsi = {}) {
  const hasil = DI_WINDOWS
    ? spawnSync([executable, ...args].join(" "), { stdio: "inherit", shell: true, ...opsi })
    : spawnSync(executable, args, { stdio: "inherit", ...opsi });

  if (hasil.error) {
    throw new Error(`Gagal menjalankan ${executable}: ${hasil.error.message}`);
  }
  if (hasil.status !== 0) {
    throw new Error(`${executable} keluar dengan kode ${hasil.status}`);
  }
}

const VERSI_PAKET = "@mediapipe/tasks-vision@1.0.1";
const URL_MODEL =
  "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task";
const URL_MODEL_POSE =
  "https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task";

const AKAR = path.resolve(__dirname, "..");
const TUJUAN = path.join(AKAR, "frontend", "vendor", "mediapipe");
const TUJUAN_WASM = path.join(TUJUAN, "wasm");
const MODUL_SUMBER = path.join(
  AKAR,
  "node_modules",
  "@mediapipe",
  "tasks-vision"
);

const BERKAS_MODUL = ["vision_bundle.mjs"];
const BERKAS_WASM = [
  "vision_wasm_internal.js",
  "vision_wasm_internal.wasm",
  "vision_wasm_nosimd_internal.js",
  "vision_wasm_nosimd_internal.wasm",
];

function log(pesan) {
  process.stdout.write(`${pesan}\n`);
}

function salin(sumber, tujuan) {
  fs.copyFileSync(sumber, tujuan);
  const ukuran = (fs.statSync(tujuan).size / 1024 / 1024).toFixed(2);
  log(`  disalin  ${path.relative(AKAR, tujuan)} (${ukuran} MB)`);
}

function unduhSatuModel(namaFile, url) {
  const tujuan = path.join(TUJUAN, namaFile);
  const paksa = process.env.FORCE === "1";

  if (fs.existsSync(tujuan) && !paksa) {
    log(`  dilewati ${namaFile} (sudah ada; set FORCE=1 untuk mengulang)`);
    return;
  }

  log(`  mengunduh ${namaFile} ...`);
  // -f membuat curl keluar non-nol saat HTTP error.
  jalankan("curl", ["-fL", "--retry", "3", "-o", tujuan, url]);
  const ukuran = (fs.statSync(tujuan).size / 1024 / 1024).toFixed(2);
  log(`  terunduh ${namaFile} (${ukuran} MB)`);
}

function unduhModel() {
  unduhSatuModel("face_landmarker.task", URL_MODEL);
  unduhSatuModel("pose_landmarker_lite.task", URL_MODEL_POSE);
}

function main() {
  log(`Menyiapkan dependensi MediaPipe di ${path.relative(AKAR, TUJUAN)}`);

  log(`Memasang ${VERSI_PAKET} ...`);
  jalankan("npm", ["install", "--no-save", VERSI_PAKET], { cwd: AKAR });

  if (!fs.existsSync(MODUL_SUMBER)) {
    throw new Error(`Paket tidak ditemukan di ${MODUL_SUMBER}`);
  }

  fs.mkdirSync(TUJUAN_WASM, { recursive: true });

  log("Menyalin modul dan WASM:");
  for (const nama of BERKAS_MODUL) {
    salin(path.join(MODUL_SUMBER, nama), path.join(TUJUAN, nama));
  }
  for (const nama of BERKAS_WASM) {
    salin(path.join(MODUL_SUMBER, "wasm", nama), path.join(TUJUAN_WASM, nama));
  }

  log("Mengunduh model:");
  unduhModel();

  log("Selesai. Verifikasi CSP dan Content-Type pada server (lihat README.md).");
}

try {
  main();
} catch (galat) {
  process.stderr.write(`Gagal: ${galat.message}\n`);
  process.exit(1);
}
