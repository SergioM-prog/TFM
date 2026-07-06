// Alimenta la página de Inferencias: histórico real (BigQuery vía API) + tarjetas
// "procesando" (subidas en curso desde UploadsContext), con auto-refresco y la
// correlación que retira una tarjeta temporal cuando su lote ya está cargado.

import { useCallback, useEffect, useRef, useState } from 'react';
import { archiveInference, listInferences } from '../../services/inferencesService';
import type { InferenceSummary } from '../../types/inference';
import { useUploads } from '../../context/UploadsContext';
import type { UploadItem } from '../../context/UploadsContext';

/** Cadencia de sondeo con subidas en proceso (pillar el lote pronto). */
const POLL_ACTIVE_MS = 6_000;
/** Cadencia de sondeo en reposo (auto-refresco razonable). */
const POLL_IDLE_MS = 30_000;
/** Tolerancia de desfase de reloj cliente/servidor al correlacionar. */
const CLOCK_SKEW_MS = 2 * 60_000;
/** Tras este tiempo sin aparecer el lote, la tarjeta pasa a "tardando…". */
export const SLOW_AFTER_MS = 4 * 60_000;

export interface InferenceFeed {
  items: InferenceSummary[];
  processing: UploadItem[];
  /** Solo la carga inicial (muestra esqueleto); los sondeos no lo activan. */
  loading: boolean;
  refreshing: boolean;
  error: string | null;
  refresh: () => void;
  /** Archiva (soft-delete) un lote: lo quita del listado al instante. */
  archive: (batchId: string) => Promise<void>;
}

/**
 * Retira (dismiss) las subidas en proceso cuyo lote ya está en el histórico. No
 * hay id común entre la subida firmada y el lote de BigQuery (lo regenera el
 * receptor de Eventarc), así que empatamos por tiempo: un lote cuyo `uploadedAt`
 * es posterior al inicio de la espera es su resultado. Con varias subidas del
 * mismo modelo, se asignan FIFO (más antigua ↔ lote más antiguo).
 */
function reconcile(
  batches: InferenceSummary[],
  processing: UploadItem[],
  dismiss: (id: string) => void,
): void {
  if (processing.length === 0) return;
  const claimed = new Set<string>();
  const oldestFirst = [...processing].sort(
    (a, b) => (a.processingSince ?? 0) - (b.processingSince ?? 0),
  );
  for (const item of oldestFirst) {
    const since = (item.processingSince ?? 0) - CLOCK_SKEW_MS;
    const match = batches
      .filter((b) => !claimed.has(b.batchId) && Date.parse(b.uploadedAt) >= since)
      .sort((a, b) => Date.parse(a.uploadedAt) - Date.parse(b.uploadedAt))[0];
    if (match) {
      claimed.add(match.batchId);
      dismiss(item.id);
    }
  }
}

export function useInferenceFeed(modelId: string): InferenceFeed {
  const { uploads, dismissUpload } = useUploads();
  const [items, setItems] = useState<InferenceSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const processing = uploads.filter(
    (u) => u.modelId === modelId && u.status === 'processing',
  );
  const hasProcessing = processing.length > 0;

  // Ref con las subidas en proceso para reconciliar siempre con la lista viva
  // sin recrear `load` (y por tanto sin reiniciar el sondeo) en cada cambio.
  const processingRef = useRef(processing);
  processingRef.current = processing;

  // Ids archivados en esta sesión: se filtran de cada sondeo para que un poll
  // en vuelo no reintroduzca un lote recién archivado (hasta que el marcador de
  // BigQuery sea visible al servidor).
  const archivedRef = useRef<Set<string>>(new Set());
  // Lista viva para restaurar si falla el archivado optimista.
  const itemsRef = useRef<InferenceSummary[]>([]);
  itemsRef.current = items;

  const load = useCallback(
    async (initial: boolean) => {
      if (initial) setLoading(true);
      else setRefreshing(true);
      try {
        const data = (await listInferences(modelId)).filter(
          (b) => !archivedRef.current.has(b.batchId),
        );
        setItems(data);
        setError(null);
        reconcile(data, processingRef.current, dismissUpload);
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Error desconocido');
      } finally {
        if (initial) setLoading(false);
        else setRefreshing(false);
      }
    },
    [modelId, dismissUpload],
  );

  const archive = useCallback(async (batchId: string) => {
    const prev = itemsRef.current;
    archivedRef.current.add(batchId);
    setItems((cur) => cur.filter((i) => i.batchId !== batchId));
    try {
      await archiveInference(batchId);
    } catch (err) {
      archivedRef.current.delete(batchId);
      setItems(prev);
      throw err;
    }
  }, []);

  // Carga inicial y al cambiar de modelo (esqueleto, lista limpia).
  useEffect(() => {
    setItems([]);
    setLoading(true);
    load(true);
  }, [load]);

  // Sondeo autoregulado: rápido con subidas en proceso, lento en reposo, en
  // pausa con la pestaña oculta. Se reinicia al cambiar la cadencia o el modelo.
  useEffect(() => {
    let timer: number | undefined;
    const schedule = () => {
      timer = window.setTimeout(
        () => {
          if (document.visibilityState === 'visible') load(false);
          schedule();
        },
        hasProcessing ? POLL_ACTIVE_MS : POLL_IDLE_MS,
      );
    };
    schedule();
    return () => window.clearTimeout(timer);
  }, [load, hasProcessing]);

  // Al volver el foco a la pestaña, refresca de inmediato.
  useEffect(() => {
    const onVisible = () => {
      if (document.visibilityState === 'visible') load(false);
    };
    document.addEventListener('visibilitychange', onVisible);
    return () => document.removeEventListener('visibilitychange', onVisible);
  }, [load]);

  const refresh = useCallback(() => load(false), [load]);

  return { items, processing, loading, refreshing, error, refresh, archive };
}
