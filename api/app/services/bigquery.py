"""Read the inbound inference data back from BigQuery for the history view.

Two access patterns (the hybrid "option C"):

* ``list_inferences`` — one cheap ``GROUP BY batch_id`` aggregation per model,
  enough to render the history cards (date, row count, source file).
* ``get_inference_detail`` — reads the rows of a single batch and computes data
  quality in plain Python (no pandas), so the API image stays light.

The model-ready row of each record lives in the ``features`` JSON column; the
quality summary is derived generically from those keys, so it works for every
model without a per-model schema.
"""
from __future__ import annotations

import json
import logging
import re
from collections import Counter
from typing import Any

from google.cloud import bigquery

from ..config import settings

logger = logging.getLogger(__name__)

_client: bigquery.Client | None = None

# Object names look like inbound/<model>/<ts>-<uuid>-<original>.csv; strip the
# generated prefix so the UI can show the file the user actually uploaded.
_UPLOAD_PREFIX = re.compile(r"^\d{8}T\d{6}Z-[0-9a-fA-F]+-")
# Pick a categorical column with a chart-friendly number of categories.
_MIN_DIST, _MAX_DIST = 2, 12


def _bq() -> bigquery.Client:
    global _client
    if _client is None:
        _client = bigquery.Client(project=settings.project_id)
    return _client


def _table_ref() -> str:
    return f"`{settings.project_id}.{settings.inbound_dataset}.{settings.inbound_table}`"


def _predictions_ref() -> str:
    return f"`{settings.project_id}.{settings.inbound_dataset}.{settings.predictions_table}`"


def _archived_ref() -> str:
    return f"`{settings.project_id}.{settings.inbound_dataset}.{settings.archived_table}`"


def predictions_summary(batch_id: str) -> dict[str, Any]:
    """Aggregate the scored rows of a batch from inbound_data.predictions.

    Returns the inference-result section for the detail view. If the batch has
    not been scored yet (no rows / table missing), reports availability False.
    """
    query = f"""
        SELECT prediction, COUNT(*) AS n, AVG(probability) AS avg_prob
        FROM {_predictions_ref()}
        WHERE batch_id = @batch_id
        GROUP BY prediction
        ORDER BY prediction
    """
    try:
        job = _bq().query(
            query,
            job_config=bigquery.QueryJobConfig(
                query_parameters=[bigquery.ScalarQueryParameter("batch_id", "STRING", batch_id)]
            ),
        )
        rows = list(job.result())
    except Exception:
        logger.exception("Could not read predictions for batch %s", batch_id)
        return {"available": False, "predictions_done": 0, "positive_rate": 0.0, "classes": []}

    if not rows:
        return {"available": False, "predictions_done": 0, "positive_rate": 0.0, "classes": []}

    total = sum(int(r["n"]) for r in rows)
    positives = sum(int(r["n"]) for r in rows if int(r["prediction"]) == 1)
    classes = [
        {"class": int(r["prediction"]), "count": int(r["n"]), "avg_prob": round(float(r["avg_prob"]), 4)}
        for r in rows
    ]
    return {
        "available": True,
        "predictions_done": total,
        "positive_rate": round(positives / total, 4) if total else 0.0,
        "classes": classes,
    }


def file_name_from_uri(source_file: str) -> str:
    """Human-friendly file name from a gs:// URI or object path."""
    base = source_file.rsplit("/", 1)[-1]
    return _UPLOAD_PREFIX.sub("", base) or base


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _as_features(value: Any) -> dict[str, Any]:
    """The JSON column may arrive already parsed (dict) or as a string."""
    if isinstance(value, dict):
        return value
    if isinstance(value, str) and value:
        try:
            parsed = json.loads(value)
            return parsed if isinstance(parsed, dict) else {}
        except json.JSONDecodeError:
            return {}
    return {}


def list_inferences(model_id: str) -> list[dict[str, Any]]:
    """One summary row per upload (batch) of the given model, newest first."""
    query = f"""
        SELECT
          batch_id,
          ANY_VALUE(model_id)    AS model_id,
          ANY_VALUE(source_file) AS source_file,
          COUNT(*)               AS row_count,
          MAX(uploaded_at)       AS uploaded_at
        FROM {_table_ref()}
        WHERE model_id = @model_id
          AND batch_id NOT IN (SELECT batch_id FROM {_archived_ref()})
        GROUP BY batch_id
        ORDER BY uploaded_at DESC
    """
    job = _bq().query(
        query,
        job_config=bigquery.QueryJobConfig(
            query_parameters=[bigquery.ScalarQueryParameter("model_id", "STRING", model_id)]
        ),
    )
    items: list[dict[str, Any]] = []
    for row in job.result():
        source_file = row["source_file"] or ""
        items.append({
            "batch_id": row["batch_id"],
            "model_id": row["model_id"],
            "source_file": source_file,
            "file_name": file_name_from_uri(source_file),
            "rows": int(row["row_count"]),
            "uploaded_at": row["uploaded_at"].isoformat() if row["uploaded_at"] else "",
        })
    return items


def model_for_batch(batch_id: str) -> str | None:
    """The model id a batch belongs to (for permission checks), or None."""
    query = f"""
        SELECT ANY_VALUE(model_id) AS model_id
        FROM {_table_ref()}
        WHERE batch_id = @batch_id
    """
    job = _bq().query(
        query,
        job_config=bigquery.QueryJobConfig(
            query_parameters=[bigquery.ScalarQueryParameter("batch_id", "STRING", batch_id)]
        ),
    )
    rows = list(job.result())
    return rows[0]["model_id"] if rows and rows[0]["model_id"] else None


def archive_inference(batch_id: str) -> None:
    """Soft-delete: mark a batch as archived so the history view hides it.

    Only writes a marker row; the inbound/predictions rows are preserved. A
    double archive is harmless — list_inferences deduplicates via NOT IN.
    """
    query = f"""
        INSERT INTO {_archived_ref()} (batch_id, archived_at)
        VALUES (@batch_id, CURRENT_TIMESTAMP())
    """
    job = _bq().query(
        query,
        job_config=bigquery.QueryJobConfig(
            query_parameters=[bigquery.ScalarQueryParameter("batch_id", "STRING", batch_id)]
        ),
    )
    job.result()


def _column_quality(rows: list[dict[str, Any]]) -> tuple[list[str], list[dict[str, Any]], float]:
    """Per-column nulls/distinct (+ numeric stats / top categories) and overall completeness."""
    n = len(rows)
    columns: list[str] = []
    seen: set[str] = set()
    for f in rows:
        for key in f:
            if key not in seen:
                seen.add(key)
                columns.append(key)

    stats: list[dict[str, Any]] = []
    total_cells = 0
    filled_cells = 0
    for col in columns:
        values = [f.get(col) for f in rows]
        present = [v for v in values if v is not None]
        nulls = n - len(present)
        total_cells += n
        filled_cells += len(present)

        numeric = [float(v) for v in present if _is_number(v)]
        is_numeric = bool(present) and len(numeric) == len(present)
        stat: dict[str, Any] = {
            "name": col,
            "type": "numeric" if is_numeric else "categorical",
            "nulls": nulls,
            "null_pct": round(100 * nulls / n, 2) if n else 0.0,
            "distinct": len({str(v) for v in present}),
        }
        if is_numeric:
            stat["min"] = min(numeric)
            stat["max"] = max(numeric)
            stat["mean"] = round(sum(numeric) / len(numeric), 4)
        else:
            counts = Counter(str(v) for v in present)
            stat["top"] = [{"value": v, "count": c} for v, c in counts.most_common(6)]
        stats.append(stat)

    completeness = round(100 * filled_cells / total_cells, 2) if total_cells else 0.0
    return columns, stats, completeness


def _distribution(rows: list[dict[str, Any]], stats: list[dict[str, Any]]) -> dict[str, Any]:
    """Full category counts for the first chart-friendly categorical column."""
    chosen = next(
        (s for s in stats if s["type"] == "categorical" and _MIN_DIST <= s["distinct"] <= _MAX_DIST),
        None,
    )
    if chosen is None:
        return {"column": None, "bars": []}
    col = chosen["name"]
    counts = Counter(str(f[col]) for f in rows if f.get(col) is not None)
    bars = [{"label": label, "count": count} for label, count in counts.most_common()]
    return {"column": col, "bars": bars}


def get_inference_detail(batch_id: str) -> dict[str, Any] | None:
    """Full data-quality summary for one batch, or None if it does not exist."""
    query = f"""
        SELECT model_id, source_file, uploaded_at, features
        FROM {_table_ref()}
        WHERE batch_id = @batch_id
        ORDER BY row_number
    """
    job = _bq().query(
        query,
        job_config=bigquery.QueryJobConfig(
            query_parameters=[bigquery.ScalarQueryParameter("batch_id", "STRING", batch_id)]
        ),
    )
    records = list(job.result())
    if not records:
        return None

    first = records[0]
    source_file = first["source_file"] or ""
    feature_rows = [_as_features(r["features"]) for r in records]
    columns, column_quality, completeness = _column_quality(feature_rows)

    return {
        "batch_id": batch_id,
        "model_id": first["model_id"],
        "source_file": source_file,
        "file_name": file_name_from_uri(source_file),
        "uploaded_at": first["uploaded_at"].isoformat() if first["uploaded_at"] else "",
        "rows": len(feature_rows),
        "columns": len(columns),
        "completeness_pct": completeness,
        "column_quality": column_quality,
        "distribution": _distribution(feature_rows, column_quality),
        # Real predictions written by the inbound job (empty until it scores).
        "inference": predictions_summary(batch_id),
        # Drift stub kept until the monitoring pipeline populates per-batch drift.
        "drift": {"available": False, "overall_psi": 0.0, "features": []},
    }
