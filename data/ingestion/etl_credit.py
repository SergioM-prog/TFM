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
DATASET_ID = os.getenv("BQ_DATASET_ID", "credit_data")
TABLE_ID = os.getenv("BQ_TABLE_ID", "loans")


def main() -> None:
    t0 = time.time()

    df = extract_credit()
    if df is None or df.empty:
        logger.warning("No credit data — source file may be absent")
        sys.exit(0)

    transformed = transform_credit(df)
    load_to_bigquery(transformed, PROJECT_ID, DATASET_ID, TABLE_ID, "WRITE_TRUNCATE")

    logger.info(
        "Done. %d rows → %s.%s.%s in %.1fs",
        len(transformed), PROJECT_ID, DATASET_ID, TABLE_ID, time.time() - t0,
    )


if __name__ == "__main__":
    main()
