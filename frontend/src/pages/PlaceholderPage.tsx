import type { LucideIcon } from 'lucide-react';
import { Construction } from 'lucide-react';

interface PlaceholderPageProps {
  title: string;
  subtitle: string;
  icon?: LucideIcon;
  /** Qué mostrará esta sección cuando se cablee. */
  planned: string[];
}

export function PlaceholderPage({ title, subtitle, icon: Icon = Construction, planned }: PlaceholderPageProps) {
  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-slate-50">{title}</h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">{subtitle}</p>
      </header>

      <div className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center dark:border-slate-700 dark:bg-slate-900/50">
        <span className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-xl bg-violet-100 text-violet-600 dark:bg-violet-500/15 dark:text-violet-300">
          <Icon size={24} />
        </span>
        <h2 className="text-lg font-semibold text-slate-800 dark:text-slate-200">Próximamente</h2>
        <p className="mx-auto mt-1 max-w-md text-sm text-slate-500 dark:text-slate-400">
          Esta sección aún no está cableada. Cuando lo esté, mostrará:
        </p>
        <ul className="mx-auto mt-4 max-w-sm space-y-1.5 text-left text-sm text-slate-600 dark:text-slate-300">
          {planned.map((p) => (
            <li key={p} className="flex gap-2">
              <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-violet-500 dark:bg-violet-400" />
              {p}
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
