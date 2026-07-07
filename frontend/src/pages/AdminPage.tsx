import { useEffect, useMemo, useState } from 'react';
import { Navigate } from 'react-router-dom';
import { Loader2, Mail, RefreshCw, ShieldCheck, UserPlus, Users } from 'lucide-react';
import { Card } from '../components/ui/Card';
import { Button } from '../components/ui/Button';
import { Modal } from '../components/ui/Modal';
import { useToast } from '../context/ToastContext';
import { usePermissions } from '../context/PermissionsContext';
import {
  PermissionMatrix,
  emptyPermMap,
  permMapFrom,
  permMapToList,
  type PermMap,
} from '../features/admin/PermissionMatrix';
import { INFERENCE_MODELS } from '../features/uploads/inferenceModels';
import { createUser, listUsers, setAdmin, updatePermissions } from '../services/adminService';
import type { AdminUser } from '../services/adminService';

const MODEL_LABEL: Record<string, string> = Object.fromEntries(
  INFERENCE_MODELS.map((m) => [m.id, m.label]),
);

export function AdminPage() {
  const { isAdmin, loading: permsLoading } = usePermissions();
  const { showToast } = useToast();

  const [users, setUsers] = useState<AdminUser[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Alta de usuario.
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [newIsAdmin, setNewIsAdmin] = useState(false);
  const [newPerm, setNewPerm] = useState<PermMap>(emptyPermMap);
  const [creating, setCreating] = useState(false);

  // Edición de permisos.
  const [editUser, setEditUser] = useState<AdminUser | null>(null);
  const [editPerm, setEditPerm] = useState<PermMap>(emptyPermMap);
  const [savingEdit, setSavingEdit] = useState(false);

  function reload() {
    setLoading(true);
    listUsers()
      .then((data) => {
        setUsers(data);
        setError(null);
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Error desconocido'))
      .finally(() => setLoading(false));
  }

  useEffect(() => {
    if (isAdmin) reload();
  }, [isAdmin]);

  const canSubmit = useMemo(
    () => fullName.trim().length > 0 && email.includes('@') && !creating,
    [fullName, email, creating],
  );

  async function handleCreate() {
    if (!canSubmit) return;
    setCreating(true);
    try {
      await createUser({
        fullName: fullName.trim(),
        email: email.trim(),
        isAdmin: newIsAdmin,
        permissions: permMapToList(newPerm),
      });
      showToast('Usuario creado; se le ha enviado un correo de invitación', 'success');
      setFullName('');
      setEmail('');
      setNewIsAdmin(false);
      setNewPerm(emptyPermMap());
      reload();
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'No se pudo crear el usuario', 'error');
    } finally {
      setCreating(false);
    }
  }

  function openEdit(user: AdminUser) {
    setEditUser(user);
    setEditPerm(permMapFrom(user.permissions));
  }

  async function handleSaveEdit() {
    if (!editUser) return;
    setSavingEdit(true);
    try {
      const updated = await updatePermissions(editUser.email, permMapToList(editPerm));
      setUsers((prev) => prev.map((u) => (u.email === updated.email ? updated : u)));
      showToast('Permisos actualizados', 'success');
      setEditUser(null);
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'No se pudieron guardar', 'error');
    } finally {
      setSavingEdit(false);
    }
  }

  async function handleToggleAdmin(user: AdminUser) {
    try {
      const updated = await setAdmin(user.email, !user.isAdmin);
      setUsers((prev) => prev.map((u) => (u.email === updated.email ? updated : u)));
      showToast(updated.isAdmin ? 'Rol de administrador concedido' : 'Rol de administrador retirado', 'success');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'No se pudo cambiar el rol', 'error');
    }
  }

  // Guard: solo administradores. Espera a resolver los permisos primero.
  if (permsLoading) {
    return (
      <div className="flex items-center justify-center gap-2 py-24 text-slate-400 dark:text-slate-500">
        <Loader2 className="animate-spin" size={20} />
        Cargando…
      </div>
    );
  }
  if (!isAdmin) return <Navigate to="/" replace />;

  const inputCls =
    'w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700 placeholder:text-slate-400 focus:border-brand-400 focus:outline-none focus:ring-2 focus:ring-brand-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:placeholder:text-slate-500';

  return (
    <div>
      <header className="mb-6 flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-slate-100">
            Administración de usuarios
          </h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Da de alta usuarios y decide qué modelos pueden ver e iterar.
          </p>
        </div>
        <button
          type="button"
          onClick={reload}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-2 text-sm font-medium text-slate-600 transition-colors hover:bg-slate-50 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
        >
          <RefreshCw size={15} className={loading ? 'animate-spin' : undefined} />
          Actualizar
        </button>
      </header>

      {/* Alta de usuario */}
      <Card className="mb-8 p-6">
        <div className="mb-4 flex items-center gap-2">
          <UserPlus size={18} className="text-brand-500" />
          <h2 className="text-base font-semibold text-slate-900 dark:text-slate-100">Nuevo usuario</h2>
        </div>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-300">
              Nombre completo
            </label>
            <input
              className={inputCls}
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              placeholder="Nombre y apellidos"
            />
          </div>
          <div>
            <label className="mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-300">
              Correo electrónico
            </label>
            <input
              type="email"
              className={inputCls}
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="usuario@correo.com"
            />
          </div>
        </div>

        <label className="mt-4 flex w-fit items-center gap-2 text-sm font-medium text-slate-700 dark:text-slate-200">
          <input
            type="checkbox"
            className="h-4 w-4 rounded border-slate-300 text-brand-500 focus:ring-brand-400 dark:border-slate-600 dark:bg-slate-800"
            checked={newIsAdmin}
            onChange={(e) => setNewIsAdmin(e.target.checked)}
          />
          <ShieldCheck size={15} className="text-amber-500" />
          Conceder rol de administrador
        </label>

        <div className="mt-5">
          <p className="mb-2 text-sm font-medium text-slate-700 dark:text-slate-300">
            Permisos por modelo
          </p>
          <PermissionMatrix value={newPerm} onChange={setNewPerm} disabled={creating} />
        </div>

        <div className="mt-5 flex justify-end">
          <Button onClick={handleCreate} disabled={!canSubmit}>
            {creating ? <Loader2 size={16} className="animate-spin" /> : <Mail size={16} />}
            {creating ? 'Creando…' : 'Crear y enviar invitación'}
          </Button>
        </div>
      </Card>

      {/* Listado de usuarios */}
      <Card className="overflow-hidden">
        <div className="flex items-center gap-2 border-b border-slate-100 px-5 py-4 dark:border-slate-800">
          <Users size={18} className="text-slate-400" />
          <h2 className="text-base font-semibold text-slate-900 dark:text-slate-100">Usuarios</h2>
        </div>

        {loading ? (
          <div className="flex items-center justify-center gap-2 py-16 text-slate-400 dark:text-slate-500">
            <Loader2 className="animate-spin" size={18} />
            Cargando usuarios…
          </div>
        ) : error ? (
          <p className="px-5 py-12 text-center text-sm text-red-600 dark:text-red-400">{error}</p>
        ) : users.length === 0 ? (
          <p className="px-5 py-12 text-center text-sm text-slate-400 dark:text-slate-500">
            Aún no hay usuarios. Crea el primero arriba.
          </p>
        ) : (
          <div className="overflow-x-auto scrollbar-thin">
            <table className="w-full min-w-[720px] text-left text-sm">
              <thead>
                <tr className="border-b border-slate-200 text-xs uppercase tracking-wider text-slate-400 dark:border-slate-800 dark:text-slate-500">
                  <th className="px-5 py-3 font-semibold">Usuario</th>
                  <th className="px-5 py-3 font-semibold">Estado</th>
                  <th className="px-5 py-3 font-semibold">Permisos</th>
                  <th className="px-5 py-3 text-right font-semibold">Acciones</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {users.map((u) => (
                  <tr key={u.email} className="align-top">
                    <td className="px-5 py-4">
                      <div className="flex items-center gap-2">
                        <span className="font-medium text-slate-900 dark:text-slate-100">{u.fullName}</span>
                        {u.isAdmin && (
                          <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2 py-0.5 text-[11px] font-medium text-amber-700 dark:bg-amber-500/15 dark:text-amber-300">
                            <ShieldCheck size={11} />
                            admin
                          </span>
                        )}
                      </div>
                      <p className="mt-0.5 text-xs text-slate-400 dark:text-slate-500">{u.email}</p>
                    </td>
                    <td className="px-5 py-4">
                      <span className="inline-flex rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                        {u.status === 'active' ? 'Activo' : 'Invitado'}
                      </span>
                    </td>
                    <td className="px-5 py-4">
                      {u.isAdmin ? (
                        <span className="text-xs text-slate-400 dark:text-slate-500">Acceso total</span>
                      ) : (
                        <PermissionSummary user={u} />
                      )}
                    </td>
                    <td className="px-5 py-4">
                      <div className="flex items-center justify-end gap-2">
                        <Button size="sm" variant="secondary" onClick={() => openEdit(u)}>
                          Editar permisos
                        </Button>
                        <Button size="sm" variant="ghost" onClick={() => handleToggleAdmin(u)}>
                          {u.isAdmin ? 'Quitar admin' : 'Hacer admin'}
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {/* Modal de edición de permisos */}
      <Modal
        open={editUser !== null}
        onClose={() => (savingEdit ? undefined : setEditUser(null))}
        title="Editar permisos"
        description={editUser ? `${editUser.fullName} · ${editUser.email}` : ''}
        footer={
          <>
            <Button variant="secondary" onClick={() => setEditUser(null)} disabled={savingEdit}>
              Cancelar
            </Button>
            <Button onClick={handleSaveEdit} disabled={savingEdit}>
              {savingEdit && <Loader2 size={16} className="animate-spin" />}
              Guardar
            </Button>
          </>
        }
      >
        <PermissionMatrix value={editPerm} onChange={setEditPerm} disabled={savingEdit} />
      </Modal>
    </div>
  );
}

function PermissionSummary({ user }: { user: AdminUser }) {
  const granted = user.permissions.filter((p) => p.canView || p.canInfer);
  if (granted.length === 0) {
    return <span className="text-xs text-slate-400 dark:text-slate-500">Sin permisos</span>;
  }
  return (
    <div className="flex flex-wrap gap-1.5">
      {granted.map((p) => (
        <span
          key={p.modelId}
          className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600 dark:bg-slate-800 dark:text-slate-300"
        >
          {MODEL_LABEL[p.modelId] ?? p.modelId}
          <span className="text-slate-400 dark:text-slate-500">
            {p.canView ? 'ver' : ''}
            {p.canView && p.canInfer ? '+' : ''}
            {p.canInfer ? 'iterar' : ''}
          </span>
        </span>
      ))}
    </div>
  );
}
