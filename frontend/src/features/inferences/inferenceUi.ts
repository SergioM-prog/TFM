// Helpers compartidos por la página de histórico de inferencias y su detalle.

import { INFERENCE_MODELS } from '../uploads/inferenceModels';

/** Etiqueta legible de un modelo de inferencia (credit → "Riesgo de Crédito"). */
export function modelLabel(modelId: string): string {
  return INFERENCE_MODELS.find((m) => m.id === modelId)?.label ?? modelId;
}

/** Fecha/hora ISO → texto legible en español (o "—" si falta). */
export function formatDateTime(iso: string): string {
  if (!iso) return '—';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString('es-ES', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

/** Número con separadores de miles; "—" si es null/undefined. */
export function formatNumber(n: number | null | undefined): string {
  if (n === null || n === undefined) return '—';
  return n.toLocaleString('es-ES', { maximumFractionDigits: 2 });
}
