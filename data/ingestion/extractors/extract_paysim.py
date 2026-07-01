from __future__ import annotations

import logging
import os

import gcsfs
import pandas as pd

logger = logging.getLogger(__name__)

_BUCKET = os.getenv("GCS_BUCKET", "tfm-ms-497614-raw-data-bucket-dev")
_PREFIX = os.getenv("GCS_PAYSIM_PREFIX", "paysim_data")
_FILE = os.getenv("GCS_PAYSIM_FILE", "PS_20174392719_1491204439457_log.csv")
PAYSIM_GCS_URI = f"gs://{_BUCKET}/{_PREFIX}/{_FILE}"

# Read the raw PaySim log directly and keep only the model-ready columns.
# Dropping nameOrig, nameDest and isFlaggedFraud at read time replicates the
# training cleaning (high-cardinality identifiers / operational leakage) and
# avoids loading the two heaviest string columns into memory.
USECOLS = [
    "step", "type", "amount", "oldbalanceOrg", "newbalanceOrig",
    "oldbalanceDest", "newbalanceDest", "isFraud",
]


def extract_paysim(
    gcs_uri: str = PAYSIM_GCS_URI, for_inference: bool = False
) -> pd.DataFrame | None:
    fs = gcsfs.GCSFileSystem()
    gcs_path = gcs_uri.removeprefix("gs://")
    if not fs.exists(gcs_path):
        logger.warning("PaySim file not found in GCS: %s — skipping", gcs_uri)
        return None
    # Frontend uploads for inference arrive without the isFraud target column.
    usecols = [c for c in USECOLS if c != "isFraud"] if for_inference else USECOLS
    df = pd.read_csv(gcs_uri, usecols=usecols, dtype=str, keep_default_na=False)
    logger.info("Extracted %d paysim rows", len(df))
    return df
