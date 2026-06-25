import type { AlertRecord } from '../../types/model';

interface SeverityStyle {
  /** Etiqueta legible de la severidad. */
  label: string;
  /** Borde + fondo pastel para tarjetas/banners (estética fondo blanco). */
  card: string;
  /** Color del texto del mensaje. */
  text: string;
  /** Chip/badge y contenedor del icono. */
  badge: string;
}

export const severityStyles: Record<AlertRecord['severity'], SeverityStyle> = {
  warning: {
    label: 'Warning',
    card: 'border-amber-200 bg-amber-50',
    text: 'text-amber-800',
    badge: 'bg-amber-100 text-amber-700',
  },
  critical: {
    label: 'Critical',
    card: 'border-red-200 bg-red-50',
    text: 'text-red-700',
    badge: 'bg-red-100 text-red-700',
  },
};
