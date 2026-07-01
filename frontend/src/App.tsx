import { Navigate, Route, Routes } from 'react-router-dom';
import { Layout } from './components/layout/Layout';
import { ProtectedRoute } from './components/layout/ProtectedRoute';
import { LoginPage } from './pages/LoginPage';
import { DashboardPage } from './pages/DashboardPage';
import { AddModelPage } from './pages/AddModelPage';
import { ModelDetailPage } from './pages/ModelDetailPage';
import { InferencesPage } from './pages/InferencesPage';
import { InferenceDetailPage } from './pages/InferenceDetailPage';
import { AlertsPage } from './pages/AlertsPage';
import { SettingsPage } from './pages/SettingsPage';

export default function App() {
  return (
    <Routes>
      {/* Ruta pública */}
      <Route path="/login" element={<LoginPage />} />

      {/* Rutas protegidas: requieren sesión */}
      <Route element={<ProtectedRoute />}>
        <Route element={<Layout />}>
          <Route index element={<DashboardPage />} />
          <Route path="add-model" element={<AddModelPage />} />
          <Route path="model/:id" element={<ModelDetailPage />} />
          <Route path="inferencias" element={<InferencesPage />} />
          <Route path="inferencias/:batchId" element={<InferenceDetailPage />} />
          <Route path="alertas" element={<AlertsPage />} />
          <Route path="ajustes" element={<SettingsPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Route>
    </Routes>
  );
}
