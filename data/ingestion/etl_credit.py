from __future__ import annotations

import logging
import os
import sys
import time

from .extractors.extract_credit import extract_credit
from .transformers.transform_credit import transform_credit
from .loaders.load_bigquery import load_to_bigquery

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

PROJECT_ID = os.getenv("GCP_PROJECT_ID", "tfm-ms-497614")
DATASET_ID = os.getenv("BQ_DATASET_ID", "impago_credito_ml")
TABLE_ID   = os.getenv("BQ_TABLE_ID",   "df_modelado")
SOURCE     = os.getenv("CREDIT_SOURCE", "")   # ruta local o GCS; vacío → GCS por defecto


def main() -> None:
    from .extractors.extract_credit import CREDIT_GCS_URI
    source = SOURCE or CREDIT_GCS_URI

    t0 = time.time()
    total_rows = 0
    first_chunk = True

    for chunk in extract_credit(source):
        transformed = transform_credit(chunk)
        disposition = "WRITE_TRUNCATE" if first_chunk else "WRITE_APPEND"
        load_to_bigquery(transformed, PROJECT_ID, DATASET_ID, TABLE_ID, disposition)
        total_rows += len(transformed)
        first_chunk = False

    if total_rows == 0:
        logger.warning("No rows loaded — source file may be absent")
        sys.exit(0)

    logger.info(
        "Done. Total %d rows → %s.%s.%s in %.1fs",
        total_rows, PROJECT_ID, DATASET_ID, TABLE_ID, time.time() - t0,
    )


if __name__ == "__main__":
    main()
