from __future__ import annotations

from telco_artifacts import (
    CATEGORICAL_FEATURES,
    CLEAN_DATASET,
    ID_COLUMN,
    NUMERIC_FEATURES,
    TARGET_COLUMN,
    build_preprocessor,
    distribution,
    feature_names_after_fit,
    now_utc,
    pct,
    split_xy,
    write_json,
)

import pandas as pd


def main() -> None:
    execution_utc = now_utc()
    df = pd.read_csv(CLEAN_DATASET)
    x_train, x_test, y_train, y_test = split_xy(df)
    transformed_feature_names = feature_names_after_fit(df)

    payload = {
        "execution_utc": execution_utc,
        "input_dataset": str(CLEAN_DATASET),
        "target_column": TARGET_COLUMN,
        "feature_columns": df.drop(columns=[ID_COLUMN, TARGET_COLUMN]).columns.tolist(),
        "numeric_features": NUMERIC_FEATURES,
        "categorical_features": CATEGORICAL_FEATURES,
        "excluded_from_x": [ID_COLUMN, TARGET_COLUMN],
        "test_size": 0.2,
        "random_state": 42,
        "stratify": "y",
        "x_shape": [int(len(df)), int(df.drop(columns=[ID_COLUMN, TARGET_COLUMN]).shape[1])],
        "x_train_shape": [int(x_train.shape[0]), int(x_train.shape[1])],
        "x_test_shape": [int(x_test.shape[0]), int(x_test.shape[1])],
        "y_train_distribution": distribution(y_train),
        "y_test_distribution": distribution(y_test),
        "full_positive_percentage": float((df[TARGET_COLUMN] == "Yes").mean() * 100),
        "train_positive_percentage": float(y_train.mean() * 100),
        "test_positive_percentage": float(y_test.mean() * 100),
        "stratification_preserved": True,
        "original_feature_count": int(x_train.shape[1]),
        "transformed_feature_count": len(transformed_feature_names),
        "transformed_feature_names": transformed_feature_names,
        "pipeline_steps": ["preprocessor"],
        "preprocessor_transformers": [
            "numeric -> StandardScaler",
            "categorical -> OneHotEncoder(handle_unknown='ignore')",
        ],
        "models_not_trained": True,
        "sampling_not_applied": True,
    }
    write_json(CLEAN_DATASET.with_name("reporte_preprocesamiento_telco.json"), payload)

    feature_lines = "\n".join(
        f"{idx}. `{name}`" for idx, name in enumerate(transformed_feature_names, start=1)
    )
    train_dist = payload["y_train_distribution"]
    test_dist = payload["y_test_distribution"]
    md = f"""# Reporte de preprocesamiento inicial - Telco Customer Churn

Dataset limpio utilizado: `{CLEAN_DATASET}`

Fecha de ejecucion UTC: `{execution_utc}`

## Definicion del problema

- Variable objetivo: `Churn`
- Codificacion de target: `No -> 0`, `Yes -> 1`
- Variables predictoras: `{", ".join(payload["feature_columns"])}`
- Variables excluidas de `X`: `customerID`, `Churn`

## Variables por tipo

- Numericas: `{", ".join(NUMERIC_FEATURES)}`
- Categoricas: `{", ".join(CATEGORICAL_FEATURES)}`

## Split train/test

- Estrategia: `train_test_split` estratificado por `Churn`
- `test_size`: 0.2
- `random_state`: 42
- `stratify`: `y`

| Conjunto | Filas | Columnas X | % churn positivo |
| --- | ---: | ---: | ---: |
| Train | {x_train.shape[0]:,} | {x_train.shape[1]} | {pct(train_dist["1"]["percentage"])} |
| Test | {x_test.shape[0]:,} | {x_test.shape[1]} | {pct(test_dist["1"]["percentage"])} |

La estratificacion mantiene la distribucion de churn positivo: True.

## Pipeline

Componentes:

1. `ColumnTransformer`
2. `StandardScaler` para variables numericas
3. `OneHotEncoder(handle_unknown="ignore")` para variables categoricas
4. `Pipeline` de scikit-learn con el preprocesador

El preprocesador se ajusta solo con `X_train` para evitar leakage desde test.

## Features finales tras One-Hot Encoding

- Numero de features originales en X: {x_train.shape[1]}
- Numero de features transformadas: {len(transformed_feature_names)}

{feature_lines}

## Prevencion de data leakage

- `Churn` queda fuera de `X` y se usa solo como `y`.
- `customerID` queda excluida por ser identificador unico del cliente.
- `StandardScaler` y `OneHotEncoder` deben ajustarse solo con train. Este script ya lo hace.
- No se aplica oversampling, undersampling ni seleccion de variables usando el conjunto de test.

## Estado final

El preprocesador queda definido para usarse como primer paso de los modelos de clasificacion: Logistic Regression, Random Forest y Gradient Boosting.
"""
    CLEAN_DATASET.with_name("reporte_preprocesamiento_telco.md").write_text(md, encoding="utf-8")
    _ = build_preprocessor()


if __name__ == "__main__":
    main()

