"""Model control-plane endpoints (migrated from the standalone backend).

Exposes the model catalog and the MLOps actions the panel triggers:
  GET  /models                 -> catalog (credit-first)
  GET  /models/{id}            -> one model's detail
  GET  /models/{id}/drift      -> latest data-drift run from BigQuery
  POST /models/{id}/retrain    -> launch the Vertex AI training pipeline
  POST /models/{id}/promote    -> promote the challenger to champion

Inference itself is NOT here: uploads are scored asynchronously by the inbound
Cloud Run Job, which writes to inbound_data.predictions. Heavy Vertex/mlops
imports are done lazily inside each handler so the service starts without them.
"""
from __future__ import annotations

import json
import logging

from fastapi import APIRouter, HTTPException, Request

from ..authz import can_view, require_infer, require_view
from ..config import settings

logger = logging.getLogger(__name__)
router = APIRouter()

# Catalogue card id -> permission/inference model id (credit, telco, paysim).
_CARD_TO_MODEL = {
    "credit-risk": "credit",
    "fraud-detection": "paysim",
    "churn-bancario": "telco",
}


def _perm_model(card_id: str) -> str:
    """Permission id behind a catalogue card (defaults to the card id itself)."""
    return _CARD_TO_MODEL.get(card_id, card_id)

# The champion is served from the Vertex AI Model Registry; the API never loads
# the artifacts (the inbound job does). Metric fields below are template values
# the panel renders; live numbers come from the drift and inference endpoints.
_CREDIT_RISK_BASE = {
    "id": "credit-risk",
    "name": "Riesgo de Crédito",
    "category": "🏦 Sector Financiero & Riesgos",
    "status": "active",
    "mode": "batch",
    "lastUpdated": "Vertex AI Model Registry",
    "endpoint": "async: upload CSV → inbound_data.predictions",
    "trend": [{"label": f"D-{i}", "value": round(90 + (i % 3) * 0.5, 1)} for i in range(16, 0, -1)],
    "metrics": {
        "activeVersion": "champion",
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
            {"version": "champion", "date": f"Vertex AI Registry ({settings.model_display_name})", "f1": 0.671, "active": True},
        ],
    },
}


@router.get("/models")
def list_models(request: Request):
    # Only the models the caller may view (admins see all); a user without the
    # permission never learns the model exists.
    return [m for m in [_CREDIT_RISK_BASE] if can_view(request, _perm_model(m["id"]))]


@router.get("/models/{model_id}")
def get_model(model_id: str, request: Request):
    if model_id != "credit-risk":
        raise HTTPException(status_code=404, detail="Modelo no encontrado")
    require_view(request, _perm_model(model_id))
    return _CREDIT_RISK_BASE


@router.get("/models/{model_id}/drift")
def get_drift(model_id: str, request: Request):
    """Latest monitoring run: per-feature drift from BigQuery."""
    if model_id != "credit-risk":
        raise HTTPException(status_code=404, detail="Modelo no encontrado")
    require_view(request, _perm_model(model_id))

    from google.cloud import bigquery

    client = bigquery.Client(project=settings.project_id)
    query = f"""
        SELECT feature_name, feature_type, drift_detected, drift_score, drift_metric,
               threshold, reference_mean, current_mean, evaluated_at
        FROM `{settings.project_id}.{settings.monitoring_dataset}.data_drift`
        WHERE model_name = @model
          AND run_id = (
            SELECT run_id FROM `{settings.project_id}.{settings.monitoring_dataset}.data_drift`
            WHERE model_name = @model
            ORDER BY evaluated_at DESC LIMIT 1
          )
        ORDER BY drift_detected DESC, drift_score DESC
    """
    cfg = bigquery.QueryJobConfig(query_parameters=[
        bigquery.ScalarQueryParameter("model", "STRING", settings.drift_model_name),
    ])
    try:
        rows = list(client.query(query, job_config=cfg).result())
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Error consultando BigQuery: {exc}")

    if not rows:
        return {"available": False, "n_features": 0, "n_drifted": 0,
                "share_drifted": 0.0, "drift_detected": False, "features": []}

    features = [{
        "feature": r["feature_name"],
        "type": r["feature_type"],
        "drift_detected": bool(r["drift_detected"]),
        "drift_score": r["drift_score"],
        "drift_metric": r["drift_metric"],
        "threshold": r["threshold"],
        "reference_mean": r["reference_mean"],
        "current_mean": r["current_mean"],
    } for r in rows]

    n_total = len(features)
    n_drifted = sum(1 for f in features if f["drift_detected"])
    share = round(n_drifted / n_total, 4) if n_total else 0.0

    return {
        "available": True,
        "evaluated_at": rows[0]["evaluated_at"].isoformat(),
        "n_features": n_total,
        "n_drifted": n_drifted,
        "share_drifted": share,
        "drift_detected": share >= 0.30,
        "features": features,
    }


@router.post("/models/{model_id}/retrain")
def trigger_retrain(model_id: str, request: Request):
    """Launch the training pipeline on Vertex AI (user decision)."""
    if model_id != "credit-risk":
        raise HTTPException(status_code=404, detail="Modelo no encontrado")
    require_infer(request, _perm_model(model_id))

    from datetime import datetime

    from google.cloud import aiplatform
    from mlops.config.dataset_configs import IMPAGO_CREDITO as cfg

    aiplatform.init(project=settings.project_id, location=settings.region)
    pipeline_root = settings.pipeline_root()
    template_uri = f"{pipeline_root}/{cfg.name}/training_pipeline.yaml"
    reference_uri = f"{pipeline_root}/{cfg.name}/reference_sample.parquet"

    params = {
        "project_id": settings.project_id,
        "region": settings.region,
        "pipeline_root": pipeline_root,
        "config_json": cfg.to_json(),
        "dataset_name": cfg.name,
        "bq_dataset": cfg.bq_dataset,
        "bq_table": cfg.bq_table,
        "target_col": cfg.target_col,
        "cat_cols_json": json.dumps(cfg.cat_cols),
        "sim_fraction": cfg.sim_fraction,
        "test_fraction": cfg.test_fraction,
        "random_state": cfg.random_state,
        "model_display_name": cfg.model_display_name,
        "min_auc_threshold": cfg.min_auc_threshold,
        "serving_container": cfg.serving_container,
        "n_estimators": cfg.lgbm.n_estimators,
        "learning_rate": cfg.lgbm.learning_rate,
        "num_leaves": cfg.lgbm.num_leaves,
        "inherit_champion_params": cfg.inherit_champion_params,
        "reference_gcs_uri": reference_uri,
    }
    try:
        job = aiplatform.PipelineJob(
            display_name=f"{cfg.name}-retrain-ui-{datetime.utcnow().strftime('%Y%m%d-%H%M')}",
            template_path=template_uri,
            pipeline_root=pipeline_root,
            parameter_values=params,
            enable_caching=False,
        )
        submit_kwargs = {}
        if settings.training_service_account:
            submit_kwargs["service_account"] = settings.training_service_account
        job.submit(**submit_kwargs)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Error lanzando el pipeline: {exc}")

    return {
        "status": "submitted",
        "job": job.resource_name,
        "display_name": job.display_name,
        "console_url": (f"https://console.cloud.google.com/vertex-ai/locations/"
                        f"{settings.region}/pipelines/runs/{job.name}?project={settings.project_id}"),
    }


@router.post("/models/{model_id}/promote")
def promote_challenger(model_id: str, request: Request):
    """Promote the current challenger to champion (human validation)."""
    if model_id != "credit-risk":
        raise HTTPException(status_code=404, detail="Modelo no encontrado")
    require_infer(request, _perm_model(model_id))

    from google.cloud import aiplatform

    aiplatform.init(project=settings.project_id, location=settings.region)
    models = aiplatform.Model.list(
        filter=f'display_name="{settings.model_display_name}"',
        project=settings.project_id, location=settings.region,
    )
    for m in models:
        reg = m.versioning_registry
        versions = reg.list_versions()
        champ = next((v for v in versions if "champion" in (v.version_aliases or [])), None)
        chall = next((v for v in versions if "challenger" in (v.version_aliases or [])), None)
        if not chall:
            continue
        if champ and champ.version_id != chall.version_id:
            reg.remove_version_aliases(target_aliases=["champion"], version=champ.version_id)
        reg.add_version_aliases(new_aliases=["champion"], version=chall.version_id)
        reg.remove_version_aliases(target_aliases=["challenger"], version=chall.version_id)
        return {
            "status": "promoted",
            "promoted_version": chall.version_id,
            "previous_champion": champ.version_id if champ else None,
            "note": "El backend cargará el nuevo champion en el próximo arranque/redeploy.",
        }

    raise HTTPException(status_code=404, detail="No hay challenger disponible para promover.")
