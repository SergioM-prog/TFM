import { useRef, useState } from 'react';
import { UploadCloud, FileSpreadsheet, Loader2, CheckCircle2, AlertCircle } from 'lucide-react';
import { Modal } from '../../components/ui/Modal';
import { Button } from '../../components/ui/Button';
import { useToast } from '../../context/ToastContext';
import { uploadBatch, type BatchResult } from '../../services/modelsService';
import type { Model } from '../../types/model';

interface AddDataModalProps {
  model: Model;
  open: boolean;
  onClose: () => void;
}

/** Modal para subir un CSV ejecutando inferencia en batch real (o simulada en modo mock). */
export function AddDataModal({ model, open, onClose }: AddDataModalProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const [result, setResult] = useState<BatchResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const { showToast } = useToast();

  function reset() {
    setFile(null);
    setUploading(false);
    setResult(null);
    setError(null);
  }

  function handleClose() {
    if (uploading) return;
    reset();
    onClose();
  }

  async function handleUpload() {
    if (!file) return;
    setUploading(true);
    setResult(null);
    setError(null);
    try {
      const res = await uploadBatch(model.id, file);
      setResult(res);
      showToast(
        `${res.rows.toLocaleString('es-ES')} filas procesadas · ${res.pct_impago}% impago`,
        'success',
      );
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Error desconocido';
      setError(msg);
      showToast(`Error: ${msg}`, 'error');
    } finally {
      setUploading(false);
    }
  }

  return (
    <Modal
      open={open}
      onClose={handleClose}
      title="Añadir datos (Batch)"
      description={`Sube un CSV para ejecutar inferencia en batch sobre "${model.name}".`}
      footer={
        result ? (
          <Button onClick={handleClose}>Cerrar</Button>
        ) : (
          <>
            <Button variant="secondary" onClick={handleClose} disabled={uploading}>
              Cancelar
            </Button>
            <Button onClick={handleUpload} disabled={!file || uploading}>
              {uploading && <Loader2 className="animate-spin" size={16} />}
              {uploading ? 'Procesando…' : 'Ejecutar inferencia'}
            </Button>
          </>
        )
      }
    >
      <input
        ref={inputRef}
        type="file"
        accept=".csv"
        className="hidden"
        onChange={(e) => { setFile(e.target.files?.[0] ?? null); setResult(null); setError(null); }}
      />

      {/* Zona de carga — se oculta cuando ya hay resultado */}
      {!result && (
        <button
          type="button"
          onClick={() => inputRef.current?.click()}
          disabled={uploading}
          className="flex w-full flex-col items-center justify-center gap-2 rounded-xl border-2 border-dashed border-slate-200 bg-slate-50 px-6 py-10 text-center transition-colors hover:border-brand-300 hover:bg-brand-50/40 disabled:cursor-not-allowed disabled:opacity-50"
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
              <p className="text-xs text-slate-400">Separador «;» · Formato df_completo_cr.csv</p>
            </>
          )}
        </button>
      )}

      {/* Error */}
      {error && (
        <div className="mt-4 flex items-start gap-3 rounded-xl border border-red-200 bg-red-50 p-4">
          <AlertCircle className="mt-0.5 shrink-0 text-red-500" size={18} />
          <p className="text-sm text-red-700">{error}</p>
        </div>
      )}

      {/* Resultados de inferencia */}
      {result && (
        <div className="mt-2 space-y-4">
          {/* Cabecera de éxito */}
          <div className="flex items-center gap-2 text-emerald-700">
            <CheckCircle2 size={18} />
            <span className="text-sm font-semibold">Inferencia completada</span>
          </div>

          {/* KPIs */}
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            {[
              { label: 'Filas procesadas', value: result.rows.toLocaleString('es-ES') },
              { label: 'Predichos: Al corriente', value: result.n_ok.toLocaleString('es-ES'), sub: `${(100 - result.pct_impago).toFixed(1)}%` },
              { label: 'Predichos: Impago', value: result.n_impago.toLocaleString('es-ES'), sub: `${result.pct_impago.toFixed(1)}%`, highlight: true },
              { label: result.auc != null ? 'AUC-ROC real' : 'Prob. media', value: result.auc != null ? result.auc.toFixed(4) : result.prob_mean.toFixed(4) },
            ].map(({ label, value, sub, highlight }) => (
              <div
                key={label}
                className={`rounded-xl border p-3 ${highlight ? 'border-amber-200 bg-amber-50' : 'border-slate-200 bg-white'}`}
              >
                <p className="text-xs text-slate-500">{label}</p>
                <p className={`mt-1 text-xl font-bold ${highlight ? 'text-amber-700' : 'text-slate-900'}`}>{value}</p>
                {sub && <p className="text-xs text-slate-400">{sub}</p>}
              </div>
            ))}
          </div>

          {/* Distribución de scores */}
          <div>
            <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
              Distribución de probabilidad de impago
            </p>
            <div className="space-y-1.5">
              {result.distribution.map(({ bucket, count, pct }) => (
                <div key={bucket} className="flex items-center gap-3">
                  <span className="w-16 shrink-0 text-right text-xs tabular-nums text-slate-500">{bucket}</span>
                  <div className="flex-1 rounded-full bg-slate-100">
                    <div
                      className="h-2 rounded-full bg-brand-400 transition-all"
                      style={{ width: `${Math.max(pct, 1)}%` }}
                    />
                  </div>
                  <span className="w-20 shrink-0 text-right text-xs tabular-nums text-slate-600">
                    {count.toLocaleString('es-ES')} ({pct}%)
                  </span>
                </div>
              ))}
            </div>
          </div>

          {/* Info umbral */}
          <p className="text-xs text-slate-400">
            Umbral aplicado: <span className="font-mono">{result.threshold}</span>
            {result.dropped > 0 && ` · ${result.dropped} filas sin etiqueta eliminadas (Recién emitido)`}
          </p>
        </div>
      )}
    </Modal>
  );
}
