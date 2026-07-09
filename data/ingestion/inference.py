"""Batch scoring for inbound uploads, reusing the credit champion model.

Loads the champion (Vertex AI Model Registry in Cloud Run, or local artifacts
when USE_LOCAL_ARTIFACTS=true) and scores the already-transformed model-ready
rows produced by the inbound ETL. The colleague's decisions are kept intact:
separate ``model.pkl`` and ``preprocessor.pkl``, ``predict_proba`` and the
optimal threshold.

Heavy imports (joblib / numpy / pandas / aiplatform / storage) are done lazily
inside the functions that need them, so the pure record-shaping helper can be
imported and unit-tested without the ML stack installed.
"""
from __future__ import annotations

import json
import logging
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

logger = logging.getLogger(__name__)

GCP_PROJECT = os.getenv("GCP_PROJECT_ID", "tfm-ms-497614")
GCP_REGION = os.getenv("GCP_REGION", "europe-west1")
USE_LOCAL = os.getenv("USE_LOCAL_ARTIFACTS", "false").lower() == "true"

# Champion display name in the Vertex AI Model Registry, per inbound model id.
# Each scores against its own champion (own preprocessor + optimal threshold).
MODEL_DISPLAY_NAMES = {
    "credit": "impago-credito-lgbm",
    "telco": "telco-churn-lgbm",
    "paysim": "paysim-fraud-lgbm",
}
SCORABLE_MODELS = set(MODEL_DISPLAY_NAMES)


def display_name_for(model_id: str) -> str:
    """Registry display name for a model id. Built-ins map explicitly; user-created
    projects (slug) use the convention ``{slug}-lgbm`` (see register_model_to_registry)."""
    return MODEL_DISPLAY_NAMES.get(model_id) or f"{model_id}-lgbm"


def _download_champion_from_registry(display_name: str) -> Path | None:
    """Download the champion artifacts from Vertex AI to a temp dir."""
    from google.cloud import aiplatform, storage

    aiplatform.init(project=GCP_PROJECT, location=GCP_REGION)
    models = aiplatform.Model.list(
        filter=f'display_name="{display_name}"',
        project=GCP_PROJECT,
        location=GCP_REGION,
    )
    if not models:
        logger.warning("No model %r in the registry", display_name)
        return None
    # Model.list() only returns the default version; the champion alias may sit on
    # an older version (e.g. after registering newer challengers). Enumerate all
    # versions to find it, then load that specific version's artifacts.
    resource = models[0].resource_name.split("@")[0]
    champ_vid = next(
        (v.version_id for v in models[0].versioning_registry.list_versions()
         if "champion" in (v.version_aliases or [])),
        None,
    )
    if champ_vid is None:
        logger.warning("No champion alias in the registry for %r", display_name)
        return None
    champion = aiplatform.Model(f"{resource}@{champ_vid}")

    artifact_uri = champion.uri.rstrip("/")
    bucket_name, prefix = artifact_uri.replace("gs://", "").split("/", 1)
    gcs = storage.Client(project=GCP_PROJECT)
    bucket = gcs.bucket(bucket_name)
    tmp_dir = Path(tempfile.mkdtemp())

    for fname in ["model.pkl", "preprocessor.pkl", "feature_names.pkl", "optimal_threshold.json"]:
        blob = bucket.blob(f"{prefix}/{fname}")
        if blob.exists():
            blob.download_to_filename(tmp_dir / fname)
    logger.info("Champion %r v%s downloaded", display_name, champion.version_id)
    return tmp_dir


def load_artifacts(model_id: str):
    """Return (model, preprocessor, threshold, source, all_features) for a model."""
    import joblib

    # Local artifacts only exist for credit (the colleague's original files).
    if USE_LOCAL and model_id == "credit":
        artifacts = Path(__file__).resolve().parents[2] / "impagos" / "artefactos_mlops"
        model = joblib.load(artifacts / "modelo_lgbm.pkl")
        preprocessor = joblib.load(artifacts / "preprocessor_lgbm.pkl")
        threshold = json.loads((artifacts / "umbrales_optimos.json").read_text())["lgbm"]
        source = "local"
    else:
        tmp = _download_champion_from_registry(display_name_for(model_id))
        if not tmp or not (tmp / "model.pkl").exists() or not (tmp / "preprocessor.pkl").exists():
            raise RuntimeError(f"No champion available in the Model Registry for {model_id!r}")
        model = joblib.load(tmp / "model.pkl")
        preprocessor = joblib.load(tmp / "preprocessor.pkl")
        thr_file = tmp / "optimal_threshold.json"
        threshold = json.loads(thr_file.read_text())["lgbm"] if thr_file.exists() else 0.5
        source = "registry"

    num_cols: list[str] = []
    cat_cols: list[str] = []
    for name, _trans, cols in preprocessor.transformers_:
        if name == "num":
            num_cols = list(cols)
        elif name == "cat":
            cat_cols = list(cols)
    return model, preprocessor, threshold, source, num_cols + cat_cols


def _build_prediction_records(
    probabilities: Sequence[float],
    *,
    threshold: float,
    batch_id: str,
    model_id: str,
    model_source: str,
    predicted_at: str | None = None,
) -> list[dict[str, Any]]:
    """Shape scored probabilities into inbound_data.predictions rows (pure)."""
    ts = predicted_at or datetime.now(timezone.utc).isoformat()
    records: list[dict[str, Any]] = []
    for i, p in enumerate(probabilities):
        prob = float(p)
        records.append({
            "batch_id": batch_id,
            "model_id": model_id,
            "row_index": i,
            "probability": prob,
            "prediction": int(prob >= threshold),
            "threshold": float(threshold),
            "model_source": model_source,
            "predicted_at": ts,
        })
    return records


def score_dataframe(transformed, *, batch_id: str, model_id: str) -> list[dict[str, Any]]:
    """Score already-transformed model-ready rows into predictions records.

    Returns an empty list for unknown model ids or models without a champion.
    """
    import numpy as np

    # Built-ins always have a champion; a custom project (slug) is scorable once it
    # has been trained ({slug}-lgbm champion). If none yet, skip gracefully so the
    # inbound rows still load (the caller isolates this in its own try/except).
    try:
        model, preprocessor, threshold, source, all_features = load_artifacts(model_id)
    except (RuntimeError, KeyError) as exc:
        logger.info("No champion available for %r (%s); skipping inference", model_id, exc)
        return []

    missing = [c for c in all_features if c not in transformed.columns]
    if missing:
        raise ValueError(f"Transformed data missing required features: {missing[:5]}...")

    X = transformed[all_features].copy()
    num_cols = [c for c in all_features if str(X[c].dtype).startswith(("int", "float"))]
    if num_cols:
        X[num_cols] = X[num_cols].replace([np.inf, -np.inf], np.nan)

    probabilities = model.predict_proba(preprocessor.transform(X))[:, 1]
    return _build_prediction_records(
        probabilities,
        threshold=threshold,
        batch_id=batch_id,
        model_id=model_id,
        model_source=source,
    )
