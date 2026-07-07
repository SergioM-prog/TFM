// Proyecto ML activo (impagos, telco, paysim) compartido por Resumen,
// Experimentos, Monitorización y Alertas. La lista viene de GET /projects;
// si no hay API se usa un catálogo estático equivalente.
import { createContext, useContext, useEffect, useMemo, useState } from 'react';
import type { ReactNode } from 'react';
import { getProjects, type Project } from '../services/projectsService';

const FALLBACK_PROJECTS: Project[] = [
  {
    id: 'impago_credito', label: 'Impagos · Riesgo de Crédito',
    model_display_name: 'impago-credito-lgbm', bq_table: 'credit_data.loans',
    target_col: 'es_default', drift_share_threshold: 0.3, min_auc_threshold: 0.65,
  },
  {
    id: 'telco_churn', label: 'Telco · Churn',
    model_display_name: 'telco-churn-lgbm', bq_table: 'telco_ml.df_modelado_telco',
    target_col: 'churn', drift_share_threshold: 0.25, min_auc_threshold: 0.7,
  },
  {
    id: 'paysim_fraud', label: 'PaySim · Fraude',
    model_display_name: 'paysim-fraud-lgbm', bq_table: 'paysim_ml.df_modelado_paysim',
    target_col: 'isFraud', drift_share_threshold: 0.2, min_auc_threshold: 0.9,
  },
];

const STORAGE_KEY = 'mlops.selectedProject';

interface ProjectContextValue {
  projects: Project[];
  selectedId: string;
  setSelectedId: (id: string) => void;
  selected: Project;
}

const ProjectContext = createContext<ProjectContextValue | undefined>(undefined);

export function ProjectProvider({ children }: { children: ReactNode }) {
  const [projects, setProjects] = useState<Project[]>(FALLBACK_PROJECTS);
  const [selectedId, setSelectedIdState] = useState<string>(
    () => localStorage.getItem(STORAGE_KEY) ?? FALLBACK_PROJECTS[0].id,
  );

  useEffect(() => {
    let active = true;
    getProjects().then((list) => {
      if (active && list?.length) setProjects(list);
    });
    return () => { active = false; };
  }, []);

  const setSelectedId = (id: string) => {
    localStorage.setItem(STORAGE_KEY, id);
    setSelectedIdState(id);
  };

  const value = useMemo(() => ({
    projects,
    selectedId,
    setSelectedId,
    selected: projects.find((p) => p.id === selectedId) ?? projects[0],
  }), [projects, selectedId]);

  return <ProjectContext.Provider value={value}>{children}</ProjectContext.Provider>;
}

export function useProject(): ProjectContextValue {
  const ctx = useContext(ProjectContext);
  if (!ctx) throw new Error('useProject debe usarse dentro de <ProjectProvider>');
  return ctx;
}
