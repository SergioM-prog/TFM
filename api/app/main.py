"""TFM IA Data API.

Backend for the MLOps panel frontend. Today it exposes the upload-signing and
event-handling endpoints that power CSV batch uploads; future endpoints
(models, predictions, ...) plug in as additional routers.
"""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .routers import events, inferences, models, uploads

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


app.include_router(uploads.router, prefix="/uploads", tags=["uploads"])
app.include_router(inferences.router, prefix="/inferences", tags=["inferences"])
app.include_router(models.router, tags=["models"])
app.include_router(events.router, tags=["events"])
