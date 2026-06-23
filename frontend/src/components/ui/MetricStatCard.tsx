import { Minus, TrendingDown, TrendingUp } from 'lucide-react';
import { Card } from './Card';
import type { PerformanceMetric, TrendDirection } from '../../types/model';

interface MetricStatCardProps {
  metric: PerformanceMetric;
}

const trend: Record<TrendDirection, { cls: string; Icon: typeof TrendingUp }> = {
  up: { cls: 'text-emerald-600', Icon: TrendingUp },
  down: { cls: 'text-red-500', Icon: TrendingDown },
  neutral: { cls: 'text-slate-400', Icon: Minus },
};

export function MetricStatCard({ metric }: MetricStatCardProps) {
  const { cls, Icon } = trend[metric.direction];
  return (
    <Card className="p-5">
      <p className="text-sm font-medium text-slate-500">{metric.label}</p>
      <p className="mt-2 text-3xl font-bold tracking-tight text-slate-900">{metric.value}</p>
      <p className={`mt-2 flex items-center gap-1 text-xs font-medium ${cls}`}>
        <Icon size={14} />
        {metric.delta}
      </p>
    </Card>
  );
}
