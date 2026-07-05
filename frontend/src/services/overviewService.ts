// Servicio de la vista Resumen. SOLO datos reales: si la API no está conectada o
// el endpoint no tiene datos, devuelve null (la UI muestra estado vacío honesto,
// nunca datos inventados).
import { config } from '../config';
import { apiFetch } from '../lib/api';

export interface DriftFeature {
  feature: string;
  drift_score: number | null;
  drift_detected: boolean;
}

export interface ModelDrift {
  modelId: string;
  available: boolean;
  evaluatedAt: string | null;
  nFeatures: number;
  nDrifted: number;
  /** PSI global = media de los PSI por feature (bandas estándar). */
  globalPsi: number | null;
  driftDetected: boolean;
  features: DriftFeature[];
}

/** Nivel de drift según bandas PSI estándar (alineado con la config del pipeline). */
export function driftLevel(psi: number | null): 'low' | 'moderate' | 'high' | 'none' {
  if (psi == null) return 'none';
  if (psi >= 0.25) return 'high';
  if (psi >= 0.1) return 'moderate';
  return 'low';
}

export interface PerfPoint {
  evaluatedAt: string;
  modelVersion: string;
  nSamples: number;
  f1: number | null;
  precision: number | null;
  recall: number | null;
  rocAuc: number | null;
  accuracy: number | null;
}

/** Serie real de rendimiento (ml_monitoring.model_performance). null si no hay API. */
export async function fetchModelPerformance(modelId: string): Promise<PerfPoint[] | null> {
  if (!config.apiBaseUrl) return null;
  try {
    const res = await fetch(`${config.apiBaseUrl}/models/${encodeURIComponent(modelId)}/performance`);
    if (!res.ok) return null;
    const d = await res.json();
    return (d.points ?? []) as PerfPoint[];
  } catch {
    return null;
  }
}

/** Lee el drift real de un modelo desde el backend (ml_monitoring.data_drift).
 *  Devuelve null si no hay API configurada o el endpoint falla. */
export async function fetchModelDrift(modelId: string): Promise<ModelDrift | null> {
  if (!config.apiBaseUrl) return null;
  try {
    const res = await apiFetch(`/models/${encodeURIComponent(modelId)}/drift`);
    if (!res.ok) return null;
    const d = await res.json();
    if (!d.available) {
      return {
        modelId, available: false, evaluatedAt: null, nFeatures: 0,
        nDrifted: 0, globalPsi: null, driftDetected: false, features: [],
      };
    }
    const feats: DriftFeature[] = (d.features ?? []).map((f: Record<string, unknown>) => ({
      feature: f.feature as string,
      drift_score: (f.drift_score as number) ?? null,
      drift_detected: Boolean(f.drift_detected),
    }));
    const scores = feats.map((f) => f.drift_score).filter((s): s is number => s != null);
    const globalPsi = scores.length ? scores.reduce((a, b) => a + b, 0) / scores.length : null;
    return {
      modelId,
      available: true,
      evaluatedAt: d.evaluated_at ?? null,
      nFeatures: d.n_features ?? feats.length,
      nDrifted: d.n_drifted ?? feats.filter((f) => f.drift_detected).length,
      globalPsi,
      driftDetected: Boolean(d.drift_detected),
      features: feats,
    };
  } catch {
    return null;
  }
}
