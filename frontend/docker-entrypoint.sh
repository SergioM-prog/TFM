#!/bin/sh
# Regenerate the runtime config from environment variables before nginx starts,
# so the same image can point at any API URL without a rebuild. Cloud Run injects
# API_BASE_URL and the Firebase config; if unset, the app falls back to mock.
set -e

CONFIG_PATH=/usr/share/nginx/html/env-config.js

cat > "$CONFIG_PATH" <<EOF
window.__APP_CONFIG__ = {
  apiBaseUrl: "${API_BASE_URL:-}",
  firebaseApiKey: "${FIREBASE_API_KEY:-}",
  firebaseAuthDomain: "${FIREBASE_AUTH_DOMAIN:-}",
  firebaseProjectId: "${FIREBASE_PROJECT_ID:-}",
};
EOF

echo "Wrote $CONFIG_PATH (apiBaseUrl=${API_BASE_URL:-<empty>}, firebase=${FIREBASE_PROJECT_ID:-<empty>})"

exec "$@"
