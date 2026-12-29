/**
 * Wrapper MediaPipe FaceLandmarker.
 *
 * Tanggung jawab modul ini hanya lapisan tipis: memuat WASM + model,
 * menjalankan inferensi, dan mengembalikan landmark ternormalisasi.
 * Seluruh logika deteksi (EAR, kepala, ekspresi) berada di modul lain agar
 * tetap murni dan dapat diuji tanpa kamera.
 *
 * Pemuatan dipisah dari inferensi memakai dynamic import terhadap path
 * vendored (`frontend/vendor/mediapipe/`), mengikuti pola zero-build frontend:
 * tidak ada langkah bundling, dan CSP tetap `script-src 'self'`.
 *
 * Isi direktori vendor (lihat frontend/vendor/mediapipe/README.md):
 *   vision_bundle.mjs                       modul ESM
 *   wasm/vision_wasm_internal.{js,wasm}     varian SIMD
 *   wasm/vision_wasm_nosimd_internal.{js,wasm}  fallback tanpa SIMD
 *   face_landmarker.task                    model (float16, ~3,7 MB)
 *
 * Fallback yang disengaja: bila FaceLandmarker gagal dimuat, modul ini
 * melempar `KesalahanMesinWajah` yang ditangani pipeline sebagai status
 * CAMERA_UNAVAILABLE, bukan membuat halaman crash.
 */

import type { Landmark } from "./types.js";

// ---------------------------------------------------------------------------
// Permukaan API MediaPipe yang dipakai (dideklarasikan lokal)
// ---------------------------------------------------------------------------

/** Titik hasil inferensi FaceLandmarker. */
export interface TitikWajah {
  x: number;
  y: number;
  z: number;
}

export interface KategoriBlendshape {
  categoryName: string;
  score: number;
}

export interface MatriksTransformasi {
  rows?: number;
  columns?: number;
  data: Float32Array | number[];
}

export interface HasilFaceLandmarker {
  faceLandmarks?: TitikWajah[][];
  faceBlendshapes?: Array<{ categories?: KategoriBlendshape[] }>;
  facialTransformationMatrixes?: MatriksTransformasi[];
}

export interface HasilDeteksiLengkap {
  landmarks: Landmark[];
  matrix: ArrayLike<number> | null;
  blendshapes: KategoriBlendshape[] | null;
}

/** Opsi untuk konstruktor FaceLandmarker. */
export interface OpsiFaceLandmarker {
  baseOptions: {
    modelAssetPath: string;
    delegate: "GPU" | "CPU";
  };
  runningMode: "IMAGE" | "VIDEO";
  numFaces: number;
  minFaceDetectionConfidence?: number;
  minFacePresenceConfidence?: number;
  minTrackingConfidence?: number;
  outputFaceBlendshapes?: boolean;
  outputFacialTransformationMatrixes?: boolean;
}

export interface FaceLandmarker {
  detectForVideo(
    video: HTMLVideoElement,
    timestampMs: number
  ): HasilFaceLandmarker;
  close(): void;
}

/** MediaPipe mengekspos `FilesetResolver` sebagai objek dengan method statis. */
interface FilesetResolverModul {
  forVisionTasks(wasmPath: string): Promise<unknown>;
}

interface FaceLandmarkerModul {
  FilesetResolver: FilesetResolverModul;
  FaceLandmarker: {
    createFromOptions(
      fileset: unknown,
      options: OpsiFaceLandmarker
    ): Promise<FaceLandmarker>;
  };
}

// ---------------------------------------------------------------------------
// Konfigurasi
// ---------------------------------------------------------------------------

export interface KonfigurasiMesinWajah {
  /**
   * Path modul MediaPipe tasks-vision yang sudah di-vendor.
   * Contoh: "/vendor/mediapipe/vision_bundle.mjs"
   */
  pathModul: string;
  /**
   * Path direktori WASM MediaPipe. Contoh: "/vendor/mediapipe/wasm"
   * Berisi vision_wasm_internal.js dan vision_wasm_internal.wasm.
   */
  pathWasm: string;
  /**
   * Path file .task model FaceLandmarker.
   * Contoh: "/vendor/mediapipe/face_landmarker.task"
   */
  pathModel: string;
  /**
   * GPU lebih cepat tetapi tidak tersedia di semua perangkat dan beberapa
   * driver. Falls back ke CPU otomatis bila GPU gagal.
   */
  gunakanGpu: boolean;
  jumlahWajah: number;
  ambangDeteksi: number;
  ambangKehadiran: number;
  ambangPelacakan: number;
}

/**
 * Path default absolut terhadap root origin. `pathModul` dipakai `import()`
 * dinamis yang resolusinya relatif terhadap file modul terkompilasi
 * (`frontend/dist/vision/`), sementara `pathWasm` dan `pathModel` dipakai
 * MediaPipe via fetch yang resolusinya relatif terhadap dokumen. Memakai path
 * absolut root membuat ketiganya konsisten dari lokasi modul mana pun.
 */
export const KONFIGURASI_MESIN_WAJAH_DEFAULT: KonfigurasiMesinWajah = {
  pathModul: "/vendor/mediapipe/vision_bundle.mjs",
  pathWasm: "/vendor/mediapipe/wasm",
  pathModel: "/vendor/mediapipe/face_landmarker.task",
  gunakanGpu: true,
  jumlahWajah: 1,
  ambangDeteksi: 0.5,
  ambangKehadiran: 0.5,
  ambangPelacakan: 0.5,
};

/** Kesalahan yang sudah dinormalisasi agar UI tidak perlu tahu detail WASM. */
export class KesalahanMesinWajah extends Error {
  readonly kode: "MUAT_GAGAL" | "INFERENSI_GAGAL";

  constructor(kode: "MUAT_GAGAL" | "INFERENSI_GAGAL", pesan: string, sebab?: unknown) {
    super(pesan);
    this.name = "KesalahanMesinWajah";
    this.kode = kode;
    if (sebab !== undefined) {
      (this as { sebab?: unknown }).sebab = sebab;
    }
  }
}

// ---------------------------------------------------------------------------
// Mesin wajah
// ---------------------------------------------------------------------------

/**
 * Pembungkus FaceLandmarker yang:inisialisasi sekali lalu dipakai ulang.
 * Inferensi berjalan sinkron pada thread utama; pemanggil bertanggung jawab
 * membatasi frekuensi (lihat pipeline.ts dan SAD 3.1.1 soal tab throttling).
 */
export class MesinWajah {
  private readonly konfigurasi: KonfigurasiMesinWajah;
  private penanda: FaceLandmarker | null = null;
  private delegateAktif: "GPU" | "CPU" = "CPU";

  constructor(konfigurasi: KonfigurasiMesinWajah = KONFIGURASI_MESIN_WAJAH_DEFAULT) {
    this.konfigurasi = konfigurasi;
  }

  /** True bila inferensi sudah siap dipakai. */
  get siap(): boolean {
    return this.penanda !== null;
  }

  /** Delegate yang benar-benar terpakai setelah fallback. */
  get delegate(): "GPU" | "CPU" {
    return this.delegateAktif;
  }

  /**
   * Muat WASM dan model. Aman dipanggil berkali-kali: pemanggilan kedua
   * setelah berhasil akan diabaikan.
   *
   * @throws KesalahanMesinWajah dengan kode MUAT_GAGAL bila modul, WASM, atau
   *         model tidak dapat diakses.
   */
  async muat(): Promise<void> {
    if (this.penanda !== null) return;

    let modul: FaceLandmarkerModul;
    try {
      modul = (await import(/* @vite-ignore */ this.konfigurasi.pathModul)) as FaceLandmarkerModul;
    } catch (sebab) {
      throw new KesalahanMesinWajah(
        "MUAT_GAGAL",
        `Gagal memuat modul MediaPipe dari "${this.konfigurasi.pathModul}". ` +
          `Jalankan "npm run vendor:mediapipe" bila file vendor belum ada.`,
        sebab
      );
    }

    // Keduanya diekspos sebagai class/objek statis, bukan instance: cek method
    // statisnya supaya kompatibel dengan bentuk ekspor tasks-vision mana pun.
    if (
      typeof modul?.FilesetResolver?.forVisionTasks !== "function" ||
      typeof modul?.FaceLandmarker?.createFromOptions !== "function"
    ) {
      throw new KesalahanMesinWajah(
        "MUAT_GAGAL",
        "Modul MediaPipe termuat tetapi tidak mengekspos FilesetResolver/FaceLandmarker. " +
          "Versi tasks-vision tidak kompatibel."
      );
    }

    let fileset: unknown;
    try {
      fileset = await modul.FilesetResolver.forVisionTasks(this.konfigurasi.pathWasm);
    } catch (sebab) {
      throw new KesalahanMesinWajah(
        "MUAT_GAGAL",
        `Gagal memuat WASM MediaPipe dari "${this.konfigurasi.pathWasm}". ` +
          `Pastikan vision_wasm_internal.js dan .wasm sudah di-vendor.`,
        sebab
      );
    }

    // GPU lebih cepat; bila gagal (driver/browser tanpa dukungan) pakai CPU.
    const urutanDelegate: Array<"GPU" | "CPU"> = this.konfigurasi.gunakanGpu
      ? ["GPU", "CPU"]
      : ["CPU"];

    let galatTerakhir: unknown = null;
    for (const delegate of urutanDelegate) {
      try {
        this.penanda = await modul.FaceLandmarker.createFromOptions(fileset, {
          baseOptions: {
            modelAssetPath: this.konfigurasi.pathModel,
            delegate,
          },
          runningMode: "VIDEO",
          numFaces: this.konfigurasi.jumlahWajah,
          minFaceDetectionConfidence: this.konfigurasi.ambangDeteksi,
          minFacePresenceConfidence: this.konfigurasi.ambangKehadiran,
          minTrackingConfidence: this.konfigurasi.ambangPelacakan,
          outputFaceBlendshapes: true,
          outputFacialTransformationMatrixes: true,
        });
        this.delegateAktif = delegate;
        return;
      } catch (galat) {
        galatTerakhir = galat;
      }
    }

    throw new KesalahanMesinWajah(
      "MUAT_GAGAL",
      "Gagal membuat FaceLandmarker pada delegate GPU maupun CPU.",
      galatTerakhir
    );
  }

  /**
   * Jalankan inferensi pada satu frame video.
   *
   * @param video elemen <video> yang sudah memiliki dimensi valid.
   * @param timestampMs nilai yang harus monoton naik; MediaPipe
   *        memakainya untuk mendeteksi frame berulang.
   * @returns landmark wajah pertama, atau null bila tidak ada wajah terdeteksi.
   * @throws KesalahanMesinWajah dengan kode INFERENSI_GAGAL bila model belum dimuat.
   */
  deteksi(video: HTMLVideoElement, timestampMs: number): Landmark[] | null {
    const lengkap = this.deteksiLengkap(video, timestampMs);
    return lengkap ? lengkap.landmarks : null;
  }

  /**
   * Jalankan inferensi lengkap: mengembalikan landmark, matriks transformasi
   * 3D (4x4 column-major), dan skor blendshape ARKit bila tersedia.
   */
  deteksiLengkap(video: HTMLVideoElement, timestampMs: number): HasilDeteksiLengkap | null {
    if (this.penanda === null) {
      throw new KesalahanMesinWajah(
        "INFERENSI_GAGAL",
        "MesinWajah.deteksi() dipanggil sebelum muat() selesai."
      );
    }

    // Guard: video belum siap. readyState 2 (HAVE_CURRENT_DATA) adalah minimum.
    if (video.readyState < 2 || video.videoWidth === 0) {
      return null;
    }

    let hasil: HasilFaceLandmarker;
    try {
      hasil = this.penanda.detectForVideo(video, timestampMs);
    } catch (sebab) {
      throw new KesalahanMesinWajah(
        "INFERENSI_GAGAL",
        "Inferensi FaceLandmarker gagal untuk frame ini.",
        sebab
      );
    }

    const wajah = hasil.faceLandmarks?.[0];
    if (!wajah || wajah.length === 0) {
      return null;
    }

    const matrix = hasil.facialTransformationMatrixes?.[0]?.data ?? null;
    const blendshapes = hasil.faceBlendshapes?.[0]?.categories ?? null;

    return {
      landmarks: wajah,
      matrix: matrix && matrix.length >= 16 ? matrix : null,
      blendshapes: blendshapes && blendshapes.length > 0 ? blendshapes : null,
    };
  }

  /** Bebaskan resource GPU. Aman dipanggil tanpa `muat()` sebelumnya. */  tutup(): void {
    if (this.penanda === null) return;
    try {
      this.penanda.close();
    } catch {
      // Penutupan yang gagal tidak boleh menggagalkan proses unmount.
    } finally {
      this.penanda = null;
    }
  }
}
