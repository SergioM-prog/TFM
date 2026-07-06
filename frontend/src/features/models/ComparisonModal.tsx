import { useEffect } from 'react';
import { Database, Minus, Radio, TrendingDown, TrendingUp, X } from 'lucide-react';
import { StatusBadge } from '../../components/ui/StatusBadge';
import type { Model, PerformanceMetric, TrendDirection } from '../../types/model';

interface ComparisonModalProps {
  open: boolean;
  models: Model[];
  onClose: () => void;
}

/** Convierte un valor mostrado ("0.847", "88.2%") a número para comparar. */
function toNumber(value: string): number {
  const n = parseFloat(value.replace(',', '.').replace(/[^0-9.\-]/g, ''));
  return Number.isFinite(n) ? n : NaN;
}

/** Índices con el mejor valor de la fila (vacío si no hay distinción clara). */
function bestIndices(nums: number[], higherBetter: boolean): number[] {
  const valid = nums.filter((n) => Number.isFinite(n));
  if (valid.length < 2) return [];
  if (valid.every((n) => n === valid[0])) return [];
  const target = higherBetter ? Math.max(...valid) : Math.min(...valid);
  return nums.reduce<number[]>((acc, n, i) => (n === target ? [...acc, i] : acc), []);
}

const trendIcon: Record<TrendDirection, { cls: string; Icon: typeof TrendingUp }> = {
  up: { cls: 'text-emerald-600 dark:text-emerald-400', Icon: TrendingUp },
  down: { cls: 'text-red-500 dark:text-red-400', Icon: TrendingDown },
  neutral: { cls: 'text-slate-400 dark:text-slate-500', Icon: Minus },
};

export function ComparisonModal({ open, models, onClose }: ComparisonModalProps) {
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    document.addEventListener('keydown', onKey);
    document.body.style.overflow = 'hidden';
    return () => {
      document.removeEventListener('keydown', onKey);
      document.body.style.overflow = '';
    };
  }, [open, onClose]);

  if (!open || models.length === 0) return null;

  // Filas de métricas de rendimiento (mayor = mejor).
  const perfRows: { label: string; pick: (m: Model) => PerformanceMetric }[] = [
    { label: 'F1 Score', pick: (m) => m.metrics.performance.f1 },
    { label: 'Precisión', pick: (m) => m.metrics.performance.precision },
    { label: 'Recall', pick: (m) => m.metrics.performance.recall },
    { label: 'AUC-ROC', pick: (m) => m.metrics.performance.aucRoc },
  ];

  const alertCounts = models.map((m) => m.metrics.drift.filter((d) => d.level !== 'ok').length);
  const bestAlerts = bestIndices(alertCounts, false);

  const gridCols = {
    gridTemplateColumns: `minmax(140px, 200px) repeat(${models.length}, minmax(0, 1fr))`,
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4"
      role="dialog"
      aria-modal="true"
      aria-label="Comparativa de modelos"
    >
      {/* Backdrop */}
      <div className="absolute inset-0 animate-fade-in bg-slate-900/40 backdrop-blur-sm dark:bg-black/60" onClick={onClose} />

      {/* Panel */}
      <div className="relative z-10 w-full max-w-4xl animate-modal-pop overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xl dark:border-slate-800 dark:bg-slate-900">
        <header className="flex items-start justify-between gap-4 border-b border-slate-100 px-6 py-4 dark:border-slate-800">
          <div>
            <h2 className="text-lg font-semibold text-slate-900 dark:text-slate-100">Comparativa de modelos</h2>
            <p className="mt-0.5 text-sm text-slate-500 dark:text-slate-400">
              Métricas principales de {models.length} modelos seleccionados
            </p>
          </div>
          <button
            onClick={onClose}
            className="rounded-md p-1 text-slate-400 transition-colors hover:bg-slate-100 hover:text-slate-600 dark:hover:bg-slate-800 dark:hover:text-slate-300"
            aria-label="Cerrar"
          >
            <X size={20} />
          </button>
        </header>

        <div className="max-h-[70vh] overflow-auto px-6 py-5 scrollbar-thin">
          <div className="min-w-[480px]">
            {/* Cabecera de columnas: nombre + estado */}
            <div className="grid items-end gap-3 pb-3" style={gridCols}>
              <span className="text-xs font-semibold uppercase tracking-wider text-slate-400 dark:text-slate-500">
                Métrica
              </span>
              {models.map((m) => {
                const ModeIcon = m.mode === 'streaming' ? Radio : Database;
                return (
                  <div key={m.id} className="min-w-0">
                    <p className="truncate text-sm font-semibold text-slate-900 dark:text-slate-100" title={m.name}>
                      {m.name}
                    </p>
                    <div className="mt-1 flex items-center gap-1.5 text-xs text-slate-400 dark:text-slate-500">
                      <ModeIcon size={12} />
                      <span>{m.metrics.activeVersion}</span>
                    </div>
                    <div className="mt-1.5">
                      <StatusBadge status={m.status} />
                    </div>
                  </div>
                );
              })}
            </div>

            {/* Filas de rendimiento */}
            {perfRows.map((row) => {
              const cells = models.map((m) => row.pick(m));
              const nums = cells.map((c) => toNumber(c.value));
              const best = bestIndices(nums, true);
              return (
                <div
                  key={row.label}
                  className="grid items-center gap-3 border-t border-slate-100 py-3 dark:border-slate-800"
                  style={gridCols}
                >
                  <span className="text-sm font-medium text-slate-500 dark:text-slate-400">{row.label}</span>
                  {cells.map((cell, i) => {
                    const { cls, Icon } = trendIcon[cell.direction];
                    const isBest = best.includes(i);
                    return (
                      <div
                        key={i}
                        className={`rounded-lg px-3 py-2 ${
                          isBest ? 'bg-brand-50 ring-1 ring-inset ring-brand-100 dark:bg-brand-500/10 dark:ring-brand-500/20' : ''
                        }`}
                      >
                        <div className="flex items-center gap-2">
                          <span
                            className={`text-lg font-bold tracking-tight ${
                              isBest ? 'text-brand-700 dark:text-brand-300' : 'text-slate-900 dark:text-slate-100'
                            }`}
                          >
                            {cell.value}
                          </span>
                          {isBest && (
                            <span className="rounded-full bg-brand-500 px-1.5 py-0.5 text-[10px] font-semibold uppercase text-white">
                              Mejor
                            </span>
                          )}
                        </div>
                        <span className={`mt-0.5 flex items-center gap-1 text-xs font-medium ${cls}`}>
                          <Icon size={12} />
                          {cell.delta}
                        </span>
                      </div>
                    );
                  })}
                </div>
              );
            })}

            {/* Features en alerta (menor = mejor) */}
            <div className="grid items-center gap-3 border-t border-slate-100 py-3 dark:border-slate-800" style={gridCols}>
              <span className="text-sm font-medium text-slate-500 dark:text-slate-400">Features en alerta</span>
              {alertCounts.map((count, i) => {
                const isBest = bestAlerts.includes(i);
                return (
                  <div
                    key={i}
                    className={`rounded-lg px-3 py-2 ${
                      isBest ? 'bg-brand-50 ring-1 ring-inset ring-brand-100 dark:bg-brand-500/10 dark:ring-brand-500/20' : ''
                    }`}
                  >
                    <span
                      className={`text-lg font-bold tracking-tight ${
                        count > 0 ? 'text-amber-600 dark:text-amber-400' : 'text-slate-900 dark:text-slate-100'
                      }`}
                    >
                      {count}
                    </span>
                  </div>
                );
              })}
            </div>

            {/* Modo de inferencia */}
            <div className="grid items-center gap-3 border-t border-slate-100 py-3 dark:border-slate-800" style={gridCols}>
              <span className="text-sm font-medium text-slate-500 dark:text-slate-400">Modo</span>
              {models.map((m) => (
                <span key={m.id} className="text-sm capitalize text-slate-700 dark:text-slate-200">
                  {m.mode}
                </span>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
