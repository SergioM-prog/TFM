import { useNavigate } from 'react-router-dom';
import { CalendarDays, CheckCircle2, FileText } from 'lucide-react';
import { Card } from '../../components/ui/Card';
import type { InferenceSummary } from '../../types/inference';
import { formatDateTime, formatNumber } from './inferenceUi';

interface InferenceCardProps {
  item: InferenceSummary;
  /** Mayor nº de filas del listado, para dibujar una barra de tamaño relativo. */
  maxRows: number;
}

export function InferenceCard({ item, maxRows }: InferenceCardProps) {
  const navigate = useNavigate();
  // Barra de tamaño relativo (mínimo 6% para que un lote pequeño siga viéndose).
  const widthPct = maxRows > 0 ? Math.max(6, Math.round((item.rows / maxRows) * 100)) : 0;

  return (
    <Card interactive className="flex flex-col">
      <button
        type="button"
        onClick={() => navigate(`/inferencias/${item.batchId}`)}
        className="flex flex-1 flex-col rounded-xl p-5 text-left focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-300"
      >
        <div className="flex items-start justify-between gap-3">
          <div className="flex min-w-0 items-center gap-2">
            <FileText size={16} className="shrink-0 text-slate-400" />
            <h3 className="truncate text-sm font-semibold text-slate-900" title={item.fileName}>
              {item.fileName}
            </h3>
          </div>
          <span className="inline-flex shrink-0 items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-600">
            <CheckCircle2 size={12} />
            Procesado
          </span>
        </div>

        <div className="mt-4">
          <p className="text-3xl font-bold tracking-tight text-slate-900">
            {formatNumber(item.rows)}
          </p>
          <p className="text-xs text-slate-400">filas inferidas</p>
          <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-slate-100">
            <div className="h-full rounded-full bg-brand-400" style={{ width: `${widthPct}%` }} />
          </div>
        </div>

        <div className="mt-4 flex items-center gap-1.5 text-xs text-slate-400">
          <CalendarDays size={13} />
          <span>{formatDateTime(item.uploadedAt)}</span>
        </div>
      </button>
    </Card>
  );
}
