import type { ReactNode } from 'react';
import { Card } from './Card';

interface KpiCardProps {
  label: string;
  value: ReactNode;
  /** Texto auxiliar bajo el valor (variación, contexto...). */
  hint?: string;
  icon?: ReactNode;
  /** Color del acento del icono/valor. */
  accent?: 'brand' | 'emerald' | 'amber' | 'slate';
}

const accents: Record<NonNullable<KpiCardProps['accent']>, string> = {
  brand: 'bg-brand-50 text-brand-600 dark:bg-brand-500/15 dark:text-brand-300',
  emerald: 'bg-emerald-50 text-emerald-600 dark:bg-emerald-500/15 dark:text-emerald-300',
  amber: 'bg-amber-50 text-amber-600 dark:bg-amber-500/15 dark:text-amber-300',
  slate: 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300',
};

export function KpiCard({ label, value, hint, icon, accent = 'brand' }: KpiCardProps) {
  return (
    <Card className="p-5">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-sm font-medium text-slate-500 dark:text-slate-400">{label}</p>
          <p className="mt-2 text-3xl font-bold tracking-tight text-slate-900 dark:text-slate-100">{value}</p>
          {hint && <p className="mt-1 text-xs text-slate-400 dark:text-slate-500">{hint}</p>}
        </div>
        {icon && (
          <span className={`flex h-10 w-10 items-center justify-center rounded-lg ${accents[accent]}`}>
            {icon}
          </span>
        )}
      </div>
    </Card>
  );
}
