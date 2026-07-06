import { useEffect, useState } from 'react';
import { X } from 'lucide-react';
import { Button } from '../../components/ui/Button';
import { severityStyles } from './severity';
import { AlertStatusBadge, formatDateTime } from './alertUi';
import type { AlertRecord, ResolutionAction } from '../../types/model';

interface ResolveAlertDrawerProps {
  open: boolean;
  alert: AlertRecord | null;
  onClose: () => void;
  onResolve: (action: ResolutionAction, notes: string) => void;
}

const actionOptions: ResolutionAction[] = [
  'Reentrenamiento lanzado',
  'Rollback a versión anterior',
  'Ajuste de umbral',
  'Falsa alarma',
];

export function ResolveAlertDrawer({ open, alert, onClose, onResolve }: ResolveAlertDrawerProps) {
  const [action, setAction] = useState<ResolutionAction | ''>('');
  const [notes, setNotes] = useState('');

  // Resetea el formulario cada vez que se abre con una alerta nueva.
  useEffect(() => {
    if (open) {
      setAction('');
      setNotes('');
    }
  }, [open, alert?.id]);

  // ESC para cerrar + bloqueo de scroll de fondo.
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

  if (!open || !alert) return null;

  const sev = severityStyles[alert.severity];

  function handleSave() {
    if (!action) return;
    onResolve(action as ResolutionAction, notes.trim());
  }

  return (
    <div className="fixed inset-0 z-50" role="dialog" aria-modal="true" aria-label="Resolver alerta">
      {/* Backdrop */}
      <div className="absolute inset-0 animate-fade-in bg-slate-900/40 backdrop-blur-sm dark:bg-black/60" onClick={onClose} />

      {/* Panel lateral */}
      <div className="absolute right-0 top-0 flex h-full w-full max-w-md animate-slide-in-right flex-col border-l border-slate-200 bg-white shadow-xl dark:border-slate-800 dark:bg-slate-900">
        <header className="flex items-start justify-between gap-4 border-b border-slate-100 px-6 py-4 dark:border-slate-800">
          <div>
            <h2 className="text-lg font-semibold text-slate-900 dark:text-slate-100">Resolver alerta</h2>
            <p className="mt-0.5 text-sm text-slate-500 dark:text-slate-400">{alert.id}</p>
          </div>
          <button
            onClick={onClose}
            className="rounded-md p-1 text-slate-400 transition-colors hover:bg-slate-100 hover:text-slate-600 dark:hover:bg-slate-800 dark:hover:text-slate-300"
            aria-label="Cerrar"
          >
            <X size={20} />
          </button>
        </header>

        <div className="flex-1 space-y-6 overflow-auto px-6 py-5 scrollbar-thin">
          {/* Resumen de la alerta */}
          <section className={`rounded-xl border ${sev.card} p-4`}>
            <div className="flex items-center justify-between gap-2">
              <span className="text-sm font-semibold text-slate-900 dark:text-slate-100">{alert.modelName}</span>
              <AlertStatusBadge status={alert.status} />
            </div>
            <dl className="mt-3 space-y-1.5 text-sm">
              <div className="flex justify-between gap-3">
                <dt className="text-slate-500 dark:text-slate-400">Anomalía</dt>
                <dd className={`font-medium ${sev.text}`}>{alert.anomaly}</dd>
              </div>
              <div className="flex justify-between gap-3">
                <dt className="text-slate-500 dark:text-slate-400">Severidad</dt>
                <dd className="font-medium capitalize text-slate-700 dark:text-slate-200">{sev.label}</dd>
              </div>
              <div className="flex justify-between gap-3">
                <dt className="text-slate-500 dark:text-slate-400">Detectada</dt>
                <dd className="text-slate-700 dark:text-slate-200">{formatDateTime(alert.timestamp)}</dd>
              </div>
            </dl>
          </section>

          {/* Acción tomada */}
          <div>
            <label className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-300">Acción tomada</label>
            <select
              value={action}
              onChange={(e) => setAction(e.target.value as ResolutionAction)}
              className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700 focus:border-brand-400 focus:outline-none focus:ring-2 focus:ring-brand-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
            >
              <option value="" disabled>
                Selecciona una acción…
              </option>
              {actionOptions.map((opt) => (
                <option key={opt} value={opt}>
                  {opt}
                </option>
              ))}
            </select>
            {action === 'Falsa alarma' && (
              <p className="mt-1.5 text-xs text-slate-400 dark:text-slate-500">
                La alerta se archivará como <span className="font-medium">Ignorada</span>.
              </p>
            )}
          </div>

          {/* Comentario técnico */}
          <div>
            <label className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-300">
              Comentario técnico
            </label>
            <textarea
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              rows={5}
              placeholder="Describe cómo se diagnosticó y resolvió la incidencia…"
              className="w-full resize-none rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700 placeholder:text-slate-400 focus:border-brand-400 focus:outline-none focus:ring-2 focus:ring-brand-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:placeholder:text-slate-500"
            />
          </div>
        </div>

        <footer className="flex justify-end gap-3 border-t border-slate-100 px-6 py-4 dark:border-slate-800">
          <Button variant="secondary" onClick={onClose}>
            Cancelar
          </Button>
          <Button onClick={handleSave} disabled={!action}>
            Guardar y marcar como resuelta
          </Button>
        </footer>
      </div>
    </div>
  );
}
