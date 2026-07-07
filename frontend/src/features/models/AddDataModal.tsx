import { useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { UploadCloud, FileSpreadsheet, CheckCircle2, AlertCircle, ArrowRight } from 'lucide-react';
import { Modal } from '../../components/ui/Modal';
import { Button } from '../../components/ui/Button';
import { useToast } from '../../context/ToastContext';
import { useUploads } from '../../context/UploadsContext';
import { usePermissions } from '../../context/PermissionsContext';
import { inferenceModelForCard } from '../uploads/inferenceModels';
import type { Model } from '../../types/model';

interface AddDataModalProps {
  model: Model;
  open: boolean;
  onClose: () => void;
}

/**
 * Modal para subir un CSV a inferencia. La subida es ASÍNCRONA: el fichero va
 * firmado directo a GCS, Eventarc dispara el Job de ETL (`etl-inbound-<env>`),
 * que puntúa el lote y escribe en BigQuery. Aquí solo lanzamos la subida en
 * segundo plano —la bandeja flotante (UploadTray) muestra el progreso— y
 * remitimos al Histórico de Inferencias para ver el resultado cuando el ETL
 * termine. No hay métricas inmediatas: el endpoint síncrono `/models/{id}/batch`
 * no existe en la API (por eso la versión anterior daba "Not Found").
 */
export function AddDataModal({ model, open, onClose }: AddDataModalProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [submitted, setSubmitted] = useState(false);
  const { showToast } = useToast();
  const { startUpload } = useUploads();
  const { canInfer } = usePermissions();
  const navigate = useNavigate();

  // Id del pipeline de ETL detrás de la tarjeta (p. ej. credit-risk → credit).
  // Si la tarjeta no mapea a un pipeline real, no se puede subir a inferencia.
  const inferenceModelId = inferenceModelForCard(model.id);
  // Además del pipeline, el usuario necesita permiso para iterar este modelo.
  const allowed = inferenceModelId ? canInfer(inferenceModelId) : false;

  function reset() {
    setFile(null);
    setSubmitted(false);
  }

  function handleClose() {
    reset();
    onClose();
  }

  function handleUpload() {
    if (!file || !inferenceModelId || !allowed) return;
    // Fire-and-forget: la subida sigue en segundo plano aunque se cierre el modal.
    startUpload(inferenceModelId, file);
    setSubmitted(true);
    showToast('CSV en cola: se procesará en segundo plano', 'success');
  }

  function goToInferences() {
    handleClose();
    navigate('/inferencias');
  }

  return (
    <Modal
      open={open}
      onClose={handleClose}
      title="Añadir datos (Batch)"
      description={`Sube un CSV para ejecutar inferencia en batch sobre "${model.name}".`}
      footer={
        submitted ? (
          <>
            <Button variant="secondary" onClick={handleClose}>
              Cerrar
            </Button>
            <Button onClick={goToInferences}>
              Ver inferencias
              <ArrowRight size={16} />
            </Button>
          </>
        ) : (
          <>
            <Button variant="secondary" onClick={handleClose}>
              Cancelar
            </Button>
            <Button onClick={handleUpload} disabled={!file || !inferenceModelId || !allowed}>
              Enviar a inferencia
            </Button>
          </>
        )
      }
    >
      {!inferenceModelId ? (
        /* La tarjeta no tiene pipeline de ETL detrás (catálogo simulado). */
        <div className="flex items-start gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4 dark:border-amber-500/30 dark:bg-amber-500/10">
          <AlertCircle className="mt-0.5 shrink-0 text-amber-500" size={18} />
          <p className="text-sm text-amber-800 dark:text-amber-200">
            Este modelo no tiene un pipeline de ETL asociado, así que aún no admite subir datos para
            inferencia.
          </p>
        </div>
      ) : !allowed ? (
        /* El usuario no tiene permiso para iterar nuevos datos en este modelo. */
        <div className="flex items-start gap-3 rounded-xl border border-slate-200 bg-slate-50 p-4 dark:border-slate-700 dark:bg-slate-800/50">
          <AlertCircle className="mt-0.5 shrink-0 text-slate-400" size={18} />
          <p className="text-sm text-slate-600 dark:text-slate-300">
            No tienes permiso para iterar nuevos datos en este modelo. Pide a un administrador que te
            conceda el permiso.
          </p>
        </div>
      ) : submitted ? (
        /* Confirmación: la subida y el scoring ocurren en segundo plano. */
        <div className="space-y-3">
          <div className="flex items-center gap-2 text-emerald-700 dark:text-emerald-300">
            <CheckCircle2 size={18} />
            <span className="text-sm font-semibold">CSV recibido</span>
          </div>
          <p className="text-sm text-slate-600 dark:text-slate-300">
            El fichero se está subiendo y procesando en segundo plano —puedes seguir el progreso en la
            bandeja de abajo a la derecha—. Cuando el ETL lo cargue en BigQuery (~1&nbsp;min), el lote
            aparecerá en el <span className="font-medium">Histórico de Inferencias</span> con sus
            métricas y calidad de datos.
          </p>
        </div>
      ) : (
        /* Selección de fichero. */
        <>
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
            className="flex w-full flex-col items-center justify-center gap-2 rounded-xl border-2 border-dashed border-slate-200 bg-slate-50 px-6 py-10 text-center transition-colors hover:border-brand-300 hover:bg-brand-50/40 dark:border-slate-700 dark:bg-slate-800/50 dark:hover:border-brand-500/50 dark:hover:bg-brand-500/10"
          >
            {file ? (
              <>
                <FileSpreadsheet className="text-brand-500" size={32} />
                <p className="text-sm font-medium text-slate-700 dark:text-slate-200">{file.name}</p>
                <p className="text-xs text-slate-400 dark:text-slate-500">Haz clic para cambiar el archivo</p>
              </>
            ) : (
              <>
                <UploadCloud className="text-slate-400" size={32} />
                <p className="text-sm font-medium text-slate-600 dark:text-slate-300">
                  Haz clic para seleccionar un archivo CSV
                </p>
                <p className="text-xs text-slate-400 dark:text-slate-500">Separador «;» · Formato df_completo_cr.csv</p>
              </>
            )}
          </button>
        </>
      )}
    </Modal>
  );
}
