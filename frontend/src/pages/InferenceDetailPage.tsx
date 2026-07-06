import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  BarChart3,
  Columns3,
  Gauge,
  Rows3,
  Sparkles,
  TrendingUp,
} from 'lucide-react';
import { Card } from '../components/ui/Card';
import { KpiCard } from '../components/ui/KpiCard';
import { CategoryBarChart } from '../components/charts/CategoryBarChart';
import { formatDateTime, formatNumber, modelLabel } from '../features/inferences/inferenceUi';
import { getInferenceDetail } from '../services/inferencesService';
import type { ColumnQuality, InferenceDetail } from '../types/inference';

export function InferenceDetailPage() {
  const { batchId } = useParams<{ batchId: string }>();
  const [detail, setDetail] = useState<InferenceDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notFound, setNotFound] = useState(false);

  useEffect(() => {
    if (!batchId) return;
    let cancelled = false;
    setLoading(true);
    setError(null);
    setNotFound(false);
    getInferenceDetail(batchId)
      .then((data) => {
        if (cancelled) return;
        if (!data) setNotFound(true);
        else setDetail(data);
      })
      .catch((err: unknown) => {
        if (!cancelled) setError(err instanceof Error ? err.message : 'Error desconocido');
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [batchId]);

  return (
    <div>
      <Link
        to="/inferencias"
        className="mb-4 inline-flex items-center gap-1.5 text-sm font-medium text-slate-500 hover:text-brand-600 dark:text-slate-400 dark:hover:text-brand-400"
      >
        <ArrowLeft size={16} />
        Volver al histórico
      </Link>

      {loading ? (
        <div className="h-64 animate-pulse rounded-xl border border-slate-200 bg-slate-50 dark:border-slate-800 dark:bg-slate-900/50" />
      ) : error ? (
        <Card className="p-8 text-center">
          <p className="text-sm text-red-600 dark:text-red-400">No se pudo cargar el detalle.</p>
          <p className="mt-1 text-xs text-slate-400 dark:text-slate-500">{error}</p>
        </Card>
      ) : notFound || !detail ? (
        <Card className="p-8 text-center">
          <p className="text-sm font-medium text-slate-700 dark:text-slate-200">Inferencia no encontrada</p>
          <p className="mt-1 text-xs text-slate-400 dark:text-slate-500">El lote {batchId} no existe o fue eliminado.</p>
        </Card>
      ) : (
        <DetailBody detail={detail} />
      )}
    </div>
  );
}

function DetailBody({ detail }: { detail: InferenceDetail }) {
  const completenessAccent = detail.completenessPct >= 99.5 ? 'emerald' : 'amber';

  return (
    <>
      <header className="mb-6">
        <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-slate-100">{detail.fileName}</h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          <span className="font-medium text-slate-700 dark:text-slate-200">{modelLabel(detail.modelId)}</span>
          {' · '}
          {formatDateTime(detail.uploadedAt)}
        </p>
      </header>

      {/* KPIs */}
      <div className="mb-6 grid grid-cols-1 gap-4 sm:grid-cols-3">
        <KpiCard label="Filas inferidas" value={formatNumber(detail.rows)} icon={<Rows3 size={20} />} />
        <KpiCard
          label="Columnas (features)"
          value={formatNumber(detail.columns)}
          icon={<Columns3 size={20} />}
          accent="slate"
        />
        <KpiCard
          label="Completitud"
          value={`${detail.completenessPct}%`}
          hint="Celdas sin valores nulos"
          icon={<Gauge size={20} />}
          accent={completenessAccent}
        />
      </div>

      {/* Distribución */}
      {detail.distribution.column && detail.distribution.bars.length > 0 && (
        <Card className="mb-6 p-5">
          <div className="mb-4 flex items-center gap-2">
            <BarChart3 size={18} className="text-brand-500" />
            <h2 className="text-base font-semibold text-slate-900 dark:text-slate-100">
              Distribución · {detail.distribution.column}
            </h2>
          </div>
          <CategoryBarChart data={detail.distribution.bars} />
        </Card>
      )}

      {/* Calidad por columna */}
      <Card className="mb-6 overflow-hidden">
        <div className="border-b border-slate-100 px-5 py-4 dark:border-slate-800">
          <h2 className="text-base font-semibold text-slate-900 dark:text-slate-100">Calidad de los datos</h2>
          <p className="mt-0.5 text-xs text-slate-400 dark:text-slate-500">
            Resumen por columna del lote inferido (nulos, valores distintos y estadísticas).
          </p>
        </div>
        <div className="overflow-x-auto scrollbar-thin">
          <table className="w-full min-w-[640px] text-left text-sm">
            <thead>
              <tr className="border-b border-slate-200 text-xs uppercase tracking-wider text-slate-400 dark:border-slate-800 dark:text-slate-500">
                <th className="px-5 py-3 font-semibold">Columna</th>
                <th className="px-5 py-3 font-semibold">Tipo</th>
                <th className="px-5 py-3 font-semibold">Nulos</th>
                <th className="px-5 py-3 font-semibold">Distintos</th>
                <th className="px-5 py-3 font-semibold">Resumen</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {detail.columnQuality.map((col) => (
                <tr key={col.name} className="hover:bg-slate-50/60 dark:hover:bg-slate-800/40">
                  <td className="px-5 py-3 font-medium text-slate-800 dark:text-slate-200">{col.name}</td>
                  <td className="px-5 py-3">
                    <span
                      className={`inline-flex rounded-full px-2 py-0.5 text-xs font-medium ${
                        col.type === 'numeric'
                          ? 'bg-brand-50 text-brand-700 dark:bg-brand-500/15 dark:text-brand-300'
                          : 'bg-violet-50 text-violet-700 dark:bg-violet-500/15 dark:text-violet-300'
                      }`}
                    >
                      {col.type === 'numeric' ? 'numérica' : 'categórica'}
                    </span>
                  </td>
                  <td className="px-5 py-3">
                    <span className={col.nulls > 0 ? 'text-amber-600 dark:text-amber-400' : 'text-slate-500 dark:text-slate-400'}>
                      {col.nulls} ({col.nullPct}%)
                    </span>
                  </td>
                  <td className="px-5 py-3 text-slate-500 dark:text-slate-400">{col.distinct}</td>
                  <td className="px-5 py-3 text-slate-500 dark:text-slate-400">{summaryOf(col)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      {/* Stubs de Vertex AI */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <StubCard
          icon={<Sparkles size={18} />}
          title="Resultado de inferencia"
          rows={[
            ['Predicciones', formatNumber(detail.inference.predictionsDone)],
            ['Tasa de positivos', `${detail.inference.positiveRate}%`],
          ]}
        />
        <StubCard
          icon={<TrendingUp size={18} />}
          title="Data drift"
          rows={[
            ['PSI global', detail.drift.overallPsi.toFixed(2)],
            ['Variables con drift', formatNumber(detail.drift.features.length)],
          ]}
        />
      </div>
    </>
  );
}

function summaryOf(col: ColumnQuality): string {
  if (col.type === 'numeric') {
    return `mín ${formatNumber(col.min)} · máx ${formatNumber(col.max)} · media ${formatNumber(col.mean)}`;
  }
  if (col.top && col.top.length > 0) {
    return col.top
      .slice(0, 3)
      .map((t) => `${t.value} (${t.count})`)
      .join(', ');
  }
  return '—';
}

function StubCard({
  icon,
  title,
  rows,
}: {
  icon: React.ReactNode;
  title: string;
  rows: [string, string][];
}) {
  return (
    <Card className="p-5">
      <div className="mb-3 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <span className="text-slate-400">{icon}</span>
          <h2 className="text-base font-semibold text-slate-900 dark:text-slate-100">{title}</h2>
        </div>
        <span className="inline-flex items-center rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-500 dark:bg-slate-800 dark:text-slate-400">
          Próximamente
        </span>
      </div>
      <dl className="space-y-2">
        {rows.map(([label, value]) => (
          <div key={label} className="flex items-center justify-between text-sm">
            <dt className="text-slate-500 dark:text-slate-400">{label}</dt>
            <dd className="font-semibold text-slate-400 dark:text-slate-500">{value}</dd>
          </div>
        ))}
      </dl>
      <p className="mt-4 text-xs text-slate-400 dark:text-slate-500">
        Se conectará con Vertex AI: aquí verás el resultado de la inferencia y el análisis de drift.
      </p>
    </Card>
  );
}
