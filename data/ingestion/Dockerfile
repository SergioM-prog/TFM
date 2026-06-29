# ETL image for Cloud Run Jobs.
#
# Build context is this directory (data/ingestion). A single image bundles every
# ETL module; the dataset to run is chosen at runtime via the run_etl entrypoint
# (`--dataset {credit,telco,paysim}` or the ETL_DATASET env var). Terraform
# creates one Cloud Run Job per dataset, all reusing this image.
#
#   docker build -t <image> data/ingestion
#   # or: gcloud builds submit --tag <image> data/ingestion

FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# Copy the package contents under the "ingestion" package so the relative
# imports (from .extractors / .transformers / .loaders) resolve correctly.
COPY . ./ingestion

ENTRYPOINT ["python", "-m", "ingestion.run_etl"]
