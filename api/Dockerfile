# API image for the Cloud Run service (FastAPI).
#
# Build context is this directory (api). Serves the frontend's backend: signs
# resumable GCS upload URLs and receives Eventarc events to run the inbound ETL
# Cloud Run Job. More endpoints (models, predictions, ...) will be added here.
#
#   docker build -t <image> api
#   # or: gcloud builds submit --tag <image> api
FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

# Cloud Run injects PORT (defaults to 8080); bind to it.
ENV PORT=8080
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT}"]
