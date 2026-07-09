"""ETL for frontend uploads (batch inference).

Triggered (via the API + Eventarc) once a user uploads a CSV to
``gs://<raw-bucket>/inbound/<model_id>/<file>.csv``. It reuses the exact same
extractors/transformers as ingestion — so a change to a transformation applies
to both paths — but runs them in inference mode: the upload is the training
dataset's hold-out split, identical to the source CSV minus the target column.

The model-ready rows (target excluded) are reshaped into the generic
``inbound_data.inbound`` table: ingestion metadata + the row payload as JSON.

Driven by environment variables, set per execution by the API when it runs the
Cloud Run Job:

  INBOUND_MODEL_ID    one of {credit, telco, paysim}
  INBOUND_SOURCE_URI  gs:// URI of the uploaded CSV
  INBOUND_BATCH_ID    optional; identifies the upload (defaults to a new uuid)
"""
from __future__ import annotations

import logging
import math
import os
import sys
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Callable

import numpy as np
import pandas as pd

from .extractors.extract_credit import extract_credit
from .extractors.extract_generic import extract_generic
from .extractors.extract_paysim import extract_paysim
from .extractors.extract_telco import extract_telco
from .transformers.transform_credit import transform_credit
from .transformers.transform_generic import transform_generic
from .transformers.transform_paysim import transform_paysim
from .transformers.transform_telco import transform_telco
from .loaders.load_inbound import load_inbound_records

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

PROJECT_ID = os.getenv("GCP_PROJECT_ID", "tfm-ms-497614")
DATASET_ID = os.getenv("BQ_DATASET_ID", "inbound_data")
TABLE_ID = os.getenv("BQ_TABLE_ID", "inbound")
PREDICTIONS_TABLE = os.getenv("BQ_PREDICTIONS_TABLE", "predictions")

# model_id -> (extractor, transformer). Both run in inference mode (no target).
# Any id outside the 3 built-ins is a user-created project (slug) → generic passthrough.
Extractor = Callable[..., "pd.DataFrame | None"]
Transformer = Callable[..., pd.DataFrame]
_MODELS: dict[str, tuple[Extractor, Transformer]] = {
    "credit": (extract_credit, transform_credit),
    "telco": (extract_telco, transform_telco),
    "paysim": (extract_paysim, transform_paysim),
}


def _pair_for(model_id: str) -> tuple[Extractor, Transformer]:
    return _MODELS.get(model_id, (extract_generic, transform_generic))


def _to_jsonable(value: Any) -> Any:
    """Coerce a pandas/numpy scalar to a JSON-serialisable Python value."""
    if value is None:
        return None
    # pandas NA / NaN / NaT (scalar-safe).
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, np.floating):
        f = float(value)
        return None if math.isnan(f) else f
    if isinstance(value, np.bool_):
        return bool(value)
    return value


def _build_records(
    df: pd.DataFrame, *, batch_id: str, model_id: str, source_uri: str, uploaded_at: str
) -> list[dict[str, Any]]:
    """Reshape model-ready rows into the generic inbound schema."""
    records: list[dict[str, Any]] = []
    for i, row in enumerate(df.to_dict(orient="records")):
        features = {k: _to_jsonable(v) for k, v in row.items()}
        records.append({
            "batch_id": batch_id,
            "model_id": model_id,
            "source_file": source_uri,
            "uploaded_at": uploaded_at,
            "row_number": i,
            "features": features,
        })
    return records


def main() -> None:
    t0 = time.time()

    model_id = os.getenv("INBOUND_MODEL_ID")
    source_uri = os.getenv("INBOUND_SOURCE_URI")
    batch_id = os.getenv("INBOUND_BATCH_ID") or uuid.uuid4().hex

    if not model_id:
        logger.error("INBOUND_MODEL_ID is required")
        sys.exit(1)
    if not source_uri:
        logger.error("INBOUND_SOURCE_URI is required (gs:// URI of the uploaded CSV)")
        sys.exit(1)

    logger.info("Inbound ETL: model=%s batch=%s source=%s", model_id, batch_id, source_uri)
    extract, transform = _pair_for(model_id)

    df = extract(source_uri, for_inference=True)
    if df is None or df.empty:
        logger.warning("No rows extracted from %s — nothing to load", source_uri)
        sys.exit(0)

    transformed = transform(df, for_inference=True)
    uploaded_at = datetime.now(timezone.utc).isoformat()
    records = _build_records(
        transformed,
        batch_id=batch_id,
        model_id=model_id,
        source_uri=source_uri,
        uploaded_at=uploaded_at,
    )
    load_inbound_records(records, PROJECT_ID, DATASET_ID, TABLE_ID)

    # Score the batch and store predictions (credit, telco, paysim — each against
    # its own champion). Inference failure must not lose the inbound rows already
    # loaded above, so it is isolated in its own try/except.
    try:
        from .inference import score_dataframe
        from .loaders.load_predictions import load_prediction_records

        pred_records = score_dataframe(transformed, batch_id=batch_id, model_id=model_id)
        if pred_records:
            load_prediction_records(pred_records, PROJECT_ID, DATASET_ID, PREDICTIONS_TABLE)
            logger.info(
                "Scored %d rows → %s.%s.%s", len(pred_records), PROJECT_ID, DATASET_ID, PREDICTIONS_TABLE
            )
    except Exception:
        logger.exception("Inference step failed; inbound rows were still loaded")

    logger.info(
        "Done. %d rows → %s.%s.%s (model=%s, batch=%s) in %.1fs",
        len(records), PROJECT_ID, DATASET_ID, TABLE_ID, model_id, batch_id, time.time() - t0,
    )


if __name__ == "__main__":
    main()
