from __future__ import annotations

import json

import joblib
import pandas as pd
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
from sklearn.model_selection import StratifiedKFold, cross_validate, cross_val_predict
from sklearn.pipeline import Pipeline

from telco_artifacts import (
    CATEGORICAL_FEATURES,
    CLEAN_DATASET,
    MODEL_PATH,
    NUMERIC_FEATURES,
    TARGET_COLUMN,
    build_preprocessor,
    now_utc,
    split_xy,
    write_json,
)


def build_model_pipeline(model) -> Pipeline:
    return Pipeline(
        steps=[
            ("preprocessor", build_preprocessor()),
            ("classifier", model),
        ]
    )


def metrics_at_threshold(y_true, y_proba, threshold: float) -> dict:
    y_pred = (y_proba >= threshold).astype(int)
    return {
        "threshold": float(threshold),
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "precision": float(precision_score(y_true, y_pred, zero_division=0)),
        "recall": float(recall_score(y_true, y_pred, zero_division=0)),
        "f1": float(f1_score(y_true, y_pred, zero_division=0)),
        "roc_auc": float(roc_auc_score(y_true, y_proba)),
        "confusion_matrix_labels": [0, 1],
        "confusion_matrix": confusion_matrix(y_true, y_pred).tolist(),
        "classification_report": classification_report(
            y_true, y_pred, target_names=["No", "Yes"], digits=6, zero_division=0
        ),
    }


def main() -> None:
    execution_utc = now_utc()
    df = pd.read_csv(CLEAN_DATASET)
    x_train, x_test, y_train, y_test = split_xy(df)

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    scoring = {
        "accuracy": "accuracy",
        "precision": "precision",
        "recall": "recall",
        "f1": "f1",
        "roc_auc": "roc_auc",
    }
    candidates = {
        "Logistic Regression": build_model_pipeline(
            LogisticRegression(max_iter=1000, random_state=42)
        ),
        "Random Forest": build_model_pipeline(RandomForestClassifier(random_state=42)),
        "Gradient Boosting": build_model_pipeline(GradientBoostingClassifier(random_state=42)),
    }

    cv_results = []
    for model_name, pipeline in candidates.items():
        scores = cross_validate(
            pipeline,
            x_train,
            y_train,
            cv=cv,
            scoring=scoring,
            n_jobs=None,
            return_train_score=False,
        )
        cv_results.append(
            {
                "model": model_name,
                "folds": 5,
                "accuracy_mean": float(scores["test_accuracy"].mean()),
                "accuracy_std": float(scores["test_accuracy"].std()),
                "precision_mean": float(scores["test_precision"].mean()),
                "precision_std": float(scores["test_precision"].std()),
                "recall_mean": float(scores["test_recall"].mean()),
                "recall_std": float(scores["test_recall"].std()),
                "f1_mean": float(scores["test_f1"].mean()),
                "f1_std": float(scores["test_f1"].std()),
                "roc_auc_mean": float(scores["test_roc_auc"].mean()),
                "roc_auc_std": float(scores["test_roc_auc"].std()),
            }
        )
    cv_results = sorted(
        cv_results,
        key=lambda item: (item["f1_mean"], item["roc_auc_mean"], item["recall_mean"]),
        reverse=True,
    )

    threshold_pipeline = build_model_pipeline(
        LogisticRegression(max_iter=1000, random_state=42)
    )
    train_oof_proba = cross_val_predict(
        threshold_pipeline,
        x_train,
        y_train,
        cv=cv,
        method="predict_proba",
    )[:, 1]

    threshold_grid = [round(value / 100, 2) for value in range(10, 91)]
    threshold_results_train = [
        metrics_at_threshold(y_train, train_oof_proba, threshold)
        for threshold in threshold_grid
    ]
    threshold_results_train = sorted(
        threshold_results_train,
        key=lambda item: (item["f1"], item["roc_auc"], item["recall"]),
        reverse=True,
    )
    best_threshold_train = threshold_results_train[0]

    existing_best_model = joblib.load(MODEL_PATH)
    test_proba = existing_best_model.predict_proba(x_test)[:, 1]
    default_threshold_test = metrics_at_threshold(y_test, test_proba, 0.5)
    optimized_threshold_test = metrics_at_threshold(
        y_test, test_proba, best_threshold_train["threshold"]
    )

    payload = {
        "execution_utc": execution_utc,
        "input_dataset": str(CLEAN_DATASET),
        "target_column": TARGET_COLUMN,
        "numeric_features": NUMERIC_FEATURES,
        "categorical_features": CATEGORICAL_FEATURES,
        "excluded_from_x": ["customerID", TARGET_COLUMN],
        "train_rows": int(x_train.shape[0]),
        "test_rows": int(x_test.shape[0]),
        "cv_strategy": {
            "type": "StratifiedKFold",
            "n_splits": 5,
            "shuffle": True,
            "random_state": 42,
            "scope": "train only",
        },
        "cross_validation_results": cv_results,
        "threshold_optimization": {
            "model": "Logistic Regression",
            "selection_metric": "f1",
            "threshold_grid": threshold_grid,
            "selection_data": "train out-of-fold probabilities",
            "best_threshold_from_train_oof": best_threshold_train,
            "top_10_thresholds_train_oof": threshold_results_train[:10],
            "test_metrics_default_threshold_0_50": default_threshold_test,
            "test_metrics_optimized_threshold": optimized_threshold_test,
        },
        "model_path_evaluated": str(MODEL_PATH),
        "methodological_note": "El umbral se selecciona con predicciones out-of-fold en train; test se usa solo para evaluacion final del umbral elegido.",
    }
    report_json = CLEAN_DATASET.with_name("reporte_validacion_umbral_telco.json")
    write_json(report_json, payload)
    threshold_config = {
        "model_path": str(MODEL_PATH),
        "positive_class": 1,
        "positive_label": "Yes",
        "recommended_threshold": best_threshold_train["threshold"],
        "selection_metric": "f1",
        "selection_data": "train out-of-fold probabilities",
        "test_metrics_at_recommended_threshold": {
            "accuracy": optimized_threshold_test["accuracy"],
            "precision": optimized_threshold_test["precision"],
            "recall": optimized_threshold_test["recall"],
            "f1": optimized_threshold_test["f1"],
            "roc_auc": optimized_threshold_test["roc_auc"],
            "confusion_matrix": optimized_threshold_test["confusion_matrix"],
        },
    }
    write_json(CLEAN_DATASET.with_name("telco_threshold_config.json"), threshold_config)

    cv_rows = "\n".join(
        "| {model} | {accuracy_mean:.6f} ± {accuracy_std:.6f} | "
        "{precision_mean:.6f} ± {precision_std:.6f} | "
        "{recall_mean:.6f} ± {recall_std:.6f} | "
        "{f1_mean:.6f} ± {f1_std:.6f} | "
        "{roc_auc_mean:.6f} ± {roc_auc_std:.6f} |".format(**result)
        for result in cv_results
    )
    top_threshold_rows = "\n".join(
        "| {threshold:.2f} | {accuracy:.6f} | {precision:.6f} | {recall:.6f} | {f1:.6f} |".format(
            **result
        )
        for result in threshold_results_train[:10]
    )

    md = f"""# Reporte de validacion cruzada y optimizacion de umbral - Telco Customer Churn

Dataset: `{CLEAN_DATASET}`

Fecha de ejecucion UTC: `{execution_utc}`

## Objetivo

Mejorar la evaluacion del pipeline Telco sin redisenar el flujo existente:

1. Validar la estabilidad de los modelos con validacion cruzada estratificada.
2. Optimizar el umbral de decision del modelo seleccionado usando probabilidades out-of-fold de train.
3. Evaluar el umbral elegido en test sin usar test para seleccionarlo.

## Configuracion

- Variable objetivo: `Churn`
- Codificacion de target: `No -> 0`, `Yes -> 1`
- Train: {x_train.shape[0]:,} filas
- Test: {x_test.shape[0]:,} filas
- Validacion cruzada: `StratifiedKFold(n_splits=5, shuffle=True, random_state=42)`
- Modelo para optimizacion de umbral: `Logistic Regression`
- Ruta del modelo evaluado en test: `{MODEL_PATH}`

## Validacion cruzada en train

| Modelo | Accuracy | Precision | Recall | F1 | ROC-AUC |
| --- | ---: | ---: | ---: | ---: | ---: |
{cv_rows}

## Optimizacion de umbral

El umbral se selecciono maximizando F1 sobre predicciones out-of-fold del conjunto train. Esto evita elegir el umbral mirando el conjunto test.

Mejor umbral encontrado en train out-of-fold: `{best_threshold_train['threshold']:.2f}`

### Top 10 umbrales en train out-of-fold

| Umbral | Accuracy | Precision | Recall | F1 |
| --- | ---: | ---: | ---: | ---: |
{top_threshold_rows}

## Evaluacion final en test

| Escenario | Umbral | Accuracy | Precision | Recall | F1 | ROC-AUC |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Baseline | 0.50 | {default_threshold_test['accuracy']:.6f} | {default_threshold_test['precision']:.6f} | {default_threshold_test['recall']:.6f} | {default_threshold_test['f1']:.6f} | {default_threshold_test['roc_auc']:.6f} |
| Umbral optimizado | {optimized_threshold_test['threshold']:.2f} | {optimized_threshold_test['accuracy']:.6f} | {optimized_threshold_test['precision']:.6f} | {optimized_threshold_test['recall']:.6f} | {optimized_threshold_test['f1']:.6f} | {optimized_threshold_test['roc_auc']:.6f} |

### Matriz de confusion con umbral 0.50

`{default_threshold_test['confusion_matrix']}`

### Matriz de confusion con umbral optimizado

`{optimized_threshold_test['confusion_matrix']}`

## Classification report con umbral optimizado

```text
{optimized_threshold_test['classification_report']}
```

## Interpretacion

- La validacion cruzada confirma la comparacion de modelos con una estimacion menos dependiente de un unico split.
- El umbral optimizado prioriza el equilibrio entre precision y recall medido por F1.
- ROC-AUC no cambia al modificar el umbral, porque evalua el ranking de probabilidades, no una frontera binaria concreta.
- Para negocio, este umbral debe revisarse con costes reales de retencion y perdida de cliente antes de produccion.

## Riesgos y control de leakage

- El umbral no se selecciona con test.
- Las transformaciones siguen dentro del `Pipeline`.
- `customerID` y `Churn` permanecen excluidas de `X`.
- La validacion cruzada se ejecuta solo sobre train, preservando test como evaluacion final.

## Artefacto operativo

La configuracion recomendada de umbral queda guardada en:

`{CLEAN_DATASET.with_name("telco_threshold_config.json")}`
"""
    CLEAN_DATASET.with_name("reporte_validacion_umbral_telco.md").write_text(
        md, encoding="utf-8"
    )


if __name__ == "__main__":
    main()
