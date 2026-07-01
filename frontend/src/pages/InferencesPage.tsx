import { useEffect, useState } from 'react';
import { Inbox, RefreshCw } from 'lucide-react';
import { Card } from '../components/ui/Card';
import { InferenceCard } from '../features/inferences/InferenceCard';
import { INFERENCE_MODELS } from '../features/uploads/inferenceModels';
import type { InferenceModel } from '../features/uploads/inferenceModels';
import { listInferences } from '../services/inferencesService';
import type { InferenceSummary } from '../types/inference';

export function InferencesPage() {
  const [active, setActive] = useState<InferenceModel['id']>(INFERENCE_MODELS[0].id);
  const [items, setItems] = useState<InferenceSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);
    listInferences(active)
      .then((data) => {
        if (!cancelled) setItems(data);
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
  }, [active, reloadKey]);

  const maxRows = items.reduce((max, i) => Math.max(max, i.rows), 0);

  return (
    <div>
      <header className="mb-6 flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Histórico de Inferencias
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Datos subidos a inferir por modelo. Cada CSV aparece aquí cuando el ETL termina de
            procesarlo y cargarlo en BigQuery.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setReloadKey((k) => k + 1)}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-2 text-sm font-medium text-slate-600 transition-colors hover:bg-slate-50"
        >
          <RefreshCw size={15} className={loading ? 'animate-spin' : undefined} />
          Actualizar
        </button>
      </header>

      {/* Pestañas por modelo */}
      <div className="mb-6 flex gap-1 border-b border-slate-200">
        {INFERENCE_MODELS.map((m) => (
          <button
            key={m.id}
            type="button"
            onClick={() => setActive(m.id)}
            className={`-mb-px border-b-2 px-4 py-2.5 text-sm font-medium transition-colors ${
              active === m.id
                ? 'border-brand-500 text-brand-700'
                : 'border-transparent text-slate-500 hover:text-slate-800'
            }`}
          >
            {m.label}
          </button>
        ))}
      </div>

      {/* Contenido */}
      {loading ? (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {[0, 1, 2].map((i) => (
            <div
              key={i}
              className="h-44 animate-pulse rounded-xl border border-slate-200 bg-slate-50"
            />
          ))}
        </div>
      ) : error ? (
        <Card className="p-8 text-center">
          <p className="text-sm text-red-600">No se pudo cargar el histórico.</p>
          <p className="mt-1 text-xs text-slate-400">{error}</p>
          <button
            type="button"
            onClick={() => setReloadKey((k) => k + 1)}
            className="mt-4 inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-2 text-sm font-medium text-slate-600 hover:bg-slate-50"
          >
            <RefreshCw size={15} />
            Reintentar
          </button>
        </Card>
      ) : items.length === 0 ? (
        <Card className="flex flex-col items-center justify-center p-12 text-center">
          <span className="flex h-12 w-12 items-center justify-center rounded-full bg-slate-100 text-slate-400">
            <Inbox size={22} />
          </span>
          <p className="mt-4 text-sm font-medium text-slate-700">
            Aún no hay inferencias para este modelo
          </p>
          <p className="mt-1 max-w-sm text-xs text-slate-400">
            Sube un CSV con la acción «Añadir datos» de una tarjeta de modelo. Aparecerá aquí en
            cuanto el ETL lo procese (puede tardar ~1 min).
          </p>
        </Card>
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {items.map((item) => (
            <InferenceCard key={item.batchId} item={item} maxRows={maxRows} />
          ))}
        </div>
      )}
    </div>
  );
}
