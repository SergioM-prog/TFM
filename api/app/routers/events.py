"""Eventarc receiver: fires the inbound ETL job when a CSV lands in GCS.

Accepts both the Eventarc CloudEvent body (the StorageObjectData directly) and
a raw Pub/Sub push envelope, so it works regardless of how the trigger is
wired. Only objects under ``<inbound_prefix>/<model_id>/`` are processed; the
model id is read from the object path.
"""
from __future__ import annotations

import base64
import json
import logging
import uuid
from typing import Any

from fastapi import APIRouter, Request, Response

from ..config import settings
from ..services.jobs import run_inbound_job

logger = logging.getLogger(__name__)
router = APIRouter()


def _extract_object_data(body: dict[str, Any]) -> dict[str, Any]:
    """Return the GCS object payload from either an Eventarc or Pub/Sub body."""
    # Raw Pub/Sub push: {"message": {"data": "<base64 StorageObjectData>"}}.
    message = body.get("message")
    if isinstance(message, dict) and message.get("data"):
        decoded = base64.b64decode(message["data"]).decode("utf-8")
        return json.loads(decoded)
    # Eventarc delivers the StorageObjectData as the body itself.
    return body


@router.post("/events")
async def handle_event(request: Request) -> Response:
    try:
        body = await request.json()
    except Exception:
        logger.warning("Event with no/invalid JSON body — ignoring")
        return Response(status_code=204)

    data = _extract_object_data(body)
    bucket = data.get("bucket")
    name = data.get("name")
    if not bucket or not name:
        logger.warning("Event missing bucket/name — ignoring: %s", data)
        return Response(status_code=204)

    # Only react to inbound uploads: <prefix>/<model_id>/<file>.
    prefix = f"{settings.inbound_prefix}/"
    if not name.startswith(prefix):
        logger.info("Object %s outside %s — ignoring", name, prefix)
        return Response(status_code=204)

    parts = name[len(prefix):].split("/", 1)
    model_id = parts[0] if parts else ""
    if model_id not in settings.allowed_models or len(parts) < 2 or not parts[1]:
        logger.warning("Cannot resolve a valid model from %s — ignoring", name)
        return Response(status_code=204)

    source_uri = f"gs://{bucket}/{name}"
    batch_id = uuid.uuid4().hex
    try:
        run_inbound_job(model_id, source_uri, batch_id)
    except Exception:
        # 500 lets Eventarc retry; the upload is already safely in GCS.
        logger.exception("Failed to start inbound job for %s", source_uri)
        return Response(status_code=500)

    logger.info("Accepted %s → inbound job (model=%s, batch=%s)", source_uri, model_id, batch_id)
    return Response(status_code=204)
