// Servicio de proyectos (impagos, telco, paysim). SOLO datos reales de la API
// (/projects/*): si la API no está conectada devuelve null y la UI muestra un
// estado vacío honesto.
import { config } from '../config';
import { apiFetch } from '../lib/api';

export interface Project {
  id: string;
  label: string;
  model_display_name: string;
  bq_table: string;
  target_col: string;
  drift_share_threshold: number;
  min_auc_threshold: number;
}

export interface DriftRun {
  run_id: string;
  evaluated_at: string;
  n_features: number;
  n_drifted: number;
  share_drifted: number;
}

export interface DriftFeatureRow {
  feature_name: string;
  feature_type: string;
  drift_detected: boolean;
  drift_score: number | null;
  drift_metric: string | null;
  threshold: number | null;
  reference_mean: number | null;
  current_mean: number | null;
}

export interface PerfRow {
  run_id: string;
  model_version: string;
  evaluated_at: string;
  n_samples: number | null;
  f1_score: number | null;
  precision: number | null;
  recall: number | null;
  roc_auc: number | null;
  accuracy: number | null;
  alert_triggered: boolean;
  alert_reason: string | null;
}

export interface ExperimentRow {
  run_id: string;
  created_at: string;
  feature_engineering: string | null;
  hp_strategy: string | null;
  param_source: string | null;
  hyperparams: Record<string, number | string>;
  roc_auc: number | null;
  average_precision: number | null;
  gini: number | null;
  optimal_threshold: number | null;
  n_train_rows: number | null;
  n_test_rows: number | null;
  train_window_rows: number | null;
  train_offset_rows: number | null;
  registered: boolean | null;
  model_version: string | null;
  pipeline_job: string | null;
}

export interface ProjectOverview {
  project: string;
  label: string;
  drift: {
    available: boolean;
    latest: DriftRun | null;
    threshold: number;
    alert: boolean;
    history: DriftRun[];
  };
  performance: {
    available: boolean;
    latest: PerfRow | null;
    history: PerfRow[];
    min_auc_threshold: number;
  };
  experiments: { latest: ExperimentRow[]; total: number };
  inference: { n_batches: number; n_rows: number; last_uploaded_at: string | null };
}

export interface ProjectMonitoring {
  project: string;
  data_drift: {
    threshold: number;
    runs: DriftRun[];
    latest_run: DriftRun | null;
    latest_features: DriftFeatureRow[];
  };
  concept_drift: {
    min_auc_threshold: number;
    history: PerfRow[];
  };
}

export interface ProjectAlert {
  id: string;
  type: 'data_drift' | 'concept_drift';
  severity: 'critical' | 'warning';
  evaluated_at: string | null;
  message: string;
  share_drifted?: number;
  roc_auc?: number | null;
  run_id: string;
}

export interface DatasetColumn {
  name: string;
  type: string;
  nullable: boolean;
  is_target: boolean;
  is_categorical: boolean;
  null_count: number;
  null_pct: number;
}

export interface ProjectDataset {
  project: string;
  dataset: string;
  table: string;
  target_col: string;
  n_rows: number;
  n_columns: number;
  size_mb: number;
  last_loaded_at: string | null;
  columns: DatasetColumn[];
}

export interface RetrainResponse {
  status: string;
  job: string;
  display_name: string;
  console_url: string;
}

/** Overrides opcionales del reentrenamiento (todo lo omitido usa el default del proyecto). */
export interface RetrainOptions {
  feature_engineering?: 'baseline' | 'scaled' | 'log_scaled';
  hp_strategy?: 'fixed' | 'inherit' | 'search';
  n_estimators?: number;
  learning_rate?: number;
  num_leaves?: number;
  min_auc_threshold?: number;
  random_state?: number;
  train_window_mode?: 'full' | 'window' | 'first_pct' | 'last_pct';
  train_window_rows?: number;
  train_window_fraction?: number;
  auto_promote?: boolean;
}

async function get<T>(path: string): Promise<T | null> {
  if (!config.apiBaseUrl) return null;
  try {
    const res = await apiFetch(path);
    if (!res.ok) return null;
    return (await res.json()) as T;
  } catch {
    return null;
  }
}

export const getProjects = () => get<Project[]>('/projects');

export const getProjectOverview = (id: string) =>
  get<ProjectOverview>(`/projects/${encodeURIComponent(id)}/overview`);

export const getProjectMonitoring = (id: string) =>
  get<ProjectMonitoring>(`/projects/${encodeURIComponent(id)}/monitoring`);

export const getProjectDataset = (id: string) =>
  get<ProjectDataset>(`/projects/${encodeURIComponent(id)}/dataset`);

export const getProjectExperiments = async (id: string) => {
  const d = await get<{ experiments: ExperimentRow[] }>(
    `/projects/${encodeURIComponent(id)}/experiments`,
  );
  return d?.experiments ?? null;
};

export const getProjectAlerts = async (id: string) => {
  const d = await get<{ alerts: ProjectAlert[] }>(
    `/projects/${encodeURIComponent(id)}/alerts`,
  );
  return d?.alerts ?? null;
};

export async function retrainProject(id: string, opts: RetrainOptions = {}): Promise<RetrainResponse> {
  const res = await apiFetch(`/projects/${encodeURIComponent(id)}/retrain`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(opts),
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail ?? `Error ${res.status} lanzando el reentrenamiento`);
  }
  return res.json();
}
