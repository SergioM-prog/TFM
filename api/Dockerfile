# API image for the Cloud Run service (FastAPI).
#
# Build context is the REPO ROOT so the image can bundle the mlops package used
# by the /models/{id}/retrain endpoint. Build with the provided cloudbuild.yaml:
#
#   gcloud builds submit . --config=api/cloudbuild.yaml --substitutions=_IMAGE=<uri>
FROM python:3.11-slim

WORKDIR /app

COPY api/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY api/app ./app
COPY mlops ./mlops

# Cloud Run injects PORT (defaults to 8080); bind to it.
ENV PORT=8080
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT}"]
