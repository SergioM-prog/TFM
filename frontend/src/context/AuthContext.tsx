import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import type { ReactNode } from 'react';
import type { User } from 'firebase/auth';
import {
  firebaseEnabled,
  loginEmail,
  loginGoogle,
  logout as fbLogout,
  subscribe,
} from '../lib/firebase';

interface AuthContextValue {
  isAuthenticated: boolean;
  /** false until Firebase resolves the initial auth state. */
  ready: boolean;
  /** Sign in with email/password. Rejects on invalid credentials. */
  login: (email: string, password: string) => Promise<void>;
  /** Sign in with a Google account (popup). */
  loginWithGoogle: () => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  // With Firebase disabled (local/mock) there is no initial state to await.
  const [ready, setReady] = useState(!firebaseEnabled);

  useEffect(() => {
    if (!firebaseEnabled) return;
    return subscribe((u) => {
      setUser(u);
      setReady(true);
    });
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    await loginEmail(email, password);
  }, []);
  const loginWithGoogle = useCallback(async () => {
    await loginGoogle();
  }, []);
  const logout = useCallback(async () => {
    await fbLogout();
  }, []);

  // With Firebase disabled, treat the session as authenticated so the mock
  // dashboard is reachable without a login backend.
  const isAuthenticated = firebaseEnabled ? user !== null : true;

  const value = useMemo(
    () => ({ isAuthenticated, ready, login, loginWithGoogle, logout }),
    [isAuthenticated, ready, login, loginWithGoogle, logout],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

// eslint-disable-next-line react-refresh/only-export-components
export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth debe usarse dentro de <AuthProvider>');
  return ctx;
}
