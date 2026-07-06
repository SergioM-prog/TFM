// Capa de servicio del histórico de inferencias. Como esta feature muestra
// datos REALES de BigQuery, usa la API siempre que config.apiBaseUrl esté
// definido (igual que uploadService); solo cae a mock en local sin backend.
// La API responde en snake_case y aquí se mapea al contrato camelCase.

import { config, MOCK_LATENCY_MS } from '../config';
import { apiFetch } from '../lib/api';
import { buildMockDetail, mockInferenceSummaries } from '../data/mockInferences';
import type {
  ColumnQuality,
  Distribution,
  InferenceDetail,
  InferenceSummary,
} from '../types/inference';

function delay(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

// ── Formas crudas de la API (snake_case) ──────────────────────────────────

interface RawSummary {
  batch_id: string;
  model_id: string;
  source_file: string;
  file_name: string;
  rows: number;
  uploaded_at: string;
}

interface RawColumnQuality {
  name: string;
  type: ColumnQuality['type'];
  nulls: number;
  null_pct: number;
  distinct: number;
  min?: number | null;
  max?: number | null;
  mean?: number | null;
  top?: { value: string; count: number }[] | null;
}

interface RawDetail {
  batch_id: string;
  model_id: string;
  source_file: string;
  file_name: string;
  uploaded_at: string;
  rows: number;
  columns: number;
  completeness_pct: number;
  column_quality: RawColumnQuality[];
  distribution: Distribution;
  inference: { available: boolean; predictions_done: number; positive_rate: number; classes: unknown[] };
  drift: { available: boolean; overall_psi: number; features: unknown[] };
}

function mapSummary(r: RawSummary): InferenceSummary {
  return {
    batchId: r.batch_id,
    modelId: r.model_id,
    sourceFile: r.source_file,
    fileName: r.file_name,
    rows: r.rows,
    uploadedAt: r.uploaded_at,
  };
}

function mapColumn(c: RawColumnQuality): ColumnQuality {
  return {
    name: c.name,
    type: c.type,
    nulls: c.nulls,
    nullPct: c.null_pct,
    distinct: c.distinct,
    min: c.min,
    max: c.max,
    mean: c.mean,
    top: c.top,
  };
}

function mapDetail(r: RawDetail): InferenceDetail {
  return {
    batchId: r.batch_id,
    modelId: r.model_id,
    sourceFile: r.source_file,
    fileName: r.file_name,
    uploadedAt: r.uploaded_at,
    rows: r.rows,
    columns: r.columns,
    completenessPct: r.completeness_pct,
    columnQuality: (r.column_quality ?? []).map(mapColumn),
    distribution: r.distribution ?? { column: null, bars: [] },
    inference: {
      available: r.inference.available,
      predictionsDone: r.inference.predictions_done,
      positiveRate: r.inference.positive_rate,
      classes: r.inference.classes,
    },
    drift: {
      available: r.drift.available,
      overallPsi: r.drift.overall_psi,
      features: r.drift.features,
    },
  };
}

// ── API pública del servicio ──────────────────────────────────────────────

/** Histórico (lotes) de un modelo, más reciente primero. */
export async function listInferences(modelId: string): Promise<InferenceSummary[]> {
  if (!config.apiBaseUrl) {
    await delay(MOCK_LATENCY_MS);
    return mockInferenceSummaries.filter((s) => s.modelId === modelId);
  }
  const res = await apiFetch(`/inferences?model=${encodeURIComponent(modelId)}`);
  if (!res.ok) {
    throw new Error(`No se pudo cargar el histórico de inferencias (${res.status}).`);
  }
  const data = await res.json();
  return ((data.items as RawSummary[]) ?? []).map(mapSummary);
}

/** Detalle de calidad de un lote, o undefined si no existe. */
export async function getInferenceDetail(batchId: string): Promise<InferenceDetail | undefined> {
  if (!config.apiBaseUrl) {
    await delay(MOCK_LATENCY_MS);
    return buildMockDetail(batchId);
  }
  const res = await apiFetch(`/inferences/${encodeURIComponent(batchId)}`);
  if (res.status === 404) return undefined;
  if (!res.ok) {
    throw new Error(`No se pudo cargar el detalle de la inferencia (${res.status}).`);
  }
  return mapDetail((await res.json()) as RawDetail);
}

/** Archiva (soft-delete) un lote: desaparece del histórico, se conserva en BD. */
export async function archiveInference(batchId: string): Promise<void> {
  if (!config.apiBaseUrl) {
    await delay(MOCK_LATENCY_MS);
    return;
  }
  const res = await apiFetch(`/inferences/${encodeURIComponent(batchId)}`, { method: 'DELETE' });
  if (!res.ok) {
    throw new Error(`No se pudo archivar la inferencia (${res.status}).`);
  }
}
