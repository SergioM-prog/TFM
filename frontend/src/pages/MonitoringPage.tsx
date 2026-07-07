// Monitorización por proyecto: data drift (PSI por feature y evolución) y
// concept drift (degradación de métricas del champion en producción).
import { useEffect, useState } from 'react';
import type { ReactNode } from 'react';
import { Activity, BarChart3 } from 'lucide-react';
import {
  CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer,
  Tooltip as RTooltip, XAxis, YAxis,
} from 'recharts';
import { ProjectSelect } from '../components/ui/ProjectSelect';
import { useChartTheme } from '../components/charts/chartTheme';
import { useProject } from '../context/ProjectContext';
import { getProjectMonitoring, type ProjectMonitoring } from '../services/projectsService';

const fmtDate = (iso: string) =>
  new Date(iso).toLocaleString('es-ES', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' });

function Panel({ title, action, children }: { title: string; action?: ReactNode; children: ReactNode }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-card dark:border-slate-800 dark:bg-slate-900/60">
      <div className="mb-4 flex items-center justify-between gap-3">
        <h2 className="text-base font-semibold text-slate-900 dark:text-slate-100">{title}</h2>
        {action}
      </div>
      {children}
    </div>
  );
}

function Empty({ note }: { note: string }) {
  return (
    <div className="flex min-h-[180px] flex-col items-center justify-center rounded-lg border border-dashed border-slate-300 bg-slate-50 px-6 py-10 text-center dark:border-slate-700 dark:bg-slate-900/40">
      <BarChart3 className="mb-2 text-slate-400 dark:text-slate-600" size={22} />
      <p className="text-sm text-slate-500 dark:text-slate-400">{note}</p>
    </div>
  );
}

/** Barra de PSI con bandas estándar (0.1 warning / 0.25 alerta). */
function PsiBar({ score }: { score: number | null }) {
  if (score == null) return <span className="text-xs text-slate-400 dark:text-slate-600">—</span>;
  const pct = Math.min(score / 0.5, 1) * 100;
  const color = score >= 0.25 ? 'bg-red-400' : score >= 0.1 ? 'bg-amber-400' : 'bg-emerald-400';
  return (
    <div className="flex items-center gap-2">
      <div className="h-1.5 w-24 overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
        <div className={`h-full rounded-full ${color}`} style={{ width: `${pct}%` }} />
      </div>
      <span className="font-mono text-xs text-slate-600 dark:text-slate-300">{score.toFixed(3)}</span>
    </div>
  );
}

export function MonitoringPage() {
  const { selected } = useProject();
  const chart = useChartTheme();
  const [data, setData] = useState<ProjectMonitoring | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    setLoading(true);
    getProjectMonitoring(selected.id)
      .then((d) => { if (active) setData(d); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [selected.id]);

  const dd = data?.data_drift;
  const cd = data?.concept_drift;

  const driftSeries = [...(dd?.runs ?? [])]
    .sort((a, b) => a.evaluated_at.localeCompare(b.evaluated_at))
    .map((r) => ({ label: fmtDate(r.evaluated_at), share: r.share_drifted }));

  const perfSeries = [...(cd?.history ?? [])]
    .sort((a, b) => a.evaluated_at.localeCompare(b.evaluated_at))
    .map((p) => ({
      label: fmtDate(p.evaluated_at), rocAuc: p.roc_auc, f1: p.f1_score,
      recall: p.recall, version: p.model_version,
    }));

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-slate-100">Monitorización</h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Data drift (PSI, Evidently) y concept drift (rendimiento en producción) del proyecto
          </p>
        </div>
        <ProjectSelect />
      </header>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Panel
          title="Data Drift — evolución"
          action={dd?.latest_run && (
            <span className="text-xs text-slate-500 dark:text-slate-400">
              último run: {fmtDate(dd.latest_run.evaluated_at)}
            </span>
          )}
        >
          {loading ? <Empty note="Cargando…" /> : !driftSeries.length ? (
            <Empty note="Sin ejecuciones de monitorización para este proyecto." />
          ) : (
            <ResponsiveContainer width="100%" height={240}>
              <LineChart data={driftSeries} margin={{ top: 8, right: 12, bottom: 0, left: -8 }}>
                <CartesianGrid strokeDasharray="3 3" stroke={chart.grid} vertical={false} />
                <XAxis dataKey="label" tick={{ fontSize: 11, fill: chart.tick }} tickLine={false} axisLine={{ stroke: chart.axisLine }} />
                <YAxis domain={[0, 1]} tickFormatter={(v: number) => `${Math.round(v * 100)}%`} tick={{ fontSize: 11, fill: chart.tick }} tickLine={false} axisLine={false} width={40} />
                <RTooltip contentStyle={chart.tooltip} labelStyle={chart.tooltipLabel} formatter={(v: number) => `${Math.round(v * 100)}%`} />
                <ReferenceLine y={dd!.threshold} stroke="#f87171" strokeDasharray="4 4" label={{ value: `umbral ${Math.round(dd!.threshold * 100)}%`, fill: '#f87171', fontSize: 10, position: 'insideTopRight' }} />
                <Line type="monotone" dataKey="share" name="% features con drift" stroke="#e879f9" strokeWidth={2.5} dot={{ r: 3 }} />
              </LineChart>
            </ResponsiveContainer>
          )}
        </Panel>

        <Panel
          title="Concept Drift — rendimiento del champion"
          action={<span className="text-xs text-slate-500 dark:text-slate-400">ml_monitoring.model_performance</span>}
        >
          {loading ? <Empty note="Cargando…" /> : !perfSeries.length ? (
            <Empty note="Sin evaluaciones de rendimiento en producción para este proyecto." />
          ) : (
            <ResponsiveContainer width="100%" height={240}>
              <LineChart data={perfSeries} margin={{ top: 8, right: 12, bottom: 0, left: -8 }}>
                <CartesianGrid strokeDasharray="3 3" stroke={chart.grid} vertical={false} />
                <XAxis dataKey="label" tick={{ fontSize: 11, fill: chart.tick }} tickLine={false} axisLine={{ stroke: chart.axisLine }} />
                <YAxis domain={[0, 1]} tick={{ fontSize: 11, fill: chart.tick }} tickLine={false} axisLine={false} width={36} />
                <RTooltip contentStyle={chart.tooltip} labelStyle={chart.tooltipLabel} />
                <ReferenceLine y={cd!.min_auc_threshold} stroke="#f87171" strokeDasharray="4 4" label={{ value: 'AUC mínimo', fill: '#f87171', fontSize: 10, position: 'insideBottomRight' }} />
                <Line type="monotone" dataKey="rocAuc" name="ROC-AUC" stroke="#a78bfa" strokeWidth={2.5} dot={{ r: 3 }} />
                <Line type="monotone" dataKey="f1" name="F1" stroke="#34d399" strokeWidth={2} dot={{ r: 3 }} />
                <Line type="monotone" dataKey="recall" name="Recall" stroke="#38bdf8" strokeWidth={1.5} dot={{ r: 2 }} />
              </LineChart>
            </ResponsiveContainer>
          )}
        </Panel>
      </div>

      <Panel
        title="Data Drift por feature (último run)"
        action={dd?.latest_run && (
          <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ${
            dd.latest_run.share_drifted >= dd.threshold
              ? 'bg-red-50 text-red-700 ring-red-500/20 dark:bg-red-500/15 dark:text-red-300 dark:ring-red-500/30'
              : 'bg-emerald-50 text-emerald-700 ring-emerald-500/20 dark:bg-emerald-500/15 dark:text-emerald-300 dark:ring-emerald-500/30'
          }`}>
            <Activity size={12} />
            {dd.latest_run.n_drifted}/{dd.latest_run.n_features} features ({Math.round(dd.latest_run.share_drifted * 100)}%)
          </span>
        )}
      >
        {loading ? <Empty note="Cargando…" /> : !dd?.latest_features.length ? (
          <Empty note="Sin detalle por feature. Ejecuta el pipeline de monitorización." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-slate-200 text-left text-xs font-medium text-slate-500 dark:border-slate-800 dark:text-slate-400">
                  <th className="py-2 pr-4">Feature</th>
                  <th className="py-2 pr-4">Tipo</th>
                  <th className="py-2 pr-4">PSI</th>
                  <th className="py-2 pr-4">Media ref → actual</th>
                  <th className="py-2">Drift</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
                {dd.latest_features.map((f) => (
                  <tr key={f.feature_name} className="text-slate-600 dark:text-slate-300">
                    <td className="py-2.5 pr-4 font-mono text-xs text-slate-700 dark:text-slate-200">{f.feature_name}</td>
                    <td className="py-2.5 pr-4 text-xs text-slate-500 dark:text-slate-400">{f.feature_type}</td>
                    <td className="py-2.5 pr-4"><PsiBar score={f.drift_score} /></td>
                    <td className="py-2.5 pr-4 font-mono text-xs text-slate-500 dark:text-slate-400">
                      {f.reference_mean != null && f.current_mean != null
                        ? `${f.reference_mean.toFixed(2)} → ${f.current_mean.toFixed(2)}`
                        : '—'}
                    </td>
                    <td className="py-2.5">
                      {f.drift_detected ? (
                        <span className="rounded-full bg-red-50 px-2 py-0.5 text-xs font-medium text-red-700 ring-1 ring-red-500/20 dark:bg-red-500/15 dark:text-red-300 dark:ring-red-500/30">drift</span>
                      ) : (
                        <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-xs font-medium text-emerald-700 ring-1 ring-emerald-500/20 dark:bg-emerald-500/15 dark:text-emerald-300 dark:ring-emerald-500/30">ok</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>
    </div>
  );
}
