"""Runtime project registry: hardcoded CONFIGS ∪ user-created projects in BigQuery.

The 3 original projects live in code (``mlops.config.dataset_configs.CONFIGS``).
User-created projects live in ``app_data.projects`` (id, label, config_json). Every
place that needs a project config goes through here, so a project created at runtime
(POST /projects) shows up across the API — catalog, retrain, drift, uploads, serving —
without a redeploy.

A "slug" is the single id used for everything for custom projects (project key =
model_id = card id = bq_table), unlike the 3 built-ins which use 3 distinct ids.
"""
from __future__ import annotations

import logging
import time
from datetime import datetime, timezone
from typing import Any

from ..config import settings

logger = logging.getLogger(__name__)

_CACHE_TTL_S = 30
_cache: tuple[float, dict[str, tuple[str, Any]]] | None = None
_client = None
_table_ready = False


def _bq():
    global _client
    from google.cloud import bigquery

    if _client is None:
        _client = bigquery.Client(project=settings.project_id)
    return _client


def _table_id() -> str:
    return f"{settings.project_id}.{settings.app_dataset}.{settings.projects_table}"


def _table_ref() -> str:
    return f"`{_table_id()}`"


def _ensure_table() -> None:
    """Create app_data.projects on first use (the app_data dataset already exists
    and the API SA has dataEditor on it)."""
    global _table_ready
    if _table_ready:
        return
    _bq().query(
        f"""CREATE TABLE IF NOT EXISTS {_table_ref()} (
              id STRING NOT NULL,
              label STRING,
              config_json STRING,
              created_at TIMESTAMP,
              created_by STRING
            )"""
    ).result()
    _table_ready = True


def _load_registry() -> dict[str, tuple[str, Any]]:
    """{slug: (label, DatasetPipelineConfig)} for user-created projects only."""
    from mlops.config.dataset_configs import DatasetPipelineConfig

    try:
        _ensure_table()
        rows = list(_bq().query(f"SELECT id, label, config_json FROM {_table_ref()}").result())
    except Exception as exc:  # noqa: BLE001 - a registry hiccup must not break the catalog
        logger.warning("projects registry query failed: %s", exc)
        return {}

    out: dict[str, tuple[str, Any]] = {}
    for r in rows:
        try:
            out[r["id"]] = (r["label"] or r["id"], DatasetPipelineConfig.from_json(r["config_json"]))
        except Exception as exc:  # noqa: BLE001 - skip a corrupt row, don't 500
            logger.warning("skipping bad project row %r: %s", r["id"], exc)
    return out


def _registry() -> dict[str, tuple[str, Any]]:
    global _cache
    now = time.time()
    if _cache and now - _cache[0] < _CACHE_TTL_S:
        return _cache[1]
    reg = _load_registry()
    _cache = (now, reg)
    return reg


def invalidate() -> None:
    global _cache
    _cache = None


def _builtin() -> dict[str, Any]:
    from mlops.config.dataset_configs import CONFIGS

    return dict(CONFIGS)


# ---- Public API ------------------------------------------------------------

def all_configs() -> dict[str, Any]:
    """{slug: DatasetPipelineConfig} = built-in CONFIGS ∪ registered projects."""
    cfgs = _builtin()
    for slug, (_label, cfg) in _registry().items():
        cfgs.setdefault(slug, cfg)
    return cfgs


def get_config(slug: str):
    cfg = all_configs().get(slug)
    if cfg is None:
        from fastapi import HTTPException

        raise HTTPException(status_code=404, detail="Proyecto no encontrado")
    return cfg


def exists(slug: str) -> bool:
    return slug in all_configs()


def is_custom(slug: str) -> bool:
    return slug in _registry()


def label_of(slug: str) -> str | None:
    reg = _registry()
    return reg[slug][0] if slug in reg else None


def custom_slugs() -> list[str]:
    return list(_registry().keys())


def register_project(slug: str, label: str, cfg, created_by: str) -> None:
    from google.cloud import bigquery

    _ensure_table()
    _bq().query(
        f"""INSERT INTO {_table_ref()} (id, label, config_json, created_at, created_by)
            VALUES (@id, @label, @cfg, @ts, @by)""",
        job_config=bigquery.QueryJobConfig(query_parameters=[
            bigquery.ScalarQueryParameter("id", "STRING", slug),
            bigquery.ScalarQueryParameter("label", "STRING", label),
            bigquery.ScalarQueryParameter("cfg", "STRING", cfg.to_json()),
            bigquery.ScalarQueryParameter("ts", "TIMESTAMP", datetime.now(timezone.utc)),
            bigquery.ScalarQueryParameter("by", "STRING", created_by or ""),
        ]),
    ).result()
    invalidate()
