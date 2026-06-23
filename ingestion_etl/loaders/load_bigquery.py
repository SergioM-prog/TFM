from __future__ import annotations

import logging
import time

import pandas as pd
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
    job_config = bigquery.LoadJobConfig(
        write_disposition=write_disposition,
        autodetect=True,
    )
    try:
        job = client.load_table_from_dataframe(df, table_ref, job_config=job_config)
        job.result()
    except Exception as exc:
        logger.error("Failed to load to %s: %s", table_ref, exc)
        raise
    elapsed = time.time() - t0
    logger.info("Loaded %d rows → %s in %.1fs", len(df), table_ref, elapsed)
