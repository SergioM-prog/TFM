import type {
  Model,
  MetricPoint,
  ModelMetrics,
  ModelVersion,
  F1EvolutionPoint,
  PsiFeature,
  PredictionBucket,
  TrendDirection,
} from '../types/model';

// ──────────────────────────────────────────────────────────────
// Categorías de negocio
// ──────────────────────────────────────────────────────────────

const CAT_FINANZAS = '🏦 Sector Financiero & Riesgos';
const CAT_DEPORTES = '⚽ Deportes & Entretenimiento';
const CAT_RETAIL = '🛒 Retail & E-Commerce';
const CAT_INDUSTRIA = '🏭 Industria & Operaciones';
const CAT_SALUD = '🏥 Salud & Seguros';

// ──────────────────────────────────────────────────────────────
// Helpers numéricos
// ──────────────────────────────────────────────────────────────

function round(n: number): number {
  return Math.round(n * 100) / 100;
}
function round3(n: number): number {
  return Math.round(n * 1000) / 1000;
}
function round1(n: number): number {
  return Math.round(n * 10) / 10;
}

// ──────────────────────────────────────────────────────────────
// Generadores de series simuladas (sparkline de la tarjeta)
// ──────────────────────────────────────────────────────────────

/** Serie estable "escalonada": tramos planos con saltos puntuales (batch). */
function steppedSeries(base: number, points: number): MetricPoint[] {
  const series: MetricPoint[] = [];
  let value = base;
  for (let i = 0; i < points; i++) {
    if (i > 0 && i % 4 === 0) {
      value += (Math.random() > 0.5 ? 1 : -1) * (0.4 + Math.random() * 0.6);
    }
    series.push({ label: `D-${points - i}`, value: round(value) });
  }
  return series;
}

/** Serie volátil sana: ruido moderado simulando tiempo real (streaming). */
function volatileSeries(base: number, points: number): MetricPoint[] {
  const series: MetricPoint[] = [];
  for (let i = 0; i < points; i++) {
    const noise = (Math.random() - 0.5) * 6;
    series.push({ label: `T-${points - i}m`, value: round(base + noise) });
  }
  return series;
}

/** Serie con caída reciente: estable al inicio y desplome en el último tercio (alerta). */
function fallingSeries(base: number, points: number): MetricPoint[] {
  const series: MetricPoint[] = [];
  const dropStart = Math.floor(points * 0.55);
  for (let i = 0; i < points; i++) {
    let value = base + (Math.random() - 0.5) * 1.2;
    if (i >= dropStart) {
      value = base - (i - dropStart) * (base * 0.045) + (Math.random() - 0.5) * 1.2;
    }
    series.push({ label: `D-${points - i}`, value: round(value) });
  }
  return series;
}

/** Serie prácticamente plana: modelo inactivo, sin tráfico. */
function flatSeries(base: number, points: number): MetricPoint[] {
  return Array.from({ length: points }, (_, i) => ({
    label: `D-${points - i}`,
    value: round(base + (Math.random() - 0.5) * 0.5),
  }));
}

/** Serie muy volátil: ruido extremo (sensor errático en alerta). */
function chaoticSeries(base: number, points: number): MetricPoint[] {
  const series: MetricPoint[] = [];
  for (let i = 0; i < points; i++) {
    const noise = (Math.random() - 0.5) * 18;
    series.push({ label: `T-${points - i}s`, value: round(base + noise) });
  }
  return series;
}

// ──────────────────────────────────────────────────────────────
// Helpers de monitorización del modelo
// ──────────────────────────────────────────────────────────────

function evolutionPoints(values: number[]): F1EvolutionPoint[] {
  return values.map((f1, i) => ({ label: `S${i + 1}`, f1 }));
}

/** Construye las barras de PSI marcando alerta (≥0.20) y aviso (≥0.10). */
function psiFeatures(entries: [string, number][]): PsiFeature[] {
  return entries.map(([feature, psi]) => ({
    feature,
    psi,
    level: psi >= 0.2 ? 'alert' : psi >= 0.1 ? 'warning' : 'ok',
  }));
}

function distribution(rows: [string, number, number][]): PredictionBucket[] {
  return rows.map(([bucket, production, training]) => ({ bucket, production, training }));
}

/** Distribución producción vs. entrenamiento con forma de campana y ligera divergencia. */
function genDistribution(shape: number[]): PredictionBucket[] {
  const buckets = ['0.0-0.2', '0.2-0.4', '0.4-0.6', '0.6-0.8', '0.8-1.0'];
  return buckets.map((bucket, i) => ({
    bucket,
    production: Math.max(0, shape[i] + Math.round((Math.random() - 0.5) * 6)),
    training: Math.max(0, shape[i] + Math.round((Math.random() - 0.5) * 6)),
  }));
}

/** Genera la serie de evolución del F1 que termina en `end` según la tendencia. */
function genEvolution(end: number, trend: TrendDirection): number[] {
  const n = 8;
  const pts: number[] = [];
  for (let i = 0; i < n; i++) {
    const t = i / (n - 1);
    let v: number;
    if (trend === 'up') v = end - 0.04 * (1 - t);
    else if (trend === 'down') v = end + 0.05 * (1 - t);
    else v = end;
    pts.push(round3(v + (Math.random() - 0.5) * 0.008));
  }
  pts[n - 1] = end;
  return pts;
}

interface MetricSeed {
  version: string;
  /** Fecha legible del despliegue activo (historial). */
  activeDate: string;
  f1: number;
  precision: number;
  recall: number;
  auc: number;
  /** Tendencia global: alimenta deltas y evolución del F1. */
  trend: TrendDirection;
  threshold: number;
  drift: [string, number][];
  distributionShape: number[];
  /** Versiones anteriores (la activa se deriva de `version`/`f1`). */
  history: { version: string; date: string }[];
}

/** Fábrica que ensambla un `ModelMetrics` completo a partir de unos pocos parámetros. */
function buildMetrics(seed: MetricSeed): ModelMetrics {
  const dir = seed.trend;
  const sign = dir === 'up' ? '+' : dir === 'down' ? '−' : '';
  const f1Delta = dir === 'neutral' ? 'sin cambio' : `${sign}${(0.006 + Math.random() * 0.018).toFixed(3)} vs anterior`;
  const precDelta = dir === 'neutral' ? 'sin cambio' : `${sign}${(0.4 + Math.random() * 1.6).toFixed(1)}%`;
  const recDelta = dir === 'neutral' ? 'sin cambio' : `${sign}${(0.4 + Math.random() * 1.6).toFixed(1)}%`;

  const versionHistory: ModelVersion[] = [
    { version: seed.version, date: seed.activeDate, f1: seed.f1, active: true },
    ...seed.history.map((h, i) => ({
      version: h.version,
      date: h.date,
      f1: round3(seed.f1 - 0.01 * (i + 1) - Math.random() * 0.005),
    })),
  ];

  return {
    activeVersion: seed.version,
    performance: {
      f1: { label: 'F1 Score', value: seed.f1.toFixed(3), delta: f1Delta, direction: dir },
      precision: { label: 'Precisión', value: `${round1(seed.precision)}%`, delta: precDelta, direction: dir },
      recall: { label: 'Recall', value: `${round1(seed.recall)}%`, delta: recDelta, direction: dir },
      aucRoc: { label: 'AUC-ROC', value: seed.auc.toFixed(3), delta: 'sin cambio', direction: 'neutral' },
    },
    f1Evolution: evolutionPoints(genEvolution(seed.f1, seed.trend)),
    f1Threshold: seed.threshold,
    drift: psiFeatures(seed.drift),
    predictionDistribution: genDistribution(seed.distributionShape),
    versionHistory,
  };
}

const endpointFor = (id: string) =>
  `https://europe-west1-aiplatform.googleapis.com/v1/projects/tfm-mlops/locations/europe-west1/endpoints/${id}:predict`;

// ──────────────────────────────────────────────────────────────
// Modelos simulados (entorno de producción con volumen)
// ──────────────────────────────────────────────────────────────

export const mockModels: Model[] = [
  // ── 🏦 Sector Financiero & Riesgos ──────────────────────────
  {
    id: 'credit-risk',
    name: 'Riesgo de Crédito',
    category: CAT_FINANZAS,
    status: 'active',
    mode: 'batch',
    lastUpdated: 'Ayer',
    endpoint: endpointFor('credit-risk'),
    trend: steppedSeries(92, 16),
    metrics: {
      activeVersion: 'v2.3.1',
      performance: {
        f1: { label: 'F1 Score', value: '0.847', delta: '+0.012 vs anterior', direction: 'up' },
        precision: { label: 'Precisión', value: '88.2%', delta: '+1.4%', direction: 'up' },
        recall: { label: 'Recall', value: '81.5%', delta: '−0.8%', direction: 'down' },
        aucRoc: { label: 'AUC-ROC', value: '0.921', delta: 'sin cambio', direction: 'neutral' },
      },
      f1Evolution: evolutionPoints([0.81, 0.82, 0.83, 0.82, 0.84, 0.83, 0.85, 0.847]),
      f1Threshold: 0.8,
      drift: psiFeatures([
        ['Ingresos', 0.06],
        ['Impagos', 0.22],
        ['Deuda', 0.05],
        ['Antigüedad', 0.18],
        ['Préstamo', 0.03],
      ]),
      predictionDistribution: distribution([
        ['0.0-0.2', 12, 14],
        ['0.2-0.4', 22, 25],
        ['0.4-0.6', 38, 33],
        ['0.6-0.8', 19, 18],
        ['0.8-1.0', 9, 10],
      ]),
      versionHistory: [
        { version: 'v2.3.1', date: 'Desplegado hace 3 días', f1: 0.847, active: true },
        { version: 'v2.2.0', date: '15 may 2026', f1: 0.835 },
        { version: 'v2.1.0', date: '28 abr 2026', f1: 0.821 },
      ],
    },
  },
  {
    id: 'fraud-detection',
    name: 'Detección de Fraude',
    category: CAT_FINANZAS,
    status: 'active',
    mode: 'streaming',
    lastUpdated: 'Hace 2 minutos',
    endpoint: endpointFor('fraud-detection'),
    trend: volatileSeries(87, 16),
    metrics: {
      activeVersion: 'v3.1.0',
      performance: {
        f1: { label: 'F1 Score', value: '0.912', delta: '+0.004 vs anterior', direction: 'up' },
        precision: { label: 'Precisión', value: '95.1%', delta: '+0.6%', direction: 'up' },
        recall: { label: 'Recall', value: '88.7%', delta: '−1.2%', direction: 'down' },
        aucRoc: { label: 'AUC-ROC', value: '0.971', delta: 'sin cambio', direction: 'neutral' },
      },
      f1Evolution: evolutionPoints([0.89, 0.9, 0.91, 0.905, 0.915, 0.91, 0.918, 0.912]),
      f1Threshold: 0.88,
      drift: psiFeatures([
        ['Importe', 0.09],
        ['Geo', 0.16],
        ['Hora', 0.05],
        ['Dispositivo', 0.24],
        ['Canal', 0.04],
      ]),
      predictionDistribution: distribution([
        ['0.0-0.2', 41, 38],
        ['0.2-0.4', 24, 27],
        ['0.4-0.6', 14, 16],
        ['0.6-0.8', 11, 10],
        ['0.8-1.0', 10, 9],
      ]),
      versionHistory: [
        { version: 'v3.1.0', date: 'Desplegado hace 6 horas', f1: 0.912, active: true },
        { version: 'v3.0.0', date: '1 jun 2026', f1: 0.905 },
        { version: 'v2.4.0', date: '12 may 2026', f1: 0.898 },
      ],
    },
  },
  {
    id: 'churn-bancario',
    name: 'Predicción de Churn Bancario',
    category: CAT_FINANZAS,
    status: 'alert',
    mode: 'batch',
    lastUpdated: 'Hace 5 horas',
    endpoint: endpointFor('churn-bancario'),
    trend: fallingSeries(84, 16),
    metrics: buildMetrics({
      version: 'v1.4.2',
      activeDate: 'Desplegado hace 5 horas',
      f1: 0.728,
      precision: 76.4,
      recall: 69.1,
      auc: 0.804,
      trend: 'down',
      threshold: 0.75,
      drift: [
        ['Antigüedad', 0.27],
        ['Saldo medio', 0.21],
        ['Productos', 0.12],
        ['Edad', 0.08],
        ['Actividad', 0.05],
      ],
      distributionShape: [10, 18, 30, 24, 18],
      history: [
        { version: 'v1.4.0', date: '2 jun 2026' },
        { version: 'v1.3.0', date: '18 may 2026' },
      ],
    }),
  },
  {
    id: 'limite-tarjeta',
    name: 'Límite de Tarjeta de Crédito',
    category: CAT_FINANZAS,
    status: 'active',
    mode: 'streaming',
    lastUpdated: 'Hace 10 segundos',
    endpoint: endpointFor('limite-tarjeta'),
    trend: volatileSeries(90, 16),
    metrics: buildMetrics({
      version: 'v2.0.3',
      activeDate: 'Desplegado hace 2 días',
      f1: 0.883,
      precision: 90.5,
      recall: 86.2,
      auc: 0.944,
      trend: 'up',
      threshold: 0.84,
      drift: [
        ['Score interno', 0.07],
        ['Uso medio', 0.11],
        ['Ingresos', 0.06],
        ['Mora 30d', 0.04],
        ['Antigüedad', 0.05],
      ],
      distributionShape: [8, 16, 28, 28, 20],
      history: [
        { version: 'v2.0.0', date: '5 jun 2026' },
        { version: 'v1.9.0', date: '20 may 2026' },
      ],
    }),
  },

  // ── ⚽ Deportes & Entretenimiento ────────────────────────────
  {
    id: 'premier-1x2',
    name: 'Predicción Resultado Premier League 1X2',
    category: CAT_DEPORTES,
    status: 'active',
    mode: 'batch',
    lastUpdated: 'Ayer',
    endpoint: endpointFor('premier-1x2'),
    trend: steppedSeries(58, 16),
    metrics: buildMetrics({
      version: 'v1.2.0',
      activeDate: 'Desplegado ayer',
      f1: 0.572,
      precision: 59.8,
      recall: 56.3,
      auc: 0.712,
      trend: 'up',
      threshold: 0.5,
      drift: [
        ['Forma local', 0.09],
        ['Forma visitante', 0.12],
        ['Lesiones', 0.06],
        ['Cuota mercado', 0.08],
        ['Clasificación', 0.05],
      ],
      distributionShape: [22, 26, 28, 16, 8],
      history: [
        { version: 'v1.1.0', date: '30 may 2026' },
        { version: 'v1.0.0', date: '14 may 2026' },
      ],
    }),
  },
  {
    id: 'goles-xg',
    name: 'Goles Esperados xG',
    category: CAT_DEPORTES,
    status: 'inactive',
    mode: 'streaming',
    lastUpdated: 'Hace 3 meses',
    endpoint: endpointFor('goles-xg'),
    trend: flatSeries(74, 16),
    metrics: buildMetrics({
      version: 'v0.9.1',
      activeDate: 'Última versión (sin tráfico)',
      f1: 0.741,
      precision: 75.6,
      recall: 72.8,
      auc: 0.83,
      trend: 'neutral',
      threshold: 0.7,
      drift: [
        ['Ángulo tiro', 0.04],
        ['Distancia', 0.05],
        ['Parte cuerpo', 0.03],
        ['Presión', 0.06],
        ['Asistencia', 0.04],
      ],
      distributionShape: [30, 26, 20, 14, 10],
      history: [
        { version: 'v0.9.0', date: '10 mar 2026' },
        { version: 'v0.8.0', date: '22 feb 2026' },
      ],
    }),
  },

  // ── 🛒 Retail & E-Commerce ───────────────────────────────────
  {
    id: 'recomendador-productos',
    name: 'Recomendador de Productos',
    category: CAT_RETAIL,
    status: 'active',
    mode: 'streaming',
    lastUpdated: 'Hace 1 minuto',
    endpoint: endpointFor('recomendador-productos'),
    trend: volatileSeries(89, 16),
    metrics: buildMetrics({
      version: 'v4.2.1',
      activeDate: 'Desplegado hace 1 día',
      f1: 0.864,
      precision: 88.9,
      recall: 84.1,
      auc: 0.935,
      trend: 'up',
      threshold: 0.82,
      drift: [
        ['Categoría', 0.08],
        ['Sesión', 0.12],
        ['Histórico', 0.06],
        ['Dispositivo', 0.05],
        ['Estacional', 0.14],
      ],
      distributionShape: [9, 17, 26, 27, 21],
      history: [
        { version: 'v4.2.0', date: '6 jun 2026' },
        { version: 'v4.1.0', date: '21 may 2026' },
      ],
    }),
  },
  {
    id: 'prevision-demanda',
    name: 'Previsión de Demanda de Stock',
    category: CAT_RETAIL,
    status: 'active',
    mode: 'batch',
    lastUpdated: 'Hoy 06:00 AM',
    endpoint: endpointFor('prevision-demanda'),
    trend: steppedSeries(91, 16),
    metrics: buildMetrics({
      version: 'v3.5.0',
      activeDate: 'Desplegado hoy',
      f1: 0.901,
      precision: 92.3,
      recall: 88.4,
      auc: 0.952,
      trend: 'up',
      threshold: 0.85,
      drift: [
        ['Estacionalidad', 0.1],
        ['Promociones', 0.07],
        ['Precio', 0.06],
        ['Festivos', 0.05],
        ['Tendencia', 0.08],
      ],
      distributionShape: [7, 15, 30, 28, 20],
      history: [
        { version: 'v3.4.0', date: '4 jun 2026' },
        { version: 'v3.3.0', date: '19 may 2026' },
      ],
    }),
  },

  // ── 🏭 Industria & Operaciones ───────────────────────────────
  {
    id: 'mantenimiento-turbinas',
    name: 'Mantenimiento Predictivo Turbinas',
    category: CAT_INDUSTRIA,
    status: 'alert',
    mode: 'streaming',
    lastUpdated: 'Hace 1 segundo',
    endpoint: endpointFor('mantenimiento-turbinas'),
    trend: chaoticSeries(78, 16),
    metrics: buildMetrics({
      version: 'v2.1.7',
      activeDate: 'Desplegado hace 1 semana',
      f1: 0.706,
      precision: 73.8,
      recall: 67.4,
      auc: 0.789,
      trend: 'down',
      threshold: 0.74,
      drift: [
        ['Vibración', 0.31],
        ['Temperatura', 0.25],
        ['Presión', 0.13],
        ['RPM', 0.18],
        ['Horas uso', 0.09],
      ],
      distributionShape: [12, 20, 26, 24, 18],
      history: [
        { version: 'v2.1.0', date: '8 jun 2026' },
        { version: 'v2.0.0', date: '24 may 2026' },
      ],
    }),
  },

  // ── 🏥 Salud & Seguros ───────────────────────────────────────
  {
    id: 'readmision-hospitalaria',
    name: 'Riesgo Readmisión Hospitalaria',
    category: CAT_SALUD,
    status: 'active',
    mode: 'batch',
    lastUpdated: 'Hace 2 días',
    endpoint: endpointFor('readmision-hospitalaria'),
    trend: steppedSeries(88, 16),
    metrics: buildMetrics({
      version: 'v1.8.0',
      activeDate: 'Desplegado hace 2 días',
      f1: 0.842,
      precision: 86.7,
      recall: 81.9,
      auc: 0.918,
      trend: 'up',
      threshold: 0.8,
      drift: [
        ['Diagnósticos', 0.09],
        ['Estancia', 0.11],
        ['Edad', 0.07],
        ['Comorbilidad', 0.13],
        ['Reingresos', 0.06],
      ],
      distributionShape: [11, 19, 30, 23, 17],
      history: [
        { version: 'v1.7.0', date: '3 jun 2026' },
        { version: 'v1.6.0', date: '17 may 2026' },
      ],
    }),
  },
];

// Plantillas para los modelos creados dinámicamente desde "Añadir Modelo".
export const newModelTrend = () => volatileSeries(90, 16);

/** Métricas de monitorización iniciales para un modelo recién desplegado. */
export function newModelMetrics(): ModelMetrics {
  const f1 = round(0.82 + Math.random() * 0.08);
  return {
    activeVersion: 'v1.0.0',
    performance: {
      f1: { label: 'F1 Score', value: f1.toFixed(3), delta: 'sin cambio', direction: 'neutral' },
      precision: {
        label: 'Precisión',
        value: `${round(85 + Math.random() * 8)}%`,
        delta: 'sin cambio',
        direction: 'neutral',
      },
      recall: {
        label: 'Recall',
        value: `${round(80 + Math.random() * 8)}%`,
        delta: 'sin cambio',
        direction: 'neutral',
      },
      aucRoc: {
        label: 'AUC-ROC',
        value: round(0.9 + Math.random() * 0.06).toFixed(3),
        delta: 'sin cambio',
        direction: 'neutral',
      },
    },
    f1Evolution: evolutionPoints([f1]),
    f1Threshold: round(f1 - 0.04),
    drift: psiFeatures([
      ['Variable 1', round(0.02 + Math.random() * 0.05)],
      ['Variable 2', round(0.02 + Math.random() * 0.05)],
      ['Variable 3', round(0.02 + Math.random() * 0.05)],
      ['Variable 4', round(0.02 + Math.random() * 0.05)],
      ['Variable 5', round(0.02 + Math.random() * 0.05)],
    ]),
    predictionDistribution: distribution([
      ['0.0-0.2', 18, 18],
      ['0.2-0.4', 24, 24],
      ['0.4-0.6', 28, 28],
      ['0.6-0.8', 18, 18],
      ['0.8-1.0', 12, 12],
    ]),
    versionHistory: [{ version: 'v1.0.0', date: 'Hace un momento', f1, active: true }],
  };
}
