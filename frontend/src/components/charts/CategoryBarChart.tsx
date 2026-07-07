import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import type { DistributionBar } from '../../types/inference';
import { useChartTheme } from './chartTheme';

interface CategoryBarChartProps {
  data: DistributionBar[];
}

const BAR = '#2eb5e8';

/** Barras simples de conteo por categoría (distribución de una columna). */
export function CategoryBarChart({ data }: CategoryBarChartProps) {
  const chart = useChartTheme();
  return (
    <ResponsiveContainer width="100%" height={260}>
      <BarChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: -16 }} barCategoryGap="22%">
        <CartesianGrid strokeDasharray="3 3" stroke={chart.grid} vertical={false} />
        <XAxis
          dataKey="label"
          tick={{ fontSize: 11, fill: chart.tick }}
          tickLine={false}
          axisLine={{ stroke: chart.axisLine }}
          interval={0}
          height={40}
        />
        <YAxis
          tick={{ fontSize: 11, fill: chart.tick }}
          tickLine={false}
          axisLine={false}
          width={36}
          allowDecimals={false}
        />
        <Tooltip
          cursor={{ fill: chart.cursorFill }}
          contentStyle={chart.tooltip}
          labelStyle={chart.tooltipLabel}
        />
        <Bar dataKey="count" name="Filas" fill={BAR} radius={[4, 4, 0, 0]} maxBarSize={48} />
      </BarChart>
    </ResponsiveContainer>
  );
}
