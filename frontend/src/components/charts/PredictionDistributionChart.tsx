import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import type { PredictionBucket } from '../../types/model';
import { useChartTheme } from './chartTheme';

interface PredictionDistributionChartProps {
  data: PredictionBucket[];
}

const PRODUCTION = '#2eb5e8';
const TRAINING = '#059669';

export function PredictionDistributionChart({ data }: PredictionDistributionChartProps) {
  const chart = useChartTheme();
  return (
    <ResponsiveContainer width="100%" height={280}>
      <BarChart
        data={data}
        margin={{ top: 8, right: 8, bottom: 0, left: -16 }}
        barCategoryGap="24%"
        barGap={4}
      >
        <CartesianGrid strokeDasharray="3 3" stroke={chart.grid} vertical={false} />
        <XAxis
          dataKey="bucket"
          tick={{ fontSize: 11, fill: chart.tick }}
          tickLine={false}
          axisLine={{ stroke: chart.axisLine }}
        />
        <YAxis
          tick={{ fontSize: 11, fill: chart.tick }}
          tickLine={false}
          axisLine={false}
          width={36}
        />
        <Tooltip
          cursor={{ fill: chart.cursorFill }}
          contentStyle={chart.tooltip}
          labelStyle={chart.tooltipLabel}
        />
        <Bar dataKey="production" name="Producción" fill={PRODUCTION} radius={[4, 4, 0, 0]} maxBarSize={28} />
        <Bar dataKey="training" name="Entrenamiento" fill={TRAINING} radius={[4, 4, 0, 0]} maxBarSize={28} />
      </BarChart>
    </ResponsiveContainer>
  );
}
