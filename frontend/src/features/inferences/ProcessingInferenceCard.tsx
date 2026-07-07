import { Loader2, FileText, CalendarDays, RefreshCw, Clock } from 'lucide-react';
import { Card } from '../../components/ui/Card';
import type { UploadItem } from '../../context/UploadsContext';
import { formatDateTime, formatNumber } from './inferenceUi';

interface ProcessingInferenceCardProps {
  item: UploadItem;
  /** El lote lleva demasiado sin aparecer (timeout): puede seguir o haber fallado. */
  slow: boolean;
  onRefresh: () => void;
}

/**
 * Tarjeta temporal (optimista) para un CSV recién subido cuyo lote todavía no
 * está en BigQuery: el ETL de inferencia corre en segundo plano. Muestra la info
 * de portada (fichero, filas estimadas, fecha) pero NO es clicable —no hay detalle
 * hasta que la inferencia termina y la sustituye la tarjeta real—.
 */
export function ProcessingInferenceCard({ item, slow, onRefresh }: ProcessingInferenceCardProps) {
  const rowsLabel = item.rowsExact ? formatNumber(item.rows) : `~${formatNumber(item.rows)}`;
  const uploadedIso = item.processingSince ? new Date(item.processingSince).toISOString() : '';

  return (
    <Card className="flex flex-col">
      <div className="flex flex-1 flex-col p-5">
        <div className="flex items-start justify-between gap-3">
          <div className="flex min-w-0 items-center gap-2">
            <FileText size={16} className="shrink-0 text-slate-400" />
            <h3 className="truncate text-sm font-semibold text-slate-900 dark:text-slate-100" title={item.fileName}>
              {item.fileName}
            </h3>
          </div>
          {slow ? (
            <span className="inline-flex shrink-0 items-center gap-1 rounded-full bg-amber-50 px-2 py-0.5 text-[11px] font-medium text-amber-600 dark:bg-amber-500/15 dark:text-amber-300">
              <Clock size={12} />
              Tardando…
            </span>
          ) : (
            <span className="inline-flex shrink-0 items-center gap-1 rounded-full bg-brand-50 px-2 py-0.5 text-[11px] font-medium text-brand-600 dark:bg-brand-500/15 dark:text-brand-300">
              <Loader2 size={12} className="animate-spin" />
              Infiriendo
            </span>
          )}
        </div>

        <div className="mt-4">
          <p className="text-3xl font-bold tracking-tight text-slate-400 dark:text-slate-500">{rowsLabel}</p>
          <p className="text-xs text-slate-400 dark:text-slate-500">
            {item.rowsExact ? 'filas' : 'filas (estimadas)'} en proceso
          </p>
          {/* Barra indeterminada mientras corre el ETL. */}
          <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
            <div className="h-full w-1/3 animate-pulse rounded-full bg-brand-300" />
          </div>
        </div>

        {slow ? (
          <div className="mt-4 space-y-2">
            <p className="text-xs text-amber-700 dark:text-amber-400">
              Está tardando más de lo normal. El ETL puede seguir en curso o haber fallado.
            </p>
            <button
              type="button"
              onClick={onRefresh}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-600 transition-colors hover:bg-slate-50 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
            >
              <RefreshCw size={13} />
              Actualizar
            </button>
          </div>
        ) : (
          uploadedIso && (
            <div className="mt-4 flex items-center gap-1.5 text-xs text-slate-400 dark:text-slate-500">
              <CalendarDays size={13} />
              <span>{formatDateTime(uploadedIso)}</span>
            </div>
          )
        )}
      </div>
    </Card>
  );
}
