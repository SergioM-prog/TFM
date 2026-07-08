// Datasets model-ready por proyecto: metadatos de la tabla en BigQuery
// (filas, columnas, tamaño, última carga del ETL) + esquema y % de nulos.
import { useEffect, useState } from 'react';
import { Database, Rows3, Columns3, HardDrive, Clock } from 'lucide-react';
import { ProjectSelect } from '../components/ui/ProjectSelect';
import { useProject } from '../context/ProjectContext';
import { getProjectDataset, type ProjectDataset } from '../services/projectsService';

const fmtNum = (n: number) => n.toLocaleString('es-ES');
const fmtDate = (iso: string | null) =>
  iso ? new Date(iso).toLocaleString('es-ES', { day: '2-digit', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' }) : '—';

function Kpi({ icon, label, value }: { icon: React.ReactNode; label: string; value: React.ReactNode }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-card dark:border-slate-800 dark:bg-slate-900/60">
      <div className="mb-2 flex items-center justify-between">
        <span className="text-xs font-medium text-slate-500 dark:text-slate-400">{label}</span>
        <span className="text-slate-400 dark:text-slate-500">{icon}</span>
      </div>
      <p className="text-2xl font-bold tracking-tight text-slate-900 dark:text-slate-100">{value}</p>
    </div>
  );
}

export function DatasetsPage() {
  const { selected } = useProject();
  const [data, setData] = useState<ProjectDataset | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    setLoading(true);
    getProjectDataset(selected.id)
      .then((d) => { if (active) setData(d); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [selected.id]);

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-slate-100">Datasets</h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Tabla model-ready del proyecto en BigQuery: volumen, esquema y calidad
          </p>
        </div>
        <ProjectSelect />
      </header>

      {loading ? (
        <p className="py-16 text-center text-sm text-slate-400 dark:text-slate-500">Cargando dataset…</p>
      ) : !data ? (
        <div className="flex min-h-[200px] flex-col items-center justify-center rounded-xl border border-dashed border-slate-300 bg-slate-50 px-6 py-10 text-center dark:border-slate-700 dark:bg-slate-900/40">
          <Database className="mb-2 text-slate-400 dark:text-slate-600" size={22} />
          <p className="text-sm text-slate-500 dark:text-slate-400">
            No hay tabla model-ready para este proyecto todavía. Ejecuta el ETL para poblarla.
          </p>
        </div>
      ) : (
        <>
          {/* Identidad de la tabla */}
          <div className="flex flex-wrap items-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-3 text-sm shadow-card dark:border-slate-800 dark:bg-slate-900/60">
            <Database size={16} className="shrink-0 text-brand-500 dark:text-brand-400" />
            <code className="rounded bg-slate-100 px-1.5 py-0.5 text-xs text-slate-700 dark:bg-slate-800 dark:text-slate-200">
              {data.dataset}.{data.table}
            </code>
            <span className="text-slate-400 dark:text-slate-500">·</span>
            <span className="text-slate-500 dark:text-slate-400">
              objetivo: <span className="font-medium text-slate-700 dark:text-slate-200">{data.target_col}</span>
            </span>
          </div>

          {/* KPIs */}
          <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
            <Kpi icon={<Rows3 size={16} />} label="Filas" value={fmtNum(data.n_rows)} />
            <Kpi icon={<Columns3 size={16} />} label="Columnas" value={data.n_columns} />
            <Kpi icon={<HardDrive size={16} />} label="Tamaño" value={`${fmtNum(data.size_mb)} MB`} />
            <Kpi icon={<Clock size={16} />} label="Última carga (ETL)" value={<span className="text-base">{fmtDate(data.last_loaded_at)}</span>} />
          </div>

          {/* Esquema + calidad */}
          <div className="rounded-xl border border-slate-200 bg-white shadow-card dark:border-slate-800 dark:bg-slate-900/60">
            <div className="border-b border-slate-100 px-5 py-3 dark:border-slate-800">
              <h2 className="text-base font-semibold text-slate-900 dark:text-slate-100">Esquema y calidad</h2>
            </div>
            <div className="overflow-x-auto scrollbar-thin">
              <table className="w-full min-w-[640px] text-left text-sm">
                <thead>
                  <tr className="border-b border-slate-200 text-xs uppercase tracking-wider text-slate-400 dark:border-slate-800 dark:text-slate-500">
                    <th className="px-5 py-3 font-semibold">Columna</th>
                    <th className="px-5 py-3 font-semibold">Tipo</th>
                    <th className="px-5 py-3 font-semibold">Nullable</th>
                    <th className="px-5 py-3 font-semibold">Nulos</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
                  {data.columns.map((c) => (
                    <tr key={c.name} className="hover:bg-slate-50/60 dark:hover:bg-slate-800/40">
                      <td className="px-5 py-2.5">
                        <span className="font-mono text-xs text-slate-700 dark:text-slate-200">{c.name}</span>
                        {c.is_target && (
                          <span className="ml-2 rounded-full bg-violet-50 px-1.5 py-0.5 text-[10px] font-medium text-violet-700 ring-1 ring-violet-500/20 dark:bg-violet-500/15 dark:text-violet-300">objetivo</span>
                        )}
                        {c.is_categorical && (
                          <span className="ml-2 rounded-full bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium text-slate-600 dark:bg-slate-800 dark:text-slate-300">categórica</span>
                        )}
                      </td>
                      <td className="px-5 py-2.5 font-mono text-xs text-slate-500 dark:text-slate-400">{c.type}</td>
                      <td className="px-5 py-2.5 text-xs text-slate-500 dark:text-slate-400">{c.nullable ? 'sí' : 'no'}</td>
                      <td className="px-5 py-2.5">
                        <div className="flex items-center gap-2">
                          <div className="h-1.5 w-20 overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
                            <div
                              className={`h-full rounded-full ${c.null_pct >= 20 ? 'bg-red-400' : c.null_pct > 0 ? 'bg-amber-400' : 'bg-emerald-400'}`}
                              style={{ width: `${Math.min(c.null_pct, 100)}%` }}
                            />
                          </div>
                          <span className="font-mono text-xs text-slate-500 dark:text-slate-400">
                            {c.null_pct}% <span className="text-slate-400 dark:text-slate-600">({fmtNum(c.null_count)})</span>
                          </span>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
