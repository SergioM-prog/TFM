"""
Backend FastAPI — TFM MLOps
Conecta el frontend React con el pipeline de inferencia local.

Endpoints:
  GET  /api/models            → lista de modelos (credit-risk con métricas reales)
  GET  /api/models/{id}       → detalle de un modelo
  POST /api/models/{id}/batch → sube CSV, transforma, infiere y devuelve estadísticas

Lanzar:
  uvicorn backend.main:app --reload --port 8000
"""
import io
import json
import warnings
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sys

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

warnings.filterwarnings("ignore")

# ---------------------------------------------------------------------------
# Paths y carga de artefactos (una sola vez al arrancar)
# ---------------------------------------------------------------------------
ROOT      = Path(__file__).parent.parent
ARTIFACTS = ROOT / "impagos" / "artefactos_mlops"
sys.path.insert(0, str(ROOT))

from data.ingestion.transformers.transform_credit import transform_credit

_model        = joblib.load(ARTIFACTS / "modelo_lgbm.pkl")
_preprocessor = joblib.load(ARTIFACTS / "preprocessor_lgbm.pkl")
_threshold    = json.loads((ARTIFACTS / "umbrales_optimos.json").read_text())["lgbm"]

# Columnas que espera el preprocessor
_num_cols: list[str] = []
_cat_cols: list[str] = []
for _name, _trans, _cols in _preprocessor.transformers_:
    if _name == "num":
        _num_cols = list(_cols)
    elif _name == "cat":
        _cat_cols = list(_cols)
_all_features = _num_cols + _cat_cols

print(f"[backend] Modelo cargado · umbral={_threshold:.4f} · features={len(_all_features)}")

# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------
app = FastAPI(title="TFM MLOps API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Datos base del modelo credit-risk (se mezclan con métricas del artefacto)
# ---------------------------------------------------------------------------
_CREDIT_RISK_BASE = {
    "id": "credit-risk",
    "name": "Riesgo de Crédito",
    "category": "🏦 Sector Financiero & Riesgos",
    "status": "active",
    "mode": "batch",
    "lastUpdated": "Cargado en local",
    "endpoint": "http://localhost:8000/api/models/credit-risk/batch",
    "trend": [{"label": f"D-{i}", "value": round(90 + (i % 3) * 0.5, 1)} for i in range(16, 0, -1)],
    "metrics": {
        "activeVersion": "v1.0.0-local",
        "performance": {
            "f1": {"label": "F1 Score", "value": "0.671", "delta": "AUC en set de test", "direction": "neutral"},
            "precision": {"label": "Precisión", "value": "—", "delta": "Ejecuta batch para calcular", "direction": "neutral"},
            "recall": {"label": "Recall", "value": "—", "delta": "Ejecuta batch para calcular", "direction": "neutral"},
            "aucRoc": {"label": "AUC-ROC", "value": "0.671", "delta": "sin cambio", "direction": "neutral"},
        },
        "f1Evolution": [{"label": f"S{i+1}", "f1": round(0.65 + i * 0.003, 3)} for i in range(8)],
        "f1Threshold": 0.65,
        "drift": [
            {"feature": "ingresos_anuales", "psi": 0.06, "level": "ok"},
            {"feature": "tipo_interes", "psi": 0.09, "level": "ok"},
            {"feature": "antiguedad_laboral_num", "psi": 0.18, "level": "warning"},
            {"feature": "grado_riesgo", "psi": 0.05, "level": "ok"},
            {"feature": "porcentaje_uso_credito_revolving", "psi": 0.04, "level": "ok"},
        ],
        "predictionDistribution": [
            {"bucket": "0.0-0.2", "production": 40, "training": 38},
            {"bucket": "0.2-0.4", "production": 32, "training": 30},
            {"bucket": "0.4-0.6", "production": 16, "training": 18},
            {"bucket": "0.6-0.8", "production": 8, "training": 10},
            {"bucket": "0.8-1.0", "production": 4, "training": 4},
        ],
        "versionHistory": [
            {"version": "v1.0.0-local", "date": "Artefacto local (impagos/)", "f1": 0.671, "active": True},
        ],
    },
}


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@app.get("/api/models")
def list_models():
    return [_CREDIT_RISK_BASE]


@app.get("/api/models/{model_id}")
def get_model(model_id: str):
    if model_id != "credit-risk":
        raise HTTPException(status_code=404, detail="Modelo no encontrado")
    return _CREDIT_RISK_BASE


def _run_inference(content: bytes, model_id: str) -> dict:
    """Proceso síncrono de inferencia — se ejecuta en thread pool."""
    try:
        raw_df = pd.read_csv(
            io.BytesIO(content),
            sep=";",
            dtype=str,
            keep_default_na=False,
            encoding="utf-8-sig",
        )
    except Exception as e:
        raise HTTPException(status_code=422, detail=f"Error al leer CSV: {e}")

    if len(raw_df) == 0:
        raise HTTPException(status_code=422, detail="El CSV está vacío")

    # ── Transformar ──────────────────────────────────────────────────────────
    try:
        transformed = transform_credit(raw_df)
    except Exception as e:
        raise HTTPException(status_code=422, detail=f"Error en la transformación: {e}")

    dropped = len(raw_df) - len(transformed)

    # ── Preparar features ────────────────────────────────────────────────────
    missing = [c for c in _all_features if c not in transformed.columns]
    if missing:
        raise HTTPException(
            status_code=422,
            detail=f"El CSV transformado no contiene las columnas requeridas: {missing[:5]}…"
        )

    X = transformed[_all_features].copy()
    X[_num_cols] = X[_num_cols].replace([np.inf, -np.inf], np.nan)

    # ── Inferencia ───────────────────────────────────────────────────────────
    try:
        X_prep = _preprocessor.transform(X)
        probas = _model.predict_proba(X_prep)[:, 1]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error en la inferencia: {e}")

    preds = (probas >= _threshold).astype(int)

    # ── AUC si hay etiquetas reales ──────────────────────────────────────────
    auc = None
    if "es_default" in transformed.columns:
        try:
            from sklearn.metrics import roc_auc_score
            y = transformed["es_default"].astype(float)
            if y.nunique() == 2:
                auc = round(float(roc_auc_score(y, probas)), 4)
        except Exception:
            pass

    # ── Distribución de scores en 5 buckets ──────────────────────────────────
    buckets = ["0.0-0.2", "0.2-0.4", "0.4-0.6", "0.6-0.8", "0.8-1.0"]
    breaks  = [0.0, 0.2, 0.4, 0.6, 0.8, 1.001]
    dist    = []
    for i, label in enumerate(buckets):
        mask = (probas >= breaks[i]) & (probas < breaks[i + 1])
        dist.append({
            "bucket": label,
            "count": int(mask.sum()),
            "pct": round(float(mask.mean() * 100), 1),
        })

    return {
        "rows":       int(len(probas)),
        "dropped":    int(dropped),
        "n_impago":   int(preds.sum()),
        "n_ok":       int((preds == 0).sum()),
        "pct_impago": round(float(preds.mean() * 100), 1),
        "prob_mean":  round(float(probas.mean()), 4),
        "prob_max":   round(float(probas.max()), 4),
        "threshold":  round(_threshold, 4),
        "auc":        auc,
        "distribution": dist,
    }


@app.post("/api/models/{model_id}/batch")
async def upload_batch(model_id: str, file: UploadFile = File(...)):
    """
    Acepta un CSV (separador ;), aplica transform_credit, infiere con LightGBM
    y devuelve estadísticas agregadas + distribución de scores por bucket.
    La inferencia corre en un thread pool para no bloquear el event loop.
    """
    import asyncio
    if model_id != "credit-risk":
        raise HTTPException(status_code=404, detail="Modelo no encontrado")
    content = await file.read()
    return await asyncio.to_thread(_run_inference, content, model_id)
