/** Klien HTTP Bearer: refresh single-flight dan retry 401 tepat satu kali. */

import { API_URL, REQUEST_TIMEOUT_MS } from "../config";
import { bacaToken, hapusToken, simpanToken } from "../auth/tokens";

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

interface OpsiRequest {
  method?: "GET" | "POST" | "DELETE";
  body?: unknown;
  /** Login dan refresh tidak boleh mengirim access token lama. */
  authenticated?: boolean;
  /** Force nonaktifkan retry (dipakai endpoint refresh itu sendiri). */
  retry?: boolean;
  headers?: Record<string, string>;
}

type PendengarAuthExpired = () => void;
let pendengarAuthExpired: PendengarAuthExpired | null = null;

export function setAuthExpiredListener(fn: PendengarAuthExpired | null): void {
  pendengarAuthExpired = fn;
}

let refreshBerjalan: Promise<boolean> | null = null;

async function refreshSekali(): Promise<boolean> {
  if (!refreshBerjalan) {
    refreshBerjalan = (async () => {
      const token = await bacaToken();
      if (!token?.refresh_token) return false;
      try {
        const controller = new AbortController();
        const timer = setTimeout(
          () => controller.abort(),
          REQUEST_TIMEOUT_MS,
        ) as ReturnType<typeof setTimeout>;
        let respons: Response;
        try {
          respons = await fetch(`${API_URL}/api/v1/auth/mobile/refresh`, {
            method: "POST",
            headers: {
              Accept: "application/json",
              "Content-Type": "application/json",
            },
            body: JSON.stringify({ refresh_token: token.refresh_token }),
            signal: controller.signal,
          });
        } finally {
          clearTimeout(timer);
        }
        if (!respons.ok) return false;
        const data = (await respons.json()) as {
          access_token: string;
          refresh_token: string;
        };
        if (!data.access_token || !data.refresh_token) return false;
        await simpanToken({
          access_token: data.access_token,
          refresh_token: data.refresh_token,
        });
        return true;
      } catch {
        return false;
      }
    })().finally(() => {
      refreshBerjalan = null;
    });
  }
  return refreshBerjalan;
}

async function bacaPesan(respons: Response): Promise<{ code: string; message: string }> {
  try {
    const data = (await respons.json()) as {
      code?: string;
      message?: string;
      detail?: string;
    };
    return {
      code: data.code ?? `HTTP_${respons.status}`,
      message: data.message ?? data.detail ?? "Permintaan ditolak server",
    };
  } catch {
    return { code: `HTTP_${respons.status}`, message: "Permintaan ditolak server" };
  }
}

async function fetchSekali(
  path: string,
  opsi: OpsiRequest,
  token: string | null,
): Promise<Response> {
  const headers: Record<string, string> = {
    Accept: "application/json",
    ...opsi.headers,
  };
  if (opsi.body !== undefined) headers["Content-Type"] = "application/json";
  if (token) headers.Authorization = `Bearer ${token}`;

  const controller = new AbortController();
  const timer = setTimeout(
    () => controller.abort(),
    REQUEST_TIMEOUT_MS,
  ) as ReturnType<typeof setTimeout>;
  try {
    return await fetch(`${API_URL}${path}`, {
      method: opsi.method ?? "GET",
      headers,
      body: opsi.body === undefined ? undefined : JSON.stringify(opsi.body),
      signal: controller.signal,
    });
  } finally {
    clearTimeout(timer);
  }
}

/** Satu titik masuk untuk semua endpoint API mobile. */
export async function request<T>(path: string, opsi: OpsiRequest = {}): Promise<T> {
  const pakaiAuth = opsi.authenticated !== false;
  const tersimpan = pakaiAuth ? await bacaToken() : null;
  let token = tersimpan?.access_token ?? null;

  try {
    let respons = await fetchSekali(path, opsi, token);

    if (respons.status === 401 && token && pakaiAuth && opsi.retry !== false) {
      const berhasil = await refreshSekali();
      if (berhasil) {
        token = (await bacaToken())?.access_token ?? null;
        respons = await fetchSekali(path, opsi, token);
      } else {
        await hapusToken();
        pendengarAuthExpired?.();
      }
    }

    if (!respons.ok) {
      const { code, message } = await bacaPesan(respons);
      throw new ApiError(respons.status, code, message);
    }
    return (await respons.json()) as T;
  } catch (error) {
    if (error instanceof ApiError) throw error;
    throw new ApiError(0, "NETWORK", "Tidak dapat terhubung ke server");
  }
}
