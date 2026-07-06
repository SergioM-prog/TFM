"""Run the inbound ETL Cloud Run Job with per-execution overrides.

Eventarc cannot target a Cloud Run Job directly, so the API receives the
storage event and triggers the job here, passing the model id and the uploaded
object's URI as environment overrides. The job (the existing ETL image, mode
``--dataset inbound``) transforms the CSV and loads it into BigQuery.
"""
from __future__ import annotations

import logging

from google.cloud import run_v2

from ..config import settings

logger = logging.getLogger(__name__)

_client: run_v2.JobsClient | None = None


def _jobs_client() -> run_v2.JobsClient:
    global _client
    if _client is None:
        _client = run_v2.JobsClient()
    return _client


def run_inbound_job(model_id: str, source_uri: str, batch_id: str) -> str:
    """Execute the inbound ETL job; return the long-running operation name."""
    client = _jobs_client()
    job_path = client.job_path(settings.project_id, settings.region, settings.inbound_job_name)

    overrides = run_v2.RunJobRequest.Overrides(
        container_overrides=[
            run_v2.RunJobRequest.Overrides.ContainerOverride(
                env=[
                    run_v2.EnvVar(name="INBOUND_MODEL_ID", value=model_id),
                    run_v2.EnvVar(name="INBOUND_SOURCE_URI", value=source_uri),
                    run_v2.EnvVar(name="INBOUND_BATCH_ID", value=batch_id),
                ]
            )
        ]
    )

    operation = client.run_job(
        request=run_v2.RunJobRequest(name=job_path, overrides=overrides)
    )
    op_name = operation.operation.name
    logger.info(
        "Started inbound job %s (model=%s, batch=%s) op=%s",
        settings.inbound_job_name, model_id, batch_id, op_name,
    )
    return op_name
