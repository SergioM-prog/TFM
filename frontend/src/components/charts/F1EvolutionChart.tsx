import {
  Area,
  CartesianGrid,
  ComposedChart,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import type { F1EvolutionPoint } from '../../types/model';

interface F1EvolutionChartProps {
  data: F1EvolutionPoint[];
  /** Umbral mínimo aceptable, dibujado como línea de referencia discontinua. */
  threshold: number;
}

const LINE = '#2eb5e8';
const THRESHOLD = '#10b981';

export function F1EvolutionChart({ data, threshold }: F1EvolutionChartProps) {
  const values = data.map((d) => d.f1);
  const min = Math.min(...values, threshold);
  const max = Math.max(...values, threshold);
  const yMin = Math.floor((min - 0.02) * 100) / 100;
  const yMax = Math.ceil((max + 0.02) * 100) / 100;

  return (
    <ResponsiveContainer width="100%" height={320}>
      <ComposedChart data={data} margin={{ top: 8, right: 12, bottom: 0, left: -8 }}>
        <defs>
          <linearGradient id="f1Fill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={LINE} stopOpacity={0.18} />
            <stop offset="100%" stopColor={LINE} stopOpacity={0} />
          </linearGradient>
        </defs>
        <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
        <XAxis
          dataKey="label"
          tick={{ fontSize: 12, fill: '#94a3b8' }}
          tickLine={false}
          axisLine={{ stroke: '#e2e8f0' }}
        />
        <YAxis
          domain={[yMin, yMax]}
          tick={{ fontSize: 11, fill: '#94a3b8' }}
          tickLine={false}
          axisLine={false}
          width={44}
          tickFormatter={(v: number) => v.toFixed(2)}
        />
        <Tooltip
          contentStyle={{
            borderRadius: 8,
            border: '1px solid #e2e8f0',
            fontSize: 12,
            boxShadow: '0 4px 12px -2px rgb(0 0 0 / 0.08)',
          }}
          labelStyle={{ color: '#64748b' }}
          formatter={(value: number) => [value.toFixed(3), 'F1']}
        />
        <ReferenceLine
          y={threshold}
          stroke={THRESHOLD}
          strokeDasharray="6 4"
          strokeWidth={2}
        />
        <Area type="monotone" dataKey="f1" stroke="none" fill="url(#f1Fill)" />
        <Line
          type="monotone"
          dataKey="f1"
          stroke={LINE}
          strokeWidth={2.5}
          dot={{ r: 4, fill: '#fff', stroke: LINE, strokeWidth: 2 }}
          activeDot={{ r: 5 }}
        />
      </ComposedChart>
    </ResponsiveContainer>
  );
}
