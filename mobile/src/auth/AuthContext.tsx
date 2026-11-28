/** Sesi autentikasi mobile berbasis Bearer + SecureStore. */

import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";

import { loginMobile, logoutMobile, statusMobile } from "../api/auth";
import { ApiError, setAuthExpiredListener } from "../api/http";
import type { AuthUser } from "../types";
import { bacaToken, bacaUser, hapusToken, simpanToken, simpanUser } from "./tokens";

type StatusAuth = "loading" | "signedIn" | "signedOut";

interface NilaiAuth {
  status: StatusAuth;
  user: AuthUser | null;
  signIn: (identifier: string, password: string) => Promise<void>;
  signOut: () => Promise<void>;
}

const KonteksAuth = createContext<NilaiAuth | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [status, setStatus] = useState<StatusAuth>("loading");
  const [user, setUser] = useState<AuthUser | null>(null);

  useEffect(() => {
    let aktif = true;
    setAuthExpiredListener(() => {
      if (!aktif) return;
      setUser(null);
      setStatus("signedOut");
    });

    (async () => {
      const token = await bacaToken();
      if (!token) {
        if (aktif) setStatus("signedOut");
        return;
      }
      try {
        const hasil = await statusMobile();
        if (!aktif) return;
        if (!hasil.authenticated) throw new ApiError(401, "AUTH_001", "Sesi berakhir");
        const info = { username: hasil.username, is_admin: hasil.is_admin };
        await simpanUser(info);
        if (aktif) {
          setUser(info);
          setStatus("signedIn");
        }
      } catch (error) {
        if (!aktif) return;
        const pengguna = await bacaUser();
        const offline = error instanceof ApiError && error.code === "NETWORK";
        if (offline && pengguna) {
          setUser(pengguna);
          setStatus("signedIn");
        } else {
          await hapusToken();
          setUser(null);
          setStatus("signedOut");
        }
      }
    })();

    return () => {
      aktif = false;
      setAuthExpiredListener(null);
    };
  }, []);

  const signIn = useCallback(async (identifier: string, password: string) => {
    const hasil = await loginMobile(identifier.trim(), password);
    await simpanToken({
      access_token: hasil.access_token,
      refresh_token: hasil.refresh_token,
    });
    const info = { username: hasil.username, is_admin: hasil.is_admin };
    await simpanUser(info);
    setUser(info);
    setStatus("signedIn");
  }, []);

  const signOut = useCallback(async () => {
    const token = await bacaToken();
    if (token?.refresh_token) {
      try {
        await logoutMobile(token.refresh_token);
      } catch {
        // Logout lokal tetap dilakukan walaupun server tidak reachable.
      }
    }
    await hapusToken();
    setUser(null);
    setStatus("signedOut");
  }, []);

  const nilai = useMemo(
    () => ({ status, user, signIn, signOut }),
    [status, user, signIn, signOut],
  );
  return <KonteksAuth.Provider value={nilai}>{children}</KonteksAuth.Provider>;
}

export function useAuth(): NilaiAuth {
  const konteks = useContext(KonteksAuth);
  if (!konteks) throw new Error("useAuth harus dipakai di dalam AuthProvider");
  return konteks;
}
