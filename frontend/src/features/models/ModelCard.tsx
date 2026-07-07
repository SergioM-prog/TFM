import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Plus, Link2, Download, Clock, Radio, Database, Sparkles } from 'lucide-react';
import { Card } from '../../components/ui/Card';
import { StatusBadge } from '../../components/ui/StatusBadge';
import { Sparkline } from '../../components/charts/Sparkline';
import { AddDataModal } from './AddDataModal';
import { ExportModal } from './ExportModal';
import { useToast } from '../../context/ToastContext';
import { getEndpoint } from '../../services/modelsService';
import type { Model } from '../../types/model';

interface ModelCardProps {
  model: Model;
  /** El modelo ha recibido nuevos datos a inferir hoy (aviso en la tarjeta). */
  hasNewData?: boolean;
  /** Muestra el control de selección para comparar modelos. */
  selectable?: boolean;
  /** La tarjeta está marcada para comparar. */
  selected?: boolean;
  /** Deshabilita la selección (límite de comparación alcanzado). */
  selectDisabled?: boolean;
  onToggleSelect?: () => void;
}

export function ModelCard({
  model,
  hasNewData = false,
  selectable = false,
  selected = false,
  selectDisabled = false,
  onToggleSelect,
}: ModelCardProps) {
  const navigate = useNavigate();
  const { showToast } = useToast();
  const [addDataOpen, setAddDataOpen] = useState(false);
  const [exportOpen, setExportOpen] = useState(false);

  async function handleCopyEndpoint() {
    const endpoint = await getEndpoint(model.id);
    try {
      await navigator.clipboard.writeText(endpoint);
    } catch {
      /* clipboard puede fallar en contextos no seguros; el toast confirma igual */
    }
    showToast('Endpoint de Vertex copiado al portapapeles', 'info');
  }

  const ModeIcon = model.mode === 'streaming' ? Radio : Database;

  return (
    <>
      <Card
        interactive
        className={`flex flex-col ${
          selected
            ? 'ring-2 ring-brand-500'
            : hasNewData
              ? 'ring-2 ring-amber-300'
              : ''
        }`}
      >
        {/* Cuerpo clicable → detalle */}
        <button
          type="button"
          onClick={() => navigate(`/model/${model.id}`)}
          className="flex-1 cursor-pointer rounded-t-xl p-5 text-left focus:outline-none focus-visible:ring-2 focus-visible:ring-brand-300"
        >
          <div className="flex items-start justify-between gap-3">
            <div className="min-w-0">
              <h3 className="truncate text-base font-semibold text-slate-900 dark:text-slate-100">{model.name}</h3>
              <div className="mt-1 flex items-center gap-1.5 text-xs text-slate-400 dark:text-slate-500">
                <ModeIcon size={13} />
                <span className="capitalize">{model.mode}</span>
              </div>
            </div>
            <StatusBadge status={model.status} />
          </div>

          {/* Aviso: se han subido nuevos datos a inferir hoy */}
          {hasNewData && (
            <div className="mt-3">
              <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2 py-0.5 text-[11px] font-semibold text-amber-700 ring-1 ring-amber-200 dark:bg-amber-500/15 dark:text-amber-300 dark:ring-amber-500/30">
                <Sparkles size={12} />
                Nuevos datos hoy
              </span>
            </div>
          )}

          {/* Sparkline */}
          <div className="mt-4">
            <Sparkline data={model.trend} label="F1 Score" />
          </div>

          <div className="mt-3 flex items-center gap-1.5 text-xs text-slate-400 dark:text-slate-500">
            <Clock size={13} />
            <span>Actualizado: {model.lastUpdated}</span>
          </div>
        </button>

        {/* Barra de acciones */}
        <div className="flex items-center justify-between gap-1 border-t border-slate-100 px-3 py-2 dark:border-slate-800">
          {selectable ? (
            <label
              title={
                selectDisabled
                  ? 'Has alcanzado el máximo de modelos a comparar'
                  : 'Seleccionar para comparar'
              }
              className={`flex select-none items-center gap-1.5 text-xs font-medium ${
                selectDisabled
                  ? 'cursor-not-allowed text-slate-300 dark:text-slate-600'
                  : 'cursor-pointer text-slate-500 hover:text-brand-600 dark:text-slate-400 dark:hover:text-brand-400'
              }`}
            >
              <input
                type="checkbox"
                checked={selected}
                disabled={selectDisabled}
                onChange={() => onToggleSelect?.()}
                className="h-4 w-4 rounded border-slate-300 text-brand-500 focus:ring-brand-400 disabled:opacity-50 dark:border-slate-600 dark:bg-slate-800"
              />
              Comparar
            </label>
          ) : (
            <span />
          )}

          <div className="flex items-center gap-1">
          <ActionButton label="Añadir datos" onClick={() => setAddDataOpen(true)}>
            <Plus size={17} />
          </ActionButton>
          <ActionButton label="Copiar endpoint" onClick={handleCopyEndpoint}>
            <Link2 size={17} />
          </ActionButton>
          <ActionButton label="Descargar predicciones" onClick={() => setExportOpen(true)}>
            <Download size={17} />
          </ActionButton>
          </div>
        </div>
      </Card>

      <AddDataModal model={model} open={addDataOpen} onClose={() => setAddDataOpen(false)} />
      <ExportModal model={model} open={exportOpen} onClose={() => setExportOpen(false)} />
    </>
  );
}

function ActionButton({
  label,
  onClick,
  children,
}: {
  label: string;
  onClick: () => void;
  children: React.ReactNode;
}) {
  return (
    <button
      type="button"
      title={label}
      aria-label={label}
      onClick={onClick}
      className="rounded-lg p-2 text-slate-400 transition-colors hover:bg-slate-100 hover:text-brand-600 dark:text-slate-500 dark:hover:bg-slate-800 dark:hover:text-brand-400"
    >
      {children}
    </button>
  );
}
