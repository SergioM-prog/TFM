import { useState } from 'react';
import { Download, Loader2 } from 'lucide-react';
import { Modal } from '../../components/ui/Modal';
import { Button } from '../../components/ui/Button';
import { useToast } from '../../context/ToastContext';
import { exportPredictions } from '../../services/modelsService';
import type { ExportFilters, Model } from '../../types/model';

interface ExportModalProps {
  model: Model;
  open: boolean;
  onClose: () => void;
}

const defaultFilters: ExportFilters = {
  dateFrom: '',
  dateTo: '',
  minConfidence: 80,
  predictionType: 'all',
};

const fieldLabel = 'mb-1.5 block text-sm font-medium text-slate-700 dark:text-slate-300';
const fieldInput =
  'w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-800 focus:border-brand-400 focus:outline-none focus:ring-2 focus:ring-brand-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200';

/** Modal de exportación de predicciones con filtros. */
export function ExportModal({ model, open, onClose }: ExportModalProps) {
  const [filters, setFilters] = useState<ExportFilters>(defaultFilters);
  const [exporting, setExporting] = useState(false);
  const { showToast } = useToast();

  function update<K extends keyof ExportFilters>(key: K, value: ExportFilters[K]) {
    setFilters((prev) => ({ ...prev, [key]: value }));
  }

  function handleClose() {
    if (exporting) return;
    onClose();
  }

  async function handleExport() {
    setExporting(true);
    const { fileName } = await exportPredictions(model.id, filters);
    setExporting(false);
    showToast(`Exportación lista: ${fileName}`, 'success');
    onClose();
  }

  return (
    <Modal
      open={open}
      onClose={handleClose}
      title="Exportar predicciones"
      description={`Filtra y descarga las predicciones de "${model.name}".`}
      footer={
        <>
          <Button variant="secondary" onClick={handleClose} disabled={exporting}>
            Cancelar
          </Button>
          <Button onClick={handleExport} disabled={exporting}>
            {exporting ? <Loader2 className="animate-spin" size={16} /> : <Download size={16} />}
            {exporting ? 'Generando…' : 'Exportar CSV'}
          </Button>
        </>
      }
    >
      <div className="space-y-4">
        {/* Rango de fechas */}
        <div className="grid grid-cols-2 gap-3">
          <div>
            <label className={fieldLabel} htmlFor="dateFrom">
              Desde
            </label>
            <input
              id="dateFrom"
              type="date"
              className={fieldInput}
              value={filters.dateFrom}
              onChange={(e) => update('dateFrom', e.target.value)}
            />
          </div>
          <div>
            <label className={fieldLabel} htmlFor="dateTo">
              Hasta
            </label>
            <input
              id="dateTo"
              type="date"
              className={fieldInput}
              value={filters.dateTo}
              onChange={(e) => update('dateTo', e.target.value)}
            />
          </div>
        </div>

        {/* % seguridad mínima */}
        <div>
          <label className={fieldLabel} htmlFor="minConfidence">
            Seguridad mínima:{' '}
            <span className="font-semibold text-brand-600 dark:text-brand-400">{filters.minConfidence}%</span>
          </label>
          <input
            id="minConfidence"
            type="range"
            min={0}
            max={100}
            step={5}
            className="w-full accent-brand-500"
            value={filters.minConfidence}
            onChange={(e) => update('minConfidence', Number(e.target.value))}
          />
        </div>

        {/* Tipo de predicción */}
        <div>
          <label className={fieldLabel} htmlFor="predictionType">
            Tipo de predicción
          </label>
          <select
            id="predictionType"
            className={fieldInput}
            value={filters.predictionType}
            onChange={(e) =>
              update('predictionType', e.target.value as ExportFilters['predictionType'])
            }
          >
            <option value="all">Todas</option>
            <option value="positive">Positiva</option>
            <option value="negative">Negativa</option>
          </select>
        </div>
      </div>
    </Modal>
  );
}
