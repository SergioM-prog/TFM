#!/bin/bash
# Despliega el frontend + BFF a Cloud Run.
# El BFF sirve el SPA y proxea /api al backend privado inyectando un identity token.
#
# Uso: bash deploy_frontend.sh [dev|prod]
set -euo pipefail

ENV="${1:-dev}"
REGION=europe-west1
SERVICE_NAME=tfm-frontend
BACKEND_SERVICE=tfm-backend
REPO=tfm-iadata-frontend

PROJECT_ID=$(gcloud config get-value project 2>/dev/null)
if [ -z "$PROJECT_ID" ] || [ "$PROJECT_ID" = "(unset)" ]; then
  echo "ERROR: no hay proyecto gcloud activo. Ejecuta: gcloud config set project <id>"
  exit 1
fi

# URL del backend privado (audiencia del identity token + destino del proxy)
BACKEND_URL=$(gcloud run services describe "$BACKEND_SERVICE" \
  --region="$REGION" --project="$PROJECT_ID" --format="value(status.url)" 2>/dev/null || echo "")
if [ -z "$BACKEND_URL" ]; then
  echo "ERROR: no se encontró el servicio backend '$BACKEND_SERVICE'. Despliega primero el backend."
  exit 1
fi

echo ""
echo "==========================================="
echo "  Deploy Frontend + BFF → Cloud Run"
echo "  Project : $PROJECT_ID"
echo "  Region  : $REGION"
echo "  Service : $SERVICE_NAME"
echo "  Backend : $BACKEND_URL  (privado)"
echo "  Env     : $ENV"
echo "==========================================="
echo ""
read -p "¿Continuar? (yes/no): " CONFIRM
[ "$CONFIRM" = "yes" ] || { echo "Cancelado."; exit 1; }

# Repo de Artifact Registry (idempotente)
if ! gcloud artifacts repositories describe "$REPO" --location="$REGION" --project="$PROJECT_ID" >/dev/null 2>&1; then
  echo ">>> Creando repo de Artifact Registry '$REPO'..."
  gcloud artifacts repositories create "$REPO" \
    --repository-format=docker --location="$REGION" --project="$PROJECT_ID"
fi

echo ""
echo ">>> Lanzando Cloud Build..."
gcloud builds submit . \
  --config=bff/cloudbuild.yaml \
  --project="$PROJECT_ID" \
  --substitutions="_BACKEND_URL=${BACKEND_URL}"

URL=$(gcloud run services describe "$SERVICE_NAME" \
  --region="$REGION" --project="$PROJECT_ID" --format="value(status.url)" 2>/dev/null || echo "")

echo ""
echo "Frontend desplegado en: $URL"
echo ""
echo ">>> IMPORTANTE: concede al SA del frontend permiso para invocar el backend privado:"
echo "    bash grant_bff_invoker.sh"
