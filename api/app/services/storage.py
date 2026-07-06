"""Generate V4 signed URLs to start resumable GCS uploads.

The browser cannot reach the bucket directly, so the API signs a short-lived
URL with which the frontend initiates a resumable upload session and then PUTs
the file straight to GCS (real progress, background, large files — the bytes
never pass through the API). On Cloud Run we sign keyless via the IAM signBlob
API, so no service-account key file is needed.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

import google.auth
from google.auth.transport import requests as ga_requests
from google.cloud import storage

from ..config import settings

logger = logging.getLogger(__name__)

_client: storage.Client | None = None


def _storage_client() -> storage.Client:
    global _client
    if _client is None:
        _client = storage.Client()
    return _client


def generate_resumable_upload_url(object_name: str, content_type: str) -> tuple[str, dict[str, str], datetime]:
    """Return (upload_url, required_headers, expires_at) for a resumable upload.

    The client POSTs to ``upload_url`` with the returned headers; GCS replies
    with a session URI in the ``Location`` header, to which the client PUTs the
    bytes.
    """
    client = _storage_client()
    blob = client.bucket(settings.raw_bucket).blob(object_name)

    # Headers that MUST be sent verbatim when initiating the resumable session;
    # they are part of the signature.
    headers = {"x-goog-resumable": "start"}
    expiration = timedelta(minutes=settings.signed_url_ttl_minutes)

    sign_kwargs = dict(
        version="v4",
        expiration=expiration,
        method="POST",
        content_type=content_type,
        headers=headers,
    )

    # Keyless signing: provide the runtime SA email + an OAuth token so the
    # library signs through IAM signBlob instead of needing a private key.
    credentials, _ = google.auth.default(
        scopes=["https://www.googleapis.com/auth/cloud-platform"]
    )
    credentials.refresh(ga_requests.Request())
    signer_email = settings.signer_service_account or getattr(
        credentials, "service_account_email", None
    )
    token = getattr(credentials, "token", None)
    if token and signer_email and signer_email != "default":
        sign_kwargs["service_account_email"] = signer_email
        sign_kwargs["access_token"] = token

    upload_url = blob.generate_signed_url(**sign_kwargs)
    expires_at = datetime.now(timezone.utc) + expiration
    return upload_url, headers, expires_at
