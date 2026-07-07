import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Plus, Loader2, GitCompare, Search, Filter } from 'lucide-react';
import { useModels } from '../context/ModelsContext';
import { usePermissions } from '../context/PermissionsContext';
import { ModelCard } from '../features/models/ModelCard';
import { ComparisonModal } from '../features/models/ComparisonModal';
import { useNewInferenceData } from '../features/inferences/useNewInferenceData';
import { inferenceModelForCard } from '../features/uploads/inferenceModels';
import { Card } from '../components/ui/Card';
import type { ModelStatus } from '../types/model';

/** Máximo de modelos que se pueden comparar a la vez (legibilidad en pantalla). */
const MAX_COMPARE = 3;

type StatusFilter = 'all' | ModelStatus;

const statusOptions: { value: StatusFilter; label: string }[] = [
  { value: 'all', label: 'Todos' },
  { value: 'active', label: 'Activos' },
  { value: 'alert', label: 'En Alerta' },
  { value: 'inactive', label: 'Inactivos' },
];

export function DashboardPage() {
  const navigate = useNavigate();
  const { models, loading } = useModels();
  const { canView } = usePermissions();
  const modelsWithNewData = useNewInferenceData();

  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [compareOpen, setCompareOpen] = useState(false);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState<StatusFilter>('all');

  function toggleSelect(id: string) {
    setSelectedIds((prev) => {
      if (prev.includes(id)) return prev.filter((x) => x !== id);
      if (prev.length >= MAX_COMPARE) return prev;
      return [...prev, id];
    });
  }

  // Mantiene el orden del grid en la comparativa.
  const selectedModels = models.filter((m) => selectedIds.includes(m.id));
  const canCompare = selectedIds.length >= 2;
  const limitReached = selectedIds.length >= MAX_COMPARE;

  // Filtra por texto y estado ANTES de agrupar (nivel global).
  const query = search.trim().toLowerCase();
  const filteredModels = models.filter((m) => {
    if (!canView(m.id)) return false; // oculta modelos sin permiso (mock => todo visible)
    const matchesSearch = m.name.toLowerCase().includes(query);
    const matchesStatus = statusFilter === 'all' || m.status === statusFilter;
    return matchesSearch && matchesStatus;
  });

  // Agrupa los modelos filtrados por categoría preservando el orden de aparición.
  // Una categoría sin modelos tras el filtro simplemente no genera grupo.
  const groups: { category: string; items: typeof models }[] = [];
  for (const model of filteredModels) {
    let group = groups.find((g) => g.category === model.category);
    if (!group) {
      group = { category: model.category, items: [] };
      groups.push(group);
    }
    group.items.push(model);
  }

  return (
    <div>
      {/* Zona fija: cabecera + filtros (permanecen al hacer scroll) */}
      <div className="sticky top-0 z-20 -mx-6 mb-6 border-b border-slate-200 bg-slate-50 px-6 pb-4 pt-6 dark:border-slate-800 dark:bg-slate-950 lg:-mx-10 lg:px-10">
      {/* Cabecera */}
      <header className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-slate-100">Dashboard</h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Monitoriza el estado y el rendimiento de tus modelos en producción.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <button
            onClick={() => canCompare && setCompareOpen(true)}
            disabled={!canCompare}
            title={canCompare ? 'Comparar modelos seleccionados' : 'Selecciona al menos 2 modelos'}
            className={`inline-flex items-center gap-2 rounded-lg px-4 py-2.5 text-sm font-semibold transition-colors ${
              canCompare
                ? 'bg-brand-500 text-white shadow-sm hover:bg-brand-600'
                : 'cursor-not-allowed bg-slate-200 text-slate-400 dark:bg-slate-800 dark:text-slate-500'
            }`}
          >
            <GitCompare size={18} />
            Comparar{selectedIds.length > 0 ? ` (${selectedIds.length})` : ''}
          </button>
          <button
            onClick={() => navigate('/add-model')}
            className="inline-flex items-center gap-2 rounded-lg bg-brand-500 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition-colors hover:bg-brand-600"
          >
            <Plus size={18} />
            Añadir Nuevo Modelo
          </button>
        </div>
      </header>

      {/* Barra de filtros (nivel global) */}
      <div className="flex flex-col gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-card dark:border-slate-800 dark:bg-slate-900 sm:flex-row sm:items-center sm:justify-between">
        <div className="relative w-full sm:max-w-xs">
          <Search
            size={16}
            className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400"
          />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Buscar modelo por nombre…"
            className="w-full rounded-lg border border-slate-200 bg-white py-2 pl-9 pr-3 text-sm text-slate-700 placeholder:text-slate-400 focus:border-brand-400 focus:outline-none focus:ring-2 focus:ring-brand-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:placeholder:text-slate-500 dark:focus:ring-brand-500/30"
          />
        </div>

        <div className="flex items-center gap-2">
          <Filter size={16} className="shrink-0 text-slate-400" />
          <div className="flex flex-wrap gap-1.5">
            {statusOptions.map((opt) => {
              const active = statusFilter === opt.value;
              return (
                <button
                  key={opt.value}
                  onClick={() => setStatusFilter(opt.value)}
                  className={`rounded-full px-3 py-1.5 text-xs font-medium transition-colors ${
                    active
                      ? 'bg-brand-500 text-white'
                      : 'bg-slate-100 text-slate-600 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:hover:bg-slate-700'
                  }`}
                >
                  {opt.label}
                </button>
              );
            })}
          </div>
        </div>
      </div>

      {/* Barra de selección */}
      {selectedIds.length > 0 && (
        <div className="mt-4 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-slate-500 dark:text-slate-400">
          <span>
            {selectedIds.length} de {MAX_COMPARE} modelos seleccionados para comparar
          </span>
          {limitReached && (
            <span className="text-amber-600 dark:text-amber-400">· límite alcanzado</span>
          )}
          <button
            onClick={() => setSelectedIds([])}
            className="font-medium text-brand-600 hover:underline"
          >
            Limpiar selección
          </button>
        </div>
      )}
      </div>

      {loading ? (
        <div className="flex items-center justify-center gap-2 py-24 text-slate-400 dark:text-slate-500">
          <Loader2 className="animate-spin" size={20} />
          Cargando modelos…
        </div>
      ) : (
        <>
          {/* Tarjeta destacada para añadir modelo (siempre al principio) */}
          <button onClick={() => navigate('/add-model')} className="block w-full text-left">
            <Card
              interactive
              className="flex items-center gap-4 border-dashed bg-slate-50/60 p-5 dark:bg-slate-900/40"
            >
              <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-full bg-brand-50 text-brand-500 dark:bg-brand-500/15 dark:text-brand-300">
                <Plus size={24} />
              </span>
              <div>
                <p className="text-sm font-semibold text-slate-700 dark:text-slate-200">Añadir Nuevo Modelo</p>
                <p className="mt-1 text-xs text-slate-400 dark:text-slate-500">
                  Entrena en la nube o sube un modelo preentrenado
                </p>
              </div>
            </Card>
          </button>

          {/* Sin resultados tras el filtro */}
          {groups.length === 0 && (
            <p className="py-16 text-center text-sm text-slate-400 dark:text-slate-500">
              Ningún modelo coincide con los filtros aplicados.
            </p>
          )}

          {/* Categorías de negocio */}
          {groups.map((group) => {
            const [emoji, ...rest] = group.category.split(' ');
            const label = rest.join(' ');
            return (
              <section key={group.category} className="mt-12">
                <div className="mb-5 flex items-center gap-3 border-b-2 border-slate-200 pb-3 dark:border-slate-800">
                  <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border border-slate-200 bg-white text-xl shadow-card dark:border-slate-800 dark:bg-slate-900">
                    {emoji}
                  </span>
                  <div>
                    <h2 className="text-xl font-bold tracking-tight text-slate-900 dark:text-slate-100">{label}</h2>
                    <p className="text-xs font-medium text-slate-400 dark:text-slate-500">
                      {group.items.length} {group.items.length === 1 ? 'modelo' : 'modelos'}
                    </p>
                  </div>
                </div>
                <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 xl:grid-cols-3">
                  {group.items.map((model) => {
                    const selected = selectedIds.includes(model.id);
                    const inferenceId = inferenceModelForCard(model.id);
                    const hasNewData = inferenceId ? modelsWithNewData.has(inferenceId) : false;
                    return (
                      <ModelCard
                        key={model.id}
                        model={model}
                        hasNewData={hasNewData}
                        selectable
                        selected={selected}
                        selectDisabled={!selected && limitReached}
                        onToggleSelect={() => toggleSelect(model.id)}
                      />
                    );
                  })}
                </div>
              </section>
            );
          })}
        </>
      )}

      <ComparisonModal
        open={compareOpen}
        models={selectedModels}
        onClose={() => setCompareOpen(false)}
      />
    </div>
  );
}
