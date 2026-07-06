"""Firebase identity provisioning for the admin panel.

Creating a user is done with the Firebase Admin SDK (uses the Cloud Run service
account's ADC + the firebaseauth.admin IAM role). Sending the invite is done via
the Identity Toolkit ``sendOobCode`` REST endpoint with the project's Web API
key, so Firebase itself delivers a native password-reset email — no external
email provider is needed. The user follows that link to set their password.
"""
from __future__ import annotations

import logging

import requests

from ..config import settings

logger = logging.getLogger(__name__)

_OOB_ENDPOINT = "https://identitytoolkit.googleapis.com/v1/accounts:sendOobCode"

_initialised = False


def _ensure_app() -> None:
    """Initialise the default Firebase Admin app once, using ADC."""
    global _initialised
    if _initialised:
        return
    import firebase_admin

    try:
        firebase_admin.get_app()
    except ValueError:
        firebase_admin.initialize_app(options={"projectId": settings.project_id})
    _initialised = True


def create_identity(email: str, full_name: str) -> str:
    """Create the Firebase user (or return the existing one's uid). Idempotent."""
    _ensure_app()
    from firebase_admin import auth as fb_auth

    try:
        user = fb_auth.get_user_by_email(email)
        return user.uid
    except fb_auth.UserNotFoundError:
        user = fb_auth.create_user(
            email=email, display_name=full_name, email_verified=False
        )
        return user.uid


def send_password_setup_email(email: str) -> None:
    """Ask Firebase to send its native password-reset email to the address."""
    if not settings.firebase_api_key:
        raise RuntimeError("FIREBASE_API_KEY is not configured; cannot send email")
    resp = requests.post(
        _OOB_ENDPOINT,
        params={"key": settings.firebase_api_key},
        json={"requestType": "PASSWORD_RESET", "email": email},
        timeout=15,
    )
    if not resp.ok:
        raise RuntimeError(f"sendOobCode failed ({resp.status_code}): {resp.text}")
