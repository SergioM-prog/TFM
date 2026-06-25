import { createContext, useCallback, useContext, useMemo, useState } from 'react';
import type { ReactNode } from 'react';

// Clave de almacenamiento y token simulado. En producción, el token vendría
// del backend (JWT) y se validaría contra la API.
const TOKEN_KEY = 'mlops-auth-token';
const MOCK_TOKEN = 'mock-auth-token';

// Credenciales hardcodeadas para el MVP.
const VALID_USER = 'admin';
const VALID_PASSWORD = 'admin';

interface AuthContextValue {
  isAuthenticated: boolean;
  /** Valida credenciales (admin/admin). Devuelve true si el login es correcto. */
  login: (username: string, password: string) => boolean;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  // Lee el token de localStorage al iniciar → la sesión persiste al recargar.
  const [token, setToken] = useState<string | null>(() => localStorage.getItem(TOKEN_KEY));

  const login = useCallback((username: string, password: string) => {
    if (username === VALID_USER && password === VALID_PASSWORD) {
      localStorage.setItem(TOKEN_KEY, MOCK_TOKEN);
      setToken(MOCK_TOKEN);
      return true;
    }
    return false;
  }, []);

  const logout = useCallback(() => {
    localStorage.removeItem(TOKEN_KEY);
    setToken(null);
  }, []);

  const value = useMemo(
    () => ({ isAuthenticated: token !== null, login, logout }),
    [token, login, logout],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

// eslint-disable-next-line react-refresh/only-export-components
export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth debe usarse dentro de <AuthProvider>');
  return ctx;
}
