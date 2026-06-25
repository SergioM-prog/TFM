from __future__ import annotations

import logging
import os
import sys
import time

from .extractors.extract_football import extract_football
from .transformers.transform_football import transform_football
from .loaders.load_bigquery import load_to_bigquery

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

PROJECT_ID = os.getenv("GCP_PROJECT_ID", "tfm-ms-497614")
DATASET_ID = os.getenv("BQ_DATASET_ID", "football_data")
TABLE_ID = os.getenv("BQ_TABLE_ID", "matches")


def main() -> None:
    t0 = time.time()

    df = extract_football()
    if df is None:
        logger.warning("No football data — season CSVs may be absent")
        sys.exit(0)

    transformed = transform_football(df)
    load_to_bigquery(transformed, PROJECT_ID, DATASET_ID, TABLE_ID, "WRITE_TRUNCATE")

    logger.info(
        "Done. %d rows → %s.%s.%s in %.1fs",
        len(transformed), PROJECT_ID, DATASET_ID, TABLE_ID, time.time() - t0,
    )


if __name__ == "__main__":
    main()
