import { Line, LineChart, ResponsiveContainer, Tooltip, YAxis } from 'recharts';
import type { MetricPoint } from '../../types/model';

interface SparklineProps {
  data: MetricPoint[];
  /** Color de la línea. Por defecto el acento de marca. */
  color?: string;
  height?: number;
  /** Etiqueta pequeña que indica qué representa la gráfica. */
  label?: string;
}

export function Sparkline({ data, color = '#2eb5e8', height = 48, label }: SparklineProps) {
  return (
    <div>
      {label && (
        <p className="mb-1 text-[10px] font-semibold uppercase tracking-wide text-slate-400">
          {label}
        </p>
      )}
      <ResponsiveContainer width="100%" height={height}>
        <LineChart data={data} margin={{ top: 4, right: 2, bottom: 4, left: 2 }}>
          <YAxis hide domain={['dataMin - 2', 'dataMax + 2']} />
          <Tooltip
            cursor={{ stroke: color, strokeWidth: 1, strokeDasharray: '3 3' }}
            contentStyle={{
              borderRadius: 8,
              border: '1px solid #e2e8f0',
              padding: '4px 8px',
              fontSize: 11,
              boxShadow: '0 4px 12px -2px rgb(0 0 0 / 0.08)',
            }}
            labelStyle={{ display: 'none' }}
            formatter={(value: number) => [value.toFixed(1), label ?? 'Valor']}
          />
          <Line
            type="monotone"
            dataKey="value"
            name={label ?? 'Valor'}
            stroke={color}
            strokeWidth={2}
            dot={false}
            activeDot={{ r: 3 }}
            isAnimationActive={false}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
