from __future__ import annotations

import pandas as pd

from telco_artifacts import (
    CATEGORICAL_FEATURES,
    NUMERIC_FEATURES,
    RAW_DATASET,
    TARGET_COLUMN,
    distribution,
    now_utc,
    pct,
    write_json,
)


VARIABLE_DESCRIPTIONS = {
    "customerID": "Identificador unico del cliente.",
    "gender": "Genero declarado del cliente.",
    "SeniorCitizen": "Indicador binario de cliente senior.",
    "Partner": "Indica si el cliente tiene pareja.",
    "Dependents": "Indica si el cliente tiene personas dependientes.",
    "tenure": "Antiguedad del cliente en meses.",
    "PhoneService": "Indica si dispone de servicio telefonico.",
    "MultipleLines": "Indica si dispone de multiples lineas telefonicas.",
    "InternetService": "Tipo de servicio de internet contratado.",
    "OnlineSecurity": "Servicio adicional de seguridad online.",
    "OnlineBackup": "Servicio adicional de backup online.",
    "DeviceProtection": "Servicio adicional de proteccion de dispositivo.",
    "TechSupport": "Servicio adicional de soporte tecnico.",
    "StreamingTV": "Servicio de streaming de TV.",
    "StreamingMovies": "Servicio de streaming de peliculas.",
    "Contract": "Tipo de contrato.",
    "PaperlessBilling": "Indicador de facturacion sin papel.",
    "PaymentMethod": "Metodo de pago.",
    "MonthlyCharges": "Cargo mensual del cliente.",
    "TotalCharges": "Cargo acumulado total; en bruto viene como texto.",
    "Churn": "Variable objetivo. Indica si el cliente causo baja.",
}


def main() -> None:
    execution_utc = now_utc()
    df = pd.read_csv(RAW_DATASET)
    blank_totalcharges = int((df["TotalCharges"].astype("string").str.strip() == "").sum())
    duplicate_rows = int(df.duplicated().sum())
    target_dist = distribution(df[TARGET_COLUMN])
    cardinality = {col: int(df[col].nunique(dropna=False)) for col in df.columns}
    nulls = {col: int(value) for col, value in df.isna().sum().items()}
    dtypes = {col: str(dtype) for col, dtype in df.dtypes.items()}

    numeric_summary = (
        df[["tenure", "MonthlyCharges"]]
        .describe(percentiles=[0.25, 0.5, 0.75, 0.95, 0.99])
        .to_dict()
    )
    totalcharges_numeric = pd.to_numeric(df["TotalCharges"], errors="coerce")
    numeric_summary["TotalCharges_numeric"] = (
        totalcharges_numeric.describe(percentiles=[0.25, 0.5, 0.75, 0.95, 0.99]).to_dict()
    )
    categorical_distributions = {
        col: {str(k): int(v) for k, v in df[col].value_counts(dropna=False).to_dict().items()}
        for col in CATEGORICAL_FEATURES
    }

    payload = {
        "execution_utc": execution_utc,
        "input_dataset": str(RAW_DATASET),
        "rows": int(df.shape[0]),
        "columns": int(df.shape[1]),
        "column_names": df.columns.tolist(),
        "dtypes": dtypes,
        "target_column": TARGET_COLUMN,
        "target_distribution": target_dist,
        "nulls": nulls,
        "duplicate_rows": duplicate_rows,
        "cardinality": cardinality,
        "blank_totalcharges": blank_totalcharges,
        "numeric_features_planned": NUMERIC_FEATURES,
        "categorical_features_planned": CATEGORICAL_FEATURES,
        "numeric_summary": numeric_summary,
        "categorical_distributions": categorical_distributions,
        "quality_issues": [
            "`TotalCharges` aparece como texto y contiene valores vacios.",
            "`customerID` es un identificador de alta cardinalidad y no debe usarse como predictor directo.",
            "La clase positiva `Churn=Yes` es minoritaria frente a `Churn=No`.",
            "No hay una columna temporal de evento que permita validacion temporal realista.",
        ],
        "recommended_decisions_before_training": [
            "Convertir `TotalCharges` a numerica.",
            "Imputar a 0.0 los `TotalCharges` vacios cuando `tenure=0`.",
            "Excluir `customerID` de X.",
            "Codificar variables categoricas con OneHotEncoder dentro de un Pipeline.",
            "Escalar variables numericas con StandardScaler dentro de un Pipeline.",
            "Usar split estratificado para mantener la proporcion de churn.",
        ],
    }
    write_json(RAW_DATASET.with_name("informe_exploracion_telco.json"), payload)

    variables_rows = "\n".join(
        f"| `{col}` | `{dtypes[col]}` | {VARIABLE_DESCRIPTIONS[col]} |"
        for col in df.columns
    )
    null_rows = "\n".join(f"| `{col}` | {count} |" for col, count in nulls.items())
    cardinality_rows = "\n".join(
        f"| `{col}` | {cardinality[col]:,} |" for col in df.columns
    )
    churn_no = target_dist["No"]
    churn_yes = target_dist["Yes"]
    cat_counts = "\n".join(
        f"- `{col}`: {cardinality[col]} categorias"
        for col in CATEGORICAL_FEATURES
    )

    md = f"""# Informe de exploracion inicial - Telco Customer Churn

Dataset analizado: `{RAW_DATASET}`

No se ha realizado limpieza persistida ni entrenamiento. El analisis se ha ejecutado en lectura sobre el CSV bruto.

Fecha de ejecucion UTC: `{execution_utc}`

## 1. Dimension del dataset

- Filas: {df.shape[0]:,}
- Columnas: {df.shape[1]}

## 2. Variables

| Variable | Tipo inferido | Descripcion |
| --- | --- | --- |
{variables_rows}

## 3. Variable objetivo

Variable objetivo recomendada: `Churn`.

Distribucion:

| Clase | Registros | Porcentaje |
| --- | ---: | ---: |
| No - No churn | {churn_no["count"]:,} | {pct(churn_no["percentage"])} |
| Yes - Churn | {churn_yes["count"]:,} | {pct(churn_yes["percentage"])} |

Conclusiones:

- La clase positiva es minoritaria, con {pct(churn_yes["percentage"])} de los registros.
- Accuracy debe interpretarse junto con Precision, Recall, F1 y ROC-AUC.

## 4. Tipos de datos

Tipos detectados en el CSV bruto:

- Enteros: `SeniorCitizen`, `tenure`
- Numericas continuas: `MonthlyCharges`
- Numerica almacenada como texto: `TotalCharges`
- Categoricas/string: resto de variables de servicio, contrato, pago, identificador y target

Variables categoricas planificadas para el modelo:

{cat_counts}

Variables numericas planificadas tras limpieza:

- `tenure`
- `MonthlyCharges`
- `TotalCharges`

## 5. Valores nulos y duplicados

- Valores nulos nativos detectados por pandas: {sum(nulls.values())}
- Filas duplicadas exactas: {duplicate_rows}
- Valores vacios en `TotalCharges`: {blank_totalcharges}

| Columna | Nulos |
| --- | ---: |
{null_rows}

## 6. Cardinalidad

| Variable | Valores unicos |
| --- | ---: |
{cardinality_rows}

## 7. Problemas de calidad detectados

1. `TotalCharges` esta almacenada como texto y contiene {blank_totalcharges} valores vacios.
2. `customerID` tiene alta cardinalidad y representa un identificador, no una caracteristica generalizable.
3. La variable objetivo esta desbalanceada hacia `Churn=No`.
4. No existe una columna temporal de fecha de baja o snapshot; por tanto, la evaluacion temporal no puede reconstruirse con garantias.

## 8. Decisiones recomendadas antes del entrenamiento

1. Convertir `TotalCharges` a numerica con `pd.to_numeric(errors="coerce")`.
2. Tratar los vacios de `TotalCharges` como `0.0` cuando `tenure = 0`.
3. Mantener todas las columnas en el dataset limpio para trazabilidad, pero excluir `customerID` de `X`.
4. Separar `Churn` como `y` antes de ajustar cualquier transformacion.
5. Usar `OneHotEncoder(handle_unknown="ignore")` para categoricas.
6. Usar `StandardScaler` para numericas.
7. Ajustar transformadores solo con train dentro de un `Pipeline`.
8. Usar split estratificado por la variable objetivo.
"""
    RAW_DATASET.with_name("informe_exploracion_telco.md").write_text(md, encoding="utf-8")


if __name__ == "__main__":
    main()

