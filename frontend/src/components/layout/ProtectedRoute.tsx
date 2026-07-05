import { Navigate, Outlet } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';

/** Permite el acceso solo si hay sesión; si no, redirige a /login. Espera a que
 *  Firebase resuelva la sesión inicial para no redirigir por error. */
export function ProtectedRoute() {
  const { isAuthenticated, ready } = useAuth();
  if (!ready) return null;
  return isAuthenticated ? <Outlet /> : <Navigate to="/login" replace />;
}
