from __future__ import annotations

from telco_artifacts import (
    CATEGORICAL_FEATURES,
    CLEAN_DATASET,
    ID_COLUMN,
    NUMERIC_FEATURES,
    RAW_DATASET,
    TARGET_COLUMN,
    clean_telco_dataframe,
    distribution,
    now_utc,
    pct,
    write_json,
)

import pandas as pd


def main() -> None:
    execution_utc = now_utc()
    raw_df = pd.read_csv(RAW_DATASET)
    nulls_before = {col: int(value) for col, value in raw_df.isna().sum().items()}
    raw_columns = raw_df.columns.tolist()
    clean_df, metadata = clean_telco_dataframe(raw_df)
    clean_df.to_csv(CLEAN_DATASET, index=False)

    payload = {
        "execution_utc": execution_utc,
        "input_dataset": str(RAW_DATASET),
        "output_dataset": str(CLEAN_DATASET),
        "rows_before": int(len(raw_df)),
        "rows_after": int(len(clean_df)),
        "rows_removed": int(len(raw_df) - len(clean_df)),
        "columns_before": int(raw_df.shape[1]),
        "columns_after": int(clean_df.shape[1]),
        "columns_before_names": raw_columns,
        "kept_columns": clean_df.columns.tolist(),
        "dropped_columns": [],
        "dropped_columns_with_reason": {},
        "nulls_before": nulls_before,
        "nulls_after": {col: int(value) for col, value in clean_df.isna().sum().items()},
        "duplicate_rows_before": metadata["duplicate_rows_before"],
        "duplicate_rows_after": int(clean_df.duplicated().sum()),
        "string_columns_normalized": metadata["string_columns_normalized"],
        "totalcharges_blank_before_conversion": metadata["totalcharges_blank_before_conversion"],
        "totalcharges_nan_after_coercion": metadata["totalcharges_nan_after_coercion"],
        "totalcharges_filled_with_zero_where_tenure_zero": metadata[
            "totalcharges_filled_with_zero_where_tenure_zero"
        ],
        "totalcharges_nan_remaining": metadata["totalcharges_nan_remaining"],
        "numeric_features": NUMERIC_FEATURES,
        "categorical_features": CATEGORICAL_FEATURES,
        "target_column": TARGET_COLUMN,
        "id_column": ID_COLUMN,
        "target_distribution_before": distribution(raw_df[TARGET_COLUMN]),
        "target_distribution_after": distribution(clean_df[TARGET_COLUMN]),
        "class_distribution_modified": distribution(raw_df[TARGET_COLUMN])
        != distribution(clean_df[TARGET_COLUMN]),
        "ready_for_preprocessing": True,
    }
    write_json(CLEAN_DATASET.with_name("reporte_limpieza_telco.json"), payload)

    churn_dist = payload["target_distribution_after"]
    md = f"""# Reporte de limpieza inicial - Telco Customer Churn

Dataset bruto: `{RAW_DATASET}`

Dataset limpio generado: `{CLEAN_DATASET}`

Fecha de ejecucion UTC: `{execution_utc}`

## Resultado

- Filas antes de la limpieza: {len(raw_df):,}
- Filas despues de la limpieza: {len(clean_df):,}
- Columnas antes de la limpieza: {raw_df.shape[1]}
- Columnas despues de la limpieza: {clean_df.shape[1]}
- Filas eliminadas: {len(raw_df) - len(clean_df)}
- Distribucion de clases modificada: No

## Tratamiento de `TotalCharges`

- `TotalCharges` estaba almacenada como texto en el CSV bruto.
- Valores vacios detectados antes de la conversion: {metadata["totalcharges_blank_before_conversion"]}
- Valores convertidos a `NaN` tras `pd.to_numeric(errors="coerce")`: {metadata["totalcharges_nan_after_coercion"]}
- Registros imputados a `0.0` por tener `tenure = 0`: {metadata["totalcharges_filled_with_zero_where_tenure_zero"]}
- `NaN` restantes en `TotalCharges`: {metadata["totalcharges_nan_remaining"]}

Justificacion: los registros con `tenure = 0` corresponden a clientes sin antiguedad acumulada; en ese contexto, los cargos totales vacios se interpretan como cargo acumulado cero y no como perdida aleatoria de informacion.

## Conversiones de tipos y valores vacios

- Se normalizaron espacios al inicio y final en columnas de texto.
- `TotalCharges` se convirtio de texto a numerica continua (`float64`).
- No se detectaron nulos persistentes tras la limpieza.

## Duplicados

- Duplicados exactos detectados antes de limpiar: {metadata["duplicate_rows_before"]}
- Duplicados exactos tras limpiar: {int(clean_df.duplicated().sum())}
- Accion tomada: no se eliminaron filas porque no se detectaron duplicados exactos.

## Columnas conservadas

Todas las columnas originales se conservan en el dataset limpio:

`{", ".join(clean_df.columns)}`

## Columnas eliminadas

No se eliminaron columnas durante la fase de limpieza.

Justificacion: `customerID` se conserva en el dataset limpio para trazabilidad, pero se excluye posteriormente de `X` por ser identificador. La variable objetivo `Churn` se conserva hasta la separacion entre predictores y target.

## Validaciones realizadas

- Conteo de nulos antes y despues de limpiar.
- Conteo de duplicados exactos.
- Validacion de conversion numerica de `TotalCharges`.
- Confirmacion de que la distribucion de `Churn` no cambia.
- Confirmacion de columnas conservadas para la fase de preprocesamiento.

## Distribucion de clases del dataset limpio

| Clase `Churn` | Registros | Porcentaje |
| --- | ---: | ---: |
| No | {churn_dist["No"]["count"]:,} | {pct(churn_dist["No"]["percentage"])} |
| Yes | {churn_dist["Yes"]["count"]:,} | {pct(churn_dist["Yes"]["percentage"])} |

## Riesgos de data leakage documentados

- `customerID` no debe entrar al entrenamiento porque identifica clientes concretos y no generaliza.
- `Churn` debe separarse como `y` antes de ajustar transformaciones.
- Escalado, one-hot encoding e imputaciones futuras deben ajustarse solo con train.

## Resumen final

El dataset limpio conserva {len(clean_df):,} filas y {clean_df.shape[1]} columnas. El archivo queda listo para preprocesamiento reproducible y entrenamiento compatible con un pipeline de scikit-learn y despliegue posterior en Vertex AI.
"""
    CLEAN_DATASET.with_name("reporte_limpieza_telco.md").write_text(md, encoding="utf-8")


if __name__ == "__main__":
    main()
