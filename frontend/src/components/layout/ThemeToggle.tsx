import { Moon, Sun } from 'lucide-react';
import { useTheme } from '../../context/ThemeContext';

function cn(...classes: (string | false | undefined)[]): string {
  return classes.filter(Boolean).join(' ');
}

/** Botón sol/luna para alternar entre el tema claro y el oscuro. */
export function ThemeToggle({ collapsed }: { collapsed?: boolean }) {
  const { theme, toggle } = useTheme();
  const isDark = theme === 'dark';
  const label = isDark ? 'Cambiar a modo claro' : 'Cambiar a modo oscuro';

  return (
    <button
      type="button"
      onClick={toggle}
      title={label}
      aria-label={label}
      className={cn(
        'flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors',
        'text-slate-500 hover:bg-slate-100 hover:text-slate-700',
        'dark:text-slate-500 dark:hover:bg-slate-800 dark:hover:text-slate-300',
        collapsed && 'justify-center px-0',
      )}
    >
      {isDark ? <Sun size={19} className="shrink-0" /> : <Moon size={19} className="shrink-0" />}
      {!collapsed && (isDark ? 'Modo claro' : 'Modo oscuro')}
    </button>
  );
}
