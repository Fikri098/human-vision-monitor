/** Manajemen sesi monitoring. */

import { request } from "./http";
import type { Session } from "../types";

export function daftarSesi(): Promise<{ sessions: Session[] }> {
  return request("/api/v1/sessions");
}

export function buatSesi(judul: string, deskripsi?: string): Promise<Session> {
  return request<Session>("/api/v1/sessions", {
    method: "POST",
    body: deskripsi ? { title: judul, description: deskripsi } : { title: judul },
  });
}

export function hentikanSesi(): Promise<{ status: string }> {
  return request("/api/v1/monitoring/stop", { method: "POST" });
}
