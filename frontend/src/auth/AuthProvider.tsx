import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import type { ReactNode } from "react";
import { getToken, setToken, setUnauthorizedHandler } from "../api/client";
import { usersApi } from "../api/services";
import type { User } from "../types";

interface AuthState {
  user: User | null;
  loading: boolean;
  /** Stores the token and loads the profile. */
  login: (token: string) => Promise<User>;
  logout: () => void;
  /** Reloads the profile (e.g. after the roles changed). */
  refresh: () => Promise<User>;
  hasRole: (role: string) => boolean;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState<boolean>(() => getToken() !== null);

  const logout = useCallback(() => {
    setToken(null);
    setUser(null);
  }, []);

  const login = useCallback(async (token: string) => {
    setToken(token);
    try {
      const me = await usersApi.me();
      setUser(me);
      return me;
    } catch (e) {
      setToken(null);
      throw e;
    }
  }, []);

  const refresh = useCallback(async () => {
    const me = await usersApi.me();
    setUser(me);
    return me;
  }, []);

  useEffect(() => {
    setUnauthorizedHandler(logout);
    return () => setUnauthorizedHandler(null);
  }, [logout]);

  useEffect(() => {
    if (getToken() === null) return;
    let cancelled = false;
    usersApi
      .me()
      .then((me) => !cancelled && setUser(me))
      .catch(() => !cancelled && logout())
      .finally(() => !cancelled && setLoading(false));
    return () => {
      cancelled = true;
    };
  }, [logout]);

  const value = useMemo<AuthState>(
    () => ({ user, loading, login, logout, refresh, hasRole: (r) => user?.roles.includes(r) ?? false }),
    [user, loading, login, logout, refresh],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
