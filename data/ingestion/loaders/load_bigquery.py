from __future__ import annotations

import logging
import time

import pandas as pd
from google.api_core.exceptions import NotFound
from google.cloud import bigquery

logger = logging.getLogger(__name__)


def load_to_bigquery(
    df: pd.DataFrame,
    project_id: str,
    dataset_id: str,
    table_id: str,
    write_disposition: str = "WRITE_TRUNCATE",
) -> None:
    t0 = time.time()
    client = bigquery.Client(project=project_id)
    table_ref = f"{project_id}.{dataset_id}.{table_id}"

    # Conform to the Terraform-managed table schema when it exists, so the load
    # never overrides the schema (no Terraform drift) and the DataFrame is
    # coerced to it. Fall back to autodetect only when the table is absent
    # (e.g. local development without the Terraform layer applied).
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
    )
    try:
        job = client.load_table_from_dataframe(df, table_ref, job_config=job_config)
        job.result()
    except Exception as exc:
        logger.error("Failed to load to %s: %s", table_ref, exc)
        raise
    elapsed = time.time() - t0
    logger.info("Loaded %d rows → %s in %.1fs", len(df), table_ref, elapsed)
