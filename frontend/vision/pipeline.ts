/**
 * Pipeline vision: orkestrasi per-frame dari kamera ke hasil deteksi.
 *
 * Pipeline adalah satu-satunya modul yang tahu tentang `<video>`, timer, dan
 * DOM. Semua perhitungan tetap berada di modul murni (ear / headpose /
 * expression) supaya dapat diuji tanpa kamera.
 *
 * Cattatan sensor penting (SAD 3.1.1):
 *  - `requestAnimationFrame` dihentikan browser ketika tab tidak aktif
 *    (mendapat 0 fps). Karena itu detection loop memakai `setInterval`
 *    bertimer, bukan rAF, dan `visibilitychange` memaksa ulang timestamp agar
 *    inferensi tidak menerima frame berulang.
 *  - Timer throttle browser di tab latar belakang bisa mencapai 1 Hz;
 *    pipeline tetap woke up pada tick lambat itu, tetapi tidak mengirim apa
 *    pun ke server selama tab tidak terlihat.
 *
 * Pipeline tidak mengirim ke backend. Pengirim (WebSocket) disedialkan di
 * lapisan aplikasi, sehingga pipeline dapat diuji dan dipakai ulang tanpa
 * jaringan.
 */

import {
  KlasifikasiEkspresi,
  hitungMetrikEkspresi,
} from "./expression.js";
import {
  KalibrasiEar,
  KlasifikasiMata,
  hitungAmbangTutup,
  hitungEAR,
} from "./ear.js";
import { EstimatorKepala } from "./headpose.js";
import {
  KONFIGURASI_MESIN_WAJAH_DEFAULT,
  MesinWajah,
  KesalahanMesinWajah,
  type KonfigurasiMesinWajah,
} from "./faceLandmarker.js";
import {
  KONFIGURASI_DEFAULT,
  type HasilDeteksi,
  type KonfigurasiDeteksi,
  type Landmark,
} from "./types.js";

// ---------------------------------------------------------------------------
// Status kamera
// ---------------------------------------------------------------------------

/** Status kamera yang dilaporkan ke UI dan ke LAPORAN. */
export type StatusKamera =
  | "IDLE"
  | "MENYIAPKAN"
  | "AKTIF"
  | "TERHIDUP" // kamera hilang saat sesi berjalan (SAD 3.1.1 / Error Guide)
  | "IZIN_DITOLAK"
  | "TIDAK_DIDUKUNG"
  | "GAGAL";

/** Registrar event yang dipakai pipeline. */
export interface PendengarPipeline {
  /** Hasil deteksi tiap frame yang berhasil diproses. */
  padaHasil?: (hasil: HasilDeteksi) => void;
  /** Perubahan status kamera. */
  padaStatus?: (status: StatusKamera, pesan?: string) => void;
  /** Progres kalibrasi baseline EAR (0..1), untuk UI progress bar. */
  padaKalibrasi?: (progres: number) => void;
}

export interface KonfigurasiPipeline {
  /**
   * Interval inferensi dalam milidetik. 33 ms = 30 fps, sesuai spesifikasi
   * sensor minimum SAD 3.1.1 (>= 720p @ 30fps).
   */
  intervalInferensiMs: number;
  /**
   * Bila true, pipeline berhenti mengirim event `padaHasil` ketika
   * document.hidden = true. Default true agar tab latar belakang tidak
   * membanjiri server.
   */
  hentikanSaatTabTersembunyi: boolean;
  /**
   * Pengaman agar `seq` tidak melompat terlalu jauh bila tab sempat
   * tersembunyi lama: bila jarak waktu sejak frame terakhir melebihi nilai
   * ini, counter `seq` disetel ulang agar backend tidak melihat ribuan
   * frame hilang.
   */
  batasJedaFrameMs: number;
  konfigurasiDeteksi: KonfigurasiDeteksi;
  konfigurasiMesinWajah?: KonfigurasiMesinWajah;
}

// ---------------------------------------------------------------------------
// Pipeline
// ---------------------------------------------------------------------------

/** Preset konfigurasi pipeline. */
export function konfigurasiPipelineDefault(
  deteksi: KonfigurasiDeteksi = KONFIGURASI_DEFAULT
): KonfigurasiPipeline {
  return {
    intervalInferensiMs: 33,
    hentikanSaatTabTersembunyi: true,
    batasJedaFrameMs: 5000,
    konfigurasiDeteksi: deteksi,
    konfigurasiMesinWajah: KONFIGURASI_MESIN_WAJAH_DEFAULT,
  };
}

/**
 * Pipeline deteksi real-time.
 *
 * Siklus hidup:
 *   new Pipeline(video, listener, config)
 *     .await mulai()   // minta izin kamera + muat model
 *   ...               // event padaHasil streamed per frame
 *     .berhenti()     // hentikan timer, lepas listener
 *     .tutup()        // bebaskan resource model
 */
export class Pipeline {
  private readonly video: HTMLVideoElement;
  private readonly pendengar: PendengarPipeline;
  private readonly konfigurasi: KonfigurasiPipeline;
  private readonly mesin: MesinWajah;

  private readonly kalibrasiEar: KalibrasiEar;
  private readonly klasifikasiMata: KlasifikasiMata;
  private readonly estimatorKepala: EstimatorKepala;
  private readonly klasifikasiEkspresi: KlasifikasiEkspresi;

  private timer: ReturnType<typeof setInterval> | null = null;
  private readonly padaPerubahanVisibilitas: () => void;

  private seq = 0;
  private timestampInferensiTerakhir = -1;
  private waktuFrameTerakhir = 0;
  private status: StatusKamera = "IDLE";

  constructor(
    video: HTMLVideoElement,
    pendengar: PendengarPipeline = {},
    konfigurasi: KonfigurasiPipeline = konfigurasiPipelineDefault()
  ) {
    this.video = video;
    this.pendengar = pendengar;
    this.konfigurasi = konfigurasi;

    this.mesin = new MesinWajah(konfigurasi.konfigurasiMesinWajah);

    const durasiKalibrasi = konfigurasi.konfigurasiDeteksi.ear.durasiKalibrasiMs;
    const mulaiMs = Date.now();

    this.kalibrasiEar = new KalibrasiEar(konfigurasi.konfigurasiDeteksi.ear, mulaiMs);
    this.klasifikasiMata = new KlasifikasiMata(konfigurasi.konfigurasiDeteksi.ear);
    this.estimatorKepala = new EstimatorKepala(
      konfigurasi.konfigurasiDeteksi.kepala,
      durasiKalibrasi,
      mulaiMs
    );
    this.klasifikasiEkspresi = new KlasifikasiEkspresi(
      konfigurasi.konfigurasiDeteksi.ekspresi,
      durasiKalibrasi,
      mulaiMs
    );

    this.padaPerubahanVisibilitas = () => {
      // Saat tab kembali terlihat, paksa frame baru dengan timestamp baru.
      // Tanpa ini MediaPipe menolak karena timestamp tidak maju.
      this.timestampInferensiTerakhir = -1;
    };
  }

  /** Status kamera terakhir. */
  get statusKamera(): StatusKamera {
    return this.status;
  }

  /** Delegate model yang aktif; "GPU" berarti akselerasi aktif. */
  get delegate(): "GPU" | "CPU" {
    return this.mesin.delegate;
  }

  /** True selama baseline EAR masih terkalibrasi. */
  get sedangKalibrasi(): boolean {
    return this.kalibrasiEar.selesai === false;
  }

  /**
   * Minta izin kamera, muat model, dan mulai loop inferensi.
   *
   * @throws KesalahanMesinWajah bila model gagal dimuat (jalur sudah
   *         ditangani CAMERA_UNAVAILABLE di lapisan aplikasi).
   */
  async mulai(): Promise<void> {
    this.setStatus("MENYIAPKAN");

    // Muat model lebih dulu supaya kegagalan tidak menyisakan stream kamera
    // yang menyala tanpa pemakai.
    try {
      await this.mesin.muat();
    } catch (galat) {
      this.setStatus("GAGAL", pesanDari(galat));
      if (galat instanceof KesalahanMesinWajah) throw galat;
      throw new KesalahanMesinWajah("MUAT_GAGAL", "Gagal tak terduga saat memuat model.", galat);
    }

    // Minta izin dan pasang stream.
    if (!navigator.mediaDevices?.getUserMedia) {
      this.setStatus("TIDAK_DIDUKUNG", "Browser tidak mendukung getUserMedia.");
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: {
          width: { ideal: 1280 },
          height: { ideal: 720 },
          frameRate: { ideal: 30, min: 15 },
          facingMode: "user",
        },
        audio: false,
      });
      this.video.srcObject = stream;
      await this.video.play();
    } catch (galat) {
      const nama = (galat as { name?: string })?.name;
      if (nama === "NotAllowedError" || nama === "SecurityError") {
        this.setStatus("IZIN_DITOLAK", "Izin kamera ditolak oleh pengguna.");
      } else if (nama === "NotFoundError" || nama === "OverconstrainedError") {
        this.setStatus("TIDAK_DIDUKUNG", "Kamera tidak ditemukan atau tidak memenuhi spesifikasi minimum.");
      } else {
        this.setStatus("GAGAL", pesanDari(galat));
      }
      return;
    }

    this.setStatus("AKTIF");
    document.addEventListener("visibilitychange", this.padaPerubahanVisibilitas);
    this.timer = setInterval(() => this.tick(), this.konfigurasi.intervalInferensiMs);
  }

  /** Hentikan loop inferensi dan lepas stream kamera. */
  berhenti(): void {
    if (this.timer !== null) {
      clearInterval(this.timer);
      this.timer = null;
    }
    document.removeEventListener("visibilitychange", this.padaPerubahanVisibilitas);

    // srcObject bertipe MediaProvider | null; kita hanya memperlakukan
    // MediaStream (tipe sebenarnya setelah getUserMedia) sehingga narrowing
    // dilakukan eksplisit.
    const stream: unknown = this.video.srcObject;
    if (isMediaStream(stream)) {
      for (const track of stream.getTracks()) {
        track.stop();
      }
    }
    this.video.srcObject = null;
    this.setStatus("IDLE");
  }

  /** Hentikan dan bebaskan resource model. Idempotent. */
  tutup(): void {
    this.berhenti();
    this.mesin.tutup();
  }

  /** Reset seluruh state deteksi untuk memulai sesi baru. */
  resetSesi(): void {
    const mulaiMs = Date.now();
    this.seq = 0;
    this.waktuFrameTerakhir = 0;
    this.timestampInferensiTerakhir = -1;
    this.kalibrasiEar.reset(mulaiMs);
    this.klasifikasiMata.reset();
    this.estimatorKepala.reset(mulaiMs);
    this.klasifikasiEkspresi.reset(mulaiMs);
  }

  // -------------------------------------------------------------------------
  // Loop internal
  // -------------------------------------------------------------------------

  /** Satu tick inferensi. Dipanggil oleh timer. */
  private tick(): void {
    // TERHIDUP tetap diproses: tick berikutnya memeriksa apakah video kembali
    // mengalir, sehingga kamera yang pulih otomatis kembali AKTIF.
    if (this.status !== "AKTIF" && this.status !== "TERHIDUP") return;

    // Jangan proses apa pun saat tab tersembunyi; timer bisa turun ke 1 Hz.
    if (this.konfigurasi.hentikanSaatTabTersembunyi && typeof document !== "undefined" && document.hidden) {
      return;
    }

    // Deteksi kamera mati: video tidak lagi mengalir.
    if (this.video.readyState < 2) {
      if (this.status !== "TERHIDUP") {
        this.setStatus("TERHIDUP", "Kamera berhenti mengirim frame.");
      }
      return;
    }
    if (this.status === "TERHIDUP") {
      this.setStatus("AKTIF");
    }

    const sekarang = Date.now();
    // Catat waktu frame terakhir; urutan seq dipertahankan agar nomor urut frame
    // dalam sesi tetap monoton naik dan tidak melanggar batasan unik database.
    this.waktuFrameTerakhir = sekarang;

    // Timestamp harus monoton naik; browser memberi ms yang bisa sama pada
    // tab yang cepat, jadi pastikan tetap naik.
    let timestamp = sekarang;
    if (timestamp <= this.timestampInferensiTerakhir) {
      timestamp = this.timestampInferensiTerakhir + 1;
    }
    this.timestampInferensiTerakhir = timestamp;

    // Inferensi dapat gagal pada frame tertentu (blur, oklusi). Perlakukan
    // sebagai kegagalan per-frame, bukan kondisi fatal pipeline.
    let landmark: Landmark[] | null;
    try {
      landmark = this.mesin.deteksi(this.video, timestamp);
    } catch (galat) {
      if (galat instanceof KesalahanMesinWajah && galat.kode === "INFERENSI_GAGAL") {
        return;
      }
      throw galat;
    }

    const hasil = landmark !== null ? this.hitungHasil(landmark, timestamp) : this.hasilTanpaWajah(timestamp);
    this.pendengar.padaHasil?.(hasil);

    if (!this.kalibrasiEar.selesai) {
      this.pendengar.padaKalibrasi?.(this.kalibrasiEar.progres);
    }
  }

  /** Susun HasilDeteksi dari landmark yang valid. */
  private hitungHasil(landmark: Landmark[], timestamp: number): HasilDeteksi {
    const rasioAspek =
      this.video.videoHeight > 0 ? this.video.videoWidth / this.video.videoHeight : 4 / 3;

    // --- EAR + status mata ---
    const ear = hitungEAR(landmark) ?? 0;
    const baseline = this.kalibrasiEar.tambah(ear);
    if (this.kalibrasiEar.selesai) {
      this.klasifikasiMata.tandaiKalibrasiSelesai();
    }
    const baselineEfektif = baseline ?? this.konfigurasi.konfigurasiDeteksi.ear.earMinimum;
    const ambangTutup = hitungAmbangTutup(baselineEfektif, this.konfigurasi.konfigurasiDeteksi.ear);
    const statusMata = this.klasifikasiMata.proses(ear, baselineEfektif, ambangTutup);

    // --- Orientasi kepala ---
    const orientasi = this.estimatorKepala.estimasi(landmark, rasioAspek) ?? {
      yaw: 0,
      pitch: 0,
      roll: 0,
    };

    // --- Ekspresi ---
    const metrikEkspresi = hitungMetrikEkspresi(landmark, rasioAspek);
    const hasilEkspresi = this.klasifikasiEkspresi.klasifikasiDenganConfidence(metrikEkspresi);
    const ekspresi = hasilEkspresi?.ekspresi ?? "neutral";
    const confidenceEkspresi = hasilEkspresi?.confidence ?? 0.5;

    return {
      seq: this.seq++,
      clientTimestamp: timestamp,
      statusMata,
      ear: round3(ear),
      baselineEar: baseline === null ? null : round3(baseline),
      ambangTutup: round3(ambangTutup),
      orientasi,
      ekspresi,
      confidenceEkspresi,
      wajahTerdeteksi: true,
    };
  }

  /** Hasil saat wajah tidak ditemukan (keluar frame). */
  private hasilTanpaWajah(timestamp: number): HasilDeteksi {
    return {
      seq: this.seq++,
      clientTimestamp: timestamp,
      statusMata: "open",
      ear: 0,
      baselineEar: null,
      ambangTutup: this.konfigurasi.konfigurasiDeteksi.ear.earMinimum,
      orientasi: { yaw: 0, pitch: 0, roll: 0 },
      ekspresi: "neutral",
      confidenceEkspresi: 1,
      wajahTerdeteksi: false,
    };
  }

  private setStatus(status: StatusKamera, pesan?: string): void {
    this.status = status;
    this.pendengar.padaStatus?.(status, pesan);
  }
}

function round3(n: number): number {
  return Math.round(n * 1000) / 1000;
}

/** Type guard untuk membedakan MediaStream dari provider lain. */
function isMediaStream(nilai: unknown): nilai is MediaStream {
  return (
    typeof nilai === "object" &&
    nilai !== null &&
    typeof (nilai as { getTracks?: unknown }).getTracks === "function"
  );
}

function pesanDari(galat: unknown): string {
  if (galat instanceof Error) return galat.message;
  return String(galat);
}
