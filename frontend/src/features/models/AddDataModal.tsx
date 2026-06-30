import { useEffect, useRef, useState } from 'react';
import { UploadCloud, FileSpreadsheet } from 'lucide-react';
import { Modal } from '../../components/ui/Modal';
import { Button } from '../../components/ui/Button';
import { useToast } from '../../context/ToastContext';
import { useUploads } from '../../context/UploadsContext';
import { INFERENCE_MODELS, defaultModelForCard } from '../uploads/inferenceModels';
import type { Model } from '../../types/model';

interface AddDataModalProps {
  model: Model;
  open: boolean;
  onClose: () => void;
}

/** Modal para adjuntar un CSV y lanzar inferencia en batch. El usuario elige el
 *  modelo destino; la subida arranca en segundo plano (la gestiona el tray). */
export function AddDataModal({ model, open, onClose }: AddDataModalProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [modelId, setModelId] = useState<string>(defaultModelForCard(model.id));
  const { showToast } = useToast();
  const { startUpload } = useUploads();

  // Re-sincroniza el modelo por defecto al abrir desde otra tarjeta.
  useEffect(() => {
    if (open) setModelId(defaultModelForCard(model.id));
  }, [open, model.id]);

  function reset() {
    setFile(null);
  }

  function handleClose() {
    reset();
    onClose();
  }

  function handleUpload() {
    if (!file) return;
    startUpload(modelId, file);
    const sizeMb = (file.size / (1024 * 1024)).toFixed(2);
    showToast(`Procesando ${file.name} (${sizeMb} MB) en segundo plano`, 'info');
    reset();
    onClose();
  }

  return (
    <Modal
      open={open}
      onClose={handleClose}
      title="Añadir datos (Batch)"
      description="Sube un CSV con nuevos registros para ejecutar inferencia en batch."
      footer={
        <>
          <Button variant="secondary" onClick={handleClose}>
            Cancelar
          </Button>
          <Button onClick={handleUpload} disabled={!file}>
            Ejecutar inferencia
          </Button>
        </>
      }
    >
      <label className="mb-1.5 block text-sm font-medium text-slate-700">
        Modelo a inferir
      </label>
      <select
        value={modelId}
        onChange={(e) => setModelId(e.target.value)}
        className="mb-5 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-700 focus:border-brand-400 focus:outline-none focus:ring-2 focus:ring-brand-300"
      >
        {INFERENCE_MODELS.map((m) => (
          <option key={m.id} value={m.id}>
            {m.label}
          </option>
        ))}
      </select>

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
        className="flex w-full flex-col items-center justify-center gap-2 rounded-xl border-2 border-dashed border-slate-200 bg-slate-50 px-6 py-10 text-center transition-colors hover:border-brand-300 hover:bg-brand-50/40"
      >
        {file ? (
          <>
            <FileSpreadsheet className="text-brand-500" size={32} />
            <p className="text-sm font-medium text-slate-700">{file.name}</p>
            <p className="text-xs text-slate-400">
              {(file.size / (1024 * 1024)).toFixed(2)} MB · haz clic para cambiar
            </p>
          </>
        ) : (
          <>
            <UploadCloud className="text-slate-400" size={32} />
            <p className="text-sm font-medium text-slate-600">
              Haz clic para seleccionar un archivo CSV
            </p>
            <p className="text-xs text-slate-400">Inferencia en batch · formato .csv</p>
          </>
        )}
      </button>

      <p className="mt-4 text-xs text-slate-400">
        La subida continúa en segundo plano: podrás seguir su progreso en el panel
        inferior derecho sin bloquear la sesión.
      </p>
    </Modal>
  );
}
