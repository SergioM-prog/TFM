#!/bin/sh
# Host launcher (macOS / Linux). The only host requirement is Docker: the whole
# deployment runs inside a container that bundles gcloud, terraform and python.
# Windows users run deploy.ps1 instead.
#
# Optional Google sign-in config (passed through to the container):
#   GOOGLE_SIGNIN_CLIENT_ID, GOOGLE_SIGNIN_CLIENT_SECRET
# Optional first-admin bootstrap (dev): ADMIN_BOOTSTRAP_EMAIL
set -e

IMAGE="tfm-iadata-deployer:latest"
GCLOUD_VOLUME="tfm-iadata-gcloud"
HERE="$(cd "$(dirname "$0")" && pwd)"

# Git Bash / MSYS on Windows rewrites any argument that looks like a POSIX path
# (e.g. -w /workspace -> C:/Program Files/Git/workspace), which breaks the docker
# run. Disable that conversion and express the repo path in Windows form so
# Docker Desktop mounts it correctly. On macOS/Linux this branch is skipped.
case "$(uname -s)" in
  MINGW* | MSYS* | CYGWIN*)
    export MSYS_NO_PATHCONV=1
    export MSYS2_ARG_CONV_EXCL="*"
    HERE="$(cd "$(dirname "$0")" && pwd -W)"
    ;;
esac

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
  -e GOOGLE_SIGNIN_CLIENT_ID="${GOOGLE_SIGNIN_CLIENT_ID:-}" \
  -e GOOGLE_SIGNIN_CLIENT_SECRET="${GOOGLE_SIGNIN_CLIENT_SECRET:-}" \
  -e ADMIN_BOOTSTRAP_EMAIL="${ADMIN_BOOTSTRAP_EMAIL:-}" \
  "$IMAGE" bash deploy/run.sh
