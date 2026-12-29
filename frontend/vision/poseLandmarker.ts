/**
 * Wrapper tipis MediaPipe PoseLandmarker (33 landmark tubuh).
 *
 * Bersifat opsional: bila model `pose_landmarker_lite.task` belum di-vendor
 * atau gagal dimuat, pemanggil dapat tetap menjalankan deteksi wajah saja
 * (`WAJAH_SAJA`) tanpa menghentikan aplikasi.
 */

import type { LandmarkPose } from "./types.js";

export interface HasilPoseLandmarker {
  landmarks?: LandmarkPose[][];
}

export interface OpsiPoseLandmarker {
  baseOptions: {
    modelAssetPath: string;
    delegate: "GPU" | "CPU";
  };
  runningMode: "IMAGE" | "VIDEO";
  numPoses: number;
  minPoseDetectionConfidence?: number;
  minPosePresenceConfidence?: number;
  minTrackingConfidence?: number;
}

export interface PoseLandmarker {
  detectForVideo(video: HTMLVideoElement, timestampMs: number): HasilPoseLandmarker;
  close(): void;
}

interface PoseLandmarkerModul {
  FilesetResolver: {
    forVisionTasks(wasmPath: string): Promise<unknown>;
  };
  PoseLandmarker: {
    createFromOptions(fileset: unknown, options: OpsiPoseLandmarker): Promise<PoseLandmarker>;
  };
}

export interface KonfigurasiMesinPose {
  pathModul: string;
  pathWasm: string;
  pathModel: string;
  gunakanGpu: boolean;
  jumlahPose: number;
  ambangDeteksi: number;
  ambangKehadiran: number;
  ambangPelacakan: number;
}

export const KONFIGURASI_MESIN_POSE_DEFAULT: KonfigurasiMesinPose = {
  pathModul: "/vendor/mediapipe/vision_bundle.mjs",
  pathWasm: "/vendor/mediapipe/wasm",
  pathModel: "/vendor/mediapipe/pose_landmarker_lite.task",
  gunakanGpu: true,
  jumlahPose: 1,
  ambangDeteksi: 0.5,
  ambangKehadiran: 0.5,
  ambangPelacakan: 0.5,
};

export class MesinPose {
  private readonly konfigurasi: KonfigurasiMesinPose;
  private penanda: PoseLandmarker | null = null;
  private delegateAktif: "GPU" | "CPU" = "CPU";

  constructor(konfigurasi: KonfigurasiMesinPose = KONFIGURASI_MESIN_POSE_DEFAULT) {
    this.konfigurasi = konfigurasi;
  }

  get siap(): boolean {
    return this.penanda !== null;
  }

  get delegate(): "GPU" | "CPU" {
    return this.delegateAktif;
  }

  /**
   * Muat WASM dan model PoseLandmarker.
   * Mengembalikan `true` bila berhasil, `false` bila model belum tersedia
   * atau gagal dimuat (sehingga pipeline tetap berjalan di mode wajah).
   */
  async muat(): Promise<boolean> {
    if (this.penanda !== null) return true;

    let modul: PoseLandmarkerModul;
    try {
      modul = (await import(/* @vite-ignore */ this.konfigurasi.pathModul)) as PoseLandmarkerModul;
    } catch {
      return false;
    }

    if (
      typeof modul?.FilesetResolver?.forVisionTasks !== "function" ||
      typeof modul?.PoseLandmarker?.createFromOptions !== "function"
    ) {
      return false;
    }

    let fileset: unknown;
    try {
      fileset = await modul.FilesetResolver.forVisionTasks(this.konfigurasi.pathWasm);
    } catch {
      return false;
    }

    const urutanDelegate: Array<"GPU" | "CPU"> = this.konfigurasi.gunakanGpu
      ? ["GPU", "CPU"]
      : ["CPU"];

    for (const delegate of urutanDelegate) {
      try {
        this.penanda = await modul.PoseLandmarker.createFromOptions(fileset, {
          baseOptions: {
            modelAssetPath: this.konfigurasi.pathModel,
            delegate,
          },
          runningMode: "VIDEO",
          numPoses: this.konfigurasi.jumlahPose,
          minPoseDetectionConfidence: this.konfigurasi.ambangDeteksi,
          minPosePresenceConfidence: this.konfigurasi.ambangKehadiran,
          minTrackingConfidence: this.konfigurasi.ambangPelacakan,
        });
        this.delegateAktif = delegate;
        return true;
      } catch {
        // Coba delegate berikutnya.
      }
    }

    return false;
  }

  /** Jalankan inferensi pose pada satu frame video. */
  deteksi(video: HTMLVideoElement, timestampMs: number): LandmarkPose[] | null {
    if (this.penanda === null || video.readyState < 2 || video.videoWidth === 0) {
      return null;
    }
    try {
      const hasil = this.penanda.detectForVideo(video, timestampMs);
      const pose = hasil.landmarks?.[0];
      return pose && pose.length > 0 ? pose : null;
    } catch {
      return null;
    }
  }

  /** Bebaskan resource GPU/WASM PoseLandmarker. */
  tutup(): void {
    if (this.penanda === null) return;
    try {
      this.penanda.close();
    } catch {
      // Abaikan galat penutupan saat unmount.
    } finally {
      this.penanda = null;
    }
  }
}
