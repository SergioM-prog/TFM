"""Generic CSV extractor for user-created projects (passthrough).

Built-in datasets have bespoke extractors (extract_credit/telco/paysim). A project
created from the panel has no bespoke code, so its inbound uploads are read here:
the whole file at once (uploads are small), letting pandas infer the delimiter and
column types. No dataset-specific logic.
"""
from __future__ import annotations

import logging
import os

import pandas as pd

logger = logging.getLogger(__name__)


def extract_generic(source: str, for_inference: bool = True) -> "pd.DataFrame | None":
    is_gcs = source.startswith("gs://")
    if is_gcs:
        import gcsfs

        if not gcsfs.GCSFileSystem().exists(source.removeprefix("gs://")):
            logger.warning("File not found: %s — skipping", source)
            return None
    elif not os.path.exists(source):
        logger.warning("File not found: %s — skipping", source)
        return None

    df = pd.read_csv(source, sep=None, engine="python")  # sep=None → sniff delimiter
    logger.info("Extracted %d rows (generic) from %s", len(df), source)
    return df
