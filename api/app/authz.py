"""Per-request authorization against the caller's per-model permissions.

Two capabilities per model: ``can_view`` (see the model and its inferences) and
``can_infer`` (upload new data to infer). Administrators and the local no-auth
development mode bypass all checks. Everything else resolves from the BigQuery
permission store (cached in the permissions service).
"""
from __future__ import annotations

from fastapi import HTTPException, Request

from .auth import caller_email
from .config import settings
from .services import permissions


def _caller_perms(request: Request) -> dict:
    # Local no-auth mode: allow everything so the API is usable without Firebase.
    if not settings.firebase_project_id:
        return {"all": True, "models": {}}
    email = caller_email(request)
    perms = permissions.get_permissions(email)
    if perms.get("is_admin"):
        return {"all": True, "models": {}}
    return {"all": False, "models": perms.get("models", {})}


def can_view(request: Request, model_id: str) -> bool:
    p = _caller_perms(request)
    return bool(p["all"] or p["models"].get(model_id, {}).get("can_view"))


def can_infer(request: Request, model_id: str) -> bool:
    p = _caller_perms(request)
    return bool(p["all"] or p["models"].get(model_id, {}).get("can_infer"))


def require_view(request: Request, model_id: str) -> None:
    if not can_view(request, model_id):
        raise HTTPException(status_code=403, detail="Sin permiso para ver este modelo")


def require_infer(request: Request, model_id: str) -> None:
    if not can_infer(request, model_id):
        raise HTTPException(
            status_code=403, detail="Sin permiso para iterar datos en este modelo"
        )
