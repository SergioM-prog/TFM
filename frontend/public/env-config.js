// Runtime configuration, served as a static file. In the container this file is
// regenerated at startup from environment variables (see docker-entrypoint.sh),
// so the API URL can change without rebuilding the image. This default (empty
// apiBaseUrl) is what local `vite dev` uses: the dashboard stays on mock data
// and CSV uploads are simulated.
window.__APP_CONFIG__ = {
  apiBaseUrl: '',
};
