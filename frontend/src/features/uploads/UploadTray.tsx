import { CheckCircle2, Loader2, UploadCloud, XCircle, X } from 'lucide-react';
import { useUploads } from '../../context/UploadsContext';
import type { UploadItem } from '../../context/UploadsContext';

function formatMB(bytes: number): string {
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function formatRows(item: UploadItem): string {
  const n = item.rows.toLocaleString('es-ES');
  return item.rowsExact ? `${n} filas` : `~${n} filas`;
}

/** Floating, minimized tray (bottom-right) showing background CSV uploads:
 *  progress while uploading, then the confirmation panel once finished. */
export function UploadTray() {
  const { uploads, dismissUpload } = useUploads();
  if (uploads.length === 0) return null;

  return (
    <div className="fixed bottom-6 right-6 z-50 flex w-96 max-w-[calc(100vw-3rem)] flex-col gap-3">
      {uploads.map((item) => (
        <UploadCard key={item.id} item={item} onDismiss={() => dismissUpload(item.id)} />
      ))}
    </div>
  );
}

function UploadCard({ item, onDismiss }: { item: UploadItem; onDismiss: () => void }) {
  const uploading = item.status === 'uploading';
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-lg animate-[fadeIn_0.2s_ease-out] dark:border-slate-800 dark:bg-slate-900">
      <div className="flex items-start gap-3">
        <StatusIcon status={item.status} />
        <div className="min-w-0 flex-1">
          <div className="flex items-center justify-between gap-2">
            <p className="truncate text-sm font-semibold text-slate-800 dark:text-slate-100">{item.fileName}</p>
            <button
              onClick={onDismiss}
              className="shrink-0 text-slate-400 transition-colors hover:text-slate-600 dark:hover:text-slate-300"
              aria-label="Cerrar"
            >
              <X size={16} />
            </button>
          </div>
          <p className="mt-0.5 truncate text-xs text-slate-500 dark:text-slate-400">
            {item.modelLabel} · {formatMB(item.sizeBytes)} · {formatRows(item)}
          </p>

          {uploading && (
            <>
              <p className="mt-2 text-xs font-medium text-brand-600 dark:text-brand-400">
                Procesando CSV en segundo plano…
              </p>
              <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
                <div
                  className="h-full rounded-full bg-brand-500 transition-[width] duration-300"
                  style={{ width: `${item.progress}%` }}
                />
              </div>
              <p className="mt-1 text-right text-xs text-slate-400 dark:text-slate-500">{item.progress}%</p>
            </>
          )}

          {item.status === 'processing' && (
            <div className="mt-2 space-y-1 rounded-lg bg-emerald-50 p-2.5 dark:bg-emerald-500/10">
              <p className="text-xs font-semibold text-emerald-700 dark:text-emerald-300">Subida completada</p>
              <p className="text-xs text-slate-600 dark:text-slate-300">
                {formatRows(item)} en cola para inferencia en BigQuery.
              </p>
              {item.gcsUri && (
                <p className="break-all font-mono text-[11px] text-slate-500 dark:text-slate-400">{item.gcsUri}</p>
              )}
            </div>
          )}

          {item.status === 'error' && (
            <div className="mt-2 rounded-lg bg-red-50 p-2.5 dark:bg-red-500/10">
              <p className="text-xs font-semibold text-red-700 dark:text-red-300">Error en la subida</p>
              <p className="mt-0.5 text-xs text-slate-600 dark:text-slate-300">{item.error}</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

function StatusIcon({ status }: { status: UploadItem['status'] }) {
  if (status === 'processing') {
    return <CheckCircle2 className="mt-0.5 shrink-0 text-emerald-500" size={20} />;
  }
  if (status === 'error') {
    return <XCircle className="mt-0.5 shrink-0 text-red-500" size={20} />;
  }
  return (
    <span className="relative mt-0.5 shrink-0">
      <UploadCloud className="text-brand-400" size={20} />
      <Loader2 className="absolute -right-1 -top-1 animate-spin text-brand-500" size={12} />
    </span>
  );
}
