/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_API_BASE_URL?: string;
  readonly VITE_USE_MOCK?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}

/** Runtime config injected by the container (public/env-config.js). Lets the
 *  deployed image point at the API without a rebuild. */
interface AppRuntimeConfig {
  apiBaseUrl?: string;
  firebaseApiKey?: string;
  firebaseAuthDomain?: string;
  firebaseProjectId?: string;
}

interface Window {
  __APP_CONFIG__?: AppRuntimeConfig;
}
