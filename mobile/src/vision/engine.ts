/** Engine murni: mengubah hasil deteksi menjadi frame metrik + keputusan alarm. */

import type { AlertLevel, EyeState, FramePayload } from "../types";
import { eyeOpenness, nextEyeState } from "./eyeState";
import { normalizeHeadPose } from "./headPose";
import { DrowsinessDetector } from "./perClos";

export interface FrameInput {
  /** Waktu dalam milidetik (monotonik). */
  t: number;
  left?: number;
  right?: number;
  faceDetected?: boolean;
  yaw?: number;
  pitch?: number;
  roll?: number;
  capturedAt?: string;
  smilingProbability?: number;
}

export interface EngineTick {
  frame: FramePayload;
  eyeState: EyeState;
  level: AlertLevel;
  perclos: number;
  closedMs: number;
}

export class MonitoringEngine {
  private seq = 0;
  private state: EyeState = "open";
  private detector = new DrowsinessDetector();

  push(input: FrameInput): EngineTick {
    const openness = eyeOpenness(input.left, input.right);
    this.state = nextEyeState(this.state, openness);

    // Wajah tidak terdeteksi tidak boleh dihitung sebagai mata tertutup.
    const hasil = this.detector.update(
      input.t,
      input.faceDetected === false ? "open" : this.state,
    );

    const smiling = input.smilingProbability;
    const frame: FramePayload = {
      frame_seq: this.seq++,
      eye_state: this.state,
      face_detected: input.faceDetected !== false,
      head_pose: normalizeHeadPose(input.yaw, input.pitch, input.roll),
      expression: smiling !== undefined && smiling >= 0.5 ? "smile" : "neutral",
      expression_confidence: smiling !== undefined && smiling >= 0 ? smiling : null,
      eye_aspect_ratio: null,
      captured_at: input.capturedAt ?? new Date(input.t).toISOString(),
    };

    return {
      frame,
      eyeState: this.state,
      level: hasil.level,
      perclos: hasil.perclos,
      closedMs: hasil.closedMs,
    };
  }

  get nextSeq(): number {
    return this.seq;
  }

  /** Menyelaraskan nomor frame dengan server setelah reconnect/retry. */
  setNextSeq(nilai: number): void {
    this.seq = Math.max(0, Math.floor(nilai));
  }

  reset(): void {
    this.seq = 0;
    this.state = "open";
    this.detector.reset();
  }
}
