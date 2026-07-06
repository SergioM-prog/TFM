"""Read-only endpoints for the inference-history view.

They expose what the inbound ETL has loaded into ``inbound_data.inbound``: a
per-model list of uploaded batches and, for one batch, a data-quality summary.
The inference-result and drift sections are stubbed with zeros until the models
run on Vertex AI.
"""
from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException, Query, Request, Response

from ..authz import require_view
from ..config import settings
from ..schemas import InferenceDetailResponse, InferenceListResponse
from ..services import bigquery as bq

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("", response_model=InferenceListResponse)
def list_inferences(
    request: Request,
    model: str = Query(..., description="Model id: credit, telco or paysim"),
):
    if model not in settings.allowed_models:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown model {model!r}; allowed: {settings.allowed_models}",
        )
    require_view(request, model)
    try:
        items = bq.list_inferences(model)
    except Exception as exc:  # BigQuery error → 502, the UI shows a retry state
        logger.exception("Failed to list inferences for model %s", model)
        raise HTTPException(status_code=502, detail="Could not read inference history") from exc
    return InferenceListResponse(model_id=model, items=items)


@router.get("/{batch_id}", response_model=InferenceDetailResponse)
def get_inference(batch_id: str, request: Request):
    try:
        detail = bq.get_inference_detail(batch_id)
    except Exception as exc:
        logger.exception("Failed to read inference detail for batch %s", batch_id)
        raise HTTPException(status_code=502, detail="Could not read inference detail") from exc
    if detail is None:
        raise HTTPException(status_code=404, detail=f"Batch {batch_id!r} not found")
    require_view(request, detail["model_id"])
    return detail


@router.delete("/{batch_id}", status_code=204)
def archive_inference(batch_id: str, request: Request):
    """Soft-delete: hide a batch from the history. Its data is kept in BigQuery."""
    try:
        model = bq.model_for_batch(batch_id)
        if model is None:
            raise HTTPException(status_code=404, detail=f"Batch {batch_id!r} not found")
        require_view(request, model)
        bq.archive_inference(batch_id)
    except HTTPException:
        raise
    except Exception as exc:  # BigQuery error → 502, the UI restores the card
        logger.exception("Failed to archive batch %s", batch_id)
        raise HTTPException(status_code=502, detail="Could not archive the inference") from exc
    return Response(status_code=204)
