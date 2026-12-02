import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { configureTokens } from "../api/client";
import { authApi } from "../api/endpoints";
import type { LoginIn, TokenPair, UserOut } from "../api/types";

const REFRESH_KEY = "sh.refresh";

interface AuthState {
  user: UserOut | null;
  ready: boolean;
  login: (body: LoginIn) => Promise<UserOut>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserOut | null>(null);
  const [ready, setReady] = useState(false);
  const accessToken = useRef<string | null>(null);
  const refreshing = useRef<Promise<boolean> | null>(null);

  const applyTokens = useCallback((pair: TokenPair) => {
    accessToken.current = pair.access_token;
    sessionStorage.setItem(REFRESH_KEY, pair.refresh_token);
    setUser(pair.user);
  }, []);

  const clear = useCallback(() => {
    accessToken.current = null;
    sessionStorage.removeItem(REFRESH_KEY);
    setUser(null);
  }, []);

  const refresh = useCallback(async (): Promise<boolean> => {
    if (refreshing.current) return refreshing.current;
    const stored = sessionStorage.getItem(REFRESH_KEY);
    if (!stored) return false;
    refreshing.current = authApi
      .refresh(stored)
      .then((pair) => {
        applyTokens(pair);
        return true;
      })
      .catch(() => {
        clear();
        return false;
      })
      .finally(() => {
        refreshing.current = null;
      });
    return refreshing.current;
  }, [applyTokens, clear]);

  useEffect(() => {
    configureTokens({ getAccessToken: () => accessToken.current, refresh });
    void refresh().finally(() => setReady(true));
  }, [refresh]);

  const login = useCallback(
    async (body: LoginIn) => {
      const pair = await authApi.login(body);
      applyTokens(pair);
      return pair.user;
    },
    [applyTokens],
  );

  const logout = useCallback(async () => {
    const stored = sessionStorage.getItem(REFRESH_KEY);
    clear();
    if (stored) await authApi.logout(stored).catch(() => undefined);
  }, [clear]);

  const value = useMemo(() => ({ user, ready, login, logout }), [user, ready, login, logout]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}

export { AuthContext };
