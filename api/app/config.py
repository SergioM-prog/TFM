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
    # Marker table for batches archived (soft-deleted) from the history view.
    archived_table: str = os.getenv("BQ_ARCHIVED_TABLE", "inbound_archived")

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

    # ---- Model control plane (catalog / drift / retrain / promote) ----
    # Deployment environment, used to build the Vertex pipeline root.
    env: str = os.getenv("ENV", "dev")
    # Champion model display name in the Vertex AI Model Registry.
    model_display_name: str = os.getenv("MODEL_DISPLAY_NAME", "impago-credito-lgbm")
    # BigQuery dataset holding monitoring tables (data_drift, model_performance).
    monitoring_dataset: str = os.getenv("BQ_MONITORING_DATASET", "ml_monitoring")
    # model_name value used in ml_monitoring.data_drift for the credit model.
    drift_model_name: str = os.getenv("DRIFT_MODEL_NAME", "impago_credito")
    # Table (in inbound_dataset) where the inbound job writes scored rows.
    predictions_table: str = os.getenv("BQ_PREDICTIONS_TABLE", "predictions")

    # Firebase project id (audience for ID-token verification).
    firebase_project_id: str = os.getenv("FIREBASE_PROJECT_ID", "")

    # ---- User management & authorization (admin panel) ----
    # BigQuery dataset/tables holding app users and their per-model permissions.
    app_dataset: str = os.getenv("BQ_APP_DATASET", "app_data")
    app_users_table: str = os.getenv("BQ_APP_USERS_TABLE", "app_users")
    user_permissions_table: str = os.getenv(
        "BQ_USER_PERMISSIONS_TABLE", "user_model_permissions"
    )
    # Runtime registry of user-created projects (id, label, config_json).
    projects_table: str = os.getenv("BQ_PROJECTS_TABLE", "projects")
    # Dataset holding the model-ready tables of user-created projects (one table
    # per project). Pre-created by Terraform; the API loads uploaded CSVs here.
    custom_dataset: str = os.getenv("BQ_CUSTOM_DATASET", "custom_data")
    # Firebase Web API key, used to trigger the native password-reset email that
    # invites a new user to set their password (Identity Toolkit sendOobCode).
    firebase_api_key: str = os.getenv("FIREBASE_API_KEY", "")
    # Email seeded as the first administrator on deploy (dev bootstrap).
    admin_bootstrap_email: str = os.getenv("ADMIN_BOOTSTRAP_EMAIL", "")

    # Dedicated SA the training pipeline runs as (empty => Vertex/compute default).
    training_service_account: str = os.getenv("TRAINING_SERVICE_ACCOUNT", "")

    def pipeline_root(self) -> str:
        """gs:// root where the training pipeline stores artifacts/templates."""
        return f"gs://{self.project_id}-model-artifacts-bucket-{self.env}/vertex_pipelines"


settings = Settings()
