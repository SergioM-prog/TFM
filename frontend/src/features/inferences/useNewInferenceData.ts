// Detecta qué modelos de inferencia tienen al menos un lote subido HOY, para que
// el Dashboard pueda avisar de "nuevos datos" en la tarjeta correspondiente.
// Consulta el histórico real (BigQuery vía la API, o el mock en local) una vez.

import { useEffect, useState } from 'react';
import { INFERENCE_MODELS } from '../uploads/inferenceModels';
import type { InferenceModel } from '../uploads/inferenceModels';
import { listInferences } from '../../services/inferencesService';

/** ¿La fecha ISO cae en el día natural de hoy (hora local)? */
function isToday(iso: string): boolean {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return false;
  const now = new Date();
  return (
    d.getFullYear() === now.getFullYear() &&
    d.getMonth() === now.getMonth() &&
    d.getDate() === now.getDate()
  );
}

/** Conjunto de ids de modelos de inferencia con datos subidos hoy. */
export function useNewInferenceData(): Set<InferenceModel['id']> {
  const [ids, setIds] = useState<Set<InferenceModel['id']>>(new Set());

  useEffect(() => {
    let cancelled = false;
    Promise.all(
      INFERENCE_MODELS.map(async (m) => {
        try {
          const items = await listInferences(m.id);
          return items.some((it) => isToday(it.uploadedAt)) ? m.id : null;
        } catch {
          return null; // un fallo puntual no debe romper el Dashboard
        }
      }),
    ).then((results) => {
      if (cancelled) return;
      setIds(new Set(results.filter((id): id is InferenceModel['id'] => id !== null)));
    });
    return () => {
      cancelled = true;
    };
  }, []);

  return ids;
}
