import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { AnnxClient, authApi, type AnnxMe } from "./api/client";
import type { BusinessId, PlatformMe } from "./api/types";

// The bearer token — a sign-in session (annx_s_…) or a development key — lives in sessionStorage for this tab only:
// it is gone when the tab closes, and the server also ends sessions after the idle timeout. Passwords are never
// stored in the browser. "Remember me" remembers only the email address (localStorage).
const STORAGE_KEY = "annx.apiKey";
const REMEMBER_KEY = "annx.rememberedEmail";
// The hosted LifeAnnx pages read their bearer token from this key (frontend/src/auth.tsx, used unchanged).
export const LIFEANNX_STORAGE_KEY = "lifeannx.apiKey";
export const SESSION_PREFIX = "annx_s_";

export type EndReason = "signed_out" | "expired";

/** Who is signed in: the platform identity, plus the Annx profile when the user has the annuity business. */
interface Identity {
  platform: PlatformMe;
  me: AnnxMe | null;
}

async function loadIdentity(client: AnnxClient): Promise<Identity> {
  const platform = await client.platformMe();
  const me = platform.businesses.some((b) => b.id === "annuity") ? await client.me() : null;
  return { platform, me };
}

interface AuthState {
  /** Set for every signed-in user of the platform. */
  platform: PlatformMe | null;
  /** Annx (annuity) profile and actions; null when the user has no annuity access. */
  me: AnnxMe | null;
  /** The bearer token, for the hosted LifeAnnx pages. */
  token: string | null;
  businesses: BusinessId[];
  hasBusiness: (business: BusinessId) => boolean;
  api: AnnxClient | null;
  loading: boolean;
  /** Why the last session ended, for the sign-in page ("expired" when the server refused the token). */
  ended: EndReason | null;
  /** Development keys (synthetic users). */
  signIn: (key: string) => Promise<void>;
  signInWithPassword: (email: string, password: string, remember: boolean) => Promise<void>;
  /** A session token handed over by the SSO callback. */
  signInWithToken: (token: string) => Promise<void>;
  /** Ends the session on the server first, then forgets it in the browser. */
  signOut: () => Promise<void>;
  /** True when the user holds the action in at least one business unit (the server checks again per record). */
  can: (action: string) => boolean;
  /** Re-read the signed-in user's roles, e.g. after an administrator changes them. */
  refreshMe: () => Promise<void>;
}

const AuthContext = createContext<AuthState | null>(null);

function store(key: string | null) {
  try {
    if (key) sessionStorage.setItem(STORAGE_KEY, key);
    else {
      sessionStorage.removeItem(STORAGE_KEY);
      sessionStorage.removeItem(LIFEANNX_STORAGE_KEY);
    }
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

export function rememberedEmail(): string {
  try {
    return localStorage.getItem(REMEMBER_KEY) ?? "";
  } catch {
    return "";
  }
}

function remember(email: string | null) {
  try {
    if (email) localStorage.setItem(REMEMBER_KEY, email);
    else localStorage.removeItem(REMEMBER_KEY);
  } catch {
    /* not remembered */
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(readKey);
  const [identity, setIdentity] = useState<Identity | null>(null);
  const [loading, setLoading] = useState<boolean>(!!token);
  const [ended, setEnded] = useState<EndReason | null>(null);
  const verified = useRef<string | null>(null); // token already checked when signing in

  const expire = useCallback(() => {
    verified.current = null;
    store(null);
    setIdentity(null);
    setToken(null);
    setEnded("expired");
  }, []);
  const api = useMemo(() => (token ? new AnnxClient(token, undefined, undefined, expire) : null), [token, expire]);

  // The hosted LifeAnnx pages call /api/v1 through their own client, which (unchanged) has no "session ended" hook.
  // A 401 from that API ends the platform session the same way as one from Annx (PRD gap assessment EC-01).
  useEffect(() => {
    if (!token) return;
    const original = window.fetch;
    const watched: typeof fetch = async (input, init) => {
      const res = await original(input, init);
      const url = typeof input === "string" ? input : input instanceof URL ? input.href : input.url;
      if (res.status === 401 && new URL(url, window.location.origin).pathname.startsWith("/api/v1/")) expire();
      return res;
    };
    window.fetch = watched;
    return () => {
      if (window.fetch === watched) window.fetch = original;
    };
  }, [token, expire]);

  useEffect(() => {
    if (!api) return;
    if (token === verified.current) {
      setLoading(false);
      return;
    }
    let alive = true;
    loadIdentity(api)
      .then((id) => alive && setIdentity(id))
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

  const accept = useCallback(async (t: string) => {
    const id = await loadIdentity(new AnnxClient(t));
    verified.current = t;
    store(t);
    setEnded(null);
    setIdentity(id);
    setToken(t);
  }, []);

  const signIn = useCallback((key: string) => accept(key.trim()), [accept]);

  const signInWithPassword = useCallback(
    async (email: string, password: string, rememberMe: boolean) => {
      const session = await authApi.login(email.trim(), password);
      remember(rememberMe ? email.trim() : null);
      await accept(session.token);
    },
    [accept],
  );

  const signOut = useCallback(async () => {
    if (token?.startsWith(SESSION_PREFIX)) await authApi.logout(token); // end it on the server too
    verified.current = null;
    store(null);
    setIdentity(null);
    setToken(null);
    setEnded("signed_out");
  }, [token]);

  const me = identity?.me ?? null;
  const platform = identity?.platform ?? null;
  const businesses = useMemo(() => (platform?.businesses ?? []).map((b) => b.id), [platform]);
  const hasBusiness = useCallback((b: BusinessId) => businesses.includes(b), [businesses]);
  const can = useCallback((action: string) => !!me?.actions.includes(action), [me]);

  const refreshMe = useCallback(async () => {
    if (api) setIdentity(await loadIdentity(api));
  }, [api]);

  const value = useMemo(
    () => ({
      platform,
      me,
      token: platform ? token : null,
      businesses,
      hasBusiness,
      api: platform ? api : null,
      loading,
      ended,
      signIn,
      signInWithPassword,
      signInWithToken: accept,
      signOut,
      can,
      refreshMe,
    }),
    [platform, me, token, businesses, hasBusiness, api, loading, ended, signIn, signInWithPassword, accept, signOut, can,
     refreshMe],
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
