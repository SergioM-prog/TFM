// Configuración de entorno. Lista para migrar a la nube (GCP):
// basta con definir VITE_API_BASE_URL en el entorno de build/despliegue
// y la capa de servicios apuntará a la API real en lugar de a los mocks.

// Runtime config (public/env-config.js) takes precedence over build-time env,
// so the deployed image can point at the API without a rebuild.
const runtime = typeof window !== 'undefined' ? window.__APP_CONFIG__ : undefined;

export const config = {
  /** URL base de la API. Vacío => la capa de servicios usa datos mock y la
   *  subida de CSV se simula. */
  apiBaseUrl: runtime?.apiBaseUrl || import.meta.env.VITE_API_BASE_URL || '',
  /** Si true, fuerza el uso de datos simulados aunque haya apiBaseUrl. */
  useMockData: (import.meta.env.VITE_USE_MOCK ?? 'true') === 'true',
};

/** Latencia simulada (ms) para que los mocks se sientan asíncronos. */
export const MOCK_LATENCY_MS = 600;

/** Duración simulada del despliegue de un modelo nuevo (ms). */
export const MOCK_DEPLOY_MS = 2000;
