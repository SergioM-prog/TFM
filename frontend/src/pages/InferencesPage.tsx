import { useEffect, useState } from 'react';
import { Inbox, Lock, RefreshCw } from 'lucide-react';
import { Card } from '../components/ui/Card';
import { InferenceCard } from '../features/inferences/InferenceCard';
import { ProcessingInferenceCard } from '../features/inferences/ProcessingInferenceCard';
import { useInferenceFeed, SLOW_AFTER_MS } from '../features/inferences/useInferenceFeed';
import { INFERENCE_MODELS } from '../features/uploads/inferenceModels';
import type { InferenceModel } from '../features/uploads/inferenceModels';
import { useToast } from '../context/ToastContext';
import { usePermissions } from '../context/PermissionsContext';

export function InferencesPage() {
  const { canView } = usePermissions();
  // Only tabs for models the user may view; without permission it never appears.
  const visibleModels = INFERENCE_MODELS.filter((m) => canView(m.id));
  const [active, setActive] = useState<InferenceModel['id']>(INFERENCE_MODELS[0].id);
  const { items, processing, loading, refreshing, error, refresh, archive } = useInferenceFeed(active);
  const { showToast } = useToast();

  // Keep the active tab within the models the user can actually see.
  useEffect(() => {
    if (visibleModels.length && !visibleModels.some((m) => m.id === active)) {
      setActive(visibleModels[0].id);
    }
  }, [visibleModels, active]);

  async function handleArchive(batchId: string) {
    try {
      await archive(batchId);
      showToast('Inferencia archivada', 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'No se pudo archivar', 'error');
      throw err; // que la tarjeta recupere su estado
    }
  }

  const maxRows = items.reduce((max, i) => Math.max(max, i.rows), 0);
  // Error solo si no hay nada que mostrar: un fallo puntual de sondeo no debe
  // borrar el listado ya cargado.
  const showError = error !== null && items.length === 0 && processing.length === 0;
  const isEmpty = !loading && !showError && items.length === 0 && processing.length === 0;

  return (
    <div>
      <header className="mb-6 flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-slate-100">
            Histórico de Inferencias
          </h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Datos subidos a inferir por modelo. Cada CSV aparece aquí cuando el ETL termina de
            procesarlo y cargarlo en BigQuery.
          </p>
        </div>
        <button
          type="button"
          onClick={refresh}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-2 text-sm font-medium text-slate-600 transition-colors hover:bg-slate-50 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
        >
          <RefreshCw size={15} className={loading || refreshing ? 'animate-spin' : undefined} />
          Actualizar
        </button>
      </header>

      {visibleModels.length === 0 ? (
        /* Sin permiso de visualización sobre ningún modelo. */
        <Card className="flex flex-col items-center justify-center p-12 text-center">
          <span className="flex h-12 w-12 items-center justify-center rounded-full bg-slate-100 text-slate-400 dark:bg-slate-800 dark:text-slate-500">
            <Lock size={22} />
          </span>
          <p className="mt-4 text-sm font-medium text-slate-700 dark:text-slate-200">
            No tienes acceso a las inferencias de ningún modelo
          </p>
          <p className="mt-1 max-w-sm text-xs text-slate-400 dark:text-slate-500">
            Pide a un administrador que te conceda permiso de visualización sobre algún modelo.
          </p>
        </Card>
      ) : (
        <>
      {/* Pestañas por modelo */}
      <div className="mb-6 flex gap-1 border-b border-slate-200 dark:border-slate-800">
        {visibleModels.map((m) => (
          <button
            key={m.id}
            type="button"
            onClick={() => setActive(m.id)}
            className={`-mb-px border-b-2 px-4 py-2.5 text-sm font-medium transition-colors ${
              active === m.id
                ? 'border-brand-500 text-brand-700 dark:text-brand-300'
                : 'border-transparent text-slate-500 hover:text-slate-800 dark:text-slate-400 dark:hover:text-slate-200'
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
              className="h-44 animate-pulse rounded-xl border border-slate-200 bg-slate-50 dark:border-slate-800 dark:bg-slate-900/50"
            />
          ))}
        </div>
      ) : showError ? (
        <Card className="p-8 text-center">
          <p className="text-sm text-red-600 dark:text-red-400">No se pudo cargar el histórico.</p>
          <p className="mt-1 text-xs text-slate-400 dark:text-slate-500">{error}</p>
          <button
            type="button"
            onClick={refresh}
            className="mt-4 inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-2 text-sm font-medium text-slate-600 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
          >
            <RefreshCw size={15} />
            Reintentar
          </button>
        </Card>
      ) : isEmpty ? (
        <Card className="flex flex-col items-center justify-center p-12 text-center">
          <span className="flex h-12 w-12 items-center justify-center rounded-full bg-slate-100 text-slate-400 dark:bg-slate-800 dark:text-slate-500">
            <Inbox size={22} />
          </span>
          <p className="mt-4 text-sm font-medium text-slate-700 dark:text-slate-200">
            Aún no hay inferencias para este modelo
          </p>
          <p className="mt-1 max-w-sm text-xs text-slate-400 dark:text-slate-500">
            Sube un CSV con la acción «Añadir datos» de una tarjeta de modelo. Aparecerá aquí en
            cuanto el ETL lo procese (puede tardar ~1 min).
          </p>
        </Card>
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {/* Tarjetas optimistas: subidas cuyo lote aún no está en BigQuery. */}
          {processing.map((u) => (
            <ProcessingInferenceCard
              key={u.id}
              item={u}
              slow={Date.now() - (u.processingSince ?? Date.now()) > SLOW_AFTER_MS}
              onRefresh={refresh}
            />
          ))}
          {items.map((item) => (
            <InferenceCard
              key={item.batchId}
              item={item}
              maxRows={maxRows}
              onArchive={handleArchive}
            />
          ))}
        </div>
      )}
        </>
      )}
    </div>
  );
}
