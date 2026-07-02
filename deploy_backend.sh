#!/bin/bash
# Despliega el backend FastAPI a Cloud Run usando Cloud Build.
# El backend carga el champion model del Vertex AI Model Registry al arrancar.
#
# Uso: bash deploy_backend.sh [dev|prod]
set -euo pipefail

ENV="${1:-dev}"
PROJECT_ID=$(gcloud config get-value project 2>/dev/null)
REGION=europe-west1
SERVICE_NAME=tfm-backend

if [ -z "$PROJECT_ID" ] || [ "$PROJECT_ID" = "(unset)" ]; then
  echo "ERROR: no hay proyecto gcloud activo. Ejecuta: gcloud config set project <id>"
  exit 1
fi

echo ""
echo "==========================================="
echo "  Deploy Backend → Cloud Run"
echo "  Project : $PROJECT_ID"
echo "  Region  : $REGION"
echo "  Service : $SERVICE_NAME"
echo "  Env     : $ENV"
echo "==========================================="
echo ""

# Confirmar
read -p "¿Continuar? (yes/no): " CONFIRM
[ "$CONFIRM" = "yes" ] || { echo "Cancelado."; exit 1; }

echo ""
echo ">>> Lanzando Cloud Build desde la raíz del proyecto..."
gcloud builds submit . \
  --config=backend/cloudbuild.yaml \
  --project="$PROJECT_ID" \
  --substitutions="_ENV=${ENV}"

echo ""
echo ">>> Obteniendo URL del servicio..."
URL=$(gcloud run services describe "$SERVICE_NAME" \
  --region="$REGION" \
  --project="$PROJECT_ID" \
  --format="value(status.url)" 2>/dev/null || echo "")

if [ -n "$URL" ]; then
  echo ""
  echo "Backend desplegado en: $URL"
  echo ""
  echo "Para conectar el frontend, actualiza frontend/.env:"
  echo "  VITE_API_BASE_URL=${URL}/api"
  echo "  VITE_USE_MOCK=false"
fi
