"""
Preprocesamiento inicial del dataset PaySim limpio.

Esta fase prepara un pipeline reproducible con scikit-learn para el futuro
entrenamiento de modelos como Logistic Regression, Random Forest y XGBoost.

No entrena modelos, no aplica muestreo, no crea variables derivadas y no
modifica la distribucion de clases.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler


BASE_DIR = Path(__file__).resolve().parent
CLEAN_DATASET = BASE_DIR / "paysim_clean_initial.csv"
REPORT_JSON = BASE_DIR / "reporte_preprocesamiento_paysim.json"
REPORT_MD = BASE_DIR / "reporte_preprocesamiento_paysim.md"

TARGET_COLUMN = "isFraud"

FEATURE_COLUMNS = [
    "step",
    "type",
    "amount",
    "oldbalanceOrg",
    "newbalanceOrig",
    "oldbalanceDest",
    "newbalanceDest",
]

NUMERIC_FEATURES = [
    "step",
    "amount",
    "oldbalanceOrg",
    "newbalanceOrig",
    "oldbalanceDest",
    "newbalanceDest",
]

CATEGORICAL_FEATURES = ["type"]

EXPECTED_COLUMNS = FEATURE_COLUMNS + [TARGET_COLUMN]

TEST_SIZE = 0.2
RANDOM_STATE = 42

DTYPES = {
    "step": "int16",
    "type": "category",
    "amount": "float32",
    "oldbalanceOrg": "float32",
    "newbalanceOrig": "float32",
    "oldbalanceDest": "float32",
    "newbalanceDest": "float32",
    "isFraud": "int8",
}


def build_preprocessing_pipeline() -> Pipeline:
    numeric_transformer = Pipeline(
        steps=[
            ("scaler", StandardScaler()),
        ]
    )

    categorical_transformer = Pipeline(
        steps=[
            (
                "onehot",
                OneHotEncoder(
                    handle_unknown="ignore",
                    sparse_output=True,
                ),
            ),
        ]
    )

    preprocessor = ColumnTransformer(
        transformers=[
            ("numeric", numeric_transformer, NUMERIC_FEATURES),
            ("categorical", categorical_transformer, CATEGORICAL_FEATURES),
        ],
        remainder="drop",
        sparse_threshold=1.0,
        verbose_feature_names_out=True,
    )

    return Pipeline(
        steps=[
            ("preprocessor", preprocessor),
        ]
    )


def validate_schema(df: pd.DataFrame) -> None:
    received_columns = list(df.columns)
    if received_columns != EXPECTED_COLUMNS:
        raise ValueError(
            "El dataset limpio no tiene el esquema esperado. "
            f"Esperado={EXPECTED_COLUMNS}; recibido={received_columns}"
        )


def class_summary(y: pd.Series) -> Dict[str, Dict[str, float]]:
    counts = y.value_counts().sort_index()
    percentages = y.value_counts(normalize=True).sort_index() * 100
    return {
        str(class_value): {
            "count": int(counts[class_value]),
            "percentage": float(percentages[class_value]),
        }
        for class_value in counts.index
    }


def format_int(value: int) -> str:
    return f"{value:,}".replace(",", ".")


def format_pct(value: float) -> str:
    return f"{value:.6f}".replace(".", ",")


def build_markdown_report(summary: Dict) -> str:
    transformed_features = "\n".join(
        f"{index + 1}. `{feature}`"
        for index, feature in enumerate(summary["transformed_feature_names"])
    )

    return f"""# Reporte de preprocesamiento inicial - PaySim

Dataset limpio utilizado: `{summary['input_dataset']}`

Fecha de ejecucion UTC: `{summary['execution_utc']}`

## Definicion del problema

- Variable objetivo: `{summary['target_column']}`
- Variables predictoras: `{', '.join(summary['feature_columns'])}`

## Variables por tipo

- Numericas: `{', '.join(summary['numeric_features'])}`
- Categoricas: `{', '.join(summary['categorical_features'])}`

## Split train/test

- Estrategia: `train_test_split` estratificado por `isFraud`
- `test_size`: {summary['test_size']}
- `random_state`: {summary['random_state']}
- `stratify`: `y`

| Conjunto | Filas | Columnas X | % fraude |
| --- | ---: | ---: | ---: |
| Train | {format_int(summary['x_train_shape'][0])} | {summary['x_train_shape'][1]} | {format_pct(summary['train_fraud_percentage'])}% |
| Test | {format_int(summary['x_test_shape'][0])} | {summary['x_test_shape'][1]} | {format_pct(summary['test_fraud_percentage'])}% |

La estratificacion mantiene la distribucion de fraude: {summary['stratification_preserved']}.

## Pipeline

Componentes:

1. `ColumnTransformer`
2. `StandardScaler` para variables numericas
3. `OneHotEncoder(handle_unknown="ignore")` para `type`
4. `Pipeline` de scikit-learn con el preprocesador

El preprocesador se ajusta solo con `X_train` para evitar leakage desde test.

## Features finales tras One-Hot Encoding

- Numero de features originales en X: {summary['original_feature_count']}
- Numero de features transformadas: {summary['transformed_feature_count']}

{transformed_features}

## Exclusiones confirmadas

- `isFraud` queda fuera de `X` y se usa solo como `y`.
- `nameOrig` no esta en el dataset limpio ni en `X`.
- `nameDest` no esta en el dataset limpio ni en `X`.
- `isFlaggedFraud` no esta en el dataset limpio ni en `X`.

## Riesgos de leakage documentados

- `StandardScaler` y `OneHotEncoder` deben ajustarse solo con train. Este script ya lo hace.
- `isFlaggedFraud` permanece excluida por posible leakage operacional.
- Los identificadores eliminados no deben reintroducirse con encodings calculados sobre todo el dataset.
- Aunque este paso usa split estratificado por requisito, para una evaluacion de despliegue podria compararse despues con un split temporal por `step`.

## Estado final

El pipeline esta listo para usarse como primer paso de entrenamiento de Logistic Regression, Random Forest o XGBoost, agregando el estimador al final del `Pipeline`.
"""


def main() -> None:
    df = pd.read_csv(CLEAN_DATASET, dtype=DTYPES)
    validate_schema(df)

    X = df[FEATURE_COLUMNS]
    y = df[TARGET_COLUMN]

    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=TEST_SIZE,
        random_state=RANDOM_STATE,
        stratify=y,
    )

    preprocessing_pipeline = build_preprocessing_pipeline()
    preprocessing_pipeline.fit(X_train, y_train)

    transformed_feature_names: List[str] = (
        preprocessing_pipeline.named_steps["preprocessor"]
        .get_feature_names_out()
        .tolist()
    )

    train_fraud_percentage = float(y_train.mean() * 100)
    test_fraud_percentage = float(y_test.mean() * 100)
    full_fraud_percentage = float(y.mean() * 100)
    tolerance_percentage_points = 0.001
    stratification_preserved = (
        abs(train_fraud_percentage - full_fraud_percentage) <= tolerance_percentage_points
        and abs(test_fraud_percentage - full_fraud_percentage) <= tolerance_percentage_points
    )

    summary = {
        "execution_utc": datetime.now(timezone.utc).isoformat(),
        "input_dataset": str(CLEAN_DATASET),
        "target_column": TARGET_COLUMN,
        "feature_columns": FEATURE_COLUMNS,
        "numeric_features": NUMERIC_FEATURES,
        "categorical_features": CATEGORICAL_FEATURES,
        "excluded_from_x": ["isFraud", "nameOrig", "nameDest", "isFlaggedFraud"],
        "test_size": TEST_SIZE,
        "random_state": RANDOM_STATE,
        "stratify": "y",
        "x_shape": [int(X.shape[0]), int(X.shape[1])],
        "x_train_shape": [int(X_train.shape[0]), int(X_train.shape[1])],
        "x_test_shape": [int(X_test.shape[0]), int(X_test.shape[1])],
        "y_train_distribution": class_summary(y_train),
        "y_test_distribution": class_summary(y_test),
        "full_fraud_percentage": full_fraud_percentage,
        "train_fraud_percentage": train_fraud_percentage,
        "test_fraud_percentage": test_fraud_percentage,
        "stratification_preserved": stratification_preserved,
        "original_feature_count": int(X.shape[1]),
        "transformed_feature_count": len(transformed_feature_names),
        "transformed_feature_names": transformed_feature_names,
        "pipeline_steps": list(preprocessing_pipeline.named_steps.keys()),
        "preprocessor_transformers": [
            "numeric -> StandardScaler",
            "categorical -> OneHotEncoder",
        ],
        "models_not_trained": True,
        "sampling_not_applied": True,
    }

    REPORT_JSON.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    REPORT_MD.write_text(build_markdown_report(summary), encoding="utf-8")

    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
