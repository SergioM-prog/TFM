import { useRef, useState } from 'react';
import { UploadCloud, FileSpreadsheet, Loader2 } from 'lucide-react';
import { Modal } from '../../components/ui/Modal';
import { Button } from '../../components/ui/Button';
import { useToast } from '../../context/ToastContext';
import { uploadBatch } from '../../services/modelsService';
import type { Model } from '../../types/model';

interface AddDataModalProps {
  model: Model;
  open: boolean;
  onClose: () => void;
}

/** Modal para subir un CSV simulando inferencia en batch. */
export function AddDataModal({ model, open, onClose }: AddDataModalProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const { showToast } = useToast();

  function reset() {
    setFile(null);
    setUploading(false);
  }

  function handleClose() {
    if (uploading) return;
    reset();
    onClose();
  }

  async function handleUpload() {
    if (!file) return;
    setUploading(true);
    const { rows } = await uploadBatch(model.id, file.name);
    setUploading(false);
    showToast(`${rows.toLocaleString('es-ES')} filas procesadas en batch`, 'success');
    reset();
    onClose();
  }

  return (
    <Modal
      open={open}
      onClose={handleClose}
      title="Añadir datos (Batch)"
      description={`Sube un CSV para ejecutar inferencia en batch sobre "${model.name}".`}
      footer={
        <>
          <Button variant="secondary" onClick={handleClose} disabled={uploading}>
            Cancelar
          </Button>
          <Button onClick={handleUpload} disabled={!file || uploading}>
            {uploading && <Loader2 className="animate-spin" size={16} />}
            {uploading ? 'Procesando…' : 'Ejecutar inferencia'}
          </Button>
        </>
      }
    >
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
            <p className="text-xs text-slate-400">Haz clic para cambiar el archivo</p>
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
    </Modal>
  );
}
