import { useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowLeft, Cloud, Info, UploadCloud, FileBox, Loader2 } from 'lucide-react';
import { Card } from '../components/ui/Card';
import { Button } from '../components/ui/Button';
import { Tooltip } from '../components/ui/Tooltip';
import { useModels } from '../context/ModelsContext';
import { useToast } from '../context/ToastContext';
import { mockAddModel } from '../services/modelsService';
import type { NewModelInput } from '../types/model';

type Source = NewModelInput['source'];

export function AddModelPage() {
  const navigate = useNavigate();
  const { addModel } = useModels();
  const { showToast } = useToast();

  const [deploying, setDeploying] = useState<Source | null>(null);
  const [progress, setProgress] = useState(0);

  async function deploy(input: NewModelInput) {
    setDeploying(input.source);
    setProgress(0);
    const model = await mockAddModel(input, setProgress);
    addModel(model); // ← añade dinámicamente la tarjeta al Dashboard
    showToast('Modelo desplegado con éxito en Vertex AI', 'success');
    setDeploying(null);
    navigate('/');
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
          onDeploy={(fileName) =>
            deploy({ name: 'Modelo Entrenado', mode: 'batch', source: 'cloud-training', fileName })
          }
        />
        <PretrainedOption
          deploying={deploying === 'pretrained'}
          disabled={deploying !== null}
          progress={progress}
          onDeploy={(fileName) =>
            deploy({ name: 'Modelo Importado', mode: 'streaming', source: 'pretrained', fileName })
          }
        />
      </div>
    </div>
  );
}

// ──────────────────────────────────────────────────────────────
// Opción A — Entrenar en la nube
// ──────────────────────────────────────────────────────────────

function CloudTrainingOption({
  deploying,
  disabled,
  progress,
  onDeploy,
}: {
  deploying: boolean;
  disabled: boolean;
  progress: number;
  onDeploy: (fileName: string) => void;
}) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);

  return (
    <Card className="flex flex-col p-6">
      <div className="mb-4 flex items-center gap-2.5">
        <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-brand-50 text-brand-600 dark:bg-brand-500/15 dark:text-brand-300">
          <Cloud size={20} />
        </span>
        <h2 className="text-lg font-semibold text-slate-900 dark:text-slate-100">Entrenar en la Nube</h2>
        <Tooltip content="Al subir tus datos, se levantará una máquina efímera en Vertex AI para entrenar el modelo de forma automática. Los resultados se guardarán en el Model Registry.">
          <Info size={16} className="text-slate-400 hover:text-brand-500" />
        </Tooltip>
      </div>

      <p className="mb-4 text-sm text-slate-500 dark:text-slate-400">
        Adjunta un CSV de entrenamiento y deja que la plataforma entrene el modelo por ti.
      </p>

      <input
        ref={inputRef}
        type="file"
        accept=".csv"
        className="hidden"
        onChange={(e) => setFile(e.target.files?.[0] ?? null)}
      />

      <button
        type="button"
        onClick={() => inputRef.current?.click()}
        disabled={disabled}
        className="mb-4 flex flex-1 flex-col items-center justify-center gap-2 rounded-xl border-2 border-dashed border-slate-200 bg-slate-50 px-6 py-8 text-center transition-colors hover:border-brand-300 hover:bg-brand-50/40 disabled:opacity-60 dark:border-slate-700 dark:bg-slate-800/50 dark:hover:border-brand-500/50 dark:hover:bg-brand-500/10"
      >
        <UploadCloud className={file ? 'text-brand-500' : 'text-slate-400'} size={30} />
        <p className="text-sm font-medium text-slate-600 dark:text-slate-300">
          {file ? file.name : 'Selecciona un CSV de entrenamiento'}
        </p>
        <p className="text-xs text-slate-400 dark:text-slate-500">Formato .csv</p>
      </button>

      {deploying ? (
        <DeployProgress progress={progress} label="Entrenando en Vertex AI…" />
      ) : (
        <Button disabled={!file || disabled} onClick={() => file && onDeploy(file.name)}>
          Entrenar y desplegar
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
  onDeploy,
}: {
  deploying: boolean;
  disabled: boolean;
  progress: number;
  onDeploy: (fileName: string) => void;
}) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [dragOver, setDragOver] = useState(false);

  function onDrop(e: React.DragEvent) {
    e.preventDefault();
    setDragOver(false);
    if (disabled) return;
    const dropped = e.dataTransfer.files?.[0];
    if (dropped) setFile(dropped);
  }

  return (
    <Card className="flex flex-col p-6">
      <div className="mb-4 flex items-center gap-2.5">
        <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-brand-50 text-brand-600 dark:bg-brand-500/15 dark:text-brand-300">
          <FileBox size={20} />
        </span>
        <h2 className="text-lg font-semibold text-slate-900 dark:text-slate-100">Modelo Preentrenado</h2>
      </div>

      <p className="mb-4 text-sm text-slate-500 dark:text-slate-400">
        Arrastra un modelo ya entrenado para desplegarlo directamente.
      </p>

      <input
        ref={inputRef}
        type="file"
        accept=".joblib,.pkl,.bst,.json,.pb"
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
          {file ? file.name : 'Arrastra tu archivo aquí o haz clic'}
        </p>
      </div>

      <p className="mb-4 text-xs leading-relaxed text-slate-400 dark:text-slate-500">
        Formatos aceptados: Scikit-Learn (.joblib, .pkl), XGBoost (.bst, .json), TensorFlow
        (saved_model.pb).
      </p>

      {deploying ? (
        <DeployProgress progress={progress} label="Desplegando en Vertex AI…" />
      ) : (
        <Button disabled={!file || disabled} onClick={() => file && onDeploy(file.name)}>
          Desplegar modelo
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
