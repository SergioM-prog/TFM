// Colores del "cromado" de los charts (rejilla, ejes, tooltip) según el tema.
// Recharts pinta con valores hex en JS, no con clases Tailwind, así que el
// modo oscuro no se hereda solo: cada gráfico lee estos valores. Las series
// (marca, emerald, ámbar, rojo) funcionan sobre ambos fondos y no se tocan.

import type { CSSProperties } from 'react';
import { useTheme } from '../../context/ThemeContext';

export interface ChartTheme {
  grid: string;
  axisLine: string;
  tick: string;
  cursorFill: string;
  tooltip: CSSProperties;
  tooltipLabel: CSSProperties;
}

export function useChartTheme(): ChartTheme {
  const dark = useTheme().theme === 'dark';
  return {
    grid: dark ? '#1e293b' : '#e2e8f0',
    axisLine: dark ? '#334155' : '#e2e8f0',
    tick: '#94a3b8', // slate-400: legible sobre claro y oscuro
    cursorFill: dark ? '#1e293b' : '#f1f5f9',
    tooltip: {
      borderRadius: 8,
      border: `1px solid ${dark ? '#334155' : '#e2e8f0'}`,
      background: dark ? '#0f172a' : '#ffffff',
      fontSize: 12,
      boxShadow: '0 4px 12px -2px rgb(0 0 0 / 0.08)',
    },
    tooltipLabel: { color: dark ? '#94a3b8' : '#64748b' },
  };
}
