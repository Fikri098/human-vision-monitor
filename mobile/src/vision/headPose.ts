/** Adapter sudut kepala ML Kit (derajat) ke format metrik backend. */

import type { HeadPose } from "../types";

const clampAngle = (nilai: number): number =>
  Math.max(-90, Math.min(90, Math.round(nilai * 10) / 10));

/** ML Kit memakai derajat; kembalikan null bila ketiga sudut tidak valid. */
export function normalizeHeadPose(
  yaw?: number,
  pitch?: number,
  roll?: number,
): HeadPose | null {
  const nilai = [yaw, pitch, roll].filter(
    (sudut): sudut is number => typeof sudut === "number" && Number.isFinite(sudut),
  );
  if (nilai.length < 3) return null;
  return { yaw: clampAngle(yaw as number), pitch: clampAngle(pitch as number), roll: clampAngle(roll as number) };
}
