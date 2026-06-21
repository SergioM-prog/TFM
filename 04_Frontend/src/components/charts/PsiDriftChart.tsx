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
  return (
    <ResponsiveContainer width="100%" height={280}>
      <BarChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: -12 }} barCategoryGap="30%">
        <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
        <XAxis
          dataKey="feature"
          tick={{ fontSize: 12, fill: '#94a3b8' }}
          tickLine={false}
          axisLine={{ stroke: '#e2e8f0' }}
        />
        <YAxis
          tick={{ fontSize: 11, fill: '#94a3b8' }}
          tickLine={false}
          axisLine={false}
          width={44}
          tickFormatter={(v: number) => v.toFixed(2)}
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
