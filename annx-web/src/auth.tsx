import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { AnnxClient, type AnnxMe } from "./api/client";

// Development sign-in: the bearer key lives in sessionStorage for this tab only (separate from LifeAnnx's key).
const STORAGE_KEY = "annx.apiKey";

interface AuthState {
  me: AnnxMe | null;
  api: AnnxClient | null;
  loading: boolean;
  signIn: (key: string) => Promise<void>;
  signOut: () => void;
  /** True when the user holds the action in at least one business unit (the server checks again per record). */
  can: (action: string) => boolean;
  /** Re-read the signed-in user's roles, e.g. after an administrator changes them. */
  refreshMe: () => Promise<void>;
}

const AuthContext = createContext<AuthState | null>(null);

function store(key: string | null) {
  try {
    if (key) sessionStorage.setItem(STORAGE_KEY, key);
    else sessionStorage.removeItem(STORAGE_KEY);
  } catch {
    /* storage unavailable: session lasts until reload */
  }
}

function readKey(): string | null {
  try {
    return sessionStorage.getItem(STORAGE_KEY);
  } catch {
    return null;
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(readKey);
  const [me, setMe] = useState<AnnxMe | null>(null);
  const [loading, setLoading] = useState<boolean>(!!token);
  const api = useMemo(() => (token ? new AnnxClient(token) : null), [token]);
  const verified = useRef<string | null>(null); // key already checked by signIn

  useEffect(() => {
    if (!api) return;
    if (token === verified.current) {
      setLoading(false);
      return;
    }
    let alive = true;
    api
      .me()
      .then((m) => alive && setMe(m))
      .catch(() => {
        if (!alive) return;
        store(null);
        setToken(null);
      })
      .finally(() => alive && setLoading(false));
    return () => {
      alive = false;
    };
  }, [api, token]);

  const signIn = useCallback(async (key: string) => {
    const k = key.trim();
    const m = await new AnnxClient(k).me();
    verified.current = k;
    store(k);
    setMe(m);
    setToken(k);
  }, []);

  const signOut = useCallback(() => {
    verified.current = null;
    store(null);
    setMe(null);
    setToken(null);
  }, []);

  const can = useCallback((action: string) => !!me?.actions.includes(action), [me]);

  const refreshMe = useCallback(async () => {
    if (api) setMe(await api.me());
  }, [api]);

  const value = useMemo(
    () => ({ me, api: me ? api : null, loading, signIn, signOut, can, refreshMe }),
    [me, api, loading, signIn, signOut, can, refreshMe],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

/** For pages rendered behind the sign-in gate. */
export function useApi(): AnnxClient {
  const { api } = useAuth();
  if (!api) throw new Error("not signed in");
  return api;
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
