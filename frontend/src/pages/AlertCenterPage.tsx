// Centro de Alertas: histórico y gestión de incidencias de los modelos en
// producción (búsqueda, filtros, paginación y resolución con notas). Vive en
// paralelo a AlertsPage, que muestra el drift/reentrenamiento por proyecto.
import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Search, Calendar, ChevronLeft, ChevronRight, ExternalLink } from 'lucide-react';
import { Card } from '../components/ui/Card';
import { Button } from '../components/ui/Button';
import { useModels } from '../context/ModelsContext';
import { useToast } from '../context/ToastContext';
import { ResolveAlertDrawer } from '../features/alerts/ResolveAlertDrawer';
import { AlertStatusBadge, Avatar, formatDateTime } from '../features/alerts/alertUi';
import type { AlertCenterStatus, AlertRecord, ResolutionAction } from '../types/model';

const PAGE_SIZE = 6;

const statusFilters: { value: 'all' | AlertCenterStatus; label: string }[] = [
  { value: 'all', label: 'Todos los estados' },
  { value: 'active', label: 'Activa' },
  { value: 'resolved', label: 'Resuelta' },
  { value: 'ignored', label: 'Ignorada' },
];

export function AlertCenterPage() {
  const navigate = useNavigate();
  const { showToast } = useToast();
  const { alerts, resolveAlert } = useModels();

  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState<'all' | AlertCenterStatus>('all');
  const [modelFilter, setModelFilter] = useState<'all' | string>('all');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [page, setPage] = useState(1);
  const [expanded, setExpanded] = useState<Set<string>>(new Set());
  const [resolving, setResolving] = useState<AlertRecord | null>(null);

  // Modelos únicos presentes en el histórico (para el desplegable).
  const modelOptions = Array.from(
    new Map(alerts.map((r) => [r.modelId, r.modelName])).entries(),
  );

  const activeCount = alerts.filter((r) => r.status === 'active').length;

  // Cualquier cambio de filtro vuelve a la primera página.
  function resetPage() {
    setPage(1);
  }

  const query = search.trim().toLowerCase();
  const filtered = alerts
    .filter((r) => {
      const matchesSearch =
        !query ||
        r.id.toLowerCase().includes(query) ||
        r.modelName.toLowerCase().includes(query);
      const matchesStatus = statusFilter === 'all' || r.status === statusFilter;
      const matchesModel = modelFilter === 'all' || r.modelId === modelFilter;
      const day = r.timestamp.slice(0, 10); // YYYY-MM-DD
      const matchesFrom = !dateFrom || day >= dateFrom;
      const matchesTo = !dateTo || day <= dateTo;
      return matchesSearch && matchesStatus && matchesModel && matchesFrom && matchesTo;
    })
    .sort((a, b) => b.timestamp.localeCompare(a.timestamp));

  const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const currentPage = Math.min(page, totalPages);
  const pageRecords = filtered.slice((currentPage - 1) * PAGE_SIZE, currentPage * PAGE_SIZE);

  function toggleExpand(id: string) {
    setExpanded((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  function handleResolve(action: ResolutionAction, notes: string) {
    if (!resolving) return;
    const newStatus: AlertCenterStatus = action === 'Falsa alarma' ? 'ignored' : 'resolved';
    resolveAlert(resolving.id, action, notes);
    showToast(
      `Alerta ${resolving.id} marcada como ${newStatus === 'ignored' ? 'ignorada' : 'resuelta'}`,
      'success',
    );
    setResolving(null);
  }

  return (
    <div>
      {/* Cabecera */}
      <header className="mb-8">
        <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-slate-100">Centro de Alertas</h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          Histórico y gestión de incidencias de los modelos en producción.
          {activeCount > 0 && (
            <span className="ml-1 font-medium text-red-600 dark:text-red-400">{activeCount} activas</span>
          )}
        </p>
      </header>

      {/* Barra de filtros */}
      <div className="mb-6 grid grid-cols-1 gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-card dark:border-slate-800 dark:bg-slate-900 md:grid-cols-2 xl:grid-cols-4">
        <div className="relative">
          <Search
            size={16}
            className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400"
          />
          <input
            type="text"
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              resetPage();
            }}
            placeholder="Buscar por ID o modelo…"
            className="w-full rounded-lg border border-slate-200 bg-white py-2 pl-9 pr-3 text-sm text-slate-700 placeholder:text-slate-400 focus:border-brand-400 focus:outline-none focus:ring-2 focus:ring-brand-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:placeholder:text-slate-500"
          />
        </div>

        <select
          value={statusFilter}
          onChange={(e) => {
            setStatusFilter(e.target.value as 'all' | AlertCenterStatus);
            resetPage();
          }}
          className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700 focus:border-brand-400 focus:outline-none focus:ring-2 focus:ring-brand-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
        >
          {statusFilters.map((opt) => (
            <option key={opt.value} value={opt.value}>
              {opt.label}
            </option>
          ))}
        </select>

        <select
          value={modelFilter}
          onChange={(e) => {
            setModelFilter(e.target.value);
            resetPage();
          }}
          className="w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700 focus:border-brand-400 focus:outline-none focus:ring-2 focus:ring-brand-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
        >
          <option value="all">Todos los modelos</option>
          {modelOptions.map(([id, name]) => (
            <option key={id} value={id}>
              {name}
            </option>
          ))}
        </select>

        <div className="flex items-center gap-2">
          <Calendar size={16} className="shrink-0 text-slate-400" />
          <input
            type="date"
            value={dateFrom}
            onChange={(e) => {
              setDateFrom(e.target.value);
              resetPage();
            }}
            aria-label="Desde"
            className="w-full rounded-lg border border-slate-200 bg-white px-2 py-2 text-sm text-slate-700 focus:border-brand-400 focus:outline-none focus:ring-2 focus:ring-brand-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
          />
          <span className="text-xs text-slate-400">–</span>
          <input
            type="date"
            value={dateTo}
            onChange={(e) => {
              setDateTo(e.target.value);
              resetPage();
            }}
            aria-label="Hasta"
            className="w-full rounded-lg border border-slate-200 bg-white px-2 py-2 text-sm text-slate-700 focus:border-brand-400 focus:outline-none focus:ring-2 focus:ring-brand-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
          />
        </div>
      </div>

      {/* Tabla de histórico */}
      <Card className="overflow-hidden">
        <div className="overflow-x-auto scrollbar-thin">
          <table className="w-full min-w-[920px] text-left text-sm">
            <thead>
              <tr className="border-b border-slate-200 text-xs uppercase tracking-wider text-slate-400 dark:border-slate-800 dark:text-slate-500">
                <th className="px-5 py-3 font-semibold">ID / Fecha</th>
                <th className="px-5 py-3 font-semibold">Modelo afectado</th>
                <th className="px-5 py-3 font-semibold">Anomalía</th>
                <th className="px-5 py-3 font-semibold">Estado</th>
                <th className="px-5 py-3 font-semibold">Resuelto por</th>
                <th className="px-5 py-3 font-semibold">Notas</th>
                <th className="px-5 py-3 text-right font-semibold">Acciones</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {pageRecords.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-5 py-12 text-center text-slate-400 dark:text-slate-500">
                    No hay alertas que coincidan con los filtros.
                  </td>
                </tr>
              ) : (
                pageRecords.map((r) => (
                  <tr key={r.id} className="align-top hover:bg-slate-50/60 dark:hover:bg-slate-800/40">
                    <td className="px-5 py-4 whitespace-nowrap">
                      <p className="font-semibold text-slate-900 dark:text-slate-100">{r.id}</p>
                      <p className="mt-0.5 text-xs text-slate-400 dark:text-slate-500">{formatDateTime(r.timestamp)}</p>
                    </td>
                    <td className="px-5 py-4">
                      <button
                        onClick={() => navigate(`/model/${r.modelId}`)}
                        className="inline-flex items-center gap-1 text-left font-medium text-brand-600 hover:underline dark:text-brand-400"
                      >
                        {r.modelName}
                        <ExternalLink size={13} className="shrink-0" />
                      </button>
                    </td>
                    <td className="px-5 py-4">
                      <span className="inline-flex rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                        {r.anomaly}
                      </span>
                    </td>
                    <td className="px-5 py-4">
                      <AlertStatusBadge status={r.status} />
                    </td>
                    <td className="px-5 py-4 whitespace-nowrap">
                      {r.resolvedBy ? (
                        <span className="inline-flex items-center gap-2">
                          <Avatar name={r.resolvedBy} />
                          <span className="text-slate-700 dark:text-slate-200">{r.resolvedBy}</span>
                        </span>
                      ) : (
                        <span className="text-slate-300 dark:text-slate-600">—</span>
                      )}
                    </td>
                    <td className="px-5 py-4">
                      {r.notes ? (
                        <div className="max-w-xs">
                          <p className={expanded.has(r.id) ? 'text-slate-600 dark:text-slate-300' : 'line-clamp-1 text-slate-600 dark:text-slate-300'}>
                            {r.notes}
                          </p>
                          {r.notes.length > 60 && (
                            <button
                              onClick={() => toggleExpand(r.id)}
                              className="mt-0.5 text-xs font-medium text-brand-600 hover:underline dark:text-brand-400"
                            >
                              {expanded.has(r.id) ? 'Ver menos' : 'Ver más'}
                            </button>
                          )}
                        </div>
                      ) : (
                        <span className="text-slate-300 dark:text-slate-600">—</span>
                      )}
                    </td>
                    <td className="px-5 py-4 text-right whitespace-nowrap">
                      {r.status === 'active' ? (
                        <Button size="sm" onClick={() => setResolving(r)}>
                          Resolver
                        </Button>
                      ) : (
                        <Button
                          size="sm"
                          variant="secondary"
                          onClick={() => navigate(`/model/${r.modelId}`)}
                        >
                          Ver detalle
                        </Button>
                      )}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        {/* Paginación */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 px-5 py-3 text-sm text-slate-500 dark:border-slate-800 dark:text-slate-400">
          <span>
            {filtered.length} alerta{filtered.length === 1 ? '' : 's'} · página {currentPage} de{' '}
            {totalPages}
          </span>
          <div className="flex items-center gap-1.5">
            <button
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              disabled={currentPage <= 1}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-3 py-1.5 font-medium text-slate-600 transition-colors hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
            >
              <ChevronLeft size={16} />
              Anterior
            </button>
            <button
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              disabled={currentPage >= totalPages}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-3 py-1.5 font-medium text-slate-600 transition-colors hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
            >
              Siguiente
              <ChevronRight size={16} />
            </button>
          </div>
        </div>
      </Card>

      <ResolveAlertDrawer
        open={resolving !== null}
        alert={resolving}
        onClose={() => setResolving(null)}
        onResolve={handleResolve}
      />
    </div>
  );
}
