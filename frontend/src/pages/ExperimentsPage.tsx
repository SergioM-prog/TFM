// Histórico de entrenamientos por proyecto (ml_monitoring.training_runs):
// hiperparámetros, feature engineering, ventana de datos y métricas por run.
import { useEffect, useState } from 'react';
import { FlaskConical, BarChart3 } from 'lucide-react';
import { ProjectSelect } from '../components/ui/ProjectSelect';
import { useProject } from '../context/ProjectContext';
import { getProjectExperiments, type ExperimentRow } from '../services/projectsService';

const fmtDate = (iso: string) =>
  new Date(iso).toLocaleString('es-ES', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' });

const FE_LABEL: Record<string, string> = {
  baseline: 'Baseline (ordinal + imputación)',
  scaled: 'Escalado (StandardScaler)',
  log_scaled: 'Log + escalado (arcsinh)',
};

function HyperChips({ hp }: { hp: Record<string, number | string> }) {
  const entries = Object.entries(hp);
  if (!entries.length) return <span className="text-xs text-slate-400 dark:text-slate-600">—</span>;
  return (
    <div className="flex flex-wrap gap-1.5">
      {entries.map(([k, v]) => (
        <span key={k} className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[11px] text-slate-600 dark:bg-slate-800 dark:text-slate-300">
          {k}={typeof v === 'number' && !Number.isInteger(v) ? v.toFixed(4) : String(v)}
        </span>
      ))}
    </div>
  );
}

function Metric({ value, digits = 3, best }: { value: number | null; digits?: number; best?: boolean }) {
  if (value == null) return <span className="text-slate-400 dark:text-slate-600">—</span>;
  return (
    <span className={best ? 'font-bold text-emerald-600 dark:text-emerald-300' : 'text-slate-800 dark:text-slate-200'}>
      {value.toFixed(digits)}
    </span>
  );
}

export function ExperimentsPage() {
  const { selected } = useProject();
  const [rows, setRows] = useState<ExperimentRow[] | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    setLoading(true);
    getProjectExperiments(selected.id)
      .then((d) => { if (active) setRows(d); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [selected.id]);

  const bestAuc = Math.max(...(rows ?? []).map((r) => r.roc_auc ?? 0), 0);

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-slate-50">Experimentos</h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Entrenamientos del proyecto: hiperparámetros, feature engineering y métricas de cada run
          </p>
        </div>
        <ProjectSelect />
      </header>

      <div className="rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900/60">
        {loading ? (
          <p className="p-8 text-center text-sm text-slate-500">Cargando experimentos…</p>
        ) : !rows?.length ? (
          <div className="flex min-h-[220px] flex-col items-center justify-center px-6 py-10 text-center">
            <BarChart3 className="mb-2 text-slate-400 dark:text-slate-600" size={22} />
            <p className="text-sm text-slate-500 dark:text-slate-400">
              Sin entrenamientos registrados para este proyecto. Lanza uno desde Alertas
              o con mlops/scripts/run_experiments.py.
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-slate-200 text-left text-xs font-medium text-slate-500 dark:border-slate-800">
                  <th className="px-4 py-3">Fecha</th>
                  <th className="px-4 py-3">Feature engineering</th>
                  <th className="px-4 py-3">Estrategia HP</th>
                  <th className="px-4 py-3">Hiperparámetros</th>
                  <th className="px-4 py-3 text-right">ROC-AUC</th>
                  <th className="px-4 py-3 text-right">AP</th>
                  <th className="px-4 py-3 text-right">Gini</th>
                  <th className="px-4 py-3 text-right">Umbral</th>
                  <th className="px-4 py-3 text-right">Filas train</th>
                  <th className="px-4 py-3">Ventana</th>
                  <th className="px-4 py-3">Registro</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800/70">
                {rows.map((r) => (
                  <tr key={r.run_id} className="align-top text-slate-700 dark:text-slate-300">
                    <td className="whitespace-nowrap px-4 py-3 text-slate-500 dark:text-slate-400">{fmtDate(r.created_at)}</td>
                    <td className="px-4 py-3">
                      <span className="inline-flex items-center gap-1.5 text-slate-800 dark:text-slate-200">
                        <FlaskConical size={13} className="text-violet-500 dark:text-violet-400" />
                        {FE_LABEL[r.feature_engineering ?? ''] ?? r.feature_engineering ?? '—'}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                        {r.hp_strategy ?? '—'}
                      </span>
                      {r.param_source && r.param_source !== r.hp_strategy && (
                        <p className="mt-1 text-[11px] text-slate-500">{r.param_source}</p>
                      )}
                    </td>
                    <td className="max-w-[260px] px-4 py-3"><HyperChips hp={r.hyperparams} /></td>
                    <td className="px-4 py-3 text-right">
                      <Metric value={r.roc_auc} best={r.roc_auc != null && r.roc_auc === bestAuc} />
                    </td>
                    <td className="px-4 py-3 text-right"><Metric value={r.average_precision} /></td>
                    <td className="px-4 py-3 text-right"><Metric value={r.gini} /></td>
                    <td className="px-4 py-3 text-right"><Metric value={r.optimal_threshold} /></td>
                    <td className="px-4 py-3 text-right text-slate-500 dark:text-slate-400">{r.n_train_rows?.toLocaleString() ?? '—'}</td>
                    <td className="whitespace-nowrap px-4 py-3 text-xs text-slate-500 dark:text-slate-400">
                      {r.train_window_rows
                        ? `${r.train_window_rows.toLocaleString()} filas desde ${r.train_offset_rows?.toLocaleString() ?? 0}`
                        : 'tabla completa'}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3">
                      {r.registered ? (
                        <span className="rounded-full bg-emerald-100 px-2 py-0.5 text-xs font-medium text-emerald-700 ring-1 ring-emerald-500/30 dark:bg-emerald-500/15 dark:text-emerald-300">
                          v{r.model_version}
                        </span>
                      ) : (
                        <span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs text-slate-500 dark:bg-slate-700/40 dark:text-slate-400">
                          no registrado
                        </span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
