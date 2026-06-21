from __future__ import annotations

from telco_artifacts import (
    CATEGORICAL_FEATURES,
    CLEAN_DATASET,
    MODEL_PATH,
    NUMERIC_FEATURES,
    TARGET_COLUMN,
    build_preprocessor,
    evaluate_pipeline,
    feature_names_after_fit,
    model_display_row,
    now_utc,
    split_xy,
    write_json,
)

import joblib
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline


def main() -> None:
    execution_utc = now_utc()
    df = pd.read_csv(CLEAN_DATASET)
    x_train, x_test, y_train, y_test = split_xy(df)

    existing_best = joblib.load(MODEL_PATH)
    models = {
        "Logistic Regression": existing_best,
        "Random Forest": Pipeline(
            [
                ("preprocessor", build_preprocessor()),
                ("classifier", RandomForestClassifier(random_state=42)),
            ]
        ),
        "Gradient Boosting": Pipeline(
            [
                ("preprocessor", build_preprocessor()),
                ("classifier", GradientBoostingClassifier(random_state=42)),
            ]
        ),
    }

    results = []
    for model_name, pipeline in models.items():
        if model_name != "Logistic Regression":
            pipeline.fit(x_train, y_train)
        results.append(evaluate_pipeline(model_name, pipeline, x_test, y_test))

    results = sorted(results, key=lambda item: (item["f1"], item["roc_auc"], item["recall"]), reverse=True)
    best_model = results[0]

    payload = {
        "execution_utc": execution_utc,
        "input_dataset": str(CLEAN_DATASET),
        "target_column": TARGET_COLUMN,
        "feature_columns": df.drop(columns=["customerID", TARGET_COLUMN]).columns.tolist(),
        "numeric_features": NUMERIC_FEATURES,
        "categorical_features": CATEGORICAL_FEATURES,
        "excluded_from_x": ["customerID", TARGET_COLUMN],
        "test_size": 0.2,
        "random_state": 42,
        "stratify": "y",
        "train_rows": int(x_train.shape[0]),
        "test_rows": int(x_test.shape[0]),
        "test_positive": int(y_test.sum()),
        "test_negative": int((y_test == 0).sum()),
        "results": results,
        "best_model": best_model,
        "best_model_path": str(MODEL_PATH),
        "best_model_feature_names": feature_names_after_fit(df),
        "model_reuse_note": "Logistic Regression se cargo desde el joblib existente. Random Forest y Gradient Boosting se reconstruyeron con el mismo split y random_state porque sus metricas no estaban persistidas.",
    }
    write_json(CLEAN_DATASET.with_name("reporte_entrenamiento_telco.json"), payload)

    comparison_rows = "\n".join(model_display_row(result) for result in results)
    detail_sections = []
    for result in results:
        detail_sections.append(
            f"""### {result['model']}

- Accuracy: {result['accuracy']:.6f}
- Precision: {result['precision']:.6f}
- Recall: {result['recall']:.6f}
- F1: {result['f1']:.6f}
- ROC-AUC: {result['roc_auc']:.6f}
- Matriz de confusion (`[[TN, FP], [FN, TP]]`): `{result['confusion_matrix']}`

Classification report:

```text
{result['classification_report']}
```"""
        )

    md = f"""# Reporte de entrenamiento inicial - Telco Customer Churn

Dataset: `{CLEAN_DATASET}`

Fecha de ejecucion UTC: `{execution_utc}`

## Variables

- Target: `Churn`
- Codificacion de target: `No -> 0`, `Yes -> 1`
- Features: `{", ".join(payload["feature_columns"])}`
- Numericas: `{", ".join(NUMERIC_FEATURES)}`
- Categoricas: `{", ".join(CATEGORICAL_FEATURES)}`
- Excluidas: `customerID`, `Churn`

## Split

- `test_size`: 0.2
- `random_state`: 42
- `stratify`: `y`
- Train: {x_train.shape[0]:,} filas
- Test: {x_test.shape[0]:,} filas

## Modelos evaluados

- Logistic Regression
- Random Forest
- Gradient Boosting

Nota de reconstruccion: la Regresion Logistica se cargo desde el `.joblib` ya existente. Random Forest y Gradient Boosting se reejecutaron con el mismo split, variables y `random_state` porque sus metricas no estaban persistidas en artefactos previos.

## Tabla comparativa

| Modelo | Accuracy | Precision | Recall | F1 | ROC-AUC |
| --- | ---: | ---: | ---: | ---: | ---: |
{comparison_rows}

## Resultados detallados

{chr(10).join(detail_sections)}

## Mejor modelo

- Modelo seleccionado: `{best_model['model']}`
- Criterio: mayor F1, usando ROC-AUC y Recall como desempate.
- Justificacion: en churn interesa identificar clientes con probabilidad de baja sin degradar excesivamente la precision; F1 equilibra precision y recall para la clase positiva.
- Archivo del modelo guardado: `{MODEL_PATH}`

## Resumen MLOps

### Riesgos de leakage

- `customerID` se excluye del entrenamiento por ser identificador.
- `Churn` solo se usa como variable objetivo.
- El preprocesador se ajusta dentro del `Pipeline`, evitando ajustar `StandardScaler` u `OneHotEncoder` con el conjunto de test.

### Limitaciones del dataset

- Dataset historico y acotado a una muestra de clientes Telco.
- No incluye costes de retencion, valor de vida del cliente ni temporalidad transaccional detallada.
- Las categorias reflejan el catalogo del dataset original y pueden cambiar en produccion.

### Limitaciones del modelo

- El umbral operativo base es 0.5; se ha generado una fase complementaria de optimizacion de umbral en `reporte_validacion_umbral_telco.md`.
- No hay calibracion explicita de probabilidades.
- La validacion temporal no puede reconstruirse porque el dataset no contiene una fecha de evento o snapshot. Como mejora de robustez, se ha generado validacion cruzada estratificada en train.

### Decisiones de diseno tomadas

- Mantener todas las variables de negocio excepto `customerID`.
- Convertir `TotalCharges` a numerica y tratar vacios con `0.0` cuando `tenure = 0`.
- Usar `StandardScaler` para numericas y `OneHotEncoder` para categoricas.
- Seleccionar el modelo por F1, con ROC-AUC y Recall como soporte.

### Compatibilidad con Vertex AI

- El modelo final es un `Pipeline` serializado con `joblib`, por lo que encapsula preprocesamiento y clasificador.
- La entrada esperada conserva el esquema tabular de Telco sin `customerID` ni `Churn` para prediccion.
- Para despliegue, debe versionarse junto con dependencias de scikit-learn y el contrato de entrada.

### Artefactos generados

- `informe_exploracion_telco.md`
- `informe_exploracion_telco.json`
- `limpieza_telco.py`
- `reporte_limpieza_telco.md`
- `reporte_limpieza_telco.json`
- `preprocesamiento_telco.py`
- `reporte_preprocesamiento_telco.md`
- `reporte_preprocesamiento_telco.json`
- `entrenamiento_modelos_telco.py`
- `reporte_entrenamiento_telco.md`
- `reporte_entrenamiento_telco.json`
- `optimizacion_umbral_validacion_telco.py`
- `reporte_validacion_umbral_telco.md`
- `reporte_validacion_umbral_telco.json`
- `telco_threshold_config.json`
- `best_churn_model.joblib`

### Pasos futuros recomendados

1. Revisar el umbral recomendado con una matriz real de costes de retencion.
2. Evaluar calibracion de probabilidades.
3. Incorporar particion temporal si en el futuro se dispone de fechas.
4. Monitorizar drift de categorias y distribuciones de cargos en produccion.
5. Preparar un contrato de inferencia para Vertex AI con validacion de esquema.

## Fase complementaria: validacion cruzada y umbral

Se genero una fase adicional para robustecer la evaluacion sin redisenar el pipeline:

- Reporte: `/Users/paolareguera/Desktop/TFM-IA-DATA/entrenamiento_telco/reporte_validacion_umbral_telco.md`
- JSON: `/Users/paolareguera/Desktop/TFM-IA-DATA/entrenamiento_telco/reporte_validacion_umbral_telco.json`
- Configuracion de umbral: `/Users/paolareguera/Desktop/TFM-IA-DATA/entrenamiento_telco/telco_threshold_config.json`

Resultado principal:

- Umbral recomendado: `0.32`
- F1 en test con umbral 0.50: `0.604046`
- F1 en test con umbral 0.32: `0.616253`
- Recall en test con umbral 0.50: `0.558824`
- Recall en test con umbral 0.32: `0.729947`

El umbral se selecciono usando predicciones out-of-fold de train y se evaluo despues en test, evitando seleccionar el umbral con informacion del conjunto de prueba.
"""
    CLEAN_DATASET.with_name("reporte_entrenamiento_telco.md").write_text(md, encoding="utf-8")


if __name__ == "__main__":
    main()
