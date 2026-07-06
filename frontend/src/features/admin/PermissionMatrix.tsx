// Editable models x {view, infer} permission grid, with per-column bulk toggles
// ("all view" / "all infer"). Shared by the create-user form and the edit modal.

import { INFERENCE_MODELS } from '../uploads/inferenceModels';
import type { ModelPermission } from '../../services/adminService';

export type PermMap = Record<string, { canView: boolean; canInfer: boolean }>;

/** All models with no access — the starting point for a new user. */
export function emptyPermMap(): PermMap {
  return Object.fromEntries(
    INFERENCE_MODELS.map((m) => [m.id, { canView: false, canInfer: false }]),
  );
}

/** Build a full map (every model present) from a user's stored permissions. */
export function permMapFrom(perms: ModelPermission[]): PermMap {
  const map = emptyPermMap();
  for (const p of perms) {
    if (map[p.modelId]) map[p.modelId] = { canView: p.canView, canInfer: p.canInfer };
  }
  return map;
}

/** Flatten the map back to the service contract. */
export function permMapToList(map: PermMap): ModelPermission[] {
  return INFERENCE_MODELS.map((m) => ({
    modelId: m.id,
    canView: map[m.id]?.canView ?? false,
    canInfer: map[m.id]?.canInfer ?? false,
  }));
}

interface PermissionMatrixProps {
  value: PermMap;
  onChange: (next: PermMap) => void;
  disabled?: boolean;
}

export function PermissionMatrix({ value, onChange, disabled }: PermissionMatrixProps) {
  const allView = INFERENCE_MODELS.every((m) => value[m.id]?.canView);
  const allInfer = INFERENCE_MODELS.every((m) => value[m.id]?.canInfer);

  function setColumn(key: 'canView' | 'canInfer', on: boolean) {
    onChange(
      Object.fromEntries(
        INFERENCE_MODELS.map((m) => [m.id, { ...value[m.id], [key]: on }]),
      ) as PermMap,
    );
  }

  function setCell(id: string, key: 'canView' | 'canInfer', on: boolean) {
    onChange({ ...value, [id]: { ...value[id], [key]: on } });
  }

  const check =
    'h-4 w-4 rounded border-slate-300 text-brand-500 focus:ring-brand-400 disabled:opacity-50 dark:border-slate-600 dark:bg-slate-800';

  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[420px] text-sm">
        <thead>
          <tr className="border-b border-slate-200 text-left text-xs font-medium text-slate-500 dark:border-slate-800 dark:text-slate-400">
            <th className="py-2 pr-3 font-semibold">Modelo</th>
            <th className="py-2 px-3">
              <label className="flex items-center gap-1.5">
                <input
                  type="checkbox"
                  className={check}
                  checked={allView}
                  disabled={disabled}
                  onChange={(e) => setColumn('canView', e.target.checked)}
                />
                Ver inferencias
              </label>
            </th>
            <th className="py-2 px-3">
              <label className="flex items-center gap-1.5">
                <input
                  type="checkbox"
                  className={check}
                  checked={allInfer}
                  disabled={disabled}
                  onChange={(e) => setColumn('canInfer', e.target.checked)}
                />
                Iterar datos
              </label>
            </th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
          {INFERENCE_MODELS.map((m) => (
            <tr key={m.id} className="text-slate-700 dark:text-slate-200">
              <td className="py-2.5 pr-3 font-medium">{m.label}</td>
              <td className="py-2.5 px-3">
                <input
                  type="checkbox"
                  aria-label={`${m.label}: ver inferencias`}
                  className={check}
                  checked={value[m.id]?.canView ?? false}
                  disabled={disabled}
                  onChange={(e) => setCell(m.id, 'canView', e.target.checked)}
                />
              </td>
              <td className="py-2.5 px-3">
                <input
                  type="checkbox"
                  aria-label={`${m.label}: iterar datos`}
                  className={check}
                  checked={value[m.id]?.canInfer ?? false}
                  disabled={disabled}
                  onChange={(e) => setCell(m.id, 'canInfer', e.target.checked)}
                />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
