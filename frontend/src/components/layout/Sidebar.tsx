import { NavLink, useNavigate } from 'react-router-dom';
import {
  LayoutDashboard,
  Settings,
  PanelLeftClose,
  PanelLeft,
  Boxes,
  BellRing,
  History,
  LogOut,
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';

interface SidebarProps {
  collapsed: boolean;
  onToggle: () => void;
}

const links = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard, end: true },
  { to: '/inferencias', label: 'Inferencias', icon: History, end: false },
  { to: '/alertas', label: 'Alertas', icon: BellRing, end: false },
  { to: '/ajustes', label: 'Ajustes', icon: Settings, end: false },
];

function cn(...classes: (string | false | undefined)[]): string {
  return classes.filter(Boolean).join(' ');
}

export function Sidebar({ collapsed, onToggle }: SidebarProps) {
  const navigate = useNavigate();
  const { logout } = useAuth();

  function handleLogout() {
    logout();
    navigate('/login', { replace: true });
  }

  return (
    <aside
      className={cn(
        'flex h-screen flex-col border-r border-slate-200 bg-white transition-all duration-200',
        collapsed ? 'w-16' : 'w-60',
      )}
    >
      {/* Marca (enlace al Dashboard) */}
      <NavLink
        to="/"
        end
        className="flex h-16 items-center gap-2.5 px-4 transition-opacity hover:opacity-80 focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-300"
        title="Ir al Dashboard"
      >
        <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-brand-500 text-white">
          <Boxes size={20} />
        </span>
        {!collapsed && (
          <div className="leading-tight">
            <p className="text-sm font-bold text-slate-900">MLOps Panel</p>
            <p className="text-[11px] text-slate-400">TFM · IA & Data</p>
          </div>
        )}
      </NavLink>

      {/* Navegación */}
      <nav className="mt-2 flex-1 space-y-1 px-2">
        {links.map(({ to, label, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            className={({ isActive }) =>
              cn(
                'flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors',
                isActive
                  ? 'bg-brand-50 text-brand-700'
                  : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900',
                collapsed && 'justify-center px-0',
              )
            }
            title={collapsed ? label : undefined}
          >
            <Icon size={20} className="shrink-0" />
            {!collapsed && label}
          </NavLink>
        ))}
      </nav>

      {/* Cerrar sesión + colapsar */}
      <div className="space-y-1 border-t border-slate-100 p-2">
        <button
          onClick={handleLogout}
          className={cn(
            'flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium text-slate-500 transition-colors hover:bg-red-50 hover:text-red-600',
            collapsed && 'justify-center px-0',
          )}
          title={collapsed ? 'Cerrar sesión' : undefined}
          aria-label="Cerrar sesión"
        >
          <LogOut size={20} className="shrink-0" />
          {!collapsed && 'Cerrar sesión'}
        </button>
        <button
          onClick={onToggle}
          className={cn(
            'flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium text-slate-500 transition-colors hover:bg-slate-100',
            collapsed && 'justify-center px-0',
          )}
          aria-label={collapsed ? 'Expandir menú' : 'Colapsar menú'}
        >
          {collapsed ? <PanelLeft size={20} /> : <PanelLeftClose size={20} />}
          {!collapsed && 'Colapsar'}
        </button>
      </div>
    </aside>
  );
}
