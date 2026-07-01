#!/bin/bash
# Concede al service account del frontend/BFF permiso para invocar el backend
# privado (roles/run.invoker sobre el servicio tfm-backend).
#
# Uso: bash grant_bff_invoker.sh
set -euo pipefail

REGION=europe-west1
BACKEND_SERVICE=tfm-backend
FRONTEND_SERVICE=tfm-frontend

PROJECT_ID=$(gcloud config get-value project 2>/dev/null)
PROJECT_NUM=$(gcloud projects describe "$PROJECT_ID" --format="value(projectNumber)")

# SA de ejecución del frontend (si está vacío, es el compute SA por defecto)
SA=$(gcloud run services describe "$FRONTEND_SERVICE" --region="$REGION" \
  --project="$PROJECT_ID" --format="value(spec.template.spec.serviceAccountName)" 2>/dev/null || echo "")
if [ -z "$SA" ]; then
  SA="${PROJECT_NUM}-compute@developer.gserviceaccount.com"
fi

echo "Concediendo roles/run.invoker sobre '$BACKEND_SERVICE' a: $SA"
gcloud run services add-iam-policy-binding "$BACKEND_SERVICE" \
  --region="$REGION" --project="$PROJECT_ID" \
  --member="serviceAccount:${SA}" \
  --role="roles/run.invoker"

echo "Hecho. El BFF ya puede invocar el backend privado."
