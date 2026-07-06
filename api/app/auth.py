"""Firebase ID-token verification for protected routes.

A FastAPI dependency that checks the ``Authorization: Bearer <id_token>`` header
against Firebase's public certificates, verifying the audience (the project id)
and the issuer. When no Firebase project is configured (local development), the
dependency is a no-op so the API stays usable without auth.
"""
from __future__ import annotations

import logging

from fastapi import HTTPException, Request
from google.auth.transport import requests as ga_requests
from google.oauth2 import id_token as google_id_token

from .config import settings

logger = logging.getLogger(__name__)

_request = ga_requests.Request()


def verify_firebase_token(request: Request) -> dict:
    """Return the token claims, or raise 401. No-op when auth is unconfigured."""
    if not settings.firebase_project_id:
        logger.warning("FIREBASE_PROJECT_ID unset — skipping token verification")
        return {}

    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing bearer token")
    token = header.split(" ", 1)[1]

    try:
        claims = google_id_token.verify_firebase_token(
            token, _request, audience=settings.firebase_project_id
        )
    except Exception as exc:
        raise HTTPException(status_code=401, detail=f"Invalid token: {exc}") from exc

    expected_iss = f"https://securetoken.google.com/{settings.firebase_project_id}"
    if not claims or claims.get("iss") != expected_iss:
        raise HTTPException(status_code=401, detail="Invalid token issuer")
    return claims


def caller_email(request: Request) -> str:
    """The verified caller's email (empty in the no-auth local mode)."""
    return (verify_firebase_token(request).get("email") or "").strip().lower()


def require_admin(request: Request) -> str:
    """Dependency: allow only administrators. Returns the caller's email.

    In local mode (no Firebase configured) auth is a no-op and this passes, so
    the API stays usable without a full environment.
    """
    if not settings.firebase_project_id:
        return ""
    email = caller_email(request)
    if not email:
        raise HTTPException(status_code=401, detail="Missing caller email")

    from .services import permissions

    if not permissions.is_admin(email):
        raise HTTPException(status_code=403, detail="Administrator access required")
    return email
