import { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, Loader2, AlertTriangle, Calendar, RefreshCw, ArrowUpCircle } from 'lucide-react';
import { Card } from '../components/ui/Card';
import { StatusBadge } from '../components/ui/StatusBadge';
import { MetricStatCard } from '../components/ui/MetricStatCard';
import { F1EvolutionChart } from '../components/charts/F1EvolutionChart';
import { PsiDriftChart } from '../components/charts/PsiDriftChart';
import { PredictionDistributionChart } from '../components/charts/PredictionDistributionChart';
import { severityStyles } from '../features/alerts/severity';
import { formatDateTime } from '../features/alerts/alertUi';
import { useModels } from '../context/ModelsContext';
import { useToast } from '../context/ToastContext';
import { getModel, getDrift, triggerRetrain, promoteChallenger } from '../services/modelsService';
import type { Model, PsiFeature, DriftLevel, DriftResponse } from '../types/model';

/** Banda de drift según el PSI (estándar: <0.1 ok, 0.1-0.25 aviso, >0.25 alerta). */
function psiLevel(psi: number | null): DriftLevel {
  if (psi == null) return 'ok';
  if (psi > 0.25) return 'alert';
  if (psi >= 0.1) return 'warning';
  return 'ok';
}

/** Chip de leyenda con punto de color, para los encabezados de las gráficas. */
function LegendDot({ color, label }: { color: string; label: string }) {
  return (
    <span className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-500 dark:text-slate-400">
      <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: color }} />
      {label}
    </span>
  );
}

type TimeRange = '24h' | '7d' | '30d' | 'all';

const timeOptions: { value: TimeRange; label: string }[] = [
  { value: '24h', label: 'Últimas 24h' },
  { value: '7d', label: '7 Días' },
  { value: '30d', label: '30 Días' },
  { value: 'all', label: 'Todo' },
];

// Fracción del histórico que se muestra según el rango (simula un zoom temporal).
const keepFraction: Record<TimeRange, number> = { '24h': 0.5, '7d': 0.7, '30d': 0.9, all: 1 };

/** Recorta el array conservando los puntos más recientes según el rango. */
function sliceByRange<T>(data: T[], range: TimeRange): T[] {
  const keep = Math.max(1, Math.ceil(data.length * keepFraction[range]));
  return data.slice(0, keep);
}

export function ModelDetailPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const { getById, getActiveAlerts, resolveAlert } = useModels();
  const { showToast } = useToast();

  // El modelo del contexto es la fuente "viva": al resolver una alerta se
  // actualiza y el banner desaparece. Solo se consulta el servicio si no está
  // en memoria (p. ej. recarga directa en /model/:id).
  const contextModel = id ? getById(id) : undefined;
  const [fetched, setFetched] = useState<Model | undefined>(undefined);
  const [loading, setLoading] = useState(!contextModel);
  const [timeRange, setTimeRange] = useState<TimeRange>('7d');
  const [drift, setDrift] = useState<DriftResponse | null>(null);
  const [retraining, setRetraining] = useState(false);
  const [promoting, setPromoting] = useState(false);
  const model = contextModel ?? fetched;

  useEffect(() => {
    if (contextModel) {
      setLoading(false);
      return;
    }
    if (!id) return;
    let active = true;
    setLoading(true);
    getModel(id)
      .then((m) => {
        if (active) setFetched(m);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [id, contextModel]);

  // Drift real desde el backend (última ejecución del monitoring pipeline en BQ).
  useEffect(() => {
    if (!model) return;
    let active = true;
    getDrift(model.id)
      .then((d) => { if (active) setDrift(d); })
      .catch(() => { /* sin drift disponible: se usa el fallback */ });
    return () => { active = false; };
  }, [model?.id]);

  async function onRetrain(alertId?: string) {
    if (!model || retraining) return;
    setRetraining(true);
    showToast('Lanzando pipeline de reentrenamiento en Vertex AI…', 'info');
    try {
      const r = await triggerRetrain(model.id);
      showToast(`Reentrenamiento lanzado: ${r.display_name}`, 'success');
      if (alertId) {
        resolveAlert(alertId, 'Reentrenamiento lanzado',
          `Pipeline ${r.display_name} lanzado desde el panel de detalle.`);
      }
    } catch (e) {
      showToast(e instanceof Error ? e.message : 'Error al lanzar el reentrenamiento', 'error');
    } finally {
      setRetraining(false);
    }
  }

  async function onPromote() {
    if (!model || promoting) return;
    setPromoting(true);
    try {
      const r = await promoteChallenger(model.id);
      showToast(`Challenger promovido a champion (v${r.promoted_version})`, 'success');
    } catch (e) {
      showToast(e instanceof Error ? e.message : 'Error al promover el challenger', 'error');
    } finally {
      setPromoting(false);
    }
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center gap-2 py-24 text-slate-400 dark:text-slate-500">
        <Loader2 className="animate-spin" size={20} />
        Cargando modelo…
      </div>
    );
  }

  if (!model) {
    return (
      <div className="py-24 text-center">
        <p className="text-slate-500 dark:text-slate-400">No se ha encontrado el modelo.</p>
        <button
          onClick={() => navigate('/')}
          className="mt-3 text-sm font-medium text-brand-600 hover:underline dark:text-brand-400"
        >
          Volver al Dashboard
        </button>
      </div>
    );
  }

  const { metrics } = model;
  const { performance } = metrics;
  const activeAlerts = getActiveAlerts(model.id);

  // Drift real (última ejecución del monitoring) si está disponible; si no, fallback mock.
  const realDrift: PsiFeature[] | null = drift?.available
    ? drift.features.slice(0, 10).map((f) => ({
        feature: f.feature,
        psi: f.drift_score ?? 0,
        level: psiLevel(f.drift_score),
      }))
    : null;

  // Datos recortados según el rango temporal (zoom simulado en Recharts).
  const driftData = realDrift ?? sliceByRange(metrics.drift, timeRange);
  const distributionData = sliceByRange(metrics.predictionDistribution, timeRange);
  const alertCount = driftData.filter((d) => d.level !== 'ok').length;

  return (
    <div>
      {/* Zona fija: volver + cabecera + filtro temporal (no se mueven al hacer scroll) */}
      <div className="sticky top-0 z-20 -mx-6 mb-8 border-b border-slate-200 bg-slate-50 px-6 pb-4 pt-6 dark:border-slate-800 dark:bg-slate-950 lg:-mx-10 lg:px-10">
        <button
          onClick={() => navigate('/')}
          className="mb-4 inline-flex items-center gap-1.5 text-sm font-medium text-slate-500 transition-colors hover:text-slate-800 dark:text-slate-400 dark:hover:text-slate-200"
        >
          <ArrowLeft size={16} />
          Volver al Dashboard
        </button>

        <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight text-slate-900 dark:text-slate-100">{model.name}</h1>
          <div className="mt-1.5 flex items-center gap-2 text-sm text-slate-500 dark:text-slate-400">
            <span>
              Modelo activo: <span className="font-semibold text-slate-700 dark:text-slate-200">{metrics.activeVersion}</span>
            </span>
            <StatusBadge status={model.status} />
          </div>
          <p className="mt-1 text-sm text-slate-400 dark:text-slate-500">Actualizado: {model.lastUpdated}</p>
        </div>

        {/* Selector temporal rápido (nivel local) */}
        <div className="flex items-center gap-2">
          <Calendar size={16} className="shrink-0 text-slate-400" />
          <div className="inline-flex items-center rounded-lg border border-slate-200 bg-white p-1 dark:border-slate-700 dark:bg-slate-800">
            {timeOptions.map((opt) => {
              const active = timeRange === opt.value;
              return (
                <button
                  key={opt.value}
                  onClick={() => setTimeRange(opt.value)}
                  className={`rounded-md px-3 py-1.5 text-xs font-medium transition-colors ${
                    active
                      ? 'bg-brand-500 text-white shadow-sm'
                      : 'text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-slate-100'
                  }`}
                >
                  {opt.label}
                </button>
              );
            })}
          </div>
        </div>
        </div>
      </div>

      {/* Acciones MLOps — siempre disponibles (decisión del usuario) */}
      <div className="mb-6 flex flex-wrap items-center justify-end gap-3">
        <button
          onClick={onPromote}
          disabled={promoting}
          className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-4 py-2.5 text-sm font-semibold text-slate-700 shadow-sm transition-colors hover:bg-slate-50 disabled:opacity-60 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700"
        >
          <ArrowUpCircle size={16} className={promoting ? 'animate-pulse' : ''} />
          {promoting ? 'Promoviendo…' : 'Promover challenger'}
        </button>
        <button
          onClick={() => onRetrain()}
          disabled={retraining}
          className="inline-flex items-center gap-2 rounded-lg bg-brand-500 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition-colors hover:bg-brand-600 disabled:opacity-60"
        >
          <RefreshCw size={16} className={retraining ? 'animate-spin' : ''} />
          {retraining ? 'Lanzando…' : 'Reentrenar modelo'}
        </button>
      </div>

      {/* Banner de alertas activas + trigger de reentrenamiento */}
      {activeAlerts.length > 0 && (
        <div className="mb-8 space-y-3">
          {activeAlerts.map((alert) => {
            const s = severityStyles[alert.severity];
            return (
              <div
                key={alert.id}
                className={`flex flex-wrap items-center justify-between gap-4 rounded-xl border ${s.card} p-5`}
              >
                <div className="flex items-start gap-3">
                  <span
                    className={`mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-lg ${s.badge}`}
                  >
                    <AlertTriangle size={18} />
                  </span>
                  <div>
                    <div className="flex items-center gap-2">
                      <span
                        className={`rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase ${s.badge}`}
                      >
                        {s.label}
                      </span>
                      <span className="text-sm font-semibold text-slate-900 dark:text-slate-100">{alert.anomaly}</span>
                    </div>
                    <p className={`mt-1 text-sm ${s.text}`}>{alert.message ?? alert.anomaly}</p>
                    <p className="mt-1 text-xs text-slate-400 dark:text-slate-500">{formatDateTime(alert.timestamp)}</p>
                  </div>
                </div>
                <button
                  onClick={() => onRetrain(alert.id)}
                  disabled={retraining}
                  className="inline-flex shrink-0 items-center gap-2 rounded-lg bg-brand-500 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition-colors hover:bg-brand-600 disabled:opacity-60"
                >
                  ⚙️ Solicitar Reentrenamiento
                </button>
              </div>
            );
          })}
        </div>
      )}

      {/* Rendimiento actual del modelo */}
      <section className="mb-10">
        <h2 className="mb-4 text-xs font-semibold uppercase tracking-wider text-slate-400 dark:text-slate-500">
Rendimiento actual del modelo
        </h2>
        <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
          <MetricStatCard metric={performance.f1} />
          <MetricStatCard metric={performance.precision} />
          <MetricStatCard metric={performance.recall} />
          <MetricStatCard metric={performance.aucRoc} />
        </div>
      </section>

      {/* Evolución temporal */}
      <section className="mb-10">
        <h2 className="mb-4 text-xs font-semibold uppercase tracking-wider text-slate-400 dark:text-slate-500">
Evolución temporal
        </h2>
        <Card className="p-6">
          <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
            <div>
              <h3 className="text-base font-semibold text-slate-900 dark:text-slate-100">
                F1 Score — últimas {metrics.f1Evolution.length} semanas
              </h3>
              <p className="text-sm text-slate-500 dark:text-slate-400">Por versión de modelo desplegado</p>
            </div>
            <div className="flex items-center gap-4">
              <LegendDot color="#2eb5e8" label="F1 producción" />
              <LegendDot color="#10b981" label="Umbral mínimo" />
            </div>
          </div>
          <F1EvolutionChart data={metrics.f1Evolution} threshold={metrics.f1Threshold} />
        </Card>
      </section>

      {/* Drift + distribución */}
      <section className="mb-10 grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card className="p-6">
          <div className="mb-4 flex items-start justify-between gap-3">
            <div>
              <h3 className="text-base font-semibold text-slate-900 dark:text-slate-100">Data drift — top features</h3>
              <p className="text-sm text-slate-500 dark:text-slate-400">PSI score por variable</p>
            </div>
            {alertCount > 0 && (
              <span className="rounded-full bg-amber-50 px-2.5 py-1 text-xs font-medium text-amber-700 dark:bg-amber-500/15 dark:text-amber-300">
                {alertCount} {alertCount === 1 ? 'feature' : 'features'} en alerta
              </span>
            )}
          </div>
          <PsiDriftChart data={driftData} />
        </Card>

        <Card className="p-6">
          <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
            <div>
              <h3 className="text-base font-semibold text-slate-900 dark:text-slate-100">Distribución de predicciones</h3>
              <p className="text-sm text-slate-500 dark:text-slate-400">Producción vs. entrenamiento</p>
            </div>
            <div className="flex items-center gap-4">
              <LegendDot color="#2eb5e8" label="Producción" />
              <LegendDot color="#059669" label="Entrenamiento" />
            </div>
          </div>
          <PredictionDistributionChart data={distributionData} />
        </Card>
      </section>

      {/* Historial de versiones */}
      <section>
        <h2 className="mb-4 text-xs font-semibold uppercase tracking-wider text-slate-400 dark:text-slate-500">
Historial de versiones
        </h2>
        <Card className="divide-y divide-slate-100 dark:divide-slate-800">
          {metrics.versionHistory.map((v) => (
            <div
              key={v.version}
              className="grid grid-cols-3 items-center gap-3 px-6 py-4 text-sm"
            >
              <div className="flex items-center gap-2">
                <span className="font-semibold text-slate-900 dark:text-slate-100">{v.version}</span>
                {v.active && (
                  <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-2 py-0.5 text-xs font-medium text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300">
                    <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
                    activo
                  </span>
                )}
              </div>
              <span className="text-center text-slate-500 dark:text-slate-400">{v.date}</span>
              <span className="text-right font-medium text-slate-700 dark:text-slate-200">F1: {v.f1.toFixed(3)}</span>
            </div>
          ))}
        </Card>
      </section>
    </div>
  );
}
