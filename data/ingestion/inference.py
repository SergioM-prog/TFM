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
MODEL_DISPLAY_NAME = os.getenv("MODEL_DISPLAY_NAME", "impago-credito-lgbm")
USE_LOCAL = os.getenv("USE_LOCAL_ARTIFACTS", "false").lower() == "true"

# Inbound model ids that currently have a champion to score against. Credit-first:
# telco/paysim rows are still landed in inbound_data.inbound but not scored yet.
SCORABLE_MODELS = {"credit"}


def _download_champion_from_registry() -> Path | None:
    """Download the champion artifacts from Vertex AI to a temp dir."""
    from google.cloud import aiplatform, storage

    aiplatform.init(project=GCP_PROJECT, location=GCP_REGION)
    versions = aiplatform.Model.list(
        filter=f'display_name="{MODEL_DISPLAY_NAME}"',
        project=GCP_PROJECT,
        location=GCP_REGION,
    )
    champion = next((m for m in versions if "champion" in (m.version_aliases or [])), None)
    if champion is None:
        logger.warning("No champion in the registry for %r", MODEL_DISPLAY_NAME)
        return None

    artifact_uri = champion.artifact_uri.rstrip("/")
    bucket_name, prefix = artifact_uri.replace("gs://", "").split("/", 1)
    gcs = storage.Client(project=GCP_PROJECT)
    bucket = gcs.bucket(bucket_name)
    tmp_dir = Path(tempfile.mkdtemp())

    for fname in ["model.pkl", "preprocessor.pkl", "feature_names.pkl", "optimal_threshold.json"]:
        blob = bucket.blob(f"{prefix}/{fname}")
        if blob.exists():
            blob.download_to_filename(tmp_dir / fname)
    logger.info("Champion %r v%s downloaded", MODEL_DISPLAY_NAME, champion.version_id)
    return tmp_dir


def load_artifacts():
    """Return (model, preprocessor, threshold, source, all_features)."""
    import joblib

    if USE_LOCAL:
        artifacts = Path(__file__).resolve().parents[2] / "impagos" / "artefactos_mlops"
        model = joblib.load(artifacts / "modelo_lgbm.pkl")
        preprocessor = joblib.load(artifacts / "preprocessor_lgbm.pkl")
        threshold = json.loads((artifacts / "umbrales_optimos.json").read_text())["lgbm"]
        source = "local"
    else:
        tmp = _download_champion_from_registry()
        if not tmp or not (tmp / "model.pkl").exists() or not (tmp / "preprocessor.pkl").exists():
            raise RuntimeError("No champion available in the Model Registry")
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

    Returns an empty list for models without a champion (telco/paysim today).
    """
    if model_id not in SCORABLE_MODELS:
        logger.info("Model %r not scorable yet (no champion); skipping inference", model_id)
        return []

    import numpy as np

    model, preprocessor, threshold, source, all_features = load_artifacts()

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
