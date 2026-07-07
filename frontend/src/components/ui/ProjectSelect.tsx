// Desplegable del proyecto ML activo (impagos, telco, paysim...).
import { FolderKanban } from 'lucide-react';
import { useProject } from '../../context/ProjectContext';

export function ProjectSelect() {
  const { projects, selectedId, setSelectedId } = useProject();
  return (
    <label className="inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 py-1.5 dark:border-slate-700 dark:bg-slate-900">
      <FolderKanban size={15} className="shrink-0 text-violet-500 dark:text-violet-400" />
      <span className="text-xs font-medium text-slate-500 dark:text-slate-400">Proyecto</span>
      <select
        value={selectedId}
        onChange={(e) => setSelectedId(e.target.value)}
        className="bg-transparent text-sm font-medium text-slate-900 focus:outline-none dark:text-slate-100 [&>option]:bg-white dark:[&>option]:bg-slate-900"
      >
        {projects.map((p) => (
          <option key={p.id} value={p.id}>{p.label}</option>
        ))}
      </select>
    </label>
  );
}
