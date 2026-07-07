import { useEffect, useState } from 'react';
import type { ReactNode } from 'react';
import { Link } from 'react-router-dom';
import {
  Boxes, TrendingUp, BarChart3, Bell, CalendarDays, ArrowRight,
  CheckCircle2, AlertTriangle, RefreshCw, FlaskConical,
} from 'lucide-react';
import { Line, LineChart, ResponsiveContainer, Tooltip as RTooltip, XAxis, YAxis, CartesianGrid, ReferenceLine } from 'recharts';
import { ProjectSelect } from '../components/ui/ProjectSelect';
import { useChartTheme } from '../components/charts/chartTheme';
import { useProject } from '../context/ProjectContext';
import { getProjectOverview, type ProjectOverview } from '../services/projectsService';

function fmtAgo(iso: string | null | undefined): string {
  if (!iso) return '—';
  const diff = Date.now() - new Date(iso).getTime();
  const h = Math.floor(diff / 3.6e6);
  if (h < 1) return 'hace <1 h';
  if (h < 24) return `hace ${h} h`;
  return `hace ${Math.floor(h / 24)} d`;
}

const fmtDate = (iso: string) =>
  new Date(iso).toLocaleString('es-ES', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' });

// ── Bloques UI ────────────────────────────────────────────────────────────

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

function Kpi({ icon, label, value, hint, hintCls, accent }: {
  icon: ReactNode; label: string; value: ReactNode; hint?: string; hintCls?: string; accent: string;
}) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-card dark:border-slate-800 dark:bg-slate-900/60">
      <div className="mb-3 flex items-center justify-between">
        <span className="text-xs font-medium text-slate-500 dark:text-slate-400">{label}</span>
        <span className={`flex h-8 w-8 items-center justify-center rounded-lg ${accent}`}>{icon}</span>
      </div>
      <p className="text-2xl font-bold tracking-tight text-slate-900 dark:text-slate-100">{value}</p>
      {hint && <p className={`mt-1 text-xs ${hintCls ?? 'text-slate-500 dark:text-slate-400'}`}>{hint}</p>}
    </div>
  );
}

// Sin h-full: con él, el recuadro punteado sumaba la altura del título del
// panel y desbordaba la tarjeta cuando el grid estiraba la fila.
function EmptyState({ note }: { note: string }) {
  return (
    <div className="flex min-h-[180px] flex-col items-center justify-center rounded-lg border border-dashed border-slate-300 bg-slate-50 px-6 py-10 text-center dark:border-slate-700 dark:bg-slate-900/40">
      <BarChart3 className="mb-2 text-slate-400 dark:text-slate-600" size={22} />
      <p className="text-sm text-slate-500 dark:text-slate-400">{note}</p>
    </div>
  );
}

// ── Página ──────────────────────────────────────────────────────────────

export function OverviewPage() {
  const { selected } = useProject();
  const chart = useChartTheme();
  const [data, setData] = useState<ProjectOverview | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    setLoading(true);
    getProjectOverview(selected.id)
      .then((d) => { if (active) setData(d); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [selected.id]);

  const drift = data?.drift;
  const perf = data?.performance;
  const experiments = data?.experiments.latest ?? [];
  const lastEval = drift?.latest?.evaluated_at ?? perf?.latest?.evaluated_at ?? null;

  const perfSeries = [...(perf?.history ?? [])]
    .sort((a, b) => a.evaluated_at.localeCompare(b.evaluated_at))
    .map((p) => ({ label: fmtDate(p.evaluated_at), rocAuc: p.roc_auc, f1: p.f1_score }));

  const driftSeries = [...(drift?.history ?? [])]
    .sort((a, b) => a.evaluated_at.localeCompare(b.evaluated_at))
    .map((r) => ({ label: fmtDate(r.evaluated_at), share: r.share_drifted }));

  return (
    <div className="space-y-6">
      {/* Cabecera */}
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-slate-100">Resumen del Sistema</h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">Estado del proyecto seleccionado: modelos, drift y experimentos</p>
        </div>
        <div className="flex flex-wrap items-center gap-4 text-xs">
          <ProjectSelect />
          <span className="inline-flex items-center gap-1.5 text-slate-500 dark:text-slate-400">
            <RefreshCw size={13} /> Última evaluación: {fmtAgo(lastEval)}
          </span>
        </div>
      </header>

      {/* KPIs */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-5">
        <Kpi icon={<Boxes size={16} />} label="Modelo" value={selected.model_display_name}
          hint={`tabla ${selected.bq_table}`} accent="bg-violet-500/15 text-violet-600 dark:text-violet-300" />
        <Kpi icon={<TrendingUp size={16} />} label="ROC-AUC (producción)"
          value={loading ? '…' : perf?.latest?.roc_auc?.toFixed(3) ?? '—'}
          hint={perf?.latest ? `versión ${perf.latest.model_version}` : 'sin evaluaciones'}
          accent="bg-sky-500/15 text-sky-600 dark:text-sky-300" />
        <Kpi icon={<BarChart3 size={16} />} label="Data Drift"
          value={loading ? '…' : drift?.latest ? `${Math.round(drift.latest.share_drifted * 100)}%` : '—'}
          hint={drift?.latest ? `${drift.latest.n_drifted}/${drift.latest.n_features} features (umbral ${Math.round((drift.threshold) * 100)}%)` : 'sin monitorización'}
          hintCls={drift?.alert ? 'text-red-500 dark:text-red-400' : undefined}
          accent="bg-fuchsia-500/15 text-fuchsia-600 dark:text-fuchsia-300" />
        <Kpi icon={<Bell size={16} />} label="Estado"
          value={loading ? '…' : drift?.alert || perf?.latest?.alert_triggered ? 'Alerta' : 'Estable'}
          hint={drift?.alert ? 'drift sobre el umbral' : perf?.latest?.alert_triggered ? 'rendimiento degradado' : 'todo en orden'}
          hintCls={drift?.alert || perf?.latest?.alert_triggered ? 'text-red-500 dark:text-red-400' : undefined}
          accent="bg-red-500/15 text-red-600 dark:text-red-300" />
        <Kpi icon={<CalendarDays size={16} />} label="Inferencias" value={loading ? '…' : data?.inference.n_batches ?? 0}
          hint={data?.inference.n_rows ? `${data.inference.n_rows.toLocaleString()} filas · ${fmtAgo(data.inference.last_uploaded_at)}` : 'sin lotes subidos'}
          accent="bg-amber-500/15 text-amber-600 dark:text-amber-300" />
      </div>

      {/* Fila: rendimiento + drift */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Panel
          title="Rendimiento de Modelos en Producción"
          action={<span className="text-xs text-slate-500 dark:text-slate-400">ROC-AUC / F1 · ml_monitoring.model_performance</span>}
        >
          {!perf?.available ? (
            <EmptyState note={loading ? 'Cargando…' : 'Aún sin evaluaciones de producción para este proyecto. Ejecuta el pipeline de monitorización para generar la serie.'} />
          ) : perfSeries.length >= 2 ? (
            <ResponsiveContainer width="100%" height={260}>
              <LineChart data={perfSeries} margin={{ top: 8, right: 12, bottom: 0, left: -8 }}>
                <CartesianGrid strokeDasharray="3 3" stroke={chart.grid} vertical={false} />
                <XAxis dataKey="label" tick={{ fontSize: 11, fill: chart.tick }} tickLine={false} axisLine={{ stroke: chart.axisLine }} />
                <YAxis domain={[0, 1]} tick={{ fontSize: 11, fill: chart.tick }} tickLine={false} axisLine={false} width={36} />
                <RTooltip contentStyle={chart.tooltip} labelStyle={chart.tooltipLabel} />
                <ReferenceLine y={perf.min_auc_threshold} stroke="#f87171" strokeDasharray="4 4" />
                <Line type="monotone" dataKey="rocAuc" name="ROC-AUC" stroke="#a78bfa" strokeWidth={2.5} dot={{ r: 3 }} />
                <Line type="monotone" dataKey="f1" name="F1" stroke="#34d399" strokeWidth={2} dot={{ r: 3 }} />
              </LineChart>
            </ResponsiveContainer>
          ) : (
            <div>
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
                {([
                  ['ROC-AUC', perf.latest?.roc_auc], ['F1', perf.latest?.f1_score],
                  ['Precisión', perf.latest?.precision], ['Recall', perf.latest?.recall],
                  ['Accuracy', perf.latest?.accuracy],
                ] as [string, number | null | undefined][]).map(([k, v]) => (
                  <div key={k} className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-center dark:border-slate-800 dark:bg-slate-900/40">
                    <p className="text-xs text-slate-500 dark:text-slate-400">{k}</p>
                    <p className="mt-1 text-xl font-bold text-slate-900 dark:text-slate-100">{v == null ? '—' : v.toFixed(3)}</p>
                  </div>
                ))}
              </div>
              <p className="mt-3 text-xs text-slate-500 dark:text-slate-400">
                {selected.model_display_name} · {perf.latest?.model_version} · {perf.latest?.n_samples?.toLocaleString()} muestras. La serie se acumula con cada ejecución de la monitorización.
              </p>
            </div>
          )}
        </Panel>

        <Panel
          title="Evolución del Data Drift"
          action={<Link to="/monitorizacion" className="inline-flex items-center gap-1 text-xs font-medium text-violet-600 hover:text-violet-500 dark:text-violet-400 dark:hover:text-violet-300">Ver monitoreo detallado <ArrowRight size={13} /></Link>}
        >
          {!drift?.available ? (
            <EmptyState note={loading ? 'Cargando…' : 'Sin ejecuciones de monitorización para este proyecto todavía.'} />
          ) : (
            <ResponsiveContainer width="100%" height={260}>
              <LineChart data={driftSeries} margin={{ top: 8, right: 12, bottom: 0, left: -8 }}>
                <CartesianGrid strokeDasharray="3 3" stroke={chart.grid} vertical={false} />
                <XAxis dataKey="label" tick={{ fontSize: 11, fill: chart.tick }} tickLine={false} axisLine={{ stroke: chart.axisLine }} />
                <YAxis domain={[0, 1]} tickFormatter={(v: number) => `${Math.round(v * 100)}%`} tick={{ fontSize: 11, fill: chart.tick }} tickLine={false} axisLine={false} width={40} />
                <RTooltip contentStyle={chart.tooltip} labelStyle={chart.tooltipLabel} formatter={(v: number) => `${Math.round(v * 100)}%`} />
                <ReferenceLine y={drift.threshold} stroke="#f87171" strokeDasharray="4 4" label={{ value: 'umbral', fill: '#f87171', fontSize: 10, position: 'insideTopRight' }} />
                <Line type="monotone" dataKey="share" name="% features con drift" stroke="#e879f9" strokeWidth={2.5} dot={{ r: 3 }} />
              </LineChart>
            </ResponsiveContainer>
          )}
        </Panel>
      </div>

      {/* Fila: experimentos + actividad */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Panel
          title="Últimos Experimentos"
          action={<Link to="/experimentos" className="inline-flex items-center gap-1 text-xs font-medium text-violet-600 hover:text-violet-500 dark:text-violet-400 dark:hover:text-violet-300">Ver todos <ArrowRight size={13} /></Link>}
        >
          {experiments.length === 0 ? (
            <EmptyState note={loading ? 'Cargando…' : 'Sin entrenamientos registrados aún para este proyecto.'} />
          ) : (
            <ul className="divide-y divide-slate-100 dark:divide-slate-800/70">
              {experiments.map((e) => (
                <li key={e.run_id} className="flex items-center gap-3 py-3">
                  <FlaskConical size={16} className="shrink-0 text-violet-500 dark:text-violet-400" />
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-medium text-slate-700 dark:text-slate-200">
                      {e.feature_engineering ?? 'baseline'} · {e.hp_strategy ?? '—'}
                      {e.model_version && <span className="ml-2 rounded bg-violet-500/15 px-1.5 py-0.5 text-[11px] text-violet-600 dark:text-violet-300">v{e.model_version}</span>}
                    </p>
                    <p className="text-xs text-slate-500 dark:text-slate-400">{fmtAgo(e.created_at)} · {e.n_train_rows?.toLocaleString() ?? '—'} filas</p>
                  </div>
                  <span className="shrink-0 text-sm font-semibold text-slate-900 dark:text-slate-100">
                    {e.roc_auc != null ? `AUC ${e.roc_auc.toFixed(3)}` : '—'}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </Panel>

        <Panel title="Actividad Reciente">
          {lastEval ? (
            <ul className="space-y-4">
              <li className="flex gap-3">
                <CheckCircle2 size={18} className="mt-0.5 shrink-0 text-emerald-500 dark:text-emerald-400" />
                <div className="min-w-0 flex-1">
                  <div className="flex items-baseline justify-between gap-2">
                    <p className="text-sm font-medium text-slate-700 dark:text-slate-200">Monitorización de drift completada</p>
                    <span className="shrink-0 text-xs text-slate-500 dark:text-slate-400">{fmtAgo(drift?.latest?.evaluated_at)}</span>
                  </div>
                  <p className="text-xs text-slate-500 dark:text-slate-400">
                    {selected.model_display_name}: {drift?.latest?.n_drifted}/{drift?.latest?.n_features} features con drift (PSI)
                  </p>
                </div>
              </li>
              {drift?.alert && (
                <li className="flex gap-3">
                  <AlertTriangle size={18} className="mt-0.5 shrink-0 text-amber-500 dark:text-amber-400" />
                  <div className="min-w-0 flex-1">
                    <div className="flex items-baseline justify-between gap-2">
                      <p className="text-sm font-medium text-slate-700 dark:text-slate-200">Data drift por encima del umbral</p>
                      <span className="shrink-0 text-xs text-slate-500 dark:text-slate-400">{fmtAgo(drift?.latest?.evaluated_at)}</span>
                    </div>
                    <p className="text-xs text-slate-500 dark:text-slate-400">
                      Revisa las <Link to="/alertas" className="text-violet-600 hover:text-violet-500 dark:text-violet-400 dark:hover:text-violet-300">alertas</Link> y considera reentrenar.
                    </p>
                  </div>
                </li>
              )}
              {experiments[0] && (
                <li className="flex gap-3">
                  <FlaskConical size={18} className="mt-0.5 shrink-0 text-sky-500 dark:text-sky-400" />
                  <div className="min-w-0 flex-1">
                    <div className="flex items-baseline justify-between gap-2">
                      <p className="text-sm font-medium text-slate-700 dark:text-slate-200">Entrenamiento completado</p>
                      <span className="shrink-0 text-xs text-slate-500 dark:text-slate-400">{fmtAgo(experiments[0].created_at)}</span>
                    </div>
                    <p className="text-xs text-slate-500 dark:text-slate-400">
                      {experiments[0].feature_engineering} · AUC {experiments[0].roc_auc?.toFixed(3) ?? '—'}
                      {experiments[0].registered ? ' · registrado en Model Registry' : ''}
                    </p>
                  </div>
                </li>
              )}
            </ul>
          ) : (
            <EmptyState note={loading ? 'Cargando…' : 'Sin actividad todavía. Ejecuta el pipeline de monitorización para ver eventos reales aquí.'} />
          )}
        </Panel>
      </div>
    </div>
  );
}
