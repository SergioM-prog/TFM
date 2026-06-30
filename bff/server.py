"""
BFF (backend-for-frontend) para el panel MLOps.

- Sirve el frontend estático (dist/) construido con Vite.
- Proxea /api/* al backend privado de Cloud Run inyectando un identity token
  (audiencia = URL del backend) obtenido del metadata server de Cloud Run.

Así el backend permanece privado (--no-allow-unauthenticated) y solo el
service account de este BFF puede invocarlo, mientras el navegador habla
únicamente con este servicio (mismo origen, sin CORS ni tokens en el cliente).
"""
import os

import httpx
import google.auth.transport.requests
import google.oauth2.id_token
from fastapi import FastAPI, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

BACKEND_URL = os.environ["BACKEND_URL"].rstrip("/")
DIST        = os.path.join(os.path.dirname(__file__), "dist")

app = FastAPI(title="TFM MLOps BFF")

_auth_request = google.auth.transport.requests.Request()


def _identity_token() -> str:
    """ID token con audiencia = backend (válido para invocar Cloud Run privado)."""
    return google.oauth2.id_token.fetch_id_token(_auth_request, BACKEND_URL)


@app.api_route("/api/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
async def proxy(path: str, request: Request):
    url     = f"{BACKEND_URL}/api/{path}"
    headers = {"Authorization": f"Bearer {_identity_token()}"}
    content_type = request.headers.get("content-type")
    if content_type:
        headers["Content-Type"] = content_type
    body = await request.body()

    async with httpx.AsyncClient(timeout=300) as client:
        resp = await client.request(
            request.method, url,
            content=body,
            params=dict(request.query_params),
            headers=headers,
        )
    return Response(
        content=resp.content,
        status_code=resp.status_code,
        media_type=resp.headers.get("content-type", "application/json"),
    )


# Assets estáticos del build de Vite
app.mount("/assets", StaticFiles(directory=os.path.join(DIST, "assets")), name="assets")


@app.get("/{full_path:path}")
async def spa(full_path: str):
    """SPA fallback: cualquier ruta no-/api sirve index.html (routing en cliente)."""
    candidate = os.path.join(DIST, full_path)
    if full_path and os.path.isfile(candidate):
        return FileResponse(candidate)
    return FileResponse(os.path.join(DIST, "index.html"))
