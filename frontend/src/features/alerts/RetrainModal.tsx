// Panel de configuración del reentrenamiento: overrides ligeros sobre la config
// del proyecto (hiperparámetros, feature engineering, selección de datos, gate
// de calidad y promoción). Lo que se deja "por defecto" no se envía y el
// pipeline usa el valor de la config del proyecto.
import { useState } from 'react';
import { Modal } from '../../components/ui/Modal';
import type { RetrainOptions } from '../../services/projectsService';

const inputCls =
  'w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700 focus:border-brand-400 focus:outline-none focus:ring-2 focus:ring-brand-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200';
const labelCls = 'mb-1 block text-xs font-medium text-slate-500 dark:text-slate-400';

interface Props {
  open: boolean;
  projectLabel: string;
  submitting: boolean;
  onClose: () => void;
  onSubmit: (opts: RetrainOptions) => void;
}

export function RetrainModal({ open, projectLabel, submitting, onClose, onSubmit }: Props) {
  const [fe, setFe] = useState('');
  const [hp, setHp] = useState('');
  const [nEst, setNEst] = useState('');
  const [lr, setLr] = useState('');
  const [leaves, setLeaves] = useState('');
  const [mode, setMode] = useState('');
  const [rows, setRows] = useState('');
  const [pct, setPct] = useState('');
  const [minAuc, setMinAuc] = useState('');
  const [seed, setSeed] = useState('');
  const [autoPromote, setAutoPromote] = useState(false);

  function build(): RetrainOptions {
    const o: RetrainOptions = { auto_promote: autoPromote };
    if (fe) o.feature_engineering = fe as RetrainOptions['feature_engineering'];
    if (hp) o.hp_strategy = hp as RetrainOptions['hp_strategy'];
    if (hp === 'fixed') {
      if (nEst) o.n_estimators = Number(nEst);
      if (lr) o.learning_rate = Number(lr);
      if (leaves) o.num_leaves = Number(leaves);
    }
    if (mode) o.train_window_mode = mode as RetrainOptions['train_window_mode'];
    if (mode === 'window' && rows) o.train_window_rows = Number(rows);
    if ((mode === 'first_pct' || mode === 'last_pct') && pct) {
      o.train_window_fraction = Number(pct) / 100;
    }
    if (minAuc) o.min_auc_threshold = Number(minAuc);
    if (seed) o.random_state = Number(seed);
    return o;
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={`Reentrenar · ${projectLabel}`}
      description="Ajusta lo que quieras; lo que dejes por defecto usa la config del proyecto."
      footer={
        <div className="flex justify-end gap-2">
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg border border-slate-200 px-4 py-2 text-sm font-medium text-slate-600 transition-colors hover:bg-slate-50 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
          >
            Cancelar
          </button>
          <button
            type="button"
            onClick={() => onSubmit(build())}
            disabled={submitting}
            className="rounded-lg bg-gradient-to-br from-violet-500 to-fuchsia-600 px-4 py-2 text-sm font-semibold text-white transition-opacity hover:opacity-90 disabled:opacity-50"
          >
            {submitting ? 'Lanzando…' : 'Lanzar reentrenamiento'}
          </button>
        </div>
      }
    >
      <div className="space-y-4">
        {/* Feature engineering + estrategia HP */}
        <div className="grid grid-cols-2 gap-3">
          <div>
            <label className={labelCls}>Feature engineering</label>
            <select className={inputCls} value={fe} onChange={(e) => setFe(e.target.value)}>
              <option value="">Por defecto</option>
              <option value="baseline">baseline</option>
              <option value="scaled">scaled</option>
              <option value="log_scaled">log_scaled</option>
            </select>
          </div>
          <div>
            <label className={labelCls}>Estrategia de hiperparámetros</label>
            <select className={inputCls} value={hp} onChange={(e) => setHp(e.target.value)}>
              <option value="">Por defecto</option>
              <option value="fixed">fixed (valores manuales)</option>
              <option value="inherit">inherit (del champion)</option>
              <option value="search">search (Optuna)</option>
            </select>
          </div>
        </div>

        {/* Hiperparámetros LGBM (solo con estrategia fixed) */}
        {hp === 'fixed' && (
          <div className="grid grid-cols-3 gap-3 rounded-lg border border-slate-200 p-3 dark:border-slate-800">
            <div>
              <label className={labelCls}>n_estimators</label>
              <input type="number" min={1} className={inputCls} value={nEst}
                onChange={(e) => setNEst(e.target.value)} placeholder="p.ej. 600" />
            </div>
            <div>
              <label className={labelCls}>learning_rate</label>
              <input type="number" step="0.01" min={0} className={inputCls} value={lr}
                onChange={(e) => setLr(e.target.value)} placeholder="p.ej. 0.05" />
            </div>
            <div>
              <label className={labelCls}>num_leaves</label>
              <input type="number" min={2} className={inputCls} value={leaves}
                onChange={(e) => setLeaves(e.target.value)} placeholder="p.ej. 63" />
            </div>
          </div>
        )}

        {/* Selección de datos */}
        <div>
          <label className={labelCls}>Datos de entrenamiento</label>
          <select className={inputCls} value={mode} onChange={(e) => setMode(e.target.value)}>
            <option value="">Por defecto</option>
            <option value="full">Tabla completa</option>
            <option value="window">Ventana dinámica (últimas N filas)</option>
            <option value="first_pct">Primeras N% (por orden)</option>
            <option value="last_pct">Últimas N% (por orden)</option>
          </select>
          {mode === 'window' && (
            <input type="number" min={1} className={`${inputCls} mt-2`} value={rows}
              onChange={(e) => setRows(e.target.value)} placeholder="Nº de filas (p.ej. 300000)" />
          )}
          {(mode === 'first_pct' || mode === 'last_pct') && (
            <input type="number" min={1} max={100} className={`${inputCls} mt-2`} value={pct}
              onChange={(e) => setPct(e.target.value)} placeholder="Porcentaje 1-100 (p.ej. 70)" />
          )}
        </div>

        {/* Umbral de calidad + semilla */}
        <div className="grid grid-cols-2 gap-3">
          <div>
            <label className={labelCls}>Umbral mínimo de AUC (gate)</label>
            <input type="number" step="0.01" min={0} max={1} className={inputCls} value={minAuc}
              onChange={(e) => setMinAuc(e.target.value)} placeholder="por defecto" />
          </div>
          <div>
            <label className={labelCls}>Semilla (random_state)</label>
            <input type="number" className={inputCls} value={seed}
              onChange={(e) => setSeed(e.target.value)} placeholder="por defecto" />
          </div>
        </div>

        {/* Promoción */}
        <label className="flex items-center gap-2 text-sm text-slate-700 dark:text-slate-200">
          <input type="checkbox" checked={autoPromote}
            onChange={(e) => setAutoPromote(e.target.checked)}
            className="h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500 dark:border-slate-600" />
          Promover a champion automáticamente
          <span className="text-xs text-slate-400 dark:text-slate-500">(si no, queda como challenger)</span>
        </label>
      </div>
    </Modal>
  );
}
