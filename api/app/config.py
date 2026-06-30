"""Runtime configuration, read from environment variables.

Terraform supplies these to the Cloud Run service (Block 4). Sensible defaults
keep local development possible without a full environment.
"""
from __future__ import annotations

import os


def _csv_list(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


class Settings:
    # GCP context.
    project_id: str = os.getenv("GCP_PROJECT_ID", "")
    region: str = os.getenv("GCP_REGION", "")

    # GCS raw-data bucket and the sub-folder where frontend uploads land.
    raw_bucket: str = os.getenv("RAW_BUCKET", "")
    inbound_prefix: str = os.getenv("INBOUND_PREFIX", "inbound")

    # Cloud Run Job executed for each upload (etl-inbound-<env>).
    inbound_job_name: str = os.getenv("INBOUND_JOB_NAME", "")

    # BigQuery dataset/table the inbound ETL loads into, read back by the
    # inference-history endpoints.
    inbound_dataset: str = os.getenv("BQ_INBOUND_DATASET", "inbound_data")
    inbound_table: str = os.getenv("BQ_INBOUND_TABLE", "inbound")

    # Models the frontend may upload data for.
    allowed_models: list[str] = _csv_list(os.getenv("ALLOWED_MODELS", "credit,telco,paysim"))

    # CORS: which frontend origins may call the API. "*" for permissive dev.
    allowed_origins: list[str] = _csv_list(os.getenv("ALLOWED_ORIGINS", "*"))

    # Signed URL lifetime and upload size cap.
    signed_url_ttl_minutes: int = int(os.getenv("SIGNED_URL_TTL_MINUTES", "30"))
    max_upload_mb: int = int(os.getenv("MAX_UPLOAD_MB", "2048"))

    # Service account used to sign URLs (keyless signBlob on Cloud Run). When
    # empty the runtime SA is auto-detected; set it explicitly if detection
    # returns "default".
    signer_service_account: str = os.getenv("SIGNER_SERVICE_ACCOUNT", "")


settings = Settings()
