"""
Backend FastAPI — TFM MLOps
Endpoints:
  GET  /api/models            → lista de modelos
  GET  /api/models/{id}       → detalle de un modelo
  POST /api/models/{id}/batch → sube CSV, transforma, infiere, devuelve estadísticas

Champion desde Vertex AI Model Registry (producción) o artefactos locales (desarrollo).
  Cloud Run : GCP_PROJECT + MODEL_DISPLAY_NAME → descarga champion al arrancar
  Local     : USE_LOCAL_ARTIFACTS=true          → usa impagos/artefactos_mlops/
"""
import io
import json
import os
import tempfile
import warnings
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sys

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

warnings.filterwarnings("ignore")

# ── Configuración ─────────────────────────────────────────────────────────────
ROOT               = Path(__file__).parent.parent
GCP_PROJECT        = os.getenv("GCP_PROJECT", "tfm-ms-497614")
GCP_REGION         = os.getenv("GCP_REGION", "europe-west1")
MODEL_DISPLAY_NAME = os.getenv("MODEL_DISPLAY_NAME", "impago-credito-lgbm")
USE_LOCAL          = os.getenv("USE_LOCAL_ARTIFACTS", "false").lower() == "true"

# ── Import transform_credit (local package o copia plana en Docker) ───────────
sys.path.insert(0, str(ROOT))
try:
    from data.ingestion.transformers.transform_credit import transform_credit
except ImportError:
    from transform_credit import transform_credit  # type: ignore


# ── Carga de artefactos ────────────────────────────────────────────────────────

def _download_champion_from_registry() -> Path | None:
    """Descarga los artefactos del modelo champion desde Vertex AI → directorio tmp."""
    from google.cloud import aiplatform, storage

    aiplatform.init(project=GCP_PROJECT, location=GCP_REGION)
    versions = aiplatform.Model.list(
        filter=f'display_name="{MODEL_DISPLAY_NAME}"',
        project=GCP_PROJECT,
        location=GCP_REGION,
    )
    champion = next(
        (m for m in versions if "champion" in (m.version_aliases or [])),
        None,
    )
    if champion is None:
        print(f"[backend] No hay champion en el registry para '{MODEL_DISPLAY_NAME}'")
        return None

    artifact_uri = champion.artifact_uri.rstrip("/")
    bucket_name, prefix = artifact_uri.replace("gs://", "").split("/", 1)

    gcs     = storage.Client(project=GCP_PROJECT)
    bucket  = gcs.bucket(bucket_name)
    tmp_dir = Path(tempfile.mkdtemp())

    files = ["model.pkl", "preprocessor.pkl", "feature_names.pkl", "optimal_threshold.json"]
    for fname in files:
        blob = bucket.blob(f"{prefix}/{fname}")
        if blob.exists():
            blob.download_to_filename(tmp_dir / fname)
        else:
            print(f"[backend] Artefacto no encontrado en registry: {fname}")

    print(f"[backend] Champion '{MODEL_DISPLAY_NAME}' v{champion.version_id} descargado "
          f"(AUC={champion.labels.get('roc_auc', 'N/A')})")
    return tmp_dir


def _load_artifacts():
    """
    Carga modelo, preprocessor y umbral.
    Orden de prioridad:
      1. Vertex AI Model Registry  (Cloud Run — USE_LOCAL_ARTIFACTS=false)
      2. Artefactos locales        (dev local — USE_LOCAL_ARTIFACTS=true)
    En Cloud Run: si no hay champion aún, el servidor arranca igualmente
    y devuelve HTTP 503 en los endpoints de inferencia.
    """
    if USE_LOCAL:
        ARTIFACTS    = ROOT / "impagos" / "artefactos_mlops"
        model        = joblib.load(ARTIFACTS / "modelo_lgbm.pkl")
        preprocessor = joblib.load(ARTIFACTS / "preprocessor_lgbm.pkl")
        threshold    = json.loads((ARTIFACTS / "umbrales_optimos.json").read_text())["lgbm"]
        return model, preprocessor, threshold, "local"

    # Cloud Run: intentar registry, arrancar aunque no haya champion
    try:
        tmp = _download_champion_from_registry()
        if tmp and (tmp / "model.pkl").exists() and (tmp / "preprocessor.pkl").exists():
            model        = joblib.load(tmp / "model.pkl")
            preprocessor = joblib.load(tmp / "preprocessor.pkl")
            thr_file     = tmp / "optimal_threshold.json"
            threshold    = json.loads(thr_file.read_text())["lgbm"] if thr_file.exists() else 0.5
            return model, preprocessor, threshold, "registry"
    except Exception as exc:
        print(f"[backend] Error cargando desde registry: {exc}.")

    # Sin modelo — el servidor arranca pero las inferencias devuelven 503
    print("[backend] Sin champion en el registry. Las inferencias retornarán 503 hasta que el "
          "training pipeline complete y el modelo sea promovido a champion.")
    return None, None, None, "unavailable"


_model, _preprocessor, _threshold, _source = _load_artifacts()

# Columnas esperadas por el preprocessor (vacías si no hay modelo todavía)
_num_cols: list[str] = []
_cat_cols: list[str] = []
if _preprocessor is not None:
    for _name, _trans, _cols in _preprocessor.transformers_:
        if _name == "num":
            _num_cols = list(_cols)
        elif _name == "cat":
            _cat_cols = list(_cols)
_all_features = _num_cols + _cat_cols

if _source == "unavailable":
    print("[backend] Sin modelo disponible — el servicio arranca y devolverá 503 en inferencia")
else:
    print(f"[backend] Modelo cargado · fuente={_source} · umbral={_threshold:.4f} · "
          f"features={len(_all_features)}")


# ── App ────────────────────────────────────────────────────────────────────────
app = FastAPI(title="TFM MLOps API", version="0.2.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Datos del modelo en el catálogo ────────────────────────────────────────────
_CREDIT_RISK_BASE = {
    "id": "credit-risk",
    "name": "Riesgo de Crédito",
    "category": "🏦 Sector Financiero & Riesgos",
    "status": "active",
    "mode": "batch",
    "lastUpdated": f"Cargado desde {_source}",
    "endpoint": f"https://tfm-backend-*.run.app/api/models/credit-risk/batch"
                if _source == "registry"
                else "http://localhost:8000/api/models/credit-risk/batch",
    "trend": [{"label": f"D-{i}", "value": round(90 + (i % 3) * 0.5, 1)} for i in range(16, 0, -1)],
    "metrics": {
        "activeVersion": "champion" if _source == "registry" else "v1.0.0-local",
        "performance": {
            "f1":        {"label": "F1 Score",   "value": "0.671", "delta": "AUC en set de test", "direction": "neutral"},
            "precision": {"label": "Precisión",  "value": "—",     "delta": "Ejecuta batch para calcular", "direction": "neutral"},
            "recall":    {"label": "Recall",     "value": "—",     "delta": "Ejecuta batch para calcular", "direction": "neutral"},
            "aucRoc":    {"label": "AUC-ROC",    "value": "0.671", "delta": "sin cambio", "direction": "neutral"},
        },
        "f1Evolution":   [{"label": f"S{i+1}", "f1": round(0.65 + i * 0.003, 3)} for i in range(8)],
        "f1Threshold":   0.65,
        "drift": [
            {"feature": "ingresos_anuales",                  "psi": 0.06, "level": "ok"},
            {"feature": "tipo_interes",                      "psi": 0.09, "level": "ok"},
            {"feature": "antiguedad_laboral_num",            "psi": 0.18, "level": "warning"},
            {"feature": "grado_riesgo",                      "psi": 0.05, "level": "ok"},
            {"feature": "porcentaje_uso_credito_revolving",  "psi": 0.04, "level": "ok"},
        ],
        "predictionDistribution": [
            {"bucket": "0.0-0.2", "production": 40, "training": 38},
            {"bucket": "0.2-0.4", "production": 32, "training": 30},
            {"bucket": "0.4-0.6", "production": 16, "training": 18},
            {"bucket": "0.6-0.8", "production": 8,  "training": 10},
            {"bucket": "0.8-1.0", "production": 4,  "training": 4},
        ],
        "versionHistory": [
            {"version": "champion" if _source == "registry" else "v1.0.0-local",
             "date": f"Vertex AI Registry ({MODEL_DISPLAY_NAME})" if _source == "registry"
                     else "Artefacto local (impagos/)",
             "f1": 0.671, "active": True},
        ],
    },
}


# ── Endpoints ──────────────────────────────────────────────────────────────────

@app.get("/api/models")
def list_models():
    return [_CREDIT_RISK_BASE]


@app.get("/api/models/{model_id}")
def get_model(model_id: str):
    if model_id != "credit-risk":
        raise HTTPException(status_code=404, detail="Modelo no encontrado")
    return _CREDIT_RISK_BASE


def _run_inference(content: bytes) -> dict:
    if _model is None:
        raise HTTPException(
            status_code=503,
            detail="Modelo no disponible. El training pipeline aún no ha completado "
                   "o el champion aún no ha sido promovido en el registry.",
        )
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

    try:
        transformed = transform_credit(raw_df)
    except Exception as e:
        raise HTTPException(status_code=422, detail=f"Error en la transformación: {e}")

    dropped = len(raw_df) - len(transformed)

    missing = [c for c in _all_features if c not in transformed.columns]
    if missing:
        raise HTTPException(
            status_code=422,
            detail=f"Columnas requeridas no encontradas: {missing[:5]}…",
        )

    X = transformed[_all_features].copy()
    X[_num_cols] = X[_num_cols].replace([np.inf, -np.inf], np.nan)

    try:
        X_prep  = _preprocessor.transform(X)
        probas  = _model.predict_proba(X_prep)[:, 1]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error en la inferencia: {e}")

    preds = (probas >= _threshold).astype(int)

    auc = None
    if "es_default" in transformed.columns:
        try:
            from sklearn.metrics import roc_auc_score
            y = transformed["es_default"].astype(float)
            if y.nunique() == 2:
                auc = round(float(roc_auc_score(y, probas)), 4)
        except Exception:
            pass

    buckets = ["0.0-0.2", "0.2-0.4", "0.4-0.6", "0.6-0.8", "0.8-1.0"]
    breaks  = [0.0, 0.2, 0.4, 0.6, 0.8, 1.001]
    dist = [
        {
            "bucket": label,
            "count": int(((probas >= breaks[i]) & (probas < breaks[i + 1])).sum()),
            "pct":   round(float(((probas >= breaks[i]) & (probas < breaks[i + 1])).mean() * 100), 1),
        }
        for i, label in enumerate(buckets)
    ]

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
        "model_source": _source,
    }


@app.post("/api/models/{model_id}/batch")
async def upload_batch(model_id: str, file: UploadFile = File(...)):
    import asyncio
    if model_id != "credit-risk":
        raise HTTPException(status_code=404, detail="Modelo no encontrado")
    content = await file.read()
    return await asyncio.to_thread(_run_inference, content)
