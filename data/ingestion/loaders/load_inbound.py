from __future__ import annotations

import logging
import time
from typing import Any

from google.api_core.exceptions import NotFound
from google.cloud import bigquery

logger = logging.getLogger(__name__)


def load_inbound_records(
    records: list[dict[str, Any]],
    project_id: str,
    dataset_id: str,
    table_id: str,
    write_disposition: str = "WRITE_APPEND",
) -> None:
    """Append inbound rows to the generic inbound table.

    Each record matches the inbound schema (batch_id, model_id, source_file,
    uploaded_at, row_number, features). The model-ready payload lives in the
    ``features`` JSON column, so a single table serves every model. Loads via
    newline-delimited JSON (the native path for JSON-typed columns) and
    appends, so successive uploads accumulate instead of overwriting.
    """
    if not records:
        logger.warning("No inbound records to load — nothing to do")
        return

    client = bigquery.Client(project=project_id)
    table_ref = f"{project_id}.{dataset_id}.{table_id}"

    # Conform to the Terraform-managed schema when the table exists (no drift);
    # fall back to autodetect only when it is absent (local dev without infra).
    try:
        schema = client.get_table(table_ref).schema
        autodetect = False
    except NotFound:
        logger.info("Table %s not found; using schema autodetect", table_ref)
        schema = None
        autodetect = True

    job_config = bigquery.LoadJobConfig(
        write_disposition=write_disposition,
        schema=schema,
        autodetect=autodetect,
        source_format=bigquery.SourceFormat.NEWLINE_DELIMITED_JSON,
    )

    t0 = time.time()
    try:
        job = client.load_table_from_json(records, table_ref, job_config=job_config)
        job.result()
    except Exception as exc:
        logger.error("Failed to load inbound rows to %s: %s", table_ref, exc)
        raise
    logger.info("Loaded %d inbound rows → %s in %.1fs", len(records), table_ref, time.time() - t0)
