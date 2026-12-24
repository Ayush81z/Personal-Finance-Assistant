import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react';
import { authApi } from '@/api/auth.api';
import {
  refreshAccessTokenSingleFlight,
  registerSessionExpiredHandler,
  setAccessToken,
} from '@/api/client';
import type { AuthUserResponse } from '@/api/types';

export type AuthStatus = 'initializing' | 'authenticated' | 'unauthenticated';

export interface AuthContextValue {
  status: AuthStatus;
  user: AuthUserResponse | null;
  sessionExpiredMessage: string | null;
  clearSessionExpiredMessage: () => void;
  login: (email: string, password: string) => Promise<void>;
  register: (fullName: string, email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  logoutAll: () => Promise<void>;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<AuthStatus>('initializing');
  const [user, setUser] = useState<AuthUserResponse | null>(null);
  const [sessionExpiredMessage, setSessionExpiredMessage] = useState<string | null>(null);

  useEffect(() => {
    registerSessionExpiredHandler(() => {
      setAccessToken(null);
      setUser(null);
      setStatus('unauthenticated');
      setSessionExpiredMessage('Your session expired. Please sign in again.');
    });
    return () => registerSessionExpiredHandler(null);
  }, []);

  useEffect(() => {
    let active = true;
    const controller = new AbortController();

    async function restoreSession() {
      try {
        const token = await refreshAccessTokenSingleFlight();
        if (!token) {
          if (active) {
            setUser(null);
            setStatus('unauthenticated');
          }
          return;
        }
        const me = await authApi.me(controller.signal);
        if (active) {
          setUser(me);
          setStatus('authenticated');
        }
      } catch {
        if (active) {
          setAccessToken(null);
          setUser(null);
          setStatus('unauthenticated');
        }
      }
    }

    void restoreSession();
    return () => {
      active = false;
      controller.abort();
    };
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const tokenRes = await authApi.login({ email, password });
    setSessionExpiredMessage(null);
    setUser(tokenRes.user);
    setStatus('authenticated');
  }, []);

  const register = useCallback(
    async (fullName: string, email: string, password: string) => {
      await authApi.register({ full_name: fullName, email, password });
      await login(email, password);
    },
    [login],
  );

  const logout = useCallback(async () => {
    try {
      await authApi.logout();
    } finally {
      setAccessToken(null);
      setUser(null);
      setStatus('unauthenticated');
    }
  }, []);

  const logoutAll = useCallback(async () => {
    try {
      await authApi.logoutAll();
    } finally {
      setAccessToken(null);
      setUser(null);
      setStatus('unauthenticated');
    }
  }, []);

  const refreshUser = useCallback(async () => {
    const me = await authApi.me();
    setUser(me);
  }, []);

  const clearSessionExpiredMessage = useCallback(() => {
    setSessionExpiredMessage(null);
  }, []);

  const value = useMemo<AuthContextValue>(
    () => ({
      status,
      user,
      sessionExpiredMessage,
      clearSessionExpiredMessage,
      login,
      register,
      logout,
      logoutAll,
      refreshUser,
    }),
    [
      status,
      user,
      sessionExpiredMessage,
      clearSessionExpiredMessage,
      login,
      register,
      logout,
      logoutAll,
      refreshUser,
    ],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useAuth must be used inside AuthProvider');
  }
  return ctx;
}
