/** Event dan ringkasan drowsiness. */

import { request } from "./http";
import type { AlertLevel, DrowsinessEvent, DrowsinessSummary } from "../types";

export function catatEvent(
  sessionId: number,
  level: Exclude<AlertLevel, "NONE">,
): Promise<DrowsinessEvent> {
  const query = `session_id=${sessionId}&event_type=${level}&level=${level}`;
  return request<DrowsinessEvent>(`/api/v1/drowsiness/events?${query}`, {
    method: "POST",
  });
}

export function akuiEvent(eventId: number): Promise<{ acknowledged: boolean }> {
  return request(`/api/v1/drowsiness/acknowledge?event_id=${eventId}`, {
    method: "POST",
  });
}

export function ringkasanSesi(sessionId: number): Promise<DrowsinessSummary> {
  return request(`/api/v1/drowsiness/summary?session_id=${sessionId}`);
}
