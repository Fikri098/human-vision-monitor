// API client for HumanVisionMonitor (TypeScript)
// Uses the types defined in types.ts

const BASE_URL = typeof window !== "undefined" && window.location.origin.includes(":8000")
  ? ""
  : "http://localhost:8000";

function getCsrfToken(): string | undefined {
  if (typeof document === "undefined") return undefined;
  const match = document.cookie.match(/(?:^|;\s*)hvm_csrf_token=([^;]*)/);
  return match ? decodeURIComponent(match[1]) : undefined;
}

export async function apiFetch(
  endpoint: string,
  init: RequestInit = {}
): Promise<Response> {
  const url = `${BASE_URL}${endpoint}`;
  const headers = new Headers(init.headers || {});
  
  // Attach CSRF token on mutating requests if present
  const method = (init.method || "GET").toUpperCase();
  if (["POST", "PUT", "DELETE", "PATCH"].includes(method)) {
    const csrf = getCsrfToken();
    if (csrf && !headers.has("x-csrf-token")) {
      headers.set("x-csrf-token", csrf);
    }
  }

  const defaults: RequestInit = {
    credentials: "include", // sends cookies (hvm_access_token, hvm_refresh_token, hvm_csrf_token)
    ...init,
    headers,
  };
  return fetch(url, defaults);
}

import * as Types from "./types.js";

async function handleApiError(res: Response, fallback: string): Promise<never> {
  let msg = fallback;
  try {
    const body = await res.json();
    // Blueprint standardized format
    if (body.message) msg = body.message;
    else if (body.detail) msg = body.detail;
  } catch { /* ignore parse errors */ }
  throw new Error(msg);
}

// ---------------------------------------------------------------------------
// Auth & User
// ---------------------------------------------------------------------------

export async function authRegister(payload: Types.RegisterPayload): Promise<Types.LoginResponse> {
  const res = await apiFetch("/api/v1/auth/register", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) return handleApiError(res, "Registration failed");
  return res.json();
}

export async function authLogin(payload: Types.LoginPayload): Promise<Types.LoginResponse> {
  const res = await apiFetch("/api/v1/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) return handleApiError(res, "Login failed");
  return res.json();
}

export async function authMe(): Promise<Types.UserInfo> {
  const res = await apiFetch("/api/v1/auth/me", {
    method: "GET",
  });
  if (!res.ok) return handleApiError(res, "Failed to fetch user");
  return res.json();
}

export async function authStatus(): Promise<Types.AuthStatus> {
  const res = await apiFetch("/api/v1/auth/status", { method: "GET" });
  if (!res.ok) return handleApiError(res, "Failed to fetch auth status");
  return res.json();
}

export async function authRefresh(): Promise<Types.RefreshResponse> {
  const res = await apiFetch("/api/v1/auth/refresh", {
    method: "POST",
  });
  if (!res.ok) return handleApiError(res, "Token refresh failed");
  return res.json();
}

export async function authLogout(): Promise<Types.LogoutResponse> {
  const res = await apiFetch("/api/v1/auth/logout", {
    method: "POST",
  });
  return res.json();
}

// ---------------------------------------------------------------------------
// Sessions
// ---------------------------------------------------------------------------

export async function sessionCreate(payload: Types.CreateSessionPayload): Promise<Types.SessionInfo> {
  const res = await apiFetch("/api/v1/sessions", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) return handleApiError(res, "Failed to create session");
  return res.json();
}

export async function sessionList(): Promise<Types.ListSessionsResponse> {
  const res = await apiFetch("/api/v1/sessions", {
    method: "GET",
  });
  if (!res.ok) return handleApiError(res, "Failed to list sessions");
  return res.json();
}

export async function sessionDetail(sessionId: number): Promise<Types.SessionInfo> {
  const res = await apiFetch(`/api/v1/sessions/${sessionId}`, {
    method: "GET",
  });
  if (!res.ok) return handleApiError(res, "Failed to get session");
  return res.json();
}

export async function sessionDelete(sessionId: number): Promise<{ detail: string }> {
  const res = await apiFetch(`/api/v1/sessions/${sessionId}`, {
    method: "DELETE",
  });
  if (!res.ok) return handleApiError(res, "Failed to end session");
  return res.json();
}

// ---------------------------------------------------------------------------
// Detection
// ---------------------------------------------------------------------------

export async function detectionSubmit(payload: Types.SubmitDetectionPayload): Promise<Types.DetectionResult> {
  const res = await apiFetch("/api/v1/detection-results", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) return handleApiError(res, "Failed to submit detection");
  return res.json();
}

export async function detectionList(sessionId: number): Promise<Types.ListDetectionResultsResponse> {
  const res = await apiFetch(`/api/v1/detection-results?session_id=${sessionId}`, {
    method: "GET",
  });
  if (!res.ok) return handleApiError(res, "Failed to get detection results");
  return res.json();
}

// ---------------------------------------------------------------------------
// Settings
// ---------------------------------------------------------------------------

export async function settingsGet(): Promise<Types.SettingsResponse> {
  const res = await apiFetch("/api/v1/settings", {
    method: "GET",
  });
  if (!res.ok) return handleApiError(res, "Failed to get settings");
  return res.json();
}

export async function settingsUpdate(settings: Types.SettingsMap): Promise<Types.SettingsResponse> {
  const res = await apiFetch("/api/v1/settings", {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(settings),
  });
  if (!res.ok) return handleApiError(res, "Failed to update settings");
  return res.json();
}

// ---------------------------------------------------------------------------
// Reports
// ---------------------------------------------------------------------------

export async function reportSummary(sessionId?: number): Promise<Types.ReportSummaryResponse> {
  const query = sessionId ? `?session_id=${sessionId}` : "";
  const res = await apiFetch(`/api/v1/report/summary${query}`, {
    method: "GET",
  });
  if (!res.ok) return handleApiError(res, "Failed to get report summary");
  return res.json();
}

// ---------------------------------------------------------------------------
// Health & WebSocket Status
// ---------------------------------------------------------------------------

export async function healthCheck(): Promise<Types.HealthCheck> {
  const res = await apiFetch("/health", {
    method: "GET",
  });
  return res.json();
}

export async function wsStatus(): Promise<Types.WsStatus> {
  const res = await apiFetch("/ws/status", {
    method: "GET",
  });
  return res.json();
}
