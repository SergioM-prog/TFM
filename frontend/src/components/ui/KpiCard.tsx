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
  brand: 'bg-brand-50 text-brand-600',
  emerald: 'bg-emerald-50 text-emerald-600',
  amber: 'bg-amber-50 text-amber-600',
  slate: 'bg-slate-100 text-slate-600',
};

export function KpiCard({ label, value, hint, icon, accent = 'brand' }: KpiCardProps) {
  return (
    <Card className="p-5">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-sm font-medium text-slate-500">{label}</p>
          <p className="mt-2 text-3xl font-bold tracking-tight text-slate-900">{value}</p>
          {hint && <p className="mt-1 text-xs text-slate-400">{hint}</p>}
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
