import { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Bell, ArrowRight, AlertTriangle, TrendingDown } from 'lucide-react';
import { useProject } from '../../context/ProjectContext';
import { getProjectAlerts, type ProjectAlert } from '../../services/projectsService';

/** Campana de alertas flotante (FAB). Muestra las alertas reales de drift del
 *  proyecto seleccionado (misma fuente que el Centro de Alertas). */
export function AlertsBell() {
  const { selected } = useProject();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const [alerts, setAlerts] = useState<ProjectAlert[]>([]);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let active = true;
    getProjectAlerts(selected.id).then((d) => { if (active) setAlerts(d ?? []); });
    return () => { active = false; };
  }, [selected.id]);

  const count = alerts.length;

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
            <h3 className="text-sm font-semibold text-slate-900 dark:text-slate-100">Alertas de drift</h3>
            <span className="text-xs text-slate-400 dark:text-slate-500">{selected.label}</span>
          </div>

          <div className="max-h-96 overflow-auto scrollbar-thin p-2">
            {count === 0 ? (
              <p className="px-4 py-8 text-center text-sm text-slate-400 dark:text-slate-500">
                No hay alertas activas 🎉
              </p>
            ) : (
              alerts.slice(0, 6).map((alert) => {
                const critical = alert.severity === 'critical';
                const Icon = alert.type === 'data_drift' ? AlertTriangle : TrendingDown;
                return (
                  <button
                    key={alert.id}
                    onClick={() => {
                      setOpen(false);
                      navigate('/alertas');
                    }}
                    className={`mb-1 block w-full rounded-lg border p-3 text-left transition-shadow hover:shadow-card ${critical ? 'border-red-200 bg-red-50/60 dark:border-red-500/30 dark:bg-red-500/10' : 'border-amber-200 bg-amber-50/60 dark:border-amber-500/30 dark:bg-amber-500/10'}`}
                  >
                    <div className="flex items-center gap-2">
                      <Icon size={14} className={critical ? 'text-red-500' : 'text-amber-500'} />
                      <span className="truncate text-sm font-semibold text-slate-900 dark:text-slate-100">
                        {alert.type === 'data_drift' ? 'Data drift' : 'Concept drift'}
                      </span>
                      <span className={`ml-auto shrink-0 rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase ${critical ? 'bg-red-100 text-red-600 dark:bg-red-500/20 dark:text-red-300' : 'bg-amber-100 text-amber-700 dark:bg-amber-500/20 dark:text-amber-300'}`}>
                        {critical ? 'Crítica' : 'Aviso'}
                      </span>
                    </div>
                    <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">{alert.message}</p>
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
        className="relative flex h-12 w-12 items-center justify-center rounded-full border border-slate-200 bg-white text-slate-600 shadow-lg transition-colors hover:text-brand-600 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300 dark:hover:text-brand-400"
        aria-label={`Alertas${count > 0 ? ` (${count} activas)` : ''}`}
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
