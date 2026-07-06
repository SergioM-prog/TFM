// The current user's authorization, resolved from GET /me/permissions and used
// to gate the UI: which models they may view/infer, and whether they are an
// administrator. Without an API configured (local/mock) everything is granted
// so the demo stays fully usable.

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import type { ReactNode } from 'react';
import { config } from '../config';
import { fetchMyPermissions } from '../services/permissionsService';
import type { MyPermissions } from '../services/permissionsService';
import { inferenceModelForCard } from '../features/uploads/inferenceModels';
import { useAuth } from './AuthContext';

interface PermissionsContextValue {
  isAdmin: boolean;
  /** True until the first /me/permissions response resolves. */
  loading: boolean;
  /** May the user see this model and its inferences? Accepts card or model id. */
  canView: (modelId: string) => boolean;
  /** May the user upload new data to infer? Accepts card or model id. */
  canInfer: (modelId: string) => boolean;
  refresh: () => void;
}

const PermissionsContext = createContext<PermissionsContextValue | null>(null);

export function PermissionsProvider({ children }: { children: ReactNode }) {
  const { ready, isAuthenticated } = useAuth();
  // Mock mode (no API): grant everything so the demo works without a backend.
  const mock = !config.apiBaseUrl;
  const [perms, setPerms] = useState<MyPermissions | null>(null);
  const [loading, setLoading] = useState(!mock);

  const load = useCallback(() => {
    if (mock) return;
    setLoading(true);
    fetchMyPermissions()
      .then(setPerms)
      .catch(() => setPerms(null))
      .finally(() => setLoading(false));
  }, [mock]);

  useEffect(() => {
    if (mock) {
      setLoading(false);
      return;
    }
    // Wait for Firebase to restore the session so the request carries a token.
    if (!ready || !isAuthenticated) return;
    load();
  }, [mock, ready, isAuthenticated, load]);

  // Resolve a card id (credit-risk) or a model id (credit) to the permission id.
  const access = useCallback(
    (id: string) => {
      if (!perms) return undefined;
      const modelId = inferenceModelForCard(id) ?? id;
      return perms.models[modelId];
    },
    [perms],
  );

  const canView = useCallback(
    (id: string) => mock || (perms?.isAdmin ?? false) || (access(id)?.canView ?? false),
    [mock, perms, access],
  );

  const canInfer = useCallback(
    (id: string) => mock || (perms?.isAdmin ?? false) || (access(id)?.canInfer ?? false),
    [mock, perms, access],
  );

  const isAdmin = mock ? true : (perms?.isAdmin ?? false);

  const value = useMemo(
    () => ({ isAdmin, loading, canView, canInfer, refresh: load }),
    [isAdmin, loading, canView, canInfer, load],
  );

  return <PermissionsContext.Provider value={value}>{children}</PermissionsContext.Provider>;
}

// eslint-disable-next-line react-refresh/only-export-components
export function usePermissions(): PermissionsContextValue {
  const ctx = useContext(PermissionsContext);
  if (!ctx) throw new Error('usePermissions debe usarse dentro de <PermissionsProvider>');
  return ctx;
}
