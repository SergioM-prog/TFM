import { useEffect, useState } from 'react';
import type { ReactNode } from 'react';
import { Link } from 'react-router-dom';
import {
  Boxes, TrendingUp, BarChart3, Bell, CalendarDays, ArrowRight,
  CheckCircle2, AlertTriangle, Info, RefreshCw,
} from 'lucide-react';
import { Line, LineChart, ResponsiveContainer, Tooltip as RTooltip, XAxis, YAxis, CartesianGrid } from 'recharts';
import { Sparkline } from '../components/charts/Sparkline';
import { useChartTheme } from '../components/charts/chartTheme';
import {
  fetchModelDrift, fetchModelPerformance, driftLevel,
  type ModelDrift, type PerfPoint,
} from '../services/overviewService';
import type { MetricPoint } from '../types/model';
import { usePermissions } from '../context/PermissionsContext';

// Modelos monitorizados (ids reales del backend). Solo 'credit-risk' tiene
// monitorización de drift conectada hoy; el resto se muestra "sin datos".
const MONITORED = [
  { id: 'credit-risk', label: 'credit_score_model' },
  { id: 'churn', label: 'churn_model' },
  { id: 'fraud', label: 'fraud_detection_model' },
];

// Permission/inference id behind each monitored model, to gate by can_view.
const MONITORED_PERM: Record<string, string> = {
  'credit-risk': 'credit',
  churn: 'telco',
  fraud: 'paysim',
};

const LEVEL_BADGE: Record<string, { text: string; cls: string }> = {
  low:      { text: 'Bajo',     cls: 'bg-emerald-50 text-emerald-700 ring-emerald-500/20 dark:bg-emerald-500/15 dark:text-emerald-300 dark:ring-emerald-500/30' },
  moderate: { text: 'Moderado', cls: 'bg-amber-50 text-amber-700 ring-amber-500/20 dark:bg-amber-500/15 dark:text-amber-300 dark:ring-amber-500/30' },
  high:     { text: 'Alto',     cls: 'bg-red-50 text-red-700 ring-red-500/20 dark:bg-red-500/15 dark:text-red-300 dark:ring-red-500/30' },
  none:     { text: 'Sin datos', cls: 'bg-slate-100 text-slate-500 ring-slate-300 dark:bg-slate-600/20 dark:text-slate-400 dark:ring-slate-600/30' },
};

const LEVEL_COLOR: Record<string, string> = {
  low: '#34d399', moderate: '#fbbf24', high: '#f87171', none: '#64748b',
};

function fmtAgo(iso: string | null): string {
  if (!iso) return '—';
  const diff = Date.now() - new Date(iso).getTime();
  const h = Math.floor(diff / 3.6e6);
  if (h < 1) return 'hace <1 h';
  if (h < 24) return `hace ${h} h`;
  return `hace ${Math.floor(h / 24)} d`;
}

// ── Bloques UI ────────────────────────────────────────────────────────────

function Panel({ title, action, children }: { title: string; action?: ReactNode; children: ReactNode }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-card dark:border-slate-800 dark:bg-slate-900/60">
      <div className="mb-4 flex items-center justify-between">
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
      <p className="text-2xl font-bold tracking-tight text-slate-900 dark:text-slate-50">{value}</p>
      {hint && <p className={`mt-1 text-xs ${hintCls ?? 'text-slate-400 dark:text-slate-500'}`}>{hint}</p>}
    </div>
  );
}

// Estado vacío "a ras" del panel que lo contiene: sin borde ni fondo propios,
// para no dibujar un recuadro dentro de otro recuadro.
function EmptyState({ note }: { note: string }) {
  return (
    <div className="flex h-full min-h-[180px] flex-col items-center justify-center px-6 py-10 text-center">
      <BarChart3 className="mb-2 text-slate-300 dark:text-slate-600" size={22} />
      <p className="text-sm text-slate-400 dark:text-slate-400">{note}</p>
    </div>
  );
}

// ── Página ──────────────────────────────────────────────────────────────

export function OverviewPage() {
  const chart = useChartTheme();
  const { canView } = usePermissions();
  // Only the models the user may view (admins see all); the rest never appear.
  const monitored = MONITORED.filter((m) => canView(MONITORED_PERM[m.id] ?? m.id));
  const [drift, setDrift] = useState<Record<string, ModelDrift | null>>({});
  const [perf, setPerf] = useState<PerfPoint[] | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    Promise.all(MONITORED.map((m) => fetchModelDrift(m.id)))
      .then((results) => {
        if (!active) return;
        const map: Record<string, ModelDrift | null> = {};
        MONITORED.forEach((m, i) => { map[m.id] = results[i]; });
        setDrift(map);
      })
      .finally(() => { if (active) setLoading(false); });
    fetchModelPerformance('credit-risk').then((p) => { if (active) setPerf(p); });
    return () => { active = false; };
  }, []);

  const driftedModels = monitored.filter((m) => drift[m.id]?.driftDetected).length;
  const withData = monitored.filter((m) => drift[m.id]?.available).length;
  const activeAlerts = driftedModels; // derivado de drift real (aún sin sistema de alertas propio)
  const lastEval = monitored.map((m) => drift[m.id]?.evaluatedAt).filter(Boolean).sort().pop() ?? null;

  return (
    <div className="space-y-6">
      {/* Cabecera */}
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-slate-50">Resumen del Sistema</h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">Vista general del estado de tus modelos y pipelines</p>
        </div>
        <div className="flex items-center gap-4 text-xs">
          <span className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-50 px-3 py-1.5 font-medium text-emerald-700 ring-1 ring-emerald-500/20 dark:bg-emerald-500/15 dark:text-emerald-300 dark:ring-emerald-500/30">
            <span className="h-1.5 w-1.5 rounded-full bg-emerald-500 dark:bg-emerald-400" /> Entorno: Producción
          </span>
          <span className="inline-flex items-center gap-1.5 text-slate-400 dark:text-slate-500">
            <RefreshCw size={13} /> Última actualización: {fmtAgo(lastEval)}
          </span>
        </div>
      </header>

      {/* KPIs */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-5">
        <Kpi icon={<Boxes size={16} />} label="Modelos en Producción" value={monitored.length}
          hint="visibles para ti" accent="bg-violet-100 text-violet-600 dark:bg-violet-500/15 dark:text-violet-300" />
        <Kpi icon={<TrendingUp size={16} />} label="Inferencias (hoy)" value="—"
          hint="sin fuente conectada" accent="bg-sky-100 text-sky-600 dark:bg-sky-500/15 dark:text-sky-300" />
        <Kpi icon={<BarChart3 size={16} />} label="Data Drift (modelos)"
          value={loading ? '…' : `${driftedModels}/${monitored.length}`}
          hint={withData ? `${withData} con monitorización` : 'sin datos'} accent="bg-fuchsia-100 text-fuchsia-600 dark:bg-fuchsia-500/15 dark:text-fuchsia-300" />
        <Kpi icon={<Bell size={16} />} label="Alertas Activas" value={loading ? '…' : activeAlerts}
          hint={activeAlerts ? 'Requiere atención' : 'todo estable'}
          hintCls={activeAlerts ? 'text-red-500 dark:text-red-400' : undefined} accent="bg-red-100 text-red-600 dark:bg-red-500/15 dark:text-red-300" />
        <Kpi icon={<CalendarDays size={16} />} label="Última Evaluación" value={fmtAgo(lastEval)}
          hint="monitorización de drift" accent="bg-amber-100 text-amber-600 dark:bg-amber-500/15 dark:text-amber-300" />
      </div>

      {/* Fila: rendimiento + drift */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Panel
          title="Rendimiento de Modelos en Producción"
          action={<span className="text-xs text-slate-400 dark:text-slate-500">ROC-AUC · monitorizado sobre datos actuales</span>}
        >
          {perf == null ? (
            <EmptyState note="Conecta la API para ver el rendimiento monitorizado." />
          ) : perf.length === 0 ? (
            <EmptyState note="Aún sin evaluaciones. Ejecuta mlops/scripts/evaluate_performance.py para el primer punto real." />
          ) : perf.length >= 2 ? (
            <ResponsiveContainer width="100%" height={260}>
              <LineChart
                data={perf.map((p) => ({ label: new Date(p.evaluatedAt).toLocaleDateString(), rocAuc: p.rocAuc, f1: p.f1 }))}
                margin={{ top: 8, right: 12, bottom: 0, left: -8 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke={chart.grid} vertical={false} />
                <XAxis dataKey="label" tick={{ fontSize: 11, fill: chart.tick }} tickLine={false} axisLine={{ stroke: chart.axisLine }} />
                <YAxis domain={[0, 1]} tick={{ fontSize: 11, fill: chart.tick }} tickLine={false} axisLine={false} width={36} />
                <RTooltip contentStyle={chart.tooltip} labelStyle={chart.tooltipLabel} />
                <Line type="monotone" dataKey="rocAuc" name="ROC-AUC" stroke="#a78bfa" strokeWidth={2.5} dot={{ r: 3 }} />
                <Line type="monotone" dataKey="f1" name="F1" stroke="#34d399" strokeWidth={2} dot={{ r: 3 }} />
              </LineChart>
            </ResponsiveContainer>
          ) : (
            <div>
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
                {([
                  ['ROC-AUC', perf[0].rocAuc], ['F1', perf[0].f1], ['Precisión', perf[0].precision],
                  ['Recall', perf[0].recall], ['Accuracy', perf[0].accuracy],
                ] as [string, number | null][]).map(([k, v]) => (
                  <div key={k} className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-center dark:border-slate-800 dark:bg-slate-900/40">
                    <p className="text-xs text-slate-500 dark:text-slate-400">{k}</p>
                    <p className="mt-1 text-xl font-bold text-slate-900 dark:text-slate-50">{v == null ? '—' : v.toFixed(3)}</p>
                  </div>
                ))}
              </div>
              <p className="mt-3 text-xs text-slate-400 dark:text-slate-500">
                credit_score_model · {perf[0].modelVersion} · {perf[0].nSamples?.toLocaleString()} muestras · monitorizado sobre datos actuales. La serie se acumula con cada evaluación/retrain.
              </p>
            </div>
          )}
        </Panel>

        <Panel
          title="Data Drift por Modelo"
          action={<Link to="/monitorizacion" className="inline-flex items-center gap-1 text-xs font-medium text-violet-600 hover:text-violet-500 dark:text-violet-400 dark:hover:text-violet-300">Ver monitoreo detallado <ArrowRight size={13} /></Link>}
        >
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-slate-200 text-left text-xs font-medium text-slate-500 dark:border-slate-800 dark:text-slate-500">
                  <th className="pb-2">Modelo</th>
                  <th className="pb-2">Drift Global (PSI)</th>
                  <th className="pb-2">Estado</th>
                  <th className="pb-2 text-right">Tendencia</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
                {monitored.map((m) => {
                  const d = drift[m.id];
                  const level = driftLevel(d?.available ? d.globalPsi : null);
                  const badge = LEVEL_BADGE[level];
                  const series: MetricPoint[] = (d?.features ?? [])
                    .filter((f) => f.drift_score != null)
                    .slice(0, 12)
                    .map((f, i) => ({ label: f.feature ?? `f${i}`, value: f.drift_score as number }));
                  return (
                    <tr key={m.id} className="text-slate-600 dark:text-slate-300">
                      <td className="py-3 font-medium text-slate-800 dark:text-slate-200">{m.label}</td>
                      <td className="py-3">
                        {d?.available && d.globalPsi != null
                          ? <span className={level === 'high' ? 'text-red-600 dark:text-red-400' : 'text-slate-800 dark:text-slate-200'}>{d.globalPsi.toFixed(2)}</span>
                          : <span className="text-slate-400 dark:text-slate-600">—</span>}
                      </td>
                      <td className="py-3">
                        <span className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ${badge.cls}`}>{badge.text}</span>
                      </td>
                      <td className="py-3">
                        <div className="ml-auto w-28">
                          {series.length
                            ? <Sparkline data={series} color={LEVEL_COLOR[level]} height={32} />
                            : <span className="block text-right text-xs text-slate-400 dark:text-slate-600">sin datos</span>}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          {loading && <p className="mt-3 text-xs text-slate-400 dark:text-slate-500">Cargando drift real…</p>}
        </Panel>
      </div>

      {/* Fila: experimentos + actividad */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Panel title="Últimos Experimentos">
          <EmptyState note="Sin registro de experimentos conectado. Falta una tabla/servicio de runs de entrenamiento (Vertex Pipelines) para poblar esta vista." />
        </Panel>

        <Panel title="Actividad Reciente">
          {lastEval ? (
            <ul className="space-y-4">
              <li className="flex gap-3">
                <CheckCircle2 size={18} className="mt-0.5 shrink-0 text-emerald-500 dark:text-emerald-400" />
                <div className="min-w-0 flex-1">
                  <div className="flex items-baseline justify-between gap-2">
                    <p className="text-sm font-medium text-slate-800 dark:text-slate-200">Monitorización de drift completada</p>
                    <span className="shrink-0 text-xs text-slate-400 dark:text-slate-500">{fmtAgo(lastEval)}</span>
                  </div>
                  <p className="text-xs text-slate-500 dark:text-slate-400">
                    credit_score_model: {drift['credit-risk']?.nDrifted}/{drift['credit-risk']?.nFeatures} features con drift (PSI)
                  </p>
                </div>
              </li>
              {drift['credit-risk']?.driftDetected && (
                <li className="flex gap-3">
                  <AlertTriangle size={18} className="mt-0.5 shrink-0 text-amber-500 dark:text-amber-400" />
                  <div className="min-w-0 flex-1">
                    <div className="flex items-baseline justify-between gap-2">
                      <p className="text-sm font-medium text-slate-800 dark:text-slate-200">Data drift detectado</p>
                      <span className="shrink-0 text-xs text-slate-400 dark:text-slate-500">{fmtAgo(lastEval)}</span>
                    </div>
                    <p className="text-xs text-slate-500 dark:text-slate-400">Drift por encima del umbral en credit_score_model</p>
                  </div>
                </li>
              )}
              <li className="flex gap-3">
                <Info size={18} className="mt-0.5 shrink-0 text-sky-500 dark:text-sky-400" />
                <div className="min-w-0 flex-1">
                  <p className="text-sm text-slate-500 dark:text-slate-400">
                    El resto del feed (entrenamientos, despliegues, inferencias) se conectará cuando haya un registro de actividad.
                  </p>
                </div>
              </li>
            </ul>
          ) : (
            <EmptyState note="Sin actividad conectada todavía. Ejecuta el pipeline de monitorización para ver eventos reales aquí." />
          )}
        </Panel>
      </div>
    </div>
  );
}
