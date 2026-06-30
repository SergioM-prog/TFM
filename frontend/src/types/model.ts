// Tipos de dominio del panel MLOps.
// Centralizar los tipos aquí permite que la capa de servicios (mock hoy,
// API real mañana) y los componentes compartan el mismo contrato.

export type ModelStatus = 'active' | 'inactive' | 'alert';

/** Modalidad de despliegue / inferencia del modelo. */
export type ModelMode = 'batch' | 'streaming';

/** Punto de una serie temporal (sparkline, drift...). */
export interface MetricPoint {
  /** Etiqueta del eje X (fecha, hora o índice legible). */
  label: string;
  value: number;
}

/** Sentido de una variación respecto al periodo anterior. */
export type TrendDirection = 'up' | 'down' | 'neutral';

/** Métrica de rendimiento de cabecera (F1, precisión, recall, AUC-ROC). */
export interface PerformanceMetric {
  /** Etiqueta legible (p. ej. "F1 Score"). */
  label: string;
  /** Valor ya formateado tal cual se muestra ("0.847", "88.2%"...). */
  value: string;
  /** Texto de variación respecto al periodo anterior ("+0.012 vs anterior"). */
  delta: string;
  /** Sentido de la variación, usado para el color e icono. */
  direction: TrendDirection;
}

/** Punto de la evolución temporal del F1 (una semana). */
export interface F1EvolutionPoint {
  /** Etiqueta de la semana (S1…S8). */
  label: string;
  /** F1 en producción esa semana. */
  f1: number;
}

/** Nivel de alerta de drift de una variable según su PSI score. */
export type DriftLevel = 'ok' | 'warning' | 'alert';

/** Barra del gráfico de data drift (PSI score por variable). */
export interface PsiFeature {
  feature: string;
  /** Population Stability Index de la variable. */
  psi: number;
  level: DriftLevel;
}

/** Tramo del histograma de distribución de predicciones. */
export interface PredictionBucket {
  /** Rango de probabilidad ("0.0-0.2"…). */
  bucket: string;
  /** Frecuencia (%) en producción. */
  production: number;
  /** Frecuencia (%) en el set de entrenamiento. */
  training: number;
}

/** Entrada del historial de versiones desplegadas. */
export interface ModelVersion {
  version: string;
  /** Fecha legible o texto relativo ("Desplegado hace 3 días"). */
  date: string;
  /** F1 score de esa versión. */
  f1: number;
  /** Versión actualmente en producción. */
  active?: boolean;
}

/** Métricas y series asociadas a un modelo, usadas en la vista de detalle. */
export interface ModelMetrics {
  /** Versión actualmente en producción (p. ej. "v2.3.1"). */
  activeVersion: string;
  /** Las cuatro métricas de rendimiento de cabecera. */
  performance: {
    f1: PerformanceMetric;
    precision: PerformanceMetric;
    recall: PerformanceMetric;
    aucRoc: PerformanceMetric;
  };
  /** Evolución del F1 en producción durante las últimas semanas. */
  f1Evolution: F1EvolutionPoint[];
  /** Umbral mínimo de F1 aceptable (línea de referencia). */
  f1Threshold: number;
  /** Data drift: PSI score por variable. */
  drift: PsiFeature[];
  /** Distribución de predicciones: producción vs. entrenamiento. */
  predictionDistribution: PredictionBucket[];
  /** Historial de versiones desplegadas. */
  versionHistory: ModelVersion[];
}

// ── Contrato de la API MLOps (backend FastAPI: drift / retrain / promote) ──

/** Drift de una feature en la última ejecución de monitorización (BigQuery). */
export interface DriftFeature {
  feature: string;
  type: 'numerical' | 'categorical';
  drift_detected: boolean;
  /** Score del test (p-value para K-S/chi², o distancia según stattest). */
  drift_score: number | null;
  /** Nombre del test estadístico usado (p. ej. "K-S p_value"). */
  drift_metric: string | null;
  threshold: number | null;
  reference_mean: number | null;
  current_mean: number | null;
}

/** Respuesta de GET /api/models/{id}/drift. */
export interface DriftResponse {
  available: boolean;
  evaluated_at?: string;
  n_features: number;
  n_drifted: number;
  share_drifted: number;
  drift_detected: boolean;
  features: DriftFeature[];
}

/** Respuesta de POST /api/models/{id}/retrain. */
export interface RetrainResponse {
  status: string;
  job: string;
  display_name: string;
  console_url: string;
}

/** Respuesta de POST /api/models/{id}/promote. */
export interface PromoteResponse {
  status: string;
  promoted_version: string;
  previous_champion: string | null;
  note?: string;
}

// ── Alertas: Centro de Control (única fuente de verdad en ModelsContext) ──

export type AlertCenterStatus = 'active' | 'resolved' | 'ignored';

export type AnomalyType =
  | 'Data Drift'
  | 'Concept Drift'
  | 'Caída de Accuracy'
  | 'Caída de F1'
  | 'Latencia alta';

export type ResolutionAction =
  | 'Reentrenamiento lanzado'
  | 'Rollback a versión anterior'
  | 'Ajuste de umbral'
  | 'Falsa alarma';

/** Registro completo de una alerta para el histórico del centro de control. */
export interface AlertRecord {
  /** Identificador legible (p. ej. "ALR-1042"). */
  id: string;
  /** Fecha/hora ISO en que se disparó la alerta. */
  timestamp: string;
  /** Modelo afectado (id para enlazar a su detalle). */
  modelId: string;
  modelName: string;
  anomaly: AnomalyType;
  /** Descripción legible de la incidencia (banner del detalle / campana). */
  message?: string;
  severity: 'warning' | 'critical';
  status: AlertCenterStatus;
  /** Usuario que resolvió/gestionó la alerta. */
  resolvedBy?: string;
  /** Acción tomada en la resolución. */
  action?: ResolutionAction;
  /** Notas técnicas de resolución. */
  notes?: string;
}

export interface Model {
  id: string;
  name: string;
  /** Categoría de negocio a la que pertenece el modelo (agrupa el Dashboard). */
  category: string;
  status: ModelStatus;
  mode: ModelMode;
  /** Texto legible de la última actualización (p. ej. "Ayer"). */
  lastUpdated: string;
  /** Endpoint simulado de la API de Vertex. */
  endpoint: string;
  /** Tendencia de rendimiento reciente (sparkline de la tarjeta). */
  trend: MetricPoint[];
  metrics: ModelMetrics;
}

/** Payload para crear/desplegar un modelo nuevo (vista "Añadir Modelo"). */
export interface NewModelInput {
  name: string;
  mode: ModelMode;
  /** Origen del despliegue: entrenamiento en nube o modelo preentrenado. */
  source: 'cloud-training' | 'pretrained';
  fileName?: string;
}

/** Filtros del modal de exportación de predicciones. */
export interface ExportFilters {
  dateFrom: string;
  dateTo: string;
  /** % de seguridad/confianza mínima (0–100). */
  minConfidence: number;
  predictionType: 'all' | 'positive' | 'negative';
}
