/** Penyimpanan token mobile. Tidak memakai cookie web sama sekali. */

import * as SecureStore from "expo-secure-store";

import type { AuthUser } from "../types";

const KUNCI_AKS = "hvm_mobile_access";
const KUNCI_REFRESH = "hvm_mobile_refresh";
const KUNCI_PENGGUNA = "hvm_mobile_user";

export interface TokenTersimpan {
  access_token: string;
  refresh_token: string;
}

export async function bacaToken(): Promise<TokenTersimpan | null> {
  const [access, refresh] = await Promise.all([
    SecureStore.getItemAsync(KUNCI_AKS),
    SecureStore.getItemAsync(KUNCI_REFRESH),
  ]);
  if (!access || !refresh) return null;
  return { access_token: access, refresh_token: refresh };
}

export async function simpanToken(token: TokenTersimpan): Promise<void> {
  await Promise.all([
    SecureStore.setItemAsync(KUNCI_AKS, token.access_token),
    SecureStore.setItemAsync(KUNCI_REFRESH, token.refresh_token),
  ]);
}

export async function hapusToken(): Promise<void> {
  await Promise.all([
    SecureStore.deleteItemAsync(KUNCI_AKS),
    SecureStore.deleteItemAsync(KUNCI_REFRESH),
    SecureStore.deleteItemAsync(KUNCI_PENGGUNA),
  ]);
}

export async function bacaUser(): Promise<AuthUser | null> {
  const mentah = await SecureStore.getItemAsync(KUNCI_PENGGUNA);
  if (!mentah) return null;
  try {
    return JSON.parse(mentah) as AuthUser;
  } catch {
    return null;
  }
}

export async function simpanUser(user: AuthUser): Promise<void> {
  await SecureStore.setItemAsync(KUNCI_PENGGUNA, JSON.stringify(user));
}
