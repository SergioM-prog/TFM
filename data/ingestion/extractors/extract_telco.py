from __future__ import annotations

import logging
import os

import gcsfs
import pandas as pd

logger = logging.getLogger(__name__)

_BUCKET = os.getenv("GCS_BUCKET", "tfm-ms-497614-raw-data-bucket-dev")
_PREFIX = os.getenv("GCS_TELCO_PREFIX", "telco_data")
TELCO_GCS_URI = f"gs://{_BUCKET}/{_PREFIX}/WA_Fn-UseC_-Telco-Customer-Churn.csv"


def extract_telco(
    gcs_uri: str = TELCO_GCS_URI, for_inference: bool = False
) -> pd.DataFrame | None:
    # for_inference is accepted for a uniform call signature across extractors;
    # telco reads every column as text, so a missing Churn target needs no
    # special handling here (the transformer drops it from the output).
    fs = gcsfs.GCSFileSystem()
    gcs_path = gcs_uri.removeprefix("gs://")
    if not fs.exists(gcs_path):
        logger.warning("Telco file not found in GCS: %s — skipping", gcs_uri)
        return None
    df = pd.read_csv(gcs_uri, dtype=str, keep_default_na=False)
    logger.info("Extracted %d telco rows", len(df))
    return df
