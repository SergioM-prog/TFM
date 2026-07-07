// Centro de alertas por proyecto: alertas reales derivadas de
// ml_monitoring.data_drift (data drift sobre umbral) y
// ml_monitoring.model_performance (degradación / concept drift), con botón
// para lanzar el reentrenamiento del proyecto en Vertex AI.
import { useEffect, useState } from 'react';
import { AlertTriangle, BellRing, CheckCircle2, ExternalLink, RefreshCw, TrendingDown } from 'lucide-react';
import { ProjectSelect } from '../components/ui/ProjectSelect';
import { RetrainModal } from '../features/alerts/RetrainModal';
import { useProject } from '../context/ProjectContext';
import { useToast } from '../context/ToastContext';
import {
  getProjectAlerts, retrainProject,
  type ProjectAlert, type RetrainOptions, type RetrainResponse,
} from '../services/projectsService';

const fmtDate = (iso: string | null) =>
  iso ? new Date(iso).toLocaleString('es-ES', { day: '2-digit', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' }) : '—';

const SEVERITY = {
  critical: { text: 'Crítica', cls: 'bg-red-100 text-red-700 ring-red-500/30 dark:bg-red-500/15 dark:text-red-300' },
  warning:  { text: 'Aviso',   cls: 'bg-amber-100 text-amber-700 ring-amber-500/30 dark:bg-amber-500/15 dark:text-amber-300' },
} as const;

const TYPE_LABEL = {
  data_drift:    { text: 'Data drift',    icon: AlertTriangle },
  concept_drift: { text: 'Concept drift', icon: TrendingDown },
} as const;

export function AlertsPage() {
  const { selected } = useProject();
  const { showToast } = useToast();
  const [alerts, setAlerts] = useState<ProjectAlert[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [retraining, setRetraining] = useState(false);
  const [configOpen, setConfigOpen] = useState(false);
  const [lastJob, setLastJob] = useState<RetrainResponse | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setLastJob(null);
    getProjectAlerts(selected.id)
      .then((d) => { if (active) setAlerts(d); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [selected.id]);

  async function handleRetrain(opts: RetrainOptions) {
    setRetraining(true);
    try {
      const res = await retrainProject(selected.id, opts);
      setLastJob(res);
      setConfigOpen(false);
      showToast(`Reentrenamiento de ${selected.label} lanzado en Vertex AI`, 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Error lanzando el reentrenamiento', 'error');
    } finally {
      setRetraining(false);
    }
  }

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-slate-50">Centro de Alertas</h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Alertas de drift del proyecto y acción de reentrenamiento
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <ProjectSelect />
          <button
            type="button"
            onClick={() => setConfigOpen(true)}
            disabled={retraining}
            className="inline-flex items-center gap-2 rounded-lg bg-gradient-to-br from-violet-500 to-fuchsia-600 px-4 py-2 text-sm font-semibold text-white transition-opacity hover:opacity-90 disabled:opacity-50"
          >
            <RefreshCw size={15} className={retraining ? 'animate-spin' : ''} />
            {retraining ? 'Lanzando…' : 'Reentrenar proyecto'}
          </button>
        </div>
      </header>

      {lastJob && (
        <div className="flex flex-wrap items-center gap-2 rounded-xl border border-emerald-500/30 bg-emerald-50 px-4 py-3 text-sm text-emerald-700 dark:bg-emerald-500/10 dark:text-emerald-200">
          <CheckCircle2 size={16} className="shrink-0" />
          <span>Pipeline de entrenamiento enviado: {lastJob.display_name}.</span>
          <a
            href={lastJob.console_url}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1 font-medium text-emerald-700 underline-offset-2 hover:underline dark:text-emerald-300"
          >
            Ver en la consola de Vertex AI <ExternalLink size={13} />
          </a>
        </div>
      )}

      <div className="rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900/60">
        {loading ? (
          <p className="p-8 text-center text-sm text-slate-500">Cargando alertas…</p>
        ) : alerts == null ? (
          <div className="flex min-h-[200px] flex-col items-center justify-center px-6 py-10 text-center">
            <BellRing className="mb-2 text-slate-400 dark:text-slate-600" size={22} />
            <p className="text-sm text-slate-500 dark:text-slate-400">Conecta la API para ver las alertas del proyecto.</p>
          </div>
        ) : alerts.length === 0 ? (
          <div className="flex min-h-[200px] flex-col items-center justify-center px-6 py-10 text-center">
            <CheckCircle2 className="mb-2 text-emerald-500 dark:text-emerald-400" size={24} />
            <p className="text-sm font-medium text-slate-800 dark:text-slate-200">Sin alertas activas</p>
            <p className="mt-1 text-xs text-slate-500">
              Ni el data drift ni el rendimiento superan los umbrales configurados
              ({Math.round(selected.drift_share_threshold * 100)}% de features / AUC {selected.min_auc_threshold}).
            </p>
          </div>
        ) : (
          <ul className="divide-y divide-slate-200 dark:divide-slate-800/70">
            {alerts.map((a) => {
              const sev = SEVERITY[a.severity];
              const type = TYPE_LABEL[a.type];
              const Icon = type.icon;
              return (
                <li key={a.id} className="flex flex-wrap items-center gap-4 px-5 py-4">
                  <span className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-lg ${a.severity === 'critical' ? 'bg-red-100 text-red-600 dark:bg-red-500/15 dark:text-red-300' : 'bg-amber-100 text-amber-600 dark:bg-amber-500/15 dark:text-amber-300'}`}>
                    <Icon size={17} />
                  </span>
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <p className="text-sm font-medium text-slate-900 dark:text-slate-100">{type.text}</p>
                      <span className={`rounded-full px-2 py-0.5 text-[11px] font-medium ring-1 ${sev.cls}`}>{sev.text}</span>
                    </div>
                    <p className="mt-0.5 text-sm text-slate-600 dark:text-slate-400">{a.message}</p>
                  </div>
                  <span className="shrink-0 text-xs text-slate-500">{fmtDate(a.evaluated_at)}</span>
                </li>
              );
            })}
          </ul>
        )}
      </div>

      <p className="text-xs text-slate-500">
        Las alertas se derivan de las tablas de monitorización en BigQuery: data drift cuando el
        porcentaje de features con drift supera el umbral del proyecto, y concept drift cuando el
        ROC-AUC del champion cae por debajo del mínimo. El reentrenamiento lanza el training
        pipeline de Vertex AI para este proyecto; la nueva versión queda como challenger hasta su
        promoción manual.
      </p>

      <RetrainModal
        open={configOpen}
        projectLabel={selected.label}
        submitting={retraining}
        onClose={() => setConfigOpen(false)}
        onSubmit={handleRetrain}
      />
    </div>
  );
}
