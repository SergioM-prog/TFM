// The caller's own permissions, used to gate the UI. Maps the API's snake_case
// MyPermissions payload to a lookup keyed by model id.

import { apiFetch } from '../lib/api';

export interface ModelAccess {
  canView: boolean;
  canInfer: boolean;
}

export interface MyPermissions {
  email: string;
  isAdmin: boolean;
  /** Access keyed by permission/inference model id (credit, telco, paysim). */
  models: Record<string, ModelAccess>;
}

interface RawPerm {
  model_id: string;
  can_view: boolean;
  can_infer: boolean;
}

interface RawMyPermissions {
  email: string;
  is_admin: boolean;
  models: RawPerm[];
}

export async function fetchMyPermissions(): Promise<MyPermissions> {
  const res = await apiFetch('/me/permissions');
  if (!res.ok) {
    throw new Error(`No se pudieron cargar los permisos (${res.status}).`);
  }
  const data = (await res.json()) as RawMyPermissions;
  const models: Record<string, ModelAccess> = {};
  for (const p of data.models ?? []) {
    models[p.model_id] = { canView: p.can_view, canInfer: p.can_infer };
  }
  return { email: data.email, isAdmin: data.is_admin, models };
}
