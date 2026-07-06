import { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Bell, ArrowRight } from 'lucide-react';
import { useModels } from '../../context/ModelsContext';
import { severityStyles } from '../../features/alerts/severity';
import { formatDateTime } from '../../features/alerts/alertUi';

/** Campana de alertas flotante (FAB). Lee la fuente única de ModelsContext. */
export function AlertsBell() {
  const { alerts } = useModels();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  const activeAlerts = alerts.filter((a) => a.status === 'active');
  const count = activeAlerts.length;

  // Cierra el panel al hacer clic fuera.
  useEffect(() => {
    if (!open) return;
    function onClick(e: MouseEvent) {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    }
    document.addEventListener('mousedown', onClick);
    return () => document.removeEventListener('mousedown', onClick);
  }, [open]);

  return (
    <div ref={ref} className="fixed bottom-6 right-6 z-50">
      {/* Panel desplegable (se abre hacia arriba) */}
      {open && (
        <div className="absolute bottom-full right-0 mb-3 w-80 origin-bottom-right animate-modal-pop overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xl dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3 dark:border-slate-800">
            <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">Alertas activas</h3>
            <span className="text-xs text-slate-400 dark:text-slate-500">{count} sin resolver</span>
          </div>

          <div className="max-h-96 overflow-auto scrollbar-thin p-2">
            {count === 0 ? (
              <p className="px-4 py-8 text-center text-sm text-slate-400 dark:text-slate-500">
                No hay alertas activas 🎉
              </p>
            ) : (
              activeAlerts.map((alert) => {
                const s = severityStyles[alert.severity];
                return (
                  <button
                    key={alert.id}
                    onClick={() => {
                      setOpen(false);
                      navigate(`/model/${alert.modelId}`);
                    }}
                    className={`mb-1 block w-full rounded-lg border ${s.card} p-3 text-left transition-shadow hover:shadow-card`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="truncate text-sm font-semibold text-slate-900 dark:text-slate-100">
                        {alert.modelName}
                      </span>
                      <span
                        className={`shrink-0 rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase ${s.badge}`}
                      >
                        {s.label}
                      </span>
                    </div>
                    <p className="mt-0.5 text-xs font-medium text-slate-500 dark:text-slate-400">{alert.anomaly}</p>
                    <p className={`mt-1 text-xs ${s.text}`}>{alert.message ?? alert.anomaly}</p>
                    <p className="mt-1 text-[11px] text-slate-400 dark:text-slate-500">{formatDateTime(alert.timestamp)}</p>
                  </button>
                );
              })
            )}
          </div>

          {/* Enlace al centro de alertas */}
          <button
            onClick={() => {
              setOpen(false);
              navigate('/alertas');
            }}
            className="flex w-full items-center justify-center gap-1.5 border-t border-slate-100 px-4 py-3 text-sm font-medium text-brand-600 transition-colors hover:bg-brand-50 dark:border-slate-800 dark:text-brand-400 dark:hover:bg-brand-500/10"
          >
            Ver todas las alertas
            <ArrowRight size={15} />
          </button>
        </div>
      )}

      {/* Botón flotante */}
      <button
        onClick={() => setOpen((o) => !o)}
        className="relative flex h-12 w-12 items-center justify-center rounded-full border border-slate-200 bg-white text-slate-600 shadow-lg transition-colors hover:text-brand-600 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300 dark:hover:text-brand-400"
        aria-label={`Alertas${count > 0 ? ` (${count} sin resolver)` : ''}`}
      >
        <Bell size={20} />
        {count > 0 && (
          <span className="absolute -right-0.5 -top-0.5 flex h-5 min-w-5 items-center justify-center rounded-full bg-red-500 px-1 text-[10px] font-semibold leading-none text-white">
            {count}
          </span>
        )}
      </button>
    </div>
  );
}
