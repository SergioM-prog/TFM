"""Endpoint that issues signed URLs for frontend CSV uploads."""
from __future__ import annotations

import logging
import re
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Request

from ..authz import require_infer
from ..config import settings
from ..schemas import SignUploadRequest, SignUploadResponse
from ..services import project_registry
from ..services.storage import generate_resumable_upload_url

logger = logging.getLogger(__name__)
router = APIRouter()

_SAFE_NAME = re.compile(r"[^A-Za-z0-9._-]+")


def _sanitize_filename(name: str) -> str:
    """Keep a readable, path-safe basename ending in .csv."""
    base = name.replace("\\", "/").split("/")[-1].strip() or "upload.csv"
    base = _SAFE_NAME.sub("_", base)
    if not base.lower().endswith(".csv"):
        base = f"{base}.csv"
    return base


@router.post("/sign", response_model=SignUploadResponse)
def sign_upload(req: SignUploadRequest, request: Request) -> SignUploadResponse:
    # Built-in models (env) or a user-created project (runtime registry).
    if req.model_id not in settings.allowed_models and not project_registry.is_custom(req.model_id):
        raise HTTPException(
            status_code=400,
            detail=f"Unknown model_id {req.model_id!r}; allowed: {settings.allowed_models}",
        )
    require_infer(request, req.model_id)
    if not settings.raw_bucket:
        raise HTTPException(status_code=500, detail="Server misconfigured: RAW_BUCKET is unset")

    if not req.filename.lower().endswith(".csv") or "csv" not in req.content_type.lower():
        raise HTTPException(status_code=400, detail="Only .csv uploads are supported")

    max_bytes = settings.max_upload_mb * 1024 * 1024
    if req.size_bytes is not None and req.size_bytes > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds the {settings.max_upload_mb} MB limit",
        )

    batch_id = uuid.uuid4().hex
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    safe_name = _sanitize_filename(req.filename)
    object_name = f"{settings.inbound_prefix}/{req.model_id}/{ts}-{batch_id}-{safe_name}"

    try:
        upload_url, headers, expires_at = generate_resumable_upload_url(
            object_name, req.content_type
        )
    except Exception as exc:  # signing failure → 502, the upload cannot proceed
        logger.exception("Failed to sign upload URL for %s", object_name)
        raise HTTPException(status_code=502, detail="Could not sign the upload URL") from exc

    return SignUploadResponse(
        batch_id=batch_id,
        upload_url=upload_url,
        method="POST",
        headers=headers,
        bucket=settings.raw_bucket,
        object=object_name,
        gcs_uri=f"gs://{settings.raw_bucket}/{object_name}",
        expires_at=expires_at.isoformat(),
    )
