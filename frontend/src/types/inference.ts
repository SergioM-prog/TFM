// Tipos del histórico de inferencias (datos subidos a inferir, leídos de
// BigQuery `inbound_data.inbound` vía la API). El servicio mapea el snake_case
// de la API a este contrato camelCase para que los componentes sean idiomáticos.

/** Una subida (lote) tal y como se muestra en una tarjeta del histórico. */
export interface InferenceSummary {
  /** Identificador del lote / ejecución que generó las filas. */
  batchId: string;
  /** Modelo al que pertenece (credit, telco, paysim). */
  modelId: string;
  /** URI gs:// del CSV subido. */
  sourceFile: string;
  /** Nombre de fichero legible (sin el prefijo generado). */
  fileName: string;
  /** Número de filas del lote. */
  rows: number;
  /** Fecha/hora ISO de ingesta en BigQuery. */
  uploadedAt: string;
}

export type ColumnQualityType = 'numeric' | 'categorical';

/** Conteo de una categoría (para columnas categóricas). */
export interface CategoryCount {
  value: string;
  count: number;
}

/** Resumen de calidad de una columna del lote. */
export interface ColumnQuality {
  name: string;
  type: ColumnQualityType;
  nulls: number;
  nullPct: number;
  distinct: number;
  /** Solo numéricas. */
  min?: number | null;
  max?: number | null;
  mean?: number | null;
  /** Solo categóricas: categorías más frecuentes. */
  top?: CategoryCount[] | null;
}

/** Barra del gráfico de distribución de una columna. */
export interface DistributionBar {
  label: string;
  count: number;
}

export interface Distribution {
  /** Columna representada, o null si no hay una adecuada. */
  column: string | null;
  bars: DistributionBar[];
}

/** Stub del resultado de inferencia (ceros hasta enganchar Vertex AI). */
export interface InferenceResultStub {
  available: boolean;
  predictionsDone: number;
  positiveRate: number;
  classes: unknown[];
}

/** Stub de métricas de data drift (ceros hasta enganchar Vertex AI). */
export interface DriftStub {
  available: boolean;
  overallPsi: number;
  features: unknown[];
}

/** Detalle completo de un lote: calidad de datos + stubs de Vertex AI. */
export interface InferenceDetail {
  batchId: string;
  modelId: string;
  sourceFile: string;
  fileName: string;
  uploadedAt: string;
  rows: number;
  columns: number;
  completenessPct: number;
  columnQuality: ColumnQuality[];
  distribution: Distribution;
  inference: InferenceResultStub;
  drift: DriftStub;
}
