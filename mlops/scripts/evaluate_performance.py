"""Evalúa el champion de crédito sobre un holdout etiquetado real y escribe las
métricas en ml_monitoring.model_performance (F1/precision/recall/ROC-AUC/accuracy).

Es el productor de la serie de rendimiento del modelo: cada ejecución añade un
punto real (evaluated_at = ahora). Reutilizable / programable.

  python -m mlops.scripts.evaluate_performance --project tfm-ms-497614
"""
import argparse
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from google.cloud import bigquery
from sklearn.metrics import (
    accuracy_score, f1_score, precision_score, recall_score, roc_auc_score,
)

ROOT      = Path(__file__).resolve().parents[2]
ARTIFACTS = ROOT / "impagos" / "artefactos_mlops"
TARGET    = "es_default"
MODEL     = "impago_credito"          # mismo model_name que usa el backend/drift
SRC_TABLE = "impago_credito_ml.df_modelado"
HOLDOUT_N = 100_000                    # muestra determinista para la evaluación


def load_holdout(project: str) -> pd.DataFrame:
    bq = bigquery.Client(project=project)
    # 20% determinista por hash de la fila (sin columna id/fecha en el dataset).
    q = f"""
      SELECT * FROM `{project}.{SRC_TABLE}` t
      WHERE MOD(ABS(FARM_FINGERPRINT(TO_JSON_STRING(t))), 5) = 0
      LIMIT {HOLDOUT_N}
    """
    rows = bq.query(q).result()
    return pd.DataFrame([dict(r) for r in rows])


def main(project: str, model_version: str) -> None:
    model        = joblib.load(ARTIFACTS / "modelo_lgbm.pkl")
    preprocessor = joblib.load(ARTIFACTS / "preprocessor_lgbm.pkl")
    threshold    = json.loads((ARTIFACTS / "umbrales_optimos.json").read_text())["lgbm"]

    df = load_holdout(project)
    y  = df[TARGET].astype(int).to_numpy()
    X  = df.drop(columns=[TARGET])
    X  = X.replace([np.inf, -np.inf], np.nan)

    proba = model.predict_proba(preprocessor.transform(X))[:, 1]
    pred  = (proba >= threshold).astype(int)

    row = {
        "run_id":        uuid.uuid4().hex,
        "model_name":    MODEL,
        "model_version": model_version,
        "evaluated_at":  datetime.now(timezone.utc).isoformat(),
        "n_samples":     int(len(df)),
        "f1_score":      round(float(f1_score(y, pred)), 6),
        "precision":     round(float(precision_score(y, pred)), 6),
        "recall":        round(float(recall_score(y, pred)), 6),
        "roc_auc":       round(float(roc_auc_score(y, proba)), 6),
        "accuracy":      round(float(accuracy_score(y, pred)), 6),
        "alert_triggered": bool(roc_auc_score(y, proba) < 0.75),
        "alert_reason":  None,
    }
    print("Métricas:", {k: row[k] for k in ("f1_score", "precision", "recall", "roc_auc", "accuracy", "n_samples")})

    bq = bigquery.Client(project=project)
    errors = bq.insert_rows_json(f"{project}.ml_monitoring.model_performance", [row])
    if errors:
        raise RuntimeError(f"Error insertando en model_performance: {errors}")
    print(f"Persistida 1 fila en {project}.ml_monitoring.model_performance (run_id={row['run_id']})")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--project", default="tfm-ms-497614")
    p.add_argument("--model-version", default="lgbm-champion")
    a = p.parse_args()
    main(a.project, a.model_version)
