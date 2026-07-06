import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import type { ReactNode } from 'react';
import { getModels } from '../services/modelsService';
import { useAuth } from './AuthContext';
import { mockAlertRecords, CURRENT_USER } from '../data/mockAlerts';
import type { AlertRecord, Model, ResolutionAction } from '../types/model';

interface ModelsContextValue {
  models: Model[];
  loading: boolean;
  /** Añade un modelo recién desplegado al estado (lo refleja el Dashboard). */
  addModel: (model: Model) => void;
  getById: (id: string) => Model | undefined;
  /** Única fuente de verdad de las alertas (centro, campana y banner). */
  alerts: AlertRecord[];
  /** Alertas activas de un modelo (banner del detalle). */
  getActiveAlerts: (modelId: string) => AlertRecord[];
  /**
   * Resuelve una alerta y la firma con el usuario actual. Una "Falsa alarma"
   * se archiva como "ignorada"; cualquier otra acción la marca "resuelta".
   */
  resolveAlert: (alertId: string, action: ResolutionAction, notes: string) => void;
}

const ModelsContext = createContext<ModelsContextValue | null>(null);

export function ModelsProvider({ children }: { children: ReactNode }) {
  const { ready, isAuthenticated } = useAuth();
  const [models, setModels] = useState<Model[]>([]);
  const [loading, setLoading] = useState(true);
  const [alerts, setAlerts] = useState<AlertRecord[]>(mockAlertRecords);

  useEffect(() => {
    // Espera a que Firebase restaure la sesión antes de pedir /models: si se
    // lanza antes, apiFetch va sin token → 401 y `models` quedaría con el objeto
    // de error (no un array), rompiendo el Dashboard. Se reintenta al autenticar.
    if (!ready || !isAuthenticated) return;
    let active = true;
    setLoading(true);
    getModels()
      .then((data) => {
        if (active) setModels(Array.isArray(data) ? data : []);
      })
      .catch(() => {
        if (active) setModels([]);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [ready, isAuthenticated]);

  const addModel = useCallback((model: Model) => {
    setModels((prev) => [...prev, model]);
  }, []);

  const getById = useCallback(
    (id: string) => models.find((m) => m.id === id),
    [models],
  );

  const getActiveAlerts = useCallback(
    (modelId: string) => alerts.filter((a) => a.modelId === modelId && a.status === 'active'),
    [alerts],
  );

  const resolveAlert = useCallback(
    (alertId: string, action: ResolutionAction, notes: string) => {
      setAlerts((prev) =>
        prev.map((a) =>
          a.id === alertId
            ? {
                ...a,
                status: action === 'Falsa alarma' ? 'ignored' : 'resolved',
                resolvedBy: CURRENT_USER,
                action,
                notes,
              }
            : a,
        ),
      );
    },
    [],
  );

  const value = useMemo(
    () => ({ models, loading, addModel, getById, alerts, getActiveAlerts, resolveAlert }),
    [models, loading, addModel, getById, alerts, getActiveAlerts, resolveAlert],
  );

  return <ModelsContext.Provider value={value}>{children}</ModelsContext.Provider>;
}

// eslint-disable-next-line react-refresh/only-export-components
export function useModels(): ModelsContextValue {
  const ctx = useContext(ModelsContext);
  if (!ctx) throw new Error('useModels debe usarse dentro de <ModelsProvider>');
  return ctx;
}
