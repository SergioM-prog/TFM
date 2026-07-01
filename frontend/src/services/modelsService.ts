// Capa de servicios. HOY devuelve datos mock; MAÑANA, cuando exista la API
// (Postgres / Vertex AI en GCP), basta con cambiar el cuerpo de cada función
// por una llamada `fetch(`${config.apiBaseUrl}/...`)` sin tocar los componentes.

import { config, MOCK_LATENCY_MS, MOCK_DEPLOY_MS } from '../config';
import { mockModels, newModelTrend, newModelMetrics } from '../data/mockModels';
import type {
  ExportFilters, Model, NewModelInput,
  DriftResponse, RetrainResponse, PromoteResponse,
} from '../types/model';

export interface BatchResult {
  rows: number;
  dropped: number;
  n_impago: number;
  n_ok: number;
  pct_impago: number;
  prob_mean: number;
  prob_max: number;
  threshold: number;
  auc: number | null;
  distribution: { bucket: string; count: number; pct: number }[];
}

function delay(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

/** Devuelve la lista de modelos monitorizados. */
export async function getModels(): Promise<Model[]> {
  if (config.useMockData || !config.apiBaseUrl) {
    await delay(MOCK_LATENCY_MS);
    return structuredClone(mockModels);
  }
  const res = await fetch(`${config.apiBaseUrl}/models`);
  return res.json();
}

/** Devuelve un modelo por id. */
export async function getModel(id: string): Promise<Model | undefined> {
  if (config.useMockData || !config.apiBaseUrl) {
    await delay(MOCK_LATENCY_MS);
    return structuredClone(mockModels.find((m) => m.id === id));
  }
  const res = await fetch(`${config.apiBaseUrl}/models/${id}`);
  return res.json();
}

/**
 * Simula el despliegue de un modelo nuevo en Vertex AI.
 *
 * Notifica el progreso (0–100) por callback para alimentar la barra de
 * progreso de la vista "Añadir Modelo", espera ~2s y devuelve el modelo
 * recién creado para que el Dashboard lo añada dinámicamente al grid.
 */
export async function mockAddModel(
  input: NewModelInput,
  onProgress?: (percent: number) => void,
): Promise<Model> {
  const steps = 20;
  for (let i = 1; i <= steps; i++) {
    await delay(MOCK_DEPLOY_MS / steps);
    onProgress?.(Math.round((i / steps) * 100));
  }

  const id = `model-${Date.now()}`;
  return {
    id,
    name: input.name || (input.source === 'cloud-training' ? 'Modelo Entrenado' : 'Modelo Importado'),
    category: '🧪 Modelos Personalizados',
    status: 'active',
    mode: input.mode,
    lastUpdated: 'Hace un momento',
    endpoint: `https://europe-west1-aiplatform.googleapis.com/v1/projects/tfm-mlops/locations/europe-west1/endpoints/${id}:predict`,
    trend: newModelTrend(),
    metrics: newModelMetrics(),
  };
}

/** Sube un CSV para inferencia en batch. En mock devuelve datos simulados. */
export async function uploadBatch(modelId: string, file: File): Promise<BatchResult> {
  if (config.useMockData || !config.apiBaseUrl) {
    await delay(MOCK_DEPLOY_MS);
    const rows = Math.floor(3000 + Math.random() * 50000);
    const n_impago = Math.floor(rows * (0.3 + Math.random() * 0.2));
    return {
      rows,
      dropped: Math.floor(rows * 0.05),
      n_impago,
      n_ok: rows - n_impago,
      pct_impago: Math.round((n_impago / rows) * 1000) / 10,
      prob_mean: 0.168,
      prob_max: 0.203,
      threshold: 0.166,
      auc: null,
      distribution: [
        { bucket: '0.0-0.2', count: Math.floor(rows * 0.55), pct: 55 },
        { bucket: '0.2-0.4', count: Math.floor(rows * 0.28), pct: 28 },
        { bucket: '0.4-0.6', count: Math.floor(rows * 0.10), pct: 10 },
        { bucket: '0.6-0.8', count: Math.floor(rows * 0.05), pct: 5 },
        { bucket: '0.8-1.0', count: Math.floor(rows * 0.02), pct: 2 },
      ],
    };
  }
  const form = new FormData();
  form.append('file', file);
  const res = await fetch(`${config.apiBaseUrl}/models/${modelId}/batch`, {
    method: 'POST',
    body: form,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail ?? 'Error en el servidor');
  }
  return res.json();
}

/** Drift por-feature de la última ejecución de monitorización (BigQuery). */
export async function getDrift(modelId: string): Promise<DriftResponse> {
  if (config.useMockData || !config.apiBaseUrl) {
    await delay(MOCK_LATENCY_MS);
    const m = mockModels.find((mm) => mm.id === modelId);
    const feats = m?.metrics.drift ?? [];
    const n_drifted = feats.filter((f) => f.level !== 'ok').length;
    return {
      available: feats.length > 0,
      evaluated_at: new Date().toISOString(),
      n_features: feats.length,
      n_drifted,
      share_drifted: feats.length ? n_drifted / feats.length : 0,
      drift_detected: feats.length ? n_drifted / feats.length >= 0.3 : false,
      features: feats.map((f) => ({
        feature: f.feature, type: 'numerical', drift_detected: f.level !== 'ok',
        drift_score: f.psi, drift_metric: 'PSI (mock)', threshold: 0.1,
        reference_mean: null, current_mean: null,
      })),
    };
  }
  const res = await fetch(`${config.apiBaseUrl}/models/${modelId}/drift`);
  if (!res.ok) throw new Error('Error consultando drift');
  return res.json();
}

/** Lanza el pipeline de reentrenamiento en Vertex AI (decisión del usuario). */
export async function triggerRetrain(modelId: string): Promise<RetrainResponse> {
  if (config.useMockData || !config.apiBaseUrl) {
    await delay(MOCK_DEPLOY_MS);
    return {
      status: 'submitted',
      job: `mock-job-${Date.now()}`,
      display_name: `${modelId}-retrain-mock`,
      console_url: 'https://console.cloud.google.com/vertex-ai/pipelines',
    };
  }
  const res = await fetch(`${config.apiBaseUrl}/models/${modelId}/retrain`, { method: 'POST' });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail ?? 'Error lanzando el reentrenamiento');
  }
  return res.json();
}

/** Promueve el challenger actual a champion (validación humana). */
export async function promoteChallenger(modelId: string): Promise<PromoteResponse> {
  if (config.useMockData || !config.apiBaseUrl) {
    await delay(MOCK_LATENCY_MS);
    return { status: 'promoted', promoted_version: 'mock', previous_champion: null };
  }
  const res = await fetch(`${config.apiBaseUrl}/models/${modelId}/promote`, { method: 'POST' });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail ?? 'Error promoviendo el challenger');
  }
  return res.json();
}

/** Devuelve el endpoint de la API de Vertex de un modelo (para copiar). */
export async function getEndpoint(modelId: string): Promise<string> {
  if (config.useMockData || !config.apiBaseUrl) {
    const model = mockModels.find((m) => m.id === modelId);
    return (
      model?.endpoint ??
      `https://europe-west1-aiplatform.googleapis.com/v1/projects/tfm-mlops/locations/europe-west1/endpoints/${modelId}:predict`
    );
  }
  const res = await fetch(`${config.apiBaseUrl}/models/${modelId}/endpoint`);
  const data = await res.json();
  return data.endpoint;
}

/** Simula la exportación de predicciones a CSV con filtros. */
export async function exportPredictions(
  modelId: string,
  filters: ExportFilters,
): Promise<{ fileName: string }> {
  await delay(MOCK_DEPLOY_MS);
  void modelId;
  void filters;
  return { fileName: `predicciones_${modelId}_${Date.now()}.csv` };
}
