import { Navigate, Route, Routes } from 'react-router-dom';
import { Layout } from './components/layout/Layout';
import { ProtectedRoute } from './components/layout/ProtectedRoute';
import { Database } from 'lucide-react';
import { ProjectProvider } from './context/ProjectContext';
import { LoginPage } from './pages/LoginPage';
import { OverviewPage } from './pages/OverviewPage';
import { DashboardPage } from './pages/DashboardPage';
import { PlaceholderPage } from './pages/PlaceholderPage';
import { AddModelPage } from './pages/AddModelPage';
import { ModelDetailPage } from './pages/ModelDetailPage';
import { InferencesPage } from './pages/InferencesPage';
import { InferenceDetailPage } from './pages/InferenceDetailPage';
import { AlertsPage } from './pages/AlertsPage';
import { AlertCenterPage } from './pages/AlertCenterPage';
import { ExperimentsPage } from './pages/ExperimentsPage';
import { MonitoringPage } from './pages/MonitoringPage';
import { SettingsPage } from './pages/SettingsPage';
import { AdminPage } from './pages/AdminPage';

export default function App() {
  return (
    <Routes>
      {/* Ruta pública */}
      <Route path="/login" element={<LoginPage />} />

      {/* Rutas protegidas: requieren sesión */}
      <Route element={<ProtectedRoute />}>
        <Route element={<ProjectProvider><Layout /></ProjectProvider>}>
          <Route index element={<OverviewPage />} />
          <Route path="modelos" element={<DashboardPage />} />
          <Route
            path="datasets"
            element={
              <PlaceholderPage
                title="Datasets"
                subtitle="Fuentes de datos model-ready en BigQuery"
                icon={Database}
                planned={[
                  'Tablas de BigQuery por tema (credit_data, telco_data, paysim_data)',
                  'Nº de filas, columnas y última carga del ETL',
                  'Esquema y calidad de datos (nulos, tipos)',
                ]}
              />
            }
          />
          <Route path="experimentos" element={<ExperimentsPage />} />
          <Route path="monitorizacion" element={<MonitoringPage />} />
          <Route path="add-model" element={<AddModelPage />} />
          <Route path="model/:id" element={<ModelDetailPage />} />
          <Route path="inferencias" element={<InferencesPage />} />
          <Route path="inferencias/:batchId" element={<InferenceDetailPage />} />
          <Route path="alertas" element={<AlertsPage />} />
          <Route path="centro-alertas" element={<AlertCenterPage />} />
          {/* Panel de administración: la propia página exige rol admin. */}
          <Route path="administracion" element={<AdminPage />} />
          <Route path="ajustes" element={<SettingsPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Route>
    </Routes>
  );
}
