import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { CalendarDays, CheckCircle2, FileText, Trash2, Loader2 } from 'lucide-react';
import { Card } from '../../components/ui/Card';
import type { InferenceSummary } from '../../types/inference';
import { formatDateTime, formatNumber } from './inferenceUi';

interface InferenceCardProps {
  item: InferenceSummary;
  /** Mayor nº de filas del listado, para dibujar una barra de tamaño relativo. */
  maxRows: number;
  /** Archiva (soft-delete) el lote; rechaza si falla para que la tarjeta se recupere. */
  onArchive: (batchId: string) => Promise<void>;
}

export function InferenceCard({ item, maxRows, onArchive }: InferenceCardProps) {
  const navigate = useNavigate();
  const [confirming, setConfirming] = useState(false);
  const [archiving, setArchiving] = useState(false);
  // Barra de tamaño relativo (mínimo 6% para que un lote pequeño siga viéndose).
  const widthPct = maxRows > 0 ? Math.max(6, Math.round((item.rows / maxRows) * 100)) : 0;

  async function handleArchive() {
    setArchiving(true);
    try {
      await onArchive(item.batchId);
      // En éxito la tarjeta se desmonta (sale del listado); no hace falta resetear.
    } catch {
      setArchiving(false);
      setConfirming(false);
    }
  }

  return (
    <Card interactive className="relative flex flex-col">
      {/* Papelera: hermana del botón de navegación (no anidada) para archivar. */}
      {!confirming && (
        <button
          type="button"
          onClick={() => setConfirming(true)}
          className="absolute bottom-2 right-2 z-10 rounded-lg p-1.5 text-slate-300 transition-colors hover:bg-slate-100 hover:text-red-500 dark:text-slate-600 dark:hover:bg-slate-800 dark:hover:text-red-400"
          aria-label="Archivar inferencia"
          title="Archivar"
        >
          <Trash2 size={15} />
        </button>
      )}

      <button
        type="button"
        onClick={() => navigate(`/inferencias/${item.batchId}`)}
        className="flex flex-1 flex-col rounded-xl p-5 text-left focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-300"
      >
        <div className="flex items-start justify-between gap-3">
          <div className="flex min-w-0 items-center gap-2">
            <FileText size={16} className="shrink-0 text-slate-400" />
            <h3 className="truncate text-sm font-semibold text-slate-900 dark:text-slate-100" title={item.fileName}>
              {item.fileName}
            </h3>
          </div>
          <span className="inline-flex shrink-0 items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-600 dark:bg-emerald-500/15 dark:text-emerald-300">
            <CheckCircle2 size={12} />
            Procesado
          </span>
        </div>

        <div className="mt-4">
          <p className="text-3xl font-bold tracking-tight text-slate-900 dark:text-slate-100">
            {formatNumber(item.rows)}
          </p>
          <p className="text-xs text-slate-400 dark:text-slate-500">filas inferidas</p>
          <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
            <div className="h-full rounded-full bg-brand-400" style={{ width: `${widthPct}%` }} />
          </div>
        </div>

        <div className="mt-4 flex items-center gap-1.5 text-xs text-slate-400 dark:text-slate-500">
          <CalendarDays size={13} />
          <span>{formatDateTime(item.uploadedAt)}</span>
        </div>
      </button>

      {/* Confirmación inline: cubre la tarjeta para pedir confirmación de archivado. */}
      {confirming && (
        <div className="absolute inset-0 z-20 flex flex-col items-center justify-center gap-3 rounded-xl bg-white/95 p-5 text-center dark:bg-slate-900/95">
          <p className="text-sm font-medium text-slate-700 dark:text-slate-200">¿Archivar esta inferencia?</p>
          <p className="max-w-xs text-xs text-slate-400 dark:text-slate-500">
            Desaparecerá del histórico. Los datos se conservan en la base de datos.
          </p>
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => setConfirming(false)}
              disabled={archiving}
              className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-600 transition-colors hover:bg-slate-50 disabled:opacity-60 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
            >
              Cancelar
            </button>
            <button
              type="button"
              onClick={handleArchive}
              disabled={archiving}
              className="inline-flex items-center gap-1.5 rounded-lg bg-red-600 px-3 py-1.5 text-xs font-medium text-white transition-colors hover:bg-red-700 disabled:opacity-60"
            >
              {archiving && <Loader2 size={13} className="animate-spin" />}
              Sí, archivar
            </button>
          </div>
        </div>
      )}
    </Card>
  );
}
