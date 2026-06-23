from __future__ import annotations

import logging

import pandas as pd

logger = logging.getLogger(__name__)

BQ_COLUMNS = [
    "step", "type", "amount", "oldbalanceOrg", "newbalanceOrig",
    "oldbalanceDest", "newbalanceDest", "isFraud",
]


def transform_paysim(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()

    for col in ["step", "isFraud"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").astype("Int64")

    for col in ["amount", "oldbalanceOrg", "newbalanceOrig", "oldbalanceDest", "newbalanceDest"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    df = df.reindex(columns=BQ_COLUMNS)
    logger.info("Transformed %d paysim rows", len(df))
    return df
