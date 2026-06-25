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

interface PredictionDistributionChartProps {
  data: PredictionBucket[];
}

const PRODUCTION = '#2eb5e8';
const TRAINING = '#059669';

export function PredictionDistributionChart({ data }: PredictionDistributionChartProps) {
  return (
    <ResponsiveContainer width="100%" height={280}>
      <BarChart
        data={data}
        margin={{ top: 8, right: 8, bottom: 0, left: -16 }}
        barCategoryGap="24%"
        barGap={4}
      >
        <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
        <XAxis
          dataKey="bucket"
          tick={{ fontSize: 11, fill: '#94a3b8' }}
          tickLine={false}
          axisLine={{ stroke: '#e2e8f0' }}
        />
        <YAxis
          tick={{ fontSize: 11, fill: '#94a3b8' }}
          tickLine={false}
          axisLine={false}
          width={36}
        />
        <Tooltip
          cursor={{ fill: '#f1f5f9' }}
          contentStyle={{
            borderRadius: 8,
            border: '1px solid #e2e8f0',
            fontSize: 12,
            boxShadow: '0 4px 12px -2px rgb(0 0 0 / 0.08)',
          }}
          labelStyle={{ color: '#64748b' }}
        />
        <Bar dataKey="production" name="Producción" fill={PRODUCTION} radius={[4, 4, 0, 0]} maxBarSize={28} />
        <Bar dataKey="training" name="Entrenamiento" fill={TRAINING} radius={[4, 4, 0, 0]} maxBarSize={28} />
      </BarChart>
    </ResponsiveContainer>
  );
}
