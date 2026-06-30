from __future__ import annotations

import logging

import pandas as pd

logger = logging.getLogger(__name__)

BQ_COLUMNS = [
    "customerID", "gender", "SeniorCitizen", "Partner", "Dependents", "tenure",
    "PhoneService", "MultipleLines", "InternetService", "OnlineSecurity", "OnlineBackup",
    "DeviceProtection", "TechSupport", "StreamingTV", "StreamingMovies", "Contract",
    "PaperlessBilling", "PaymentMethod", "MonthlyCharges", "TotalCharges", "Churn",
]


def transform_telco(df: pd.DataFrame, for_inference: bool = False) -> pd.DataFrame:
    """Apply the telco model-ready transformation.

    When ``for_inference`` is True the upload arrives without the ``Churn``
    target, so it is excluded from the output columns.
    """
    df = df.copy()

    for col in df.select_dtypes(include=["object", "string"]).columns:
        df[col] = df[col].astype(str).str.strip()

    df["TotalCharges"] = pd.to_numeric(
        df["TotalCharges"].replace("", None), errors="coerce"
    )
    tenure_zero_mask = df["TotalCharges"].isna() & (df["tenure"].astype(str) == "0")
    df.loc[tenure_zero_mask, "TotalCharges"] = 0.0

    # Type numeric columns as in the training cleaning (tenure/SeniorCitizen are
    # whole numbers; MonthlyCharges/TotalCharges are continuous).
    df["tenure"] = pd.to_numeric(df["tenure"], errors="coerce").astype("Int64")
    df["SeniorCitizen"] = pd.to_numeric(df["SeniorCitizen"], errors="coerce").astype("Int64")
    df["MonthlyCharges"] = pd.to_numeric(df["MonthlyCharges"], errors="coerce")

    df = df.drop_duplicates().reset_index(drop=True)
    columns = [c for c in BQ_COLUMNS if c != "Churn"] if for_inference else BQ_COLUMNS
    df = df.reindex(columns=columns)
    logger.info("Transformed %d telco rows", len(df))
    return df
