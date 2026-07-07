import { Cloud, Server, Bell } from 'lucide-react';
import { Card } from '../components/ui/Card';
import { config } from '../config';

export function SettingsPage() {
  const rows = [
    {
      icon: Server,
      label: 'Origen de datos',
      value: config.useMockData || !config.apiBaseUrl ? 'Datos simulados (mock)' : 'API en vivo',
    },
    {
      icon: Cloud,
      label: 'API base URL',
      value: config.apiBaseUrl || '— (sin configurar)',
    },
    {
      icon: Bell,
      label: 'Notificaciones',
      value: 'Toasts en la app',
    },
  ];

  return (
    <div>
      <header className="mb-8">
        <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-slate-100">Ajustes</h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          Configuración del panel. La conexión a la API se define por variables de entorno
          (<code className="rounded bg-slate-100 px-1 py-0.5 text-xs dark:bg-slate-800">VITE_API_BASE_URL</code>),
          lista para el despliegue en GCP.
        </p>
      </header>

      <Card className="divide-y divide-slate-100 dark:divide-slate-800">
        {rows.map(({ icon: Icon, label, value }) => (
          <div key={label} className="flex items-center justify-between gap-4 px-6 py-4">
            <div className="flex items-center gap-3">
              <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-slate-100 text-slate-500 dark:bg-slate-800 dark:text-slate-400">
                <Icon size={18} />
              </span>
              <span className="text-sm font-medium text-slate-700 dark:text-slate-200">{label}</span>
            </div>
            <span className="text-sm text-slate-500 dark:text-slate-400">{value}</span>
          </div>
        ))}
      </Card>
    </div>
  );
}
