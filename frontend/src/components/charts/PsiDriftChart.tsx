import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import type { DriftLevel, PsiFeature } from '../../types/model';
import { useChartTheme } from './chartTheme';

interface PsiDriftChartProps {
  data: PsiFeature[];
}

// Verde-azulado (ok), ámbar (aviso) y rojo (alerta), como en el diseño objetivo.
const levelColor: Record<DriftLevel, string> = {
  ok: '#3ec6f5',
  warning: '#f59e0b',
  alert: '#ef4444',
};

export function PsiDriftChart({ data }: PsiDriftChartProps) {
  const chart = useChartTheme();
  return (
    <ResponsiveContainer width="100%" height={280}>
      <BarChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: -12 }} barCategoryGap="30%">
        <CartesianGrid strokeDasharray="3 3" stroke={chart.grid} vertical={false} />
        <XAxis
          dataKey="feature"
          tick={{ fontSize: 12, fill: chart.tick }}
          tickLine={false}
          axisLine={{ stroke: chart.axisLine }}
        />
        <YAxis
          tick={{ fontSize: 11, fill: chart.tick }}
          tickLine={false}
          axisLine={false}
          width={44}
          tickFormatter={(v: number) => v.toFixed(2)}
        />
        <Tooltip
          cursor={{ fill: chart.cursorFill }}
          contentStyle={chart.tooltip}
          labelStyle={chart.tooltipLabel}
          formatter={(value: number) => [value.toFixed(3), 'PSI']}
        />
        <Bar dataKey="psi" radius={[4, 4, 0, 0]} maxBarSize={52}>
          {data.map((d, index) => (
            <Cell key={index} fill={levelColor[d.level]} />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}
