// Runtime configuration, served as a static file. In the container this file is
// regenerated at startup from environment variables (see docker-entrypoint.sh),
// so the API URL and Firebase config can change without rebuilding the image.
// These defaults (empty) are what local `vite dev` uses: the dashboard stays on
// mock data, CSV uploads are simulated, and Firebase auth is bypassed.
window.__APP_CONFIG__ = {
  apiBaseUrl: '',
  firebaseApiKey: '',
  firebaseAuthDomain: '',
  firebaseProjectId: '',
};
