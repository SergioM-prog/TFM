// Capa de servicios. HOY devuelve datos mock; MAÑANA, cuando exista la API
// (Postgres / Vertex AI en GCP), basta con cambiar el cuerpo de cada función
// por una llamada `fetch(`${config.apiBaseUrl}/...`)` sin tocar los componentes.

import { config, MOCK_LATENCY_MS, MOCK_DEPLOY_MS } from '../config';
import { mockModels, newModelTrend, newModelMetrics } from '../data/mockModels';
import type { ExportFilters, Model, NewModelInput } from '../types/model';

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

/** Simula la subida de un CSV para inferencia en batch. */
export async function uploadBatch(modelId: string, fileName: string): Promise<{ rows: number }> {
  await delay(MOCK_DEPLOY_MS);
  // Valor simulado de filas procesadas
  void modelId;
  void fileName;
  return { rows: Math.floor(1000 + Math.random() * 50000) };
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
