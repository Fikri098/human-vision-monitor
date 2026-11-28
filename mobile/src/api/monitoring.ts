/** Upload batch metrik turunan. Frame mentah tidak pernah dikirim. */

import { request } from "./http";
import type { FramePayload } from "../types";

export interface HasilBatch {
  status: string;
  session_id: number;
  accepted: number;
  skipped: number;
  next_frame_seq: number;
}

export function kirimFrame(
  sessionId: number,
  frames: FramePayload[],
): Promise<HasilBatch> {
  return request<HasilBatch>("/api/v1/mobile/monitoring/frames", {
    method: "POST",
    body: { session_id: sessionId, frames },
  });
}

/** Nomor frame terakhir pada sesi yang dipakai ulang setelah app restart. */
export async function seqTerakhir(sessionId: number): Promise<number> {
  const hasil = await request<{ results: Array<{ frame_seq: number }> }>(
    `/api/v1/detection-results?session_id=${sessionId}`,
  );
  return hasil.results.reduce((maks, baris) => Math.max(maks, baris.frame_seq), -1);
}
