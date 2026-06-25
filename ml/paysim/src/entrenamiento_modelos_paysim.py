"""
Entrenamiento y comparacion inicial de modelos para fraude PaySim.

Modelos:
- Logistic Regression con class_weight="balanced"
- Random Forest con class_weight="balanced" y parametros controlados
- Gradient Boosting de scikit-learn

No usa isFlaggedFraud, nameOrig ni nameDest. No aplica oversampling ni
undersampling para balanceo; solo usa una muestra controlada de entrenamiento
para mantener el tiempo de ejecucion razonable, conservando todos los fraudes
del split train y muestreando no fraude de forma reproducible.
"""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Tuple

import joblib
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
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
from sklearn.utils.class_weight import compute_sample_weight


BASE_DIR = Path(__file__).resolve().parent
CLEAN_DATASET = BASE_DIR / "paysim_clean_initial.csv"
BEST_MODEL_PATH = BASE_DIR / "best_paysim_fraud_model.joblib"
REPORT_JSON = BASE_DIR / "reporte_entrenamiento_modelos_paysim.json"
REPORT_MD = BASE_DIR / "reporte_entrenamiento_modelos_paysim.md"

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
MAX_NON_FRAUD_TRAIN_SAMPLE = 200_000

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


def format_int(value: int) -> str:
    return f"{value:,}".replace(",", ".")


def format_float(value: float) -> str:
    return f"{value:.6f}"


def build_preprocessor() -> ColumnTransformer:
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
                    sparse_output=False,
                ),
            ),
        ]
    )

    return ColumnTransformer(
        transformers=[
            ("numeric", numeric_transformer, NUMERIC_FEATURES),
            ("categorical", categorical_transformer, CATEGORICAL_FEATURES),
        ],
        remainder="drop",
        verbose_feature_names_out=True,
    )


def build_model_pipelines() -> Dict[str, Pipeline]:
    return {
        "Logistic Regression": Pipeline(
            steps=[
                ("preprocessor", build_preprocessor()),
                (
                    "classifier",
                    LogisticRegression(
                        class_weight="balanced",
                        max_iter=500,
                        solver="lbfgs",
                        random_state=RANDOM_STATE,
                    ),
                ),
            ]
        ),
        "Random Forest": Pipeline(
            steps=[
                ("preprocessor", build_preprocessor()),
                (
                    "classifier",
                    RandomForestClassifier(
                        n_estimators=80,
                        max_depth=12,
                        min_samples_leaf=10,
                        max_features="sqrt",
                        class_weight="balanced",
                        n_jobs=-1,
                        random_state=RANDOM_STATE,
                    ),
                ),
            ]
        ),
        "Gradient Boosting": Pipeline(
            steps=[
                ("preprocessor", build_preprocessor()),
                (
                    "classifier",
                    GradientBoostingClassifier(
                        n_estimators=80,
                        learning_rate=0.05,
                        max_depth=3,
                        subsample=0.8,
                        random_state=RANDOM_STATE,
                    ),
                ),
            ]
        ),
    }


def validate_schema(df: pd.DataFrame) -> None:
    received_columns = list(df.columns)
    if received_columns != EXPECTED_COLUMNS:
        raise ValueError(
            "El dataset limpio no tiene el esquema esperado. "
            f"Esperado={EXPECTED_COLUMNS}; recibido={received_columns}"
        )


def make_training_sample(
    X_train: pd.DataFrame,
    y_train: pd.Series,
) -> Tuple[pd.DataFrame, pd.Series, Dict]:
    train_data = X_train.copy()
    train_data[TARGET_COLUMN] = y_train.values

    fraud = train_data[train_data[TARGET_COLUMN] == 1]
    non_fraud = train_data[train_data[TARGET_COLUMN] == 0]

    sampled_non_fraud = non_fraud.sample(
        n=min(MAX_NON_FRAUD_TRAIN_SAMPLE, len(non_fraud)),
        random_state=RANDOM_STATE,
    )

    sampled = (
        pd.concat([fraud, sampled_non_fraud], axis=0)
        .sample(frac=1.0, random_state=RANDOM_STATE)
        .reset_index(drop=True)
    )

    y_sample = sampled[TARGET_COLUMN]
    X_sample = sampled.drop(columns=[TARGET_COLUMN])

    sample_info = {
        "sampling_used_for_training_runtime": True,
        "sampling_type": "all_train_frauds_plus_reproducible_non_fraud_sample",
        "train_rows_full": int(len(X_train)),
        "train_frauds_full": int((y_train == 1).sum()),
        "train_non_frauds_full": int((y_train == 0).sum()),
        "train_rows_used": int(len(X_sample)),
        "train_frauds_used": int((y_sample == 1).sum()),
        "train_non_frauds_used": int((y_sample == 0).sum()),
        "max_non_fraud_train_sample": MAX_NON_FRAUD_TRAIN_SAMPLE,
    }
    return X_sample, y_sample, sample_info


def predict_scores(model: Pipeline, X_test: pd.DataFrame) -> List[float]:
    if hasattr(model.named_steps["classifier"], "predict_proba"):
        return model.predict_proba(X_test)[:, 1]
    return model.decision_function(X_test)


def evaluate_model(
    model_name: str,
    model: Pipeline,
    X_test: pd.DataFrame,
    y_test: pd.Series,
    elapsed_seconds: float,
) -> Dict:
    y_pred = model.predict(X_test)
    y_score = predict_scores(model, X_test)
    matrix = confusion_matrix(y_test, y_pred, labels=[0, 1])
    report = classification_report(y_test, y_pred, digits=6, zero_division=0)

    return {
        "model": model_name,
        "precision": float(precision_score(y_test, y_pred, zero_division=0)),
        "recall": float(recall_score(y_test, y_pred, zero_division=0)),
        "f1": float(f1_score(y_test, y_pred, zero_division=0)),
        "roc_auc": float(roc_auc_score(y_test, y_score)),
        "pr_auc_average_precision": float(average_precision_score(y_test, y_score)),
        "confusion_matrix_labels": [0, 1],
        "confusion_matrix": matrix.tolist(),
        "classification_report": report,
        "elapsed_seconds": elapsed_seconds,
    }


def select_best_model(results: List[Dict]) -> Dict:
    return max(
        results,
        key=lambda item: (
            item["pr_auc_average_precision"],
            item["f1"],
            item["recall"],
        ),
    )


def print_model_details(result: Dict) -> None:
    print("\n" + "=" * 90)
    print(result["model"])
    print("=" * 90)
    print("Matriz de confusion [labels: 0, 1]:")
    print(result["confusion_matrix"])
    print("\nClassification report:")
    print(result["classification_report"])


def print_comparison_table(results: List[Dict]) -> None:
    print("\nTabla comparativa final")
    print(
        f"{'Modelo':<24} {'Precision':>10} {'Recall':>10} {'F1':>10} "
        f"{'ROC-AUC':>10} {'PR-AUC':>10}"
    )
    for result in results:
        print(
            f"{result['model']:<24} "
            f"{result['precision']:>10.6f} "
            f"{result['recall']:>10.6f} "
            f"{result['f1']:>10.6f} "
            f"{result['roc_auc']:>10.6f} "
            f"{result['pr_auc_average_precision']:>10.6f}"
        )


def build_markdown_report(summary: Dict) -> str:
    table_rows = "\n".join(
        "| {model} | {precision} | {recall} | {f1} | {roc_auc} | {pr_auc} |".format(
            model=result["model"],
            precision=format_float(result["precision"]),
            recall=format_float(result["recall"]),
            f1=format_float(result["f1"]),
            roc_auc=format_float(result["roc_auc"]),
            pr_auc=format_float(result["pr_auc_average_precision"]),
        )
        for result in summary["results"]
    )

    return f"""# Reporte de entrenamiento inicial - PaySim

Dataset: `{summary['input_dataset']}`

Fecha de ejecucion UTC: `{summary['execution_utc']}`

## Variables

- Target: `{summary['target_column']}`
- Features: `{', '.join(summary['feature_columns'])}`
- Numericas: `{', '.join(summary['numeric_features'])}`
- Categoricas: `{', '.join(summary['categorical_features'])}`

## Split

- `test_size`: {summary['test_size']}
- `random_state`: {summary['random_state']}
- `stratify`: `y`
- Train completo: {format_int(summary['sample_info']['train_rows_full'])} filas
- Test completo: {format_int(summary['test_rows'])} filas

## Muestra de entrenamiento

Se uso una muestra controlada de entrenamiento por tiempo de ejecucion:

- Fraudes de train conservados: {format_int(summary['sample_info']['train_frauds_used'])}
- No fraude de train usado: {format_int(summary['sample_info']['train_non_frauds_used'])}
- Total usado para entrenar: {format_int(summary['sample_info']['train_rows_used'])}

El test se evaluo completo. No se uso `isFlaggedFraud`, `nameOrig` ni `nameDest`.

## Tabla comparativa

| Modelo | Precision | Recall | F1 | ROC-AUC | PR-AUC |
| --- | ---: | ---: | ---: | ---: | ---: |
{table_rows}

## Mejor modelo

- Modelo seleccionado: `{summary['best_model']['model']}`
- Criterio: mayor PR-AUC, usando F1 y Recall como desempate.
- Justificacion: PR-AUC es mas informativa que Accuracy en un problema con fraude extremadamente desbalanceado.
- Archivo guardado: `{summary['best_model_path']}`

## Riesgos y notas MLOps

- La muestra de entrenamiento acelera la comparacion inicial; antes de produccion conviene reentrenar el ganador con mas datos o con una estrategia de validacion temporal.
- El preprocesador se ajusta dentro del `Pipeline`, evitando leakage del test.
- `isFlaggedFraud` sigue excluida por posible leakage operacional.
- No se aplico oversampling ni undersampling para balanceo de clase.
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

    X_train_used, y_train_used, sample_info = make_training_sample(X_train, y_train)
    model_pipelines = build_model_pipelines()
    fitted_models: Dict[str, Pipeline] = {}
    results: List[Dict] = []

    sample_weight_balanced = compute_sample_weight(
        class_weight="balanced",
        y=y_train_used,
    )

    for model_name, model in model_pipelines.items():
        print(f"\nEntrenando {model_name}...")
        start_time = time.perf_counter()
        if model_name == "Gradient Boosting":
            model.fit(
                X_train_used,
                y_train_used,
                classifier__sample_weight=sample_weight_balanced,
            )
        else:
            model.fit(X_train_used, y_train_used)
        elapsed_seconds = time.perf_counter() - start_time

        result = evaluate_model(model_name, model, X_test, y_test, elapsed_seconds)
        results.append(result)
        fitted_models[model_name] = model
        print_model_details(result)

    print_comparison_table(results)

    best_result = select_best_model(results)
    best_model = fitted_models[best_result["model"]]
    joblib.dump(best_model, BEST_MODEL_PATH)

    transformed_feature_names = (
        best_model.named_steps["preprocessor"].get_feature_names_out().tolist()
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
        "test_rows": int(len(X_test)),
        "test_frauds": int((y_test == 1).sum()),
        "test_non_frauds": int((y_test == 0).sum()),
        "sample_info": sample_info,
        "results": results,
        "best_model": best_result,
        "best_model_path": str(BEST_MODEL_PATH),
        "best_model_feature_names": transformed_feature_names,
    }

    REPORT_JSON.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    REPORT_MD.write_text(build_markdown_report(summary), encoding="utf-8")

    print("\nMejor modelo seleccionado:")
    print(
        f"{best_result['model']} "
        f"(PR-AUC={best_result['pr_auc_average_precision']:.6f}, "
        f"F1={best_result['f1']:.6f}, Recall={best_result['recall']:.6f})"
    )
    print(f"Modelo guardado en: {BEST_MODEL_PATH}")


if __name__ == "__main__":
    main()
