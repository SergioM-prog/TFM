// Mock del histórico de inferencias, usado en desarrollo local cuando no hay
// API configurada (config.apiBaseUrl vacío). Reproduce lo que devolvería la API
// real para que la UI se pueda desarrollar sin backend.

import type { ColumnQuality, Distribution, InferenceDetail, InferenceSummary } from '../types/inference';

const GS = 'gs://tfm-ms-497614-raw-data-bucket-dev/inbound';

// Marca de tiempo de "hoy" para que el aviso de nuevos datos del Dashboard sea
// visible en local sin backend (los lotes más recientes de credit y telco).
const TODAY_ISO = new Date().toISOString();

export const mockInferenceSummaries: InferenceSummary[] = [
  {
    batchId: 'mock-credit-2',
    modelId: 'credit',
    sourceFile: `${GS}/credit/20260630T203241Z-9d29162b-muestra-inferencia-riesgo-credito.csv`,
    fileName: 'muestra-inferencia-riesgo-credito.csv',
    rows: 20,
    uploadedAt: TODAY_ISO,
  },
  {
    batchId: 'mock-credit-1',
    modelId: 'credit',
    sourceFile: `${GS}/credit/20260628T110140Z-1a2b3c4d-lote-junio.csv`,
    fileName: 'lote-junio.csv',
    rows: 35,
    uploadedAt: '2026-06-28T11:02:10Z',
  },
  {
    batchId: 'mock-telco-1',
    modelId: 'telco',
    sourceFile: `${GS}/telco/20260630T181500Z-aabbccdd-muestra-inferencia-telco-churn.csv`,
    fileName: 'muestra-inferencia-telco-churn.csv',
    rows: 20,
    uploadedAt: TODAY_ISO,
  },
  {
    batchId: 'mock-paysim-2',
    modelId: 'paysim',
    sourceFile: `${GS}/paysim/20260629T094000Z-eeff0011-muestra-inferencia-paysim-fraude.csv`,
    fileName: 'muestra-inferencia-paysim-fraude.csv',
    rows: 20,
    uploadedAt: '2026-06-29T09:40:00Z',
  },
  {
    batchId: 'mock-paysim-1',
    modelId: 'paysim',
    sourceFile: `${GS}/paysim/20260627T160500Z-22334455-transacciones.csv`,
    fileName: 'transacciones.csv',
    rows: 12,
    uploadedAt: '2026-06-27T16:05:00Z',
  },
];

// Columnas representativas por modelo (subconjunto, para que el detalle mock
// tenga aspecto realista sin reproducir el esquema completo).
const MOCK_COLUMNS: Record<string, ColumnQuality[]> = {
  credit: [
    { name: 'importe_solicitado', type: 'numeric', nulls: 0, nullPct: 0, distinct: 18, min: 6000, max: 30000, mean: 15600 },
    { name: 'ingresos_anuales', type: 'numeric', nulls: 0, nullPct: 0, distinct: 20, min: 35000, max: 110000, mean: 67250 },
    { name: 'tipo_interes', type: 'numeric', nulls: 0, nullPct: 0, distinct: 20, min: 6.49, max: 27.49, mean: 14.72 },
    {
      name: 'grado_riesgo', type: 'categorical', nulls: 0, nullPct: 0, distinct: 7,
      top: [{ value: 'A', count: 6 }, { value: 'B', count: 4 }, { value: 'C', count: 4 }, { value: 'D', count: 3 }],
    },
    {
      name: 'tipo_vivienda', type: 'categorical', nulls: 0, nullPct: 0, distinct: 3,
      top: [{ value: 'Hipoteca', count: 9 }, { value: 'Alquiler', count: 8 }, { value: 'Propia', count: 3 }],
    },
  ],
  telco: [
    { name: 'tenure', type: 'numeric', nulls: 0, nullPct: 0, distinct: 18, min: 1, max: 71, mean: 33.4 },
    { name: 'MonthlyCharges', type: 'numeric', nulls: 0, nullPct: 0, distinct: 20, min: 18.95, max: 113.25, mean: 73.1 },
    {
      name: 'Contract', type: 'categorical', nulls: 0, nullPct: 0, distinct: 3,
      top: [{ value: 'Month-to-month', count: 12 }, { value: 'One year', count: 5 }, { value: 'Two year', count: 3 }],
    },
    {
      name: 'InternetService', type: 'categorical', nulls: 0, nullPct: 0, distinct: 3,
      top: [{ value: 'Fiber optic', count: 11 }, { value: 'DSL', count: 7 }, { value: 'No', count: 2 }],
    },
  ],
  paysim: [
    { name: 'amount', type: 'numeric', nulls: 0, nullPct: 0, distinct: 20, min: 181, max: 1505626.01, mean: 178432.5 },
    { name: 'oldbalanceOrg', type: 'numeric', nulls: 0, nullPct: 0, distinct: 19, min: 0, max: 1942244, mean: 142880.3 },
    {
      name: 'type', type: 'categorical', nulls: 0, nullPct: 0, distinct: 5,
      top: [{ value: 'PAYMENT', count: 7 }, { value: 'CASH_OUT', count: 4 }, { value: 'TRANSFER', count: 4 }, { value: 'CASH_IN', count: 3 }],
    },
  ],
};

const MOCK_DISTRIBUTION: Record<string, Distribution> = {
  credit: {
    column: 'grado_riesgo',
    bars: [
      { label: 'A', count: 6 }, { label: 'B', count: 4 }, { label: 'C', count: 4 },
      { label: 'D', count: 3 }, { label: 'E', count: 2 }, { label: 'F', count: 1 },
    ],
  },
  telco: {
    column: 'Contract',
    bars: [{ label: 'Month-to-month', count: 12 }, { label: 'One year', count: 5 }, { label: 'Two year', count: 3 }],
  },
  paysim: {
    column: 'type',
    bars: [
      { label: 'PAYMENT', count: 7 }, { label: 'CASH_OUT', count: 4 },
      { label: 'TRANSFER', count: 4 }, { label: 'CASH_IN', count: 3 }, { label: 'DEBIT', count: 2 },
    ],
  },
};

/** Detalle simulado de un lote a partir de su resumen (o undefined si no existe). */
export function buildMockDetail(batchId: string): InferenceDetail | undefined {
  const summary = mockInferenceSummaries.find((s) => s.batchId === batchId);
  if (!summary) return undefined;

  const columnQuality = MOCK_COLUMNS[summary.modelId] ?? MOCK_COLUMNS.credit;
  return {
    batchId: summary.batchId,
    modelId: summary.modelId,
    sourceFile: summary.sourceFile,
    fileName: summary.fileName,
    uploadedAt: summary.uploadedAt,
    rows: summary.rows,
    columns: columnQuality.length,
    completenessPct: 100,
    columnQuality,
    distribution: MOCK_DISTRIBUTION[summary.modelId] ?? { column: null, bars: [] },
    // Stubs a cero, igual que la API: se llenarán cuando los modelos corran en Vertex AI.
    inference: { available: false, predictionsDone: 0, positiveRate: 0, classes: [] },
    drift: { available: false, overallPsi: 0, features: [] },
  };
}
