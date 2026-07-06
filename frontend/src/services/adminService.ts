// Admin control plane: manage users and their per-model permissions. Maps the
// API's snake_case payloads to the camelCase contract used by the UI.

import { apiFetch } from '../lib/api';

export interface ModelPermission {
  modelId: string;
  canView: boolean;
  canInfer: boolean;
}

export interface AdminUser {
  email: string;
  fullName: string;
  isAdmin: boolean;
  status: string;
  createdAt: string;
  permissions: ModelPermission[];
}

export interface CreateUserInput {
  fullName: string;
  email: string;
  isAdmin: boolean;
  permissions: ModelPermission[];
}

// ── Wire shapes (snake_case) ───────────────────────────────────────────────

interface RawPerm {
  model_id: string;
  can_view: boolean;
  can_infer: boolean;
}

interface RawUser {
  email: string;
  full_name: string;
  is_admin: boolean;
  status: string;
  created_at: string;
  permissions: RawPerm[];
}

function mapPerm(p: RawPerm): ModelPermission {
  return { modelId: p.model_id, canView: p.can_view, canInfer: p.can_infer };
}

function mapUser(u: RawUser): AdminUser {
  return {
    email: u.email,
    fullName: u.full_name,
    isAdmin: u.is_admin,
    status: u.status,
    createdAt: u.created_at,
    permissions: (u.permissions ?? []).map(mapPerm),
  };
}

function toRawPerms(perms: ModelPermission[]): RawPerm[] {
  return perms.map((p) => ({ model_id: p.modelId, can_view: p.canView, can_infer: p.canInfer }));
}

async function readError(res: Response, fallback: string): Promise<never> {
  let detail = '';
  try {
    detail = (await res.json())?.detail ?? '';
  } catch {
    /* respuesta sin cuerpo JSON */
  }
  throw new Error(detail || `${fallback} (${res.status}).`);
}

// ── API ─────────────────────────────────────────────────────────────────

export async function listUsers(): Promise<AdminUser[]> {
  const res = await apiFetch('/admin/users');
  if (!res.ok) return readError(res, 'No se pudieron cargar los usuarios');
  const data = await res.json();
  return ((data.items as RawUser[]) ?? []).map(mapUser);
}

export async function createUser(input: CreateUserInput): Promise<AdminUser> {
  const res = await apiFetch('/admin/users', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      full_name: input.fullName,
      email: input.email,
      is_admin: input.isAdmin,
      permissions: toRawPerms(input.permissions),
    }),
  });
  if (!res.ok) return readError(res, 'No se pudo crear el usuario');
  return mapUser(await res.json());
}

export async function updatePermissions(
  email: string,
  permissions: ModelPermission[],
): Promise<AdminUser> {
  const res = await apiFetch(`/admin/users/${encodeURIComponent(email)}/permissions`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ permissions: toRawPerms(permissions) }),
  });
  if (!res.ok) return readError(res, 'No se pudieron guardar los permisos');
  return mapUser(await res.json());
}

export async function setAdmin(email: string, isAdmin: boolean): Promise<AdminUser> {
  const res = await apiFetch(`/admin/users/${encodeURIComponent(email)}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ is_admin: isAdmin }),
  });
  if (!res.ok) return readError(res, 'No se pudo cambiar el rol');
  return mapUser(await res.json());
}
