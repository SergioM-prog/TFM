#!/bin/sh
# Host launcher (macOS / Linux). The only host requirement is Docker: the whole
# deployment runs inside a container that bundles gcloud, terraform and python.
# Windows users run deploy.ps1 instead.
#
# Optional auth config (passed through to the container):
#   FIREBASE_WEB_API_KEY, GOOGLE_SIGNIN_CLIENT_ID, GOOGLE_SIGNIN_CLIENT_SECRET
set -e

IMAGE="tfm-iadata-deployer:latest"
GCLOUD_VOLUME="tfm-iadata-gcloud"
HERE="$(cd "$(dirname "$0")" && pwd)"

open_docker() {
  case "$(uname -s)" in
    Darwin) open -a Docker >/dev/null 2>&1 || true ;;
    *)      echo "Please start Docker manually and re-run." ;;
  esac
}

# 1) Ensure the Docker daemon is running; try to start it if not.
if ! docker info >/dev/null 2>&1; then
  echo "Docker is not running. Attempting to start it..."
  open_docker
  printf "Waiting for Docker to start"
  n=0
  until docker info >/dev/null 2>&1; do
    n=$((n + 1))
    if [ "$n" -gt 90 ]; then
      echo ""
      echo "Docker did not start in time. Start Docker Desktop and re-run."
      exit 1
    fi
    printf "."
    sleep 2
  done
  echo " ready."
fi

# 2) Build the deployer image on first run (cached afterwards).
if ! docker image inspect "$IMAGE" >/dev/null 2>&1; then
  echo ">>> Building the deployer image (first run only)..."
  docker build -t "$IMAGE" "$HERE/deploy"
fi

# 3) Run the deployment inside the container. -it for the interactive prompts and
#    the browser code-flow login; the named volume persists gcloud credentials.
docker run -it --rm \
  -v "$HERE":/workspace \
  -v "$GCLOUD_VOLUME":/root/.config/gcloud \
  -w /workspace \
  -e FIREBASE_WEB_API_KEY="${FIREBASE_WEB_API_KEY:-}" \
  -e GOOGLE_SIGNIN_CLIENT_ID="${GOOGLE_SIGNIN_CLIENT_ID:-}" \
  -e GOOGLE_SIGNIN_CLIENT_SECRET="${GOOGLE_SIGNIN_CLIENT_SECRET:-}" \
  "$IMAGE" bash deploy/run.sh
