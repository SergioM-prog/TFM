from __future__ import annotations

import logging

import pandas as pd

logger = logging.getLogger(__name__)

BQ_COLUMNS = [
    "step", "type", "amount", "oldbalanceOrg", "newbalanceOrig",
    "oldbalanceDest", "newbalanceDest", "isFraud",
]


def transform_paysim(df: pd.DataFrame, for_inference: bool = False) -> pd.DataFrame:
    """Apply the paysim model-ready transformation.

    When ``for_inference`` is True the upload arrives without the ``isFraud``
    target, so it is excluded from the output columns.
    """
    df = df.copy()

    for col in ["step", "isFraud"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").astype("Int64")

    for col in ["amount", "oldbalanceOrg", "newbalanceOrig", "oldbalanceDest", "newbalanceDest"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    columns = [c for c in BQ_COLUMNS if c != "isFraud"] if for_inference else BQ_COLUMNS
    df = df.reindex(columns=columns)
    logger.info("Transformed %d paysim rows", len(df))
    return df
