from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import joblib
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler


BASE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = BASE_DIR.parent
RAW_DATASET = BASE_DIR / "WA_Fn-UseC_-Telco-Customer-Churn.csv"
CLEAN_DATASET = BASE_DIR / "telco_clean_initial.csv"
MODEL_PATH = BASE_DIR / "best_churn_model.joblib"

TARGET_COLUMN = "Churn"
ID_COLUMN = "customerID"
NUMERIC_FEATURES = ["tenure", "MonthlyCharges", "TotalCharges"]
CATEGORICAL_FEATURES = [
    "SeniorCitizen",
    "gender",
    "Partner",
    "Dependents",
    "PhoneService",
    "MultipleLines",
    "InternetService",
    "OnlineSecurity",
    "OnlineBackup",
    "DeviceProtection",
    "TechSupport",
    "StreamingTV",
    "StreamingMovies",
    "Contract",
    "PaperlessBilling",
    "PaymentMethod",
]


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def write_json(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def pct(value: float) -> str:
    return f"{value:.6f}%".replace(".", ",")


def clean_telco_dataframe(raw_df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    df = raw_df.copy()
    string_cols = df.select_dtypes(include=["object", "string"]).columns.tolist()
    for col in string_cols:
        df[col] = df[col].astype("string").str.strip()

    blank_totalcharges = int((df["TotalCharges"] == "").sum())
    df["TotalCharges"] = pd.to_numeric(df["TotalCharges"], errors="coerce")
    totalcharges_nan_after_coercion = int(df["TotalCharges"].isna().sum())
    tenure_zero_fill_mask = df["TotalCharges"].isna() & (df["tenure"] == 0)
    totalcharges_filled_with_zero = int(tenure_zero_fill_mask.sum())
    df.loc[tenure_zero_fill_mask, "TotalCharges"] = 0.0
    remaining_totalcharges_nan = int(df["TotalCharges"].isna().sum())

    duplicate_rows_before = int(df.duplicated().sum())
    if duplicate_rows_before:
        df = df.drop_duplicates().reset_index(drop=True)

    metadata = {
        "string_columns_normalized": string_cols,
        "totalcharges_blank_before_conversion": blank_totalcharges,
        "totalcharges_nan_after_coercion": totalcharges_nan_after_coercion,
        "totalcharges_filled_with_zero_where_tenure_zero": totalcharges_filled_with_zero,
        "totalcharges_nan_remaining": remaining_totalcharges_nan,
        "duplicate_rows_before": duplicate_rows_before,
    }
    return df, metadata


def build_preprocessor() -> ColumnTransformer:
    numeric_transformer = Pipeline(steps=[("scaler", StandardScaler())])
    categorical_transformer = Pipeline(
        steps=[("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=False))]
    )
    return ColumnTransformer(
        transformers=[
            ("num", numeric_transformer, NUMERIC_FEATURES),
            ("cat", categorical_transformer, CATEGORICAL_FEATURES),
        ],
        remainder="drop",
        verbose_feature_names_out=False,
    )


def split_xy(df: pd.DataFrame):
    x = df.drop(columns=[ID_COLUMN, TARGET_COLUMN])
    y = df[TARGET_COLUMN].map({"No": 0, "Yes": 1})
    return train_test_split(x, y, test_size=0.2, random_state=42, stratify=y)


def distribution(series: pd.Series) -> dict:
    counts = series.value_counts(dropna=False).to_dict()
    total = len(series)
    return {
        str(k): {"count": int(v), "percentage": float(v / total * 100)}
        for k, v in counts.items()
    }


def feature_names_after_fit(df: pd.DataFrame) -> list[str]:
    x_train, _, _, _ = split_xy(df)
    preprocessor = build_preprocessor()
    preprocessor.fit(x_train)
    return preprocessor.get_feature_names_out().tolist()


def evaluate_pipeline(name: str, pipeline: Pipeline, x_test, y_test) -> dict:
    y_pred = pipeline.predict(x_test)
    y_proba = pipeline.predict_proba(x_test)[:, 1]
    return {
        "model": name,
        "accuracy": float(accuracy_score(y_test, y_pred)),
        "precision": float(precision_score(y_test, y_pred)),
        "recall": float(recall_score(y_test, y_pred)),
        "f1": float(f1_score(y_test, y_pred)),
        "roc_auc": float(roc_auc_score(y_test, y_proba)),
        "confusion_matrix_labels": [0, 1],
        "confusion_matrix": confusion_matrix(y_test, y_pred).tolist(),
        "classification_report": classification_report(
            y_test, y_pred, target_names=["No", "Yes"], digits=6
        ),
    }


def model_display_row(result: dict) -> str:
    return (
        f"| {result['model']} | {result['accuracy']:.6f} | "
        f"{result['precision']:.6f} | {result['recall']:.6f} | "
        f"{result['f1']:.6f} | {result['roc_auc']:.6f} |"
    )
