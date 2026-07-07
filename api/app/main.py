"""TFM IA Data API.

Backend for the MLOps panel frontend. Today it exposes the upload-signing and
event-handling endpoints that power CSV batch uploads; future endpoints
(models, predictions, ...) plug in as additional routers.
"""
from __future__ import annotations

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .auth import verify_firebase_token
from .config import settings
from .routers import admin, events, inferences, me, models, projects, uploads

app = FastAPI(title="TFM IA Data API", version="0.2.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/healthz", tags=["health"])
def healthz() -> dict[str, str]:
    return {"status": "ok"}


# Protected routers require a valid Firebase ID token. The Eventarc receiver
# (/events) is service-to-service and IAM-protected, and /healthz is public.
_auth = [Depends(verify_firebase_token)]
app.include_router(uploads.router, prefix="/uploads", tags=["uploads"], dependencies=_auth)
app.include_router(inferences.router, prefix="/inferences", tags=["inferences"], dependencies=_auth)
app.include_router(models.router, tags=["models"], dependencies=_auth)
app.include_router(projects.router, tags=["projects"], dependencies=_auth)
app.include_router(me.router, prefix="/me", tags=["me"], dependencies=_auth)
# The admin router self-enforces admin access per endpoint (require_admin), and
# exposes the self-guarding /admin/bootstrap without auth for first-run seeding.
app.include_router(admin.router, prefix="/admin", tags=["admin"])
app.include_router(events.router, tags=["events"])
