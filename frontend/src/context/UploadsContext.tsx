import { createContext, useCallback, useContext, useMemo, useState } from 'react';
import type { ReactNode } from 'react';
import { estimateRows, uploadCsv } from '../services/uploadService';
import { INFERENCE_MODELS } from '../features/uploads/inferenceModels';

// 'uploading' = subiendo bytes a GCS; 'processing' = subida hecha, el ETL de
// inferencia corre en segundo plano (se retira cuando el lote aparece en el
// histórico); 'error' = falló la subida a GCS.
export type UploadStatus = 'uploading' | 'processing' | 'error';

export interface UploadItem {
  id: string;
  modelId: string;
  modelLabel: string;
  fileName: string;
  sizeBytes: number;
  /** Estimated (or exact) data rows in the CSV. */
  rows: number;
  rowsExact: boolean;
  progress: number;
  status: UploadStatus;
  /** Momento (ms epoch) en que terminó la subida y arrancó el ETL; base para
   *  medir el timeout "está tardando más de lo normal". */
  processingSince?: number;
  gcsUri?: string;
  object?: string;
  error?: string;
}

interface UploadsContextValue {
  uploads: UploadItem[];
  /** Start a background upload; returns the item id. */
  startUpload: (modelId: string, file: File) => string;
  dismissUpload: (id: string) => void;
}

const UploadsContext = createContext<UploadsContextValue | null>(null);

function labelFor(modelId: string): string {
  return INFERENCE_MODELS.find((m) => m.id === modelId)?.label ?? modelId;
}

export function UploadsProvider({ children }: { children: ReactNode }) {
  const [uploads, setUploads] = useState<UploadItem[]>([]);

  const update = useCallback((id: string, patch: Partial<UploadItem>) => {
    setUploads((prev) => prev.map((u) => (u.id === id ? { ...u, ...patch } : u)));
  }, []);

  const dismissUpload = useCallback((id: string) => {
    setUploads((prev) => prev.filter((u) => u.id !== id));
  }, []);

  const startUpload = useCallback(
    (modelId: string, file: File) => {
      const id = `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
      const item: UploadItem = {
        id,
        modelId,
        modelLabel: labelFor(modelId),
        fileName: file.name,
        sizeBytes: file.size,
        rows: 0,
        rowsExact: false,
        progress: 0,
        status: 'uploading',
      };
      setUploads((prev) => [item, ...prev]);

      // Fire-and-forget: the upload runs in the background so the modal can
      // close and the user keeps working.
      void (async () => {
        try {
          const estimate = await estimateRows(file);
          update(id, { rows: estimate.rows, rowsExact: estimate.exact });
          const result = await uploadCsv(modelId, file, {
            onProgress: (percent) => update(id, { progress: percent }),
          });
          update(id, {
            status: 'processing',
            progress: 100,
            processingSince: Date.now(),
            gcsUri: result.gcsUri,
            object: result.object,
          });
        } catch (err) {
          const message = err instanceof Error ? err.message : 'Error desconocido';
          update(id, { status: 'error', error: message });
        }
      })();

      return id;
    },
    [update],
  );

  const value = useMemo(
    () => ({ uploads, startUpload, dismissUpload }),
    [uploads, startUpload, dismissUpload],
  );

  return <UploadsContext.Provider value={value}>{children}</UploadsContext.Provider>;
}

// eslint-disable-next-line react-refresh/only-export-components
export function useUploads(): UploadsContextValue {
  const ctx = useContext(UploadsContext);
  if (!ctx) throw new Error('useUploads debe usarse dentro de <UploadsProvider>');
  return ctx;
}
