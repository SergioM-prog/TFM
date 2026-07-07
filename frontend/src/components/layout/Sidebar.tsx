import { NavLink, useNavigate } from 'react-router-dom';
import {
  LayoutDashboard, Database, FlaskConical, Boxes, History, Activity,
  BellRing, ListChecks, Settings, PanelLeftClose, PanelLeft, LogOut, Hexagon, ShieldCheck,
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { usePermissions } from '../../context/PermissionsContext';
import { ThemeToggle } from './ThemeToggle';

interface SidebarProps {
  collapsed: boolean;
  onToggle: () => void;
}

const links = [
  { to: '/', label: 'Resumen', icon: LayoutDashboard, end: true },
  { to: '/datasets', label: 'Datasets', icon: Database, end: false },
  { to: '/experimentos', label: 'Experimentos', icon: FlaskConical, end: false },
  { to: '/modelos', label: 'Modelos', icon: Boxes, end: false },
  { to: '/inferencias', label: 'Inferencias', icon: History, end: false },
  { to: '/monitorizacion', label: 'Monitorización', icon: Activity, end: false },
  { to: '/alertas', label: 'Alertas', icon: BellRing, end: false },
  { to: '/centro-alertas', label: 'Centro de Alertas', icon: ListChecks, end: false },
  { to: '/ajustes', label: 'Configuración', icon: Settings, end: false },
];

// Solo visible para administradores (se añade en el render).
const adminLink = { to: '/administracion', label: 'Administración', icon: ShieldCheck, end: false };

function cn(...classes: (string | false | undefined)[]): string {
  return classes.filter(Boolean).join(' ');
}

export function Sidebar({ collapsed, onToggle }: SidebarProps) {
  const navigate = useNavigate();
  const { logout } = useAuth();
  const { isAdmin } = usePermissions();
  // El enlace de administración solo aparece para administradores.
  const navLinks = isAdmin ? [...links, adminLink] : links;

  function handleLogout() {
    logout();
    navigate('/login', { replace: true });
  }

  return (
    <aside
      className={cn(
        'flex h-screen flex-col border-r border-slate-200 bg-white transition-all duration-200 dark:border-slate-800 dark:bg-slate-900',
        collapsed ? 'w-16' : 'w-64',
      )}
    >
      {/* Marca */}
      <NavLink to="/" end className="flex h-16 items-center gap-2.5 px-4 transition-opacity hover:opacity-80" title="Ir al Resumen">
        <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-gradient-to-br from-violet-500 to-fuchsia-600 text-white">
          <Hexagon size={20} />
        </span>
        {!collapsed && <p className="text-base font-bold text-slate-900 dark:text-slate-50">MLOps Dashboard</p>}
      </NavLink>

      <div className="flex-1 overflow-y-auto scrollbar-thin">
        {/* Navegación */}
        {!collapsed && <p className="px-4 pb-1 pt-4 text-[10px] font-semibold uppercase tracking-wider text-slate-400 dark:text-slate-500">Navegación</p>}
        <nav className={cn('space-y-1 px-2', collapsed && 'mt-4')}>
          {navLinks.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) =>
                cn(
                  'flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors',
                  isActive
                    ? 'bg-violet-50 text-violet-700 ring-1 ring-violet-500/20 dark:bg-violet-500/15 dark:text-violet-300 dark:ring-violet-500/25'
                    : 'text-slate-500 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-slate-100',
                  collapsed && 'justify-center px-0',
                )
              }
              title={collapsed ? label : undefined}
            >
              <Icon size={19} className="shrink-0" />
              {!collapsed && label}
            </NavLink>
          ))}
        </nav>

      </div>

      {/* Footer: usuario + tema + colapsar */}
      <div className="border-t border-slate-200 p-3 dark:border-slate-800">
        <div className={cn('flex items-center gap-3', collapsed && 'justify-center')}>
          <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-slate-200 text-sm font-semibold text-slate-700 dark:bg-slate-700 dark:text-slate-200">A</span>
          {!collapsed && (
            <div className="min-w-0 flex-1 leading-tight">
              <p className="truncate text-sm font-semibold text-slate-900 dark:text-slate-100">admin</p>
              <p className="text-[11px] text-slate-500">Administrador</p>
            </div>
          )}
          {!collapsed && (
            <button onClick={handleLogout} title="Cerrar sesión" aria-label="Cerrar sesión"
              className="rounded-lg p-1.5 text-slate-500 transition-colors hover:bg-red-50 hover:text-red-600 dark:hover:bg-red-500/10 dark:hover:text-red-400">
              <LogOut size={18} />
            </button>
          )}
        </div>
        <div className="mt-2">
          <ThemeToggle collapsed={collapsed} />
        </div>
        <button
          onClick={onToggle}
          className={cn(
            'mt-1 flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium text-slate-500 transition-colors hover:bg-slate-100 hover:text-slate-700 dark:hover:bg-slate-800 dark:hover:text-slate-300',
            collapsed && 'justify-center px-0',
          )}
          aria-label={collapsed ? 'Expandir menú' : 'Colapsar menú'}
        >
          {collapsed ? <PanelLeft size={19} /> : <PanelLeftClose size={19} />}
          {!collapsed && 'Colapsar'}
        </button>
      </div>
    </aside>
  );
}
