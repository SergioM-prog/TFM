// Capa de servicios. HOY devuelve datos mock; MAÑANA, cuando exista la API
// (Postgres / Vertex AI en GCP), basta con cambiar el cuerpo de cada función
// por una llamada `fetch(`${config.apiBaseUrl}/...`)` sin tocar los componentes.

import { config, MOCK_LATENCY_MS, MOCK_DEPLOY_MS } from '../config';
import { apiFetch } from '../lib/api';
import { getIdToken } from '../lib/firebase';
import { mockModels, newModelTrend, newModelMetrics } from '../data/mockModels';
import type {
  ExportFilters, Model, NewModelInput,
  DriftResponse, RetrainResponse, PromoteResponse,
} from '../types/model';

function delay(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

/** Devuelve la lista de modelos monitorizados. */
export async function getModels(): Promise<Model[]> {
  if (config.useMockData || !config.apiBaseUrl) {
    await delay(MOCK_LATENCY_MS);
    return structuredClone(mockModels);
  }
  const res = await apiFetch(`/models`);
  if (!res.ok) throw new Error(`Error cargando modelos (${res.status})`);
  return res.json();
}

/** Devuelve un modelo por id. */
export async function getModel(id: string): Promise<Model | undefined> {
  if (config.useMockData || !config.apiBaseUrl) {
    await delay(MOCK_LATENCY_MS);
    return structuredClone(mockModels.find((m) => m.id === id));
  }
  const res = await apiFetch(`/models/${id}`);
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

/**
 * Sube un modelo preentrenado (bundle .zip) y lo registra como nueva versión
 * del proyecto elegido, con rol champion o challenger. Usa XHR para reportar el
 * progreso real de subida. Requiere API real (no funciona en modo mock).
 */
export async function uploadPretrainedModel(
  modelId: string,
  role: 'champion' | 'challenger',
  file: File,
  onProgress?: (percent: number) => void,
): Promise<{ status: string; version: string; role: string }> {
  if (!config.apiBaseUrl) {
    throw new Error('Subir un modelo requiere la API real (configura VITE_API_BASE_URL).');
  }
  const token = await getIdToken();
  const form = new FormData();
  form.append('role', role);
  form.append('archive', file);

  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open('POST', `${config.apiBaseUrl}/models/${modelId}/upload`);
    if (token) xhr.setRequestHeader('Authorization', `Bearer ${token}`);
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) onProgress?.(Math.round((e.loaded / e.total) * 100));
    };
    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        resolve(JSON.parse(xhr.responseText));
      } else {
        let detail: string | undefined;
        try { detail = JSON.parse(xhr.responseText).detail; } catch { /* texto plano */ }
        reject(new Error(detail ?? `Error subiendo el modelo (${xhr.status})`));
      }
    };
    xhr.onerror = () => reject(new Error('Error de red al subir el modelo'));
    xhr.send(form);
  });
}

/**
 * Crea un proyecto nuevo subiendo un CSV: se carga como tabla model-ready en
 * BigQuery y queda registrado (aparece en todo el panel). NO entrena — el usuario
 * lanza el reentrenamiento después. Requiere API real.
 */
export async function createProject(
  name: string,
  targetCol: string,
  catCols: string[],
  file: File,
  onProgress?: (percent: number) => void,
): Promise<{ status: string; id: string; label: string; n_rows: number }> {
  if (!config.apiBaseUrl) {
    throw new Error('Crear un proyecto requiere la API real (configura VITE_API_BASE_URL).');
  }
  const token = await getIdToken();
  const form = new FormData();
  form.append('name', name);
  form.append('target_col', targetCol);
  form.append('cat_cols', JSON.stringify(catCols));
  form.append('dataset', file);

  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open('POST', `${config.apiBaseUrl}/projects`);
    if (token) xhr.setRequestHeader('Authorization', `Bearer ${token}`);
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) onProgress?.(Math.round((e.loaded / e.total) * 100));
    };
    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        resolve(JSON.parse(xhr.responseText));
      } else {
        let detail: string | undefined;
        try { detail = JSON.parse(xhr.responseText).detail; } catch { /* texto plano */ }
        reject(new Error(detail ?? `Error creando el proyecto (${xhr.status})`));
      }
    };
    xhr.onerror = () => reject(new Error('Error de red al crear el proyecto'));
    xhr.send(form);
  });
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
  const res = await apiFetch(`/models/${modelId}/drift`);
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
  const res = await apiFetch(`/models/${modelId}/retrain`, { method: 'POST' });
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
  const res = await apiFetch(`/models/${modelId}/promote`, { method: 'POST' });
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
  const res = await apiFetch(`/models/${modelId}/endpoint`);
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
