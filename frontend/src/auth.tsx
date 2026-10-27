import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { ApiClient } from "./api/client";
import type { Me } from "./api/types";

// Development sign-in: the bearer API key lives in sessionStorage for this tab only.
// An SSO flow would replace this provider without changing the pages.
const STORAGE_KEY = "lifeannx.apiKey";

interface AuthState {
  me: Me | null;
  api: ApiClient | null;
  loading: boolean;
  signIn: (key: string) => Promise<void>;
  signOut: () => void;
  can: (permission: string) => boolean;
}

const AuthContext = createContext<AuthState | null>(null);

function readKey(): string | null {
  try {
    return sessionStorage.getItem(STORAGE_KEY);
  } catch {
    return null;
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(readKey);
  const [me, setMe] = useState<Me | null>(null);
  const [loading, setLoading] = useState<boolean>(!!token);
  const api = useMemo(() => (token ? new ApiClient(token) : null), [token]);

  useEffect(() => {
    if (!api) return;
    let alive = true;
    api
      .me()
      .then((m) => alive && setMe(m))
      .catch(() => {
        if (!alive) return;
        try {
          sessionStorage.removeItem(STORAGE_KEY);
        } catch {
          /* storage unavailable */
        }
        setToken(null);
      })
      .finally(() => alive && setLoading(false));
    return () => {
      alive = false;
    };
  }, [api]);

  const signIn = useCallback(async (key: string) => {
    const client = new ApiClient(key.trim());
    const m = await client.me();
    try {
      sessionStorage.setItem(STORAGE_KEY, key.trim());
    } catch {
      /* storage unavailable: session lasts until reload */
    }
    setMe(m);
    setToken(key.trim());
  }, []);

  const signOut = useCallback(() => {
    try {
      sessionStorage.removeItem(STORAGE_KEY);
    } catch {
      /* storage unavailable */
    }
    setMe(null);
    setToken(null);
  }, []);

  const can = useCallback((p: string) => !!me?.permissions.includes(p), [me]);

  const value = useMemo(
    () => ({ me, api: me ? api : null, loading, signIn, signOut, can }),
    [me, api, loading, signIn, signOut, can],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}

/** For pages rendered behind the sign-in gate. */
export function useApi(): ApiClient {
  const { api } = useAuth();
  if (!api) throw new Error("not signed in");
  return api;
}
