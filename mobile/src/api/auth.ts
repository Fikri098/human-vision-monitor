/** Endpoint autentikasi Bearer mobile. */

import { request } from "./http";
import type { LoginResponse } from "../types";

export function loginMobile(
  identifier: string,
  password: string,
): Promise<LoginResponse> {
  return request<LoginResponse>("/api/v1/auth/mobile/login", {
    method: "POST",
    authenticated: false,
    retry: false,
    body: { identifier, password },
  });
}

export function refreshMobile(refreshToken: string): Promise<LoginResponse> {
  return request<LoginResponse>("/api/v1/auth/mobile/refresh", {
    method: "POST",
    authenticated: false,
    retry: false,
    body: { refresh_token: refreshToken },
  });
}

export function logoutMobile(refreshToken: string): Promise<{ status: string }> {
  return request<{ status: string }>("/api/v1/auth/mobile/logout", {
    method: "POST",
    retry: false,
    body: { refresh_token: refreshToken },
  });
}

export function statusMobile(): Promise<{
  authenticated: boolean;
  username: string;
  is_admin: boolean;
}> {
  return request("/api/v1/auth/status");
}
