import type { AlertCenterStatus } from '../../types/model';

/** Formatea una fecha ISO a "15 jun 2026, 08:42". */
export function formatDateTime(iso: string): string {
  return new Date(iso).toLocaleString('es-ES', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

interface StatusStyle {
  label: string;
  /** Chip/badge: rojo (activa), verde (resuelta), gris (ignorada). */
  chip: string;
  dot: string;
}

export const statusStyles: Record<AlertCenterStatus, StatusStyle> = {
  active: { label: 'Activa', chip: 'bg-red-50 text-red-700 dark:bg-red-500/15 dark:text-red-300', dot: 'bg-red-500' },
  resolved: { label: 'Resuelta', chip: 'bg-emerald-50 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300', dot: 'bg-emerald-500' },
  ignored: { label: 'Ignorada', chip: 'bg-slate-100 text-slate-500 dark:bg-slate-800 dark:text-slate-400', dot: 'bg-slate-400' },
};

/** Insignia de estado de una alerta. */
export function AlertStatusBadge({ status }: { status: AlertCenterStatus }) {
  const s = statusStyles[status];
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium ${s.chip}`}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${s.dot}`} />
      {s.label}
    </span>
  );
}

/** Avatar circular con las iniciales del usuario. */
export function Avatar({ name }: { name: string }) {
  const initials = name
    .split(' ')
    .slice(0, 2)
    .map((w) => w[0])
    .join('')
    .toUpperCase();
  return (
    <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-brand-100 text-[11px] font-semibold text-brand-700 dark:bg-brand-500/15 dark:text-brand-300">
      {initials}
    </span>
  );
}
