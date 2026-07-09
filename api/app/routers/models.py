"""Model control-plane endpoints (multi-project: credit, telco, paysim).

Exposes the model catalog and the MLOps actions the panel triggers:
  GET  /models                 -> catalog (one card per project, its champion)
  GET  /models/{id}            -> one model's detail
  GET  /models/{id}/drift      -> latest data-drift run from BigQuery
  GET  /models/{id}/endpoint   -> the (batch) serving endpoint string
  POST /models/{id}/retrain    -> launch the Vertex AI training pipeline
  POST /models/{id}/promote    -> promote the challenger to champion

Each card's champion (active version) is read from the Vertex AI Model Registry;
its metrics come from ml_monitoring.training_runs. Inference itself is NOT here:
uploads are scored asynchronously by the inbound Cloud Run Job, which writes to
inbound_data.predictions. Heavy Vertex/BigQuery imports are lazy so the service
starts without them.
"""
from __future__ import annotations

import logging

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile

from ..authz import can_view, require_infer, require_view
from ..config import settings
from ..services import project_registry

logger = logging.getLogger(__name__)
router = APIRouter()

# Catalogue card id -> {permission/inference model id, CONFIGS project key,
# display name, business category used to group the dashboard}.
_CATALOG = {
    "credit-risk": {
        "model": "credit", "project": "impago_credito",
        "name": "Riesgo de Crédito", "category": "🏦 Sector Financiero & Riesgos",
    },
    "fraud-detection": {
        "model": "paysim", "project": "paysim_fraud",
        "name": "Detección de Fraude", "category": "🏦 Sector Financiero & Riesgos",
    },
    "churn-bancario": {
        "model": "telco", "project": "telco_churn",
        "name": "Churn de Clientes", "category": "📡 Telecomunicaciones",
    },
}


def _catalog() -> dict:
    """Built-in catalog ∪ user-created projects (slug used as card id/model/project)."""
    cat = dict(_CATALOG)
    for slug in project_registry.custom_slugs():
        cat[slug] = {
            "model": slug, "project": slug,
            "name": project_registry.label_of(slug) or slug,
            "category": "🧪 Proyectos personalizados",
        }
    return cat


def _meta(card_id: str) -> dict:
    meta = _catalog().get(card_id)
    if not meta:
        raise HTTPException(status_code=404, detail="Modelo no encontrado")
    return meta


def _cfg(project_key: str):
    return project_registry.get_config(project_key)


def _fmt(v) -> str:
    return f"{v:.4f}" if isinstance(v, (int, float)) else "—"


def _parse_auc(label) -> float | None:
    """register_model_to_registry stores roc_auc as a label ('0_7204')."""
    if not label:
        return None
    try:
        return float(str(label).replace("_", "."))
    except ValueError:
        return None


def _registry_info(display_name: str):
    """(champion_version, champion_auc, versions) from the Model Registry.

    champion_auc is read from the champion version's roc_auc label (authoritative,
    covers champions that predate ml_monitoring.training_runs). versions is the
    raw list_versions() output used to build the version history.
    """
    from google.cloud import aiplatform

    aiplatform.init(project=settings.project_id, location=settings.region)
    models = aiplatform.Model.list(
        filter=f'display_name="{display_name}"',
        project=settings.project_id, location=settings.region,
    )
    if not models:
        return None, None, []
    resource = models[0].resource_name.split("@")[0]
    versions = list(models[0].versioning_registry.list_versions())
    champ = next((v for v in versions if "champion" in (v.version_aliases or [])), None)
    if not champ:
        return None, None, versions
    labels = aiplatform.Model(f"{resource}@{champ.version_id}").labels or {}
    return champ.version_id, _parse_auc(labels.get("roc_auc")), versions


def _run_aucs(model_name: str) -> dict[str, float]:
    """{model_version: roc_auc} for registered runs (for challenger metrics)."""
    from google.cloud import bigquery

    client = bigquery.Client(project=settings.project_id)
    query = f"""
        SELECT model_version, roc_auc
        FROM `{settings.project_id}.{settings.monitoring_dataset}.training_runs`
        WHERE model_name = @m AND registered = TRUE AND model_version IS NOT NULL
    """
    job = bigquery.QueryJobConfig(query_parameters=[
        bigquery.ScalarQueryParameter("m", "STRING", model_name),
    ])
    try:
        return {r["model_version"]: r["roc_auc"] for r in client.query(query, job_config=job).result()}
    except Exception as exc:  # noqa: BLE001 - a missing table shouldn't 500 the catalog
        logger.warning("training_runs query failed for %s: %s", model_name, exc)
        return {}


def _card(card_id: str) -> dict:
    """Build the full Model card for a project from its champion + metrics."""
    meta = _meta(card_id)
    cfg = _cfg(meta["project"])

    try:
        champion, champ_auc, versions = _registry_info(cfg.model_display_name)
    except Exception as exc:  # noqa: BLE001 - registry hiccup => inactive card, not a 500
        logger.warning("Registry lookup failed for %s: %s", cfg.model_display_name, exc)
        champion, champ_auc, versions = None, None, []

    run_aucs = _run_aucs(cfg.name)
    if champ_auc is None and champion in run_aucs:
        champ_auc = run_aucs[champion]

    auc_str = _fmt(champ_auc)
    version_history = []
    for v in versions:
        is_champ = v.version_id == champion
        f1 = champ_auc if is_champ else run_aucs.get(v.version_id)
        # Skip old versions with no recorded metric (predate training_runs); keep
        # the champion always and any version with a known AUC.
        if not is_champ and not isinstance(f1, (int, float)):
            continue
        version_history.append({
            "version": v.version_id,
            "date": v.version_create_time.date().isoformat() if v.version_create_time else "—",
            "f1": round(f1, 4) if isinstance(f1, (int, float)) else 0,
            "active": is_champ,
        })
    version_history.sort(key=lambda x: int(x["version"]) if x["version"].isdigit() else 0, reverse=True)

    return {
        "id": card_id,
        "name": meta["name"],
        "category": meta["category"],
        "status": "active" if champion else "inactive",
        "mode": "batch",
        "lastUpdated": f"Vertex AI Registry · v{champion}" if champion else "sin champion",
        "endpoint": "async: upload CSV → inbound_data.predictions",
        # ponytail: flat sparkline at the champion AUC — the card needs a series;
        # real per-week evolution isn't tracked, the detail drift comes from /drift.
        "trend": [{"label": f"D-{i}", "value": round(champ_auc, 4) if champ_auc else 0}
                  for i in range(8, 0, -1)],
        "metrics": {
            "activeVersion": f"v{champion}" if champion else "—",
            "performance": {
                "f1":        {"label": "F1 Score", "value": auc_str, "delta": "AUC en test", "direction": "neutral"},
                "precision": {"label": "Precisión", "value": "—", "delta": "Ejecuta batch para calcular", "direction": "neutral"},
                "recall":    {"label": "Recall", "value": "—", "delta": "Ejecuta batch para calcular", "direction": "neutral"},
                "aucRoc":    {"label": "AUC-ROC", "value": auc_str, "delta": "champion", "direction": "neutral"},
            },
            "f1Evolution": [],
            "f1Threshold": cfg.min_auc_threshold,
            "drift": [],  # real per-feature drift served by /models/{id}/drift
            "predictionDistribution": [],
            "versionHistory": version_history,
        },
    }


@router.get("/models")
def list_models(request: Request):
    # One card per project the caller may view (admins see all).
    return [_card(cid) for cid, meta in _catalog().items()
            if can_view(request, meta["model"])]


@router.get("/models/{model_id}")
def get_model(model_id: str, request: Request):
    meta = _meta(model_id)
    require_view(request, meta["model"])
    return _card(model_id)


@router.get("/models/{model_id}/endpoint")
def get_endpoint(model_id: str, request: Request):
    meta = _meta(model_id)
    require_view(request, meta["model"])
    return {"endpoint": "async: sube un CSV en «Añadir datos» → inbound_data.predictions"}


@router.get("/models/{model_id}/drift")
def get_drift(model_id: str, request: Request):
    """Latest monitoring run: per-feature drift from BigQuery."""
    meta = _meta(model_id)
    require_view(request, meta["model"])
    cfg = _cfg(meta["project"])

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
    job = bigquery.QueryJobConfig(query_parameters=[
        bigquery.ScalarQueryParameter("model", "STRING", cfg.name),
    ])
    try:
        rows = list(client.query(query, job_config=job).result())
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
        "drift_detected": share >= cfg.drift.drift_share_threshold,
        "features": features,
    }


@router.post("/models/{model_id}/retrain")
def trigger_retrain(model_id: str, request: Request):
    """Launch the training pipeline on Vertex AI (user decision)."""
    meta = _meta(model_id)
    require_infer(request, meta["model"])

    from .projects import submit_retrain

    return submit_retrain(_cfg(meta["project"]))


@router.post("/models/{model_id}/promote")
def promote_challenger(model_id: str, request: Request):
    """Promote the current challenger to champion (human validation)."""
    meta = _meta(model_id)
    require_infer(request, meta["model"])
    cfg = _cfg(meta["project"])

    from google.cloud import aiplatform

    aiplatform.init(project=settings.project_id, location=settings.region, staging_bucket=settings.pipeline_root())
    models = aiplatform.Model.list(
        filter=f'display_name="{cfg.model_display_name}"',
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


# Bundle de artefactos que el scoring in-process espera (data/ingestion/inference.py).
# optimal_threshold.json es opcional (el serving usa 0.5 por defecto si falta).
_REQUIRED_ARTIFACTS = {"model.pkl", "preprocessor.pkl", "feature_names.pkl"}


@router.post("/models/{model_id}/upload")
def upload_pretrained(
    model_id: str,
    request: Request,
    role: str = Form("challenger"),
    archive: UploadFile = File(...),
):
    """Registra un modelo preentrenado (subido como .zip) en el Model Registry.

    El .zip debe traer el bundle que el scoring espera: model.pkl, preprocessor.pkl,
    feature_names.pkl (+ optimal_threshold.json opcional). Se sube a GCS y se crea
    una nueva versión del modelo del proyecto con el alias elegido. El scoring lo
    recoge en la siguiente subida de CSV (load_artifacts relee el champion cada vez).
    """
    import io
    import json as _json
    import zipfile
    from datetime import datetime

    meta = _meta(model_id)
    require_infer(request, meta["model"])
    if role not in ("champion", "challenger"):
        raise HTTPException(status_code=400, detail="role debe ser 'champion' o 'challenger'")
    cfg = _cfg(meta["project"])

    try:
        zf = zipfile.ZipFile(io.BytesIO(archive.file.read()))
    except zipfile.BadZipFile:
        raise HTTPException(status_code=400, detail="El archivo debe ser un .zip con el bundle del modelo")

    # basename → ruta interna (soporta zips con carpeta raíz).
    by_base = {n.split("/")[-1]: n for n in zf.namelist() if not n.endswith("/")}
    missing = _REQUIRED_ARTIFACTS - by_base.keys()
    if missing:
        raise HTTPException(
            status_code=400,
            detail=f"Faltan ficheros en el .zip: {sorted(missing)}. "
                   f"Debe contener {sorted(_REQUIRED_ARTIFACTS)} (+ optimal_threshold.json opcional).",
        )

    try:
        thr = _json.loads(zf.read(by_base["optimal_threshold.json"]))["lgbm"]
    except Exception:  # noqa: BLE001 - ausente o malformado → contrato de serving usa 0.5
        thr = 0.5

    # 1) Subir el bundle a un directorio gs:// bajo el pipeline root del proyecto.
    root = settings.pipeline_root()  # gs://BUCKET/vertex_pipelines
    bucket_name = root.split("/")[2]
    base_prefix = "/".join(root.split("/")[3:])
    ts = datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")
    dest_prefix = f"{base_prefix}/{cfg.name}/uploaded/{ts}"
    artifact_uri = f"gs://{bucket_name}/{dest_prefix}"

    from google.cloud import aiplatform, storage

    bucket = storage.Client(project=settings.project_id).bucket(bucket_name)
    for base in _REQUIRED_ARTIFACTS | {"optimal_threshold.json"}:
        if base in by_base:
            bucket.blob(f"{dest_prefix}/{base}").upload_from_string(zf.read(by_base[base]))

    # 2) Registrar como nueva versión del modelo del proyecto (mismo linaje = mismo display_name).
    aiplatform.init(project=settings.project_id, location=settings.region, staging_bucket=root)
    existing = aiplatform.Model.list(
        filter=f'display_name="{cfg.model_display_name}"',
        project=settings.project_id, location=settings.region,
    )
    parent = None
    if existing:
        champ = next((m for m in existing if "champion" in (m.version_aliases or [])), None)
        parent = (champ or existing[0]).resource_name.split("@")[0]

    try:
        model = aiplatform.Model.upload(
            display_name=cfg.model_display_name,
            parent_model=parent,
            artifact_uri=artifact_uri,
            serving_container_image_uri=cfg.serving_container,
            serving_container_environment_variables={"OPTIMAL_THRESHOLD": str(thr)},
            labels={"source": "uploaded"},
            sync=True,
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Error registrando el modelo en Vertex: {exc}")

    # 3) Alias. Para 'champion' se mueve el alias desde la versión anterior (como /promote).
    registry = model.versioning_registry
    if role == "champion":
        old = next((v for v in registry.list_versions()
                    if "champion" in (v.version_aliases or []) and v.version_id != model.version_id), None)
        if old:
            registry.remove_version_aliases(target_aliases=["champion"], version=old.version_id)
        registry.add_version_aliases(new_aliases=["champion"], version=model.version_id)
    else:
        registry.add_version_aliases(new_aliases=["challenger"], version=model.version_id)

    return {
        "status": "registered",
        "model_id": model_id,
        "version": model.version_id,
        "role": role,
        "artifact_uri": artifact_uri,
        "note": "El scoring cargará este artefacto en la próxima subida de CSV.",
    }
