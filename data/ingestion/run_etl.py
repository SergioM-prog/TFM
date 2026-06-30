"""Single parameterized entrypoint for the ETL Cloud Run image.

One image bundles every ETL module; the ``--dataset`` argument (or the
``ETL_DATASET`` environment variable) selects which one runs. Terraform
instantiates one Cloud Run Job per dataset, all sharing this same image and
differing only in the argument and the allocated resources/timeout.

Football is intentionally not registered here: no model is trained on it, so it
is excluded from the cloud pipeline.
"""
from __future__ import annotations

import argparse
import logging
import os
import sys

from .etl_credit import main as credit_main
from .etl_inbound import main as inbound_main
from .etl_paysim import main as paysim_main
from .etl_telco import main as telco_main

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

ETLS = {
    "credit": credit_main,
    "telco": telco_main,
    "paysim": paysim_main,
    # Frontend uploads for batch inference; parameterized via INBOUND_* env vars
    # (model + source URI) rather than a fixed dataset/table.
    "inbound": inbound_main,
}


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a single dataset ETL.")
    parser.add_argument(
        "--dataset",
        choices=sorted(ETLS),
        default=os.getenv("ETL_DATASET"),
        help="Which dataset ETL to run (or set ETL_DATASET).",
    )
    args = parser.parse_args()

    if args.dataset not in ETLS:
        parser.error(
            f"--dataset is required and must be one of {sorted(ETLS)} "
            f"(got {args.dataset!r})."
        )

    logger.info("Running ETL for dataset: %s", args.dataset)
    try:
        ETLS[args.dataset]()
    except Exception:
        logger.exception("ETL for dataset %s failed", args.dataset)
        sys.exit(1)


if __name__ == "__main__":
    main()
