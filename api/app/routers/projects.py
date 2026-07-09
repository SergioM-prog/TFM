"""Project-level observability endpoints (multi-dataset).

Un "proyecto" es cada caso de uso ML (impagos, telco, paysim) definido en
mlops.config.dataset_configs. Todos los endpoints leen BigQuery:

  GET  /projects                      -> catálogo de proyectos
  GET  /projects/{id}/overview        -> KPIs del panel inicial
  GET  /projects/{id}/experiments     -> histórico de entrenamientos (training_runs)
  GET  /projects/{id}/monitoring      -> data drift + concept drift
  GET  /projects/{id}/alerts          -> alertas derivadas de drift/performance
  POST /projects/{id}/retrain         -> lanza el training pipeline en Vertex AI
"""
from __future__ import annotations

import json
import logging
import re
from functools import lru_cache
from typing import Literal, Optional

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from pydantic import BaseModel

from ..auth import require_admin
from ..config import settings
from ..services import project_registry

logger = logging.getLogger(__name__)
router = APIRouter()

# Metadatos de presentación de los 3 proyectos built-in; la config técnica (tabla
# BQ, umbrales, hiperparámetros) vive en mlops.config.dataset_configs.CONFIGS. Los
# proyectos creados en runtime no están aquí: su label/model_id salen del registro
# (project_registry), donde el slug ES el model_id.
_PROJECT_META = {
    "impago_credito": {"label": "Impagos · Riesgo de Crédito", "upload_model_id": "credit"},
    "telco_churn":    {"label": "Telco · Churn",               "upload_model_id": "telco"},
    "paysim_fraud":   {"label": "PaySim · Fraude",             "upload_model_id": "paysim"},
}


def _cfg(project_id: str):
    return project_registry.get_config(project_id)


def _label(project_id: str) -> str:
    if project_id in _PROJECT_META:
        return _PROJECT_META[project_id]["label"]
    return project_registry.label_of(project_id) or project_id


def _upload_model_id(project_id: str) -> str:
    """Model id used for permissions/inbound. Built-ins map to credit/telco/paysim;
    custom projects use the slug itself."""
    if project_id in _PROJECT_META:
        return _PROJECT_META[project_id]["upload_model_id"]
    return project_id


@lru_cache(maxsize=1)
def _bq():
    from google.cloud import bigquery

    return bigquery.Client(project=settings.project_id)


def _query(sql: str, **params):
    from google.cloud import bigquery

    job_config = bigquery.QueryJobConfig(query_parameters=[
        bigquery.ScalarQueryParameter(k, "STRING", v) for k, v in params.items()
    ])
    try:
        return [dict(r) for r in _bq().query(sql, job_config=job_config).result()]
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Error consultando BigQuery: {exc}")


def _mon(table: str) -> str:
    return f"`{settings.project_id}.{settings.monitoring_dataset}.{table}`"


def _iso(v):
    return v.isoformat() if hasattr(v, "isoformat") else v


# ---------------------------------------------------------------------------
# Catálogo
# ---------------------------------------------------------------------------

@router.get("/projects")
def list_projects():
    return [{
        "id": name,
        "label": _label(name),
        "model_display_name": cfg.model_display_name,
        "bq_table": f"{cfg.bq_dataset}.{cfg.bq_table}",
        "target_col": cfg.target_col,
        "drift_share_threshold": cfg.drift.drift_share_threshold,
        "min_auc_threshold": cfg.min_auc_threshold,
    } for name, cfg in project_registry.all_configs().items()]


# ---------------------------------------------------------------------------
# Datos agregados reutilizados por overview/monitoring/alerts
# ---------------------------------------------------------------------------

def _drift_runs(model_name: str, limit: int = 30) -> list[dict]:
    rows = _query(f"""
        SELECT run_id,
               MAX(evaluated_at)      AS evaluated_at,
               COUNT(*)               AS n_features,
               COUNTIF(drift_detected) AS n_drifted
        FROM {_mon('data_drift')}
        WHERE model_name = @model
        GROUP BY run_id
        ORDER BY evaluated_at DESC
        LIMIT {int(limit)}
    """, model=model_name)
    return [{
        "run_id": r["run_id"],
        "evaluated_at": _iso(r["evaluated_at"]),
        "n_features": r["n_features"],
        "n_drifted": r["n_drifted"],
        "share_drifted": round(r["n_drifted"] / r["n_features"], 4) if r["n_features"] else 0.0,
    } for r in rows]


def _performance_history(model_name: str, limit: int = 50) -> list[dict]:
    rows = _query(f"""
        SELECT run_id, model_version, evaluated_at, n_samples, f1_score,
               precision, recall, roc_auc, accuracy, alert_triggered, alert_reason
        FROM {_mon('model_performance')}
        WHERE model_name = @model
        ORDER BY evaluated_at DESC
        LIMIT {int(limit)}
    """, model=model_name)
    return [{**r, "evaluated_at": _iso(r["evaluated_at"])} for r in rows]


def _experiments(model_name: str, limit: int = 50) -> list[dict]:
    rows = _query(f"""
        SELECT run_id, created_at, feature_engineering, hp_strategy, param_source,
               hyperparams, roc_auc, average_precision, gini, optimal_threshold,
               n_train_rows, n_test_rows, train_window_rows, train_offset_rows,
               registered, model_version, pipeline_job
        FROM {_mon('training_runs')}
        WHERE model_name = @model
        ORDER BY created_at DESC
        LIMIT {int(limit)}
    """, model=model_name)
    out = []
    for r in rows:
        try:
            hyper = json.loads(r["hyperparams"]) if r["hyperparams"] else {}
        except (TypeError, ValueError):
            hyper = {}
        out.append({**r, "created_at": _iso(r["created_at"]), "hyperparams": hyper})
    return out


# ---------------------------------------------------------------------------
# Endpoints por proyecto
# ---------------------------------------------------------------------------

@router.get("/projects/{project_id}/overview")
def project_overview(project_id: str):
    cfg = _cfg(project_id)
    drift_runs = _drift_runs(cfg.name, limit=12)
    perf = _performance_history(cfg.name, limit=12)
    experiments = _experiments(cfg.name, limit=5)

    inbound = _query(f"""
        SELECT COUNT(DISTINCT batch_id) AS n_batches,
               COUNT(*)                 AS n_rows,
               MAX(uploaded_at)         AS last_uploaded_at
        FROM `{settings.project_id}.{settings.inbound_dataset}.{settings.inbound_table}`
        WHERE model_id = @model
    """, model=_upload_model_id(project_id))
    inb = inbound[0] if inbound else {}

    latest_drift = drift_runs[0] if drift_runs else None
    return {
        "project": project_id,
        "label": _label(project_id),
        "drift": {
            "available": latest_drift is not None,
            "latest": latest_drift,
            "threshold": cfg.drift.drift_share_threshold,
            "alert": bool(latest_drift and
                          latest_drift["share_drifted"] >= cfg.drift.drift_share_threshold),
            "history": drift_runs,
        },
        "performance": {
            "available": bool(perf),
            "latest": perf[0] if perf else None,
            "history": perf,
            "min_auc_threshold": cfg.min_auc_threshold,
        },
        "experiments": {"latest": experiments, "total": len(experiments)},
        "inference": {
            "n_batches": inb.get("n_batches", 0),
            "n_rows": inb.get("n_rows", 0),
            "last_uploaded_at": _iso(inb.get("last_uploaded_at")),
        },
    }


@router.get("/projects/{project_id}/experiments")
def project_experiments(project_id: str):
    cfg = _cfg(project_id)
    return {"project": project_id, "experiments": _experiments(cfg.name)}


@router.get("/projects/{project_id}/monitoring")
def project_monitoring(project_id: str):
    cfg = _cfg(project_id)
    runs = _drift_runs(cfg.name)

    latest_features: list[dict] = []
    if runs:
        latest_features = _query(f"""
            SELECT feature_name, feature_type, drift_detected, drift_score,
                   drift_metric, threshold, reference_mean, current_mean
            FROM {_mon('data_drift')}
            WHERE model_name = @model AND run_id = @run
            ORDER BY drift_detected DESC, drift_score DESC
        """, model=cfg.name, run=runs[0]["run_id"])

    return {
        "project": project_id,
        "data_drift": {
            "threshold": cfg.drift.drift_share_threshold,
            "runs": runs,
            "latest_run": runs[0] if runs else None,
            "latest_features": latest_features,
        },
        "concept_drift": {
            "min_auc_threshold": cfg.min_auc_threshold,
            "history": _performance_history(cfg.name),
        },
    }


@router.get("/projects/{project_id}/alerts")
def project_alerts(project_id: str):
    cfg = _cfg(project_id)
    threshold = cfg.drift.drift_share_threshold
    alerts: list[dict] = []

    for run in _drift_runs(cfg.name):
        if run["share_drifted"] >= threshold:
            alerts.append({
                "id": f"drift-{run['run_id']}",
                "type": "data_drift",
                "severity": "critical" if run["share_drifted"] >= min(1.0, threshold * 2) else "warning",
                "evaluated_at": run["evaluated_at"],
                "message": (f"Data drift en {run['n_drifted']}/{run['n_features']} features "
                            f"({run['share_drifted']:.0%} ≥ umbral {threshold:.0%})"),
                "share_drifted": run["share_drifted"],
                "run_id": run["run_id"],
            })

    for p in _performance_history(cfg.name):
        if p["alert_triggered"]:
            alerts.append({
                "id": f"perf-{p['run_id']}",
                "type": "concept_drift",
                "severity": "critical",
                "evaluated_at": p["evaluated_at"],
                "message": p["alert_reason"] or
                           f"Degradación de rendimiento (AUC {p['roc_auc']})",
                "roc_auc": p["roc_auc"],
                "run_id": p["run_id"],
            })

    alerts.sort(key=lambda a: a["evaluated_at"] or "", reverse=True)
    return {"project": project_id, "threshold": threshold, "alerts": alerts}


# ---------------------------------------------------------------------------
# Dataset model-ready (esquema + calidad) desde BigQuery
# ---------------------------------------------------------------------------

@router.get("/projects/{project_id}/dataset")
def project_dataset(project_id: str):
    """Metadatos de la tabla model-ready del proyecto: filas, columnas, tamaño,
    última carga del ETL, esquema (tipo/nullable) y % de nulos por columna."""
    cfg = _cfg(project_id)
    proj, ds, tbl = settings.project_id, cfg.bq_dataset, cfg.bq_table

    # Esquema (barato): INFORMATION_SCHEMA.COLUMNS.
    cols = _query(
        f"SELECT column_name, data_type, is_nullable "
        f"FROM `{proj}.{ds}.INFORMATION_SCHEMA.COLUMNS` "
        f"WHERE table_name = @tbl ORDER BY ordinal_position",
        tbl=tbl,
    )
    if not cols:
        raise HTTPException(status_code=404,
                            detail=f"Tabla {ds}.{tbl} no encontrada (¿ETL sin ejecutar?)")

    # Metadatos de tabla (barato): __TABLES__.
    meta = _query(
        f"SELECT row_count, size_bytes, "
        f"TIMESTAMP_MILLIS(last_modified_time) AS last_modified "
        f"FROM `{proj}.{ds}.__TABLES__` WHERE table_id = @tbl",
        tbl=tbl,
    )
    m = meta[0] if meta else {}
    total = m.get("row_count") or 0

    # Nulos por columna: un único escaneo de la tabla (COUNTIF por columna).
    countifs = ", ".join(f"COUNTIF(`{c['column_name']}` IS NULL) AS `{c['column_name']}`"
                         for c in cols)
    nulls = (_query(f"SELECT {countifs} FROM `{proj}.{ds}.{tbl}`") or [{}])[0]

    cat = set(cfg.cat_cols)
    columns = []
    for c in cols:
        name = c["column_name"]
        nc = nulls.get(name, 0) or 0
        columns.append({
            "name": name,
            "type": c["data_type"],
            "nullable": c["is_nullable"] == "YES",
            "is_target": name == cfg.target_col,
            "is_categorical": name in cat,
            "null_count": nc,
            "null_pct": round(100 * nc / total, 2) if total else 0.0,
        })

    return {
        "project": project_id,
        "dataset": ds,
        "table": tbl,
        "target_col": cfg.target_col,
        "n_rows": total,
        "n_columns": len(cols),
        "size_mb": round((m.get("size_bytes") or 0) / 1e6, 1),
        "last_loaded_at": _iso(m.get("last_modified")),
        "columns": columns,
    }


# ---------------------------------------------------------------------------
# Reentrenamiento (por proyecto)
# ---------------------------------------------------------------------------

class RetrainOptions(BaseModel):
    """Overrides opcionales del panel de reentrenamiento. Lo que no se envía
    conserva el valor por defecto de la config del proyecto."""
    feature_engineering: Optional[Literal["baseline", "scaled", "log_scaled"]] = None
    hp_strategy: Optional[Literal["fixed", "inherit", "search"]] = None
    n_estimators: Optional[int] = None
    learning_rate: Optional[float] = None
    num_leaves: Optional[int] = None
    min_auc_threshold: Optional[float] = None
    random_state: Optional[int] = None
    train_window_mode: Optional[Literal["full", "window", "first_pct", "last_pct"]] = None
    train_window_rows: Optional[int] = None
    train_window_fraction: Optional[float] = None
    auto_promote: bool = False


def _apply_overrides(cfg, opts: "RetrainOptions"):
    """Aplica los overrides no nulos sobre la config del proyecto (dataclass)."""
    from dataclasses import replace
    from mlops.config.dataset_configs import LGBMParams

    changes = {}
    for f in ("feature_engineering", "hp_strategy", "min_auc_threshold",
              "random_state", "train_window_mode", "train_window_rows",
              "train_window_fraction"):
        val = getattr(opts, f)
        if val is not None:
            changes[f] = val

    lgbm_changes = {k: getattr(opts, k)
                    for k in ("n_estimators", "learning_rate", "num_leaves")
                    if getattr(opts, k) is not None}
    if lgbm_changes:
        changes["lgbm"] = replace(cfg.lgbm, **lgbm_changes)

    return replace(cfg, **changes) if changes else cfg


def build_training_params(cfg, auto_promote: bool = False) -> dict:
    """Parámetros del training pipeline (mismos nombres que la firma KFP).

    Espejo de mlops.pipelines.training_pipeline._build_parameter_values, que no
    podemos importar aquí porque ese módulo requiere kfp (no instalado en la
    imagen del API).
    """
    pipeline_root = settings.pipeline_root()
    hp_strategy = cfg.hp_strategy or (
        "inherit" if cfg.inherit_champion_params else "search"
    )
    return {
        "project_id":               settings.project_id,
        "region":                   settings.region,
        "pipeline_root":            pipeline_root,
        "config_json":              cfg.to_json(),
        "dataset_name":             cfg.name,
        "bq_dataset":               cfg.bq_dataset,
        "bq_table":                 cfg.bq_table,
        "target_col":               cfg.target_col,
        "cat_cols_json":            json.dumps(cfg.cat_cols),
        "sim_fraction":             cfg.sim_fraction,
        "test_fraction":            cfg.test_fraction,
        "random_state":             cfg.random_state,
        "model_display_name":       cfg.model_display_name,
        "min_auc_threshold":        cfg.min_auc_threshold,
        "serving_container":        cfg.serving_container,
        "n_estimators":             cfg.lgbm.n_estimators,
        "learning_rate":            cfg.lgbm.learning_rate,
        "num_leaves":               cfg.lgbm.num_leaves,
        "hp_strategy":              hp_strategy,
        "feature_engineering":      cfg.feature_engineering,
        "train_window_rows":        cfg.train_window_rows,
        "window_watermark_gcs_uri": (
            f"{pipeline_root}/{cfg.name}/monitoring_watermark.json"
        ),
        "reference_gcs_uri": f"{pipeline_root}/{cfg.name}/reference_sample.parquet",
        "train_window_mode":        cfg.train_window_mode,
        "train_window_fraction":    cfg.train_window_fraction,
        "auto_promote":             auto_promote,
    }


def submit_retrain(cfg, auto_promote: bool = False) -> dict:
    """Lanza el training pipeline en Vertex AI para la config dada."""
    from datetime import datetime

    from google.cloud import aiplatform

    pipeline_root = settings.pipeline_root()
    # staging_bucket explícito: sin él, Vertex crea un bucket cloud-ai-platform-* propio.
    aiplatform.init(project=settings.project_id, location=settings.region, staging_bucket=pipeline_root)
    template_uri = f"{pipeline_root}/{cfg.name}/training_pipeline.yaml"

    try:
        job = aiplatform.PipelineJob(
            display_name=f"{cfg.name}-retrain-ui-{datetime.utcnow().strftime('%Y%m%d-%H%M')}",
            template_path=template_uri,
            pipeline_root=pipeline_root,
            parameter_values=build_training_params(cfg, auto_promote),
            enable_caching=False,
        )
        submit_kwargs = {}
        if settings.training_service_account:
            submit_kwargs["service_account"] = settings.training_service_account
        job.submit(**submit_kwargs)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Error lanzando el pipeline: {exc}")

    return {
        "status": "submitted",
        "job": job.resource_name,
        "display_name": job.display_name,
        "console_url": (f"https://console.cloud.google.com/vertex-ai/locations/"
                        f"{settings.region}/pipelines/runs/{job.name}"
                        f"?project={settings.project_id}"),
    }


@router.post("/projects/{project_id}/retrain")
def project_retrain(project_id: str, opts: Optional[RetrainOptions] = None):
    opts = opts or RetrainOptions()
    cfg = _apply_overrides(_cfg(project_id), opts)
    return submit_retrain(cfg, auto_promote=opts.auto_promote)


# ---------------------------------------------------------------------------
# Crear proyecto nuevo (subir dataset → tabla model-ready → registro)
# ---------------------------------------------------------------------------

_SLUG_RE = re.compile(r"[^a-z0-9_]+")


def _slugify(name: str) -> str:
    return _SLUG_RE.sub("_", (name or "").strip().lower()).strip("_")


def _safe_col(c: str) -> str:
    """A BigQuery-valid column name."""
    s = re.sub(r"[^0-9A-Za-z_]", "_", str(c)).strip("_") or "col"
    return f"c_{s}" if s[0].isdigit() else s


def _safe_columns(cols) -> list[str]:
    out: list[str] = []
    used: set[str] = set()
    for c in cols:
        base = _safe_col(c)
        s, i = base, 1
        while s in used:
            s, i = f"{base}_{i}", i + 1
        used.add(s)
        out.append(s)
    return out


def _copy_pipeline_templates(slug: str) -> None:
    """Copy the compiled (dataset-agnostic) training+monitoring templates from a
    built-in project's prefix to the new project's prefix. No kfp needed — the YAML
    is agnostic and only the parameter_values differ (see publish_templates.py)."""
    from google.cloud import storage
    from mlops.config.dataset_configs import CONFIGS

    root = settings.pipeline_root()  # gs://BUCKET/vertex_pipelines
    bucket_name = root.split("/")[2]
    prefix = "/".join(root.split("/")[3:])
    src_name = next(iter(CONFIGS))

    bucket = storage.Client(project=settings.project_id).bucket(bucket_name)
    for fname in ("training_pipeline.yaml", "compiled_pipeline.yaml"):
        src = bucket.blob(f"{prefix}/{src_name}/{fname}")
        if not src.exists():
            raise HTTPException(
                status_code=500,
                detail=f"No se encontró el template {fname} en gs://{bucket_name}/{prefix}/{src_name}/",
            )
        bucket.copy_blob(src, bucket, f"{prefix}/{slug}/{fname}")


@router.post("/projects")
def create_project(
    request: Request,
    name: str = Form(...),
    target_col: str = Form(...),
    cat_cols: str = Form("[]"),          # lista JSON de columnas categóricas
    dataset: UploadFile = File(...),     # CSV model-ready (o razonablemente limpio)
):
    """Crea un proyecto nuevo: carga el CSV como tabla model-ready en BigQuery,
    copia los templates de pipeline y registra la config. NO entrena (el usuario
    lanza el reentrenamiento después). Passthrough: sin feature engineering a medida."""
    import io

    import pandas as pd

    created_by = require_admin(request)
    slug = _slugify(name)
    if not slug:
        raise HTTPException(status_code=400, detail="Nombre de proyecto inválido")
    if project_registry.exists(slug):
        raise HTTPException(status_code=409, detail=f"El proyecto {slug!r} ya existe")

    raw = dataset.file.read()
    if len(raw) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"El CSV supera {settings.max_upload_mb} MB")
    try:
        df = pd.read_csv(io.BytesIO(raw))
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=f"No se pudo leer el CSV: {exc}")
    if df.empty:
        raise HTTPException(status_code=400, detail="El CSV no tiene filas")

    # Sanear nombres de columnas a nombres válidos de BigQuery y remapear la
    # selección del usuario (target/categóricas) a los nombres saneados.
    orig_cols = list(df.columns)
    mapping = dict(zip(orig_cols, _safe_columns(orig_cols)))
    df.columns = [mapping[c] for c in orig_cols]

    target_safe = mapping.get(target_col)
    if target_safe is None:
        raise HTTPException(status_code=400, detail=f"La columna target {target_col!r} no está en el CSV")

    try:
        cats_in = json.loads(cat_cols) or []
    except (TypeError, ValueError):
        cats_in = []
    if cats_in:
        cats_safe = [mapping[c] for c in cats_in if c in mapping and c != target_col]
    else:  # autodetección: columnas de texto (excluida la target)
        cats_safe = [c for c in df.columns if c != target_safe and df[c].dtype == object]

    # 1) Cargar la tabla model-ready en el dataset de proyectos custom.
    from google.cloud import bigquery

    table_id = f"{settings.project_id}.{settings.custom_dataset}.{slug}"
    client = bigquery.Client(project=settings.project_id)
    try:
        client.load_table_from_dataframe(
            df, table_id,
            job_config=bigquery.LoadJobConfig(write_disposition="WRITE_TRUNCATE"),
        ).result()
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Error cargando la tabla en BigQuery: {exc}")

    # 2) Config del proyecto (un único slug para todo).
    from mlops.config.dataset_configs import DatasetPipelineConfig

    cfg = DatasetPipelineConfig(
        name=slug,
        bq_dataset=settings.custom_dataset,
        bq_table=slug,
        target_col=target_safe,
        cat_cols=cats_safe,
        model_display_name=f"{slug}-lgbm",
    )

    # 3) Templates de pipeline en el prefijo del proyecto nuevo.
    _copy_pipeline_templates(slug)

    # 4) Registrar.
    project_registry.register_project(slug, name.strip(), cfg, created_by)

    return {
        "status": "created",
        "id": slug,
        "label": name.strip(),
        "bq_table": f"{settings.custom_dataset}.{slug}",
        "n_rows": int(len(df)),
        "target_col": target_safe,
        "cat_cols": cats_safe,
        "note": "Proyecto creado. Lanza un reentrenamiento para generar el primer modelo.",
    }
