import type { ModelStatus } from '../../types/model';

interface StatusBadgeProps {
  status: ModelStatus;
}

const styles: Record<ModelStatus, { label: string; chip: string; dot: string }> = {
  active: { label: 'Activo', chip: 'bg-emerald-50 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300', dot: 'bg-emerald-500' },
  alert: { label: 'Alerta', chip: 'bg-amber-50 text-amber-700 dark:bg-amber-500/15 dark:text-amber-300', dot: 'bg-amber-500' },
  inactive: { label: 'Inactivo', chip: 'bg-slate-100 text-slate-500 dark:bg-slate-800 dark:text-slate-400', dot: 'bg-slate-400' },
};

export function StatusBadge({ status }: StatusBadgeProps) {
  const { label, chip, dot } = styles[status];
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium ${chip}`}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${dot}`} />
      {label}
    </span>
  );
}
