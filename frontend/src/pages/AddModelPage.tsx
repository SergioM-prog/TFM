import { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowLeft, Cloud, Info, UploadCloud, FileBox, Loader2 } from 'lucide-react';
import { Card } from '../components/ui/Card';
import { Button } from '../components/ui/Button';
import { Tooltip } from '../components/ui/Tooltip';
import { useToast } from '../context/ToastContext';
import { createProject, getModels, uploadPretrainedModel } from '../services/modelsService';

type Source = 'cloud-training' | 'pretrained';
type ProjectOption = { id: string; name: string };
type Role = 'champion' | 'challenger';

export function AddModelPage() {
  const navigate = useNavigate();
  const { showToast } = useToast();

  const [deploying, setDeploying] = useState<Source | null>(null);
  const [progress, setProgress] = useState(0);
  const [projects, setProjects] = useState<ProjectOption[]>([]);

  // Proyectos existentes = tarjetas del catálogo (los datasets registrados).
  useEffect(() => {
    getModels()
      .then((ms) => setProjects(ms.map((m) => ({ id: m.id, name: m.name }))))
      .catch(() => setProjects([]));
  }, []);

  async function createNewProject(name: string, targetCol: string, catCols: string[], file: File) {
    setDeploying('cloud-training');
    setProgress(0);
    try {
      const res = await createProject(name, targetCol, catCols, file, setProgress);
      showToast(
        `Proyecto "${res.label}" creado (${res.n_rows} filas). Lanza un reentrenamiento para entrenar el modelo.`,
        'success',
      );
      navigate('/');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Error creando el proyecto', 'error');
    } finally {
      setDeploying(null);
    }
  }

  async function deployPretrained(modelId: string, role: Role, file: File) {
    setDeploying('pretrained');
    setProgress(0);
    try {
      const res = await uploadPretrainedModel(modelId, role, file, setProgress);
      showToast(`Modelo registrado como ${res.role} (versión v${res.version})`, 'success');
      navigate('/');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Error subiendo el modelo', 'error');
    } finally {
      setDeploying(null);
    }
  }

  return (
    <div>
      <button
        onClick={() => navigate('/')}
        className="mb-6 inline-flex items-center gap-1.5 text-sm font-medium text-slate-500 transition-colors hover:text-slate-800 dark:text-slate-400 dark:hover:text-slate-200"
      >
        <ArrowLeft size={16} />
        Volver al Dashboard
      </button>

      <header className="mb-8">
        <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-slate-100">Añadir Nuevo Modelo</h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          Elige la modalidad de despliegue para tu modelo de IA.
        </p>
      </header>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <CloudTrainingOption
          deploying={deploying === 'cloud-training'}
          disabled={deploying !== null}
          progress={progress}
          onCreate={createNewProject}
        />
        <PretrainedOption
          deploying={deploying === 'pretrained'}
          disabled={deploying !== null}
          progress={progress}
          projects={projects}
          onDeploy={deployPretrained}
        />
      </div>
    </div>
  );
}

// ──────────────────────────────────────────────────────────────
// Opción A — Entrenar en la nube
// ──────────────────────────────────────────────────────────────

/** Parsea la cabecera del CSV (y unas filas de muestra) para poblar el desplegable
 *  de target y autodetectar columnas categóricas (valores no numéricos). */
function parseCsvHeader(text: string): { columns: string[]; autoCats: string[] } {
  const lines = text.split(/\r?\n/).filter((l) => l.trim().length);
  if (!lines.length) return { columns: [], autoCats: [] };
  const semis = (lines[0].match(/;/g) ?? []).length;
  const commas = (lines[0].match(/,/g) ?? []).length;
  const delim = semis > commas ? ';' : ',';
  const clean = (s: string) => s.trim().replace(/^"|"$/g, '');
  const columns = lines[0].split(delim).map(clean);
  const sample = lines.slice(1, 21).map((l) => l.split(delim).map(clean));
  const autoCats = columns.filter((_, i) => {
    const vals = sample.map((r) => r[i] ?? '').filter((v) => v !== '');
    return vals.length > 0 && vals.some((v) => Number.isNaN(Number(v)));
  });
  return { columns, autoCats };
}

function CloudTrainingOption({
  deploying,
  disabled,
  progress,
  onCreate,
}: {
  deploying: boolean;
  disabled: boolean;
  progress: number;
  onCreate: (name: string, targetCol: string, catCols: string[], file: File) => void;
}) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [name, setName] = useState('');
  const [columns, setColumns] = useState<string[]>([]);
  const [target, setTarget] = useState('');
  const [cats, setCats] = useState<string[]>([]);

  async function onFile(f: File | null) {
    setFile(f);
    setColumns([]);
    setTarget('');
    setCats([]);
    if (!f) return;
    // Solo hace falta la cabecera + unas filas: leer los primeros 64 KB.
    const head = await f.slice(0, 64 * 1024).text();
    const { columns: cols, autoCats } = parseCsvHeader(head);
    setColumns(cols);
    const defaultTarget = cols[cols.length - 1] ?? '';
    setTarget(defaultTarget);
    setCats(autoCats.filter((c) => c !== defaultTarget));
  }

  const ready = !!file && !!name.trim() && !!target && !disabled;

  return (
    <Card className="flex flex-col p-6">
      <div className="mb-4 flex items-center gap-2.5">
        <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-brand-50 text-brand-600 dark:bg-brand-500/15 dark:text-brand-300">
          <Cloud size={20} />
        </span>
        <h2 className="text-lg font-semibold text-slate-900 dark:text-slate-100">Nuevo Proyecto (dataset)</h2>
        <Tooltip content="Sube un CSV: se guarda como tabla model-ready en BigQuery y se registra el proyecto. Luego lánzale un reentrenamiento para generar el modelo en Vertex AI.">
          <Info size={16} className="text-slate-400 hover:text-brand-500" />
        </Tooltip>
      </div>

      <p className="mb-4 text-sm text-slate-500 dark:text-slate-400">
        Sube un dataset (CSV) y créalo como proyecto nuevo. El entrenamiento se lanza después.
      </p>

      <label className="mb-1.5 block text-xs font-medium text-slate-500 dark:text-slate-400">Nombre del proyecto</label>
      <input
        type="text"
        value={name}
        onChange={(e) => setName(e.target.value)}
        disabled={disabled}
        placeholder="p. ej. Ventas Q3"
        className="mb-4 w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700 disabled:opacity-60 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
      />

      <input
        ref={inputRef}
        type="file"
        accept=".csv"
        className="hidden"
        onChange={(e) => onFile(e.target.files?.[0] ?? null)}
      />

      <button
        type="button"
        onClick={() => inputRef.current?.click()}
        disabled={disabled}
        className="mb-4 flex flex-col items-center justify-center gap-2 rounded-xl border-2 border-dashed border-slate-200 bg-slate-50 px-6 py-6 text-center transition-colors hover:border-brand-300 hover:bg-brand-50/40 disabled:opacity-60 dark:border-slate-700 dark:bg-slate-800/50 dark:hover:border-brand-500/50 dark:hover:bg-brand-500/10"
      >
        <UploadCloud className={file ? 'text-brand-500' : 'text-slate-400'} size={28} />
        <p className="text-sm font-medium text-slate-600 dark:text-slate-300">
          {file ? file.name : 'Selecciona un CSV'}
        </p>
        <p className="text-xs text-slate-400 dark:text-slate-500">Formato .csv</p>
      </button>

      {columns.length > 0 && (
        <>
          <label className="mb-1.5 block text-xs font-medium text-slate-500 dark:text-slate-400">Columna objetivo (target)</label>
          <select
            value={target}
            onChange={(e) => {
              setTarget(e.target.value);
              setCats((cs) => cs.filter((c) => c !== e.target.value));
            }}
            disabled={disabled}
            className="mb-4 w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700 disabled:opacity-60 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
          >
            {columns.map((c) => (
              <option key={c} value={c}>{c}</option>
            ))}
          </select>

          <label className="mb-1.5 block text-xs font-medium text-slate-500 dark:text-slate-400">
            Columnas categóricas <span className="text-slate-400">(autodetectadas, ajustables)</span>
          </label>
          <div className="mb-4 flex max-h-32 flex-wrap gap-1.5 overflow-y-auto">
            {columns.filter((c) => c !== target).map((c) => {
              const on = cats.includes(c);
              return (
                <button
                  key={c}
                  type="button"
                  disabled={disabled}
                  onClick={() => setCats((cs) => (on ? cs.filter((x) => x !== c) : [...cs, c]))}
                  className={`rounded-md border px-2 py-1 text-xs transition-colors disabled:opacity-60 ${
                    on
                      ? 'border-brand-500 bg-brand-50 text-brand-700 dark:border-brand-500/60 dark:bg-brand-500/15 dark:text-brand-300'
                      : 'border-slate-200 text-slate-500 hover:border-brand-300 dark:border-slate-700 dark:text-slate-400'
                  }`}
                >
                  {c}
                </button>
              );
            })}
          </div>
        </>
      )}

      {deploying ? (
        <DeployProgress progress={progress} label="Subiendo dataset y creando proyecto…" />
      ) : (
        <Button disabled={!ready} onClick={() => file && onCreate(name.trim(), target, cats, file)}>
          Crear proyecto
        </Button>
      )}
    </Card>
  );
}

// ──────────────────────────────────────────────────────────────
// Opción B — Modelo preentrenado (drag & drop)
// ──────────────────────────────────────────────────────────────

function PretrainedOption({
  deploying,
  disabled,
  progress,
  projects,
  onDeploy,
}: {
  deploying: boolean;
  disabled: boolean;
  progress: number;
  projects: ProjectOption[];
  onDeploy: (modelId: string, role: Role, file: File) => void;
}) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [dragOver, setDragOver] = useState(false);
  const [projectId, setProjectId] = useState('');
  const [role, setRole] = useState<Role>('challenger');

  function onDrop(e: React.DragEvent) {
    e.preventDefault();
    setDragOver(false);
    if (disabled) return;
    const dropped = e.dataTransfer.files?.[0];
    if (dropped) setFile(dropped);
  }

  const ready = !!file && !!projectId && !disabled;

  return (
    <Card className="flex flex-col p-6">
      <div className="mb-4 flex items-center gap-2.5">
        <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-brand-50 text-brand-600 dark:bg-brand-500/15 dark:text-brand-300">
          <FileBox size={20} />
        </span>
        <h2 className="text-lg font-semibold text-slate-900 dark:text-slate-100">Modelo Preentrenado</h2>
        <Tooltip content="Registra un modelo ya entrenado como nueva versión de un proyecto existente. Se sirve igual que los demás: el scoring lo carga al subir un CSV.">
          <Info size={16} className="text-slate-400 hover:text-brand-500" />
        </Tooltip>
      </div>

      <p className="mb-4 text-sm text-slate-500 dark:text-slate-400">
        Sube el bundle (.zip) de un modelo entrenado y regístralo en un proyecto existente.
      </p>

      <label className="mb-1.5 block text-xs font-medium text-slate-500 dark:text-slate-400">Proyecto</label>
      <select
        value={projectId}
        onChange={(e) => setProjectId(e.target.value)}
        disabled={disabled}
        className="mb-4 w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700 disabled:opacity-60 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
      >
        <option value="" disabled>
          {projects.length ? 'Selecciona un proyecto…' : 'Cargando proyectos…'}
        </option>
        {projects.map((p) => (
          <option key={p.id} value={p.id}>{p.name}</option>
        ))}
      </select>

      <label className="mb-1.5 block text-xs font-medium text-slate-500 dark:text-slate-400">Rol</label>
      <div className="mb-4 flex gap-2">
        {(['challenger', 'champion'] as Role[]).map((r) => (
          <button
            key={r}
            type="button"
            disabled={disabled}
            onClick={() => setRole(r)}
            className={`flex-1 rounded-lg border px-3 py-2 text-sm font-medium capitalize transition-colors disabled:opacity-60 ${
              role === r
                ? 'border-brand-500 bg-brand-50 text-brand-700 dark:border-brand-500/60 dark:bg-brand-500/15 dark:text-brand-300'
                : 'border-slate-200 text-slate-600 hover:border-brand-300 dark:border-slate-700 dark:text-slate-300'
            }`}
          >
            {r}
          </button>
        ))}
      </div>

      <input
        ref={inputRef}
        type="file"
        accept=".zip"
        className="hidden"
        onChange={(e) => setFile(e.target.files?.[0] ?? null)}
      />

      <div
        onClick={() => !disabled && inputRef.current?.click()}
        onDragOver={(e) => {
          e.preventDefault();
          setDragOver(true);
        }}
        onDragLeave={() => setDragOver(false)}
        onDrop={onDrop}
        className={`mb-3 flex flex-1 cursor-pointer flex-col items-center justify-center gap-2 rounded-xl border-2 border-dashed px-6 py-8 text-center transition-colors ${
          dragOver
            ? 'border-brand-400 bg-brand-50/60 dark:border-brand-500/60 dark:bg-brand-500/10'
            : 'border-slate-200 bg-slate-50 hover:border-brand-300 hover:bg-brand-50/40 dark:border-slate-700 dark:bg-slate-800/50 dark:hover:border-brand-500/50 dark:hover:bg-brand-500/10'
        } ${disabled ? 'pointer-events-none opacity-60' : ''}`}
      >
        <UploadCloud className={file ? 'text-brand-500' : 'text-slate-400'} size={30} />
        <p className="text-sm font-medium text-slate-600 dark:text-slate-300">
          {file ? file.name : 'Arrastra tu .zip aquí o haz clic'}
        </p>
      </div>

      <p className="mb-4 text-xs leading-relaxed text-slate-400 dark:text-slate-500">
        El .zip debe contener: <code>model.pkl</code>, <code>preprocessor.pkl</code>,{' '}
        <code>feature_names.pkl</code> y (opcional) <code>optimal_threshold.json</code>.
      </p>

      {deploying ? (
        <DeployProgress progress={progress} label="Subiendo y registrando…" />
      ) : (
        <Button disabled={!ready} onClick={() => file && projectId && onDeploy(projectId, role, file)}>
          Registrar modelo
        </Button>
      )}
    </Card>
  );
}

// ──────────────────────────────────────────────────────────────
// Barra de progreso del despliegue simulado
// ──────────────────────────────────────────────────────────────

function DeployProgress({ progress, label }: { progress: number; label: string }) {
  return (
    <div>
      <div className="mb-1.5 flex items-center justify-between text-xs text-slate-500 dark:text-slate-400">
        <span className="inline-flex items-center gap-1.5">
          <Loader2 className="animate-spin text-brand-500" size={14} />
          {label}
        </span>
        <span className="font-semibold text-brand-600 dark:text-brand-400">{progress}%</span>
      </div>
      <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
        <div
          className="h-full rounded-full bg-brand-500 transition-all duration-100"
          style={{ width: `${progress}%` }}
        />
      </div>
    </div>
  );
}
