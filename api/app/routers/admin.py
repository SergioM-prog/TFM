"""Admin control plane: manage users and their per-model permissions.

Every endpoint here requires the caller to be an administrator, except
``POST /admin/bootstrap`` which is self-guarding (dev only, and only while no
administrator exists yet) so the deploy can seed the first admin.
"""
from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException

from ..auth import require_admin
from ..config import settings
from ..schemas import (
    AppUser,
    AppUserListResponse,
    CreateUserRequest,
    UpdatePermissionsRequest,
    UpdateUserRequest,
)
from ..services import identity, permissions

logger = logging.getLogger(__name__)
router = APIRouter()


def _find_user(email: str) -> AppUser:
    key = email.strip().lower()
    for u in permissions.list_users():
        if u["email"].strip().lower() == key:
            return AppUser(**u)
    raise HTTPException(status_code=404, detail="Usuario no encontrado")


@router.get("/users", response_model=AppUserListResponse)
def list_users(_: str = Depends(require_admin)) -> AppUserListResponse:
    return AppUserListResponse(items=[AppUser(**u) for u in permissions.list_users()])


@router.post("/users", response_model=AppUser, status_code=201)
def create_user(body: CreateUserRequest, admin_email: str = Depends(require_admin)) -> AppUser:
    email = body.email.strip().lower()
    if "@" not in email:
        raise HTTPException(status_code=422, detail="Correo no válido")

    try:
        uid = identity.create_identity(email, body.full_name)
    except Exception as exc:  # noqa: BLE001 - surface as a gateway error
        raise HTTPException(status_code=502, detail=f"No se pudo crear la identidad: {exc}")

    permissions.upsert_user(
        email, body.full_name, body.is_admin,
        invited_by=admin_email or "bootstrap", firebase_uid=uid, status="invited",
    )
    permissions.replace_permissions(email, [p.model_dump() for p in body.permissions])

    # The invite email is best-effort: the user exists even if delivery fails,
    # and the admin can resend by re-saving the user.
    try:
        identity.send_password_setup_email(email)
    except Exception as exc:  # noqa: BLE001
        logger.warning("User %s created but invite email failed: %s", email, exc)

    return _find_user(email)


@router.put("/users/{email}/permissions", response_model=AppUser)
def update_permissions(
    email: str, body: UpdatePermissionsRequest, _: str = Depends(require_admin)
) -> AppUser:
    _find_user(email)  # 404 if unknown
    permissions.replace_permissions(email, [p.model_dump() for p in body.permissions])
    return _find_user(email)


@router.patch("/users/{email}", response_model=AppUser)
def update_user(
    email: str, body: UpdateUserRequest, _: str = Depends(require_admin)
) -> AppUser:
    _find_user(email)  # 404 if unknown
    permissions.set_admin(email, body.is_admin)
    return _find_user(email)


@router.post("/bootstrap")
def bootstrap() -> dict[str, str]:
    """Seed the first administrator (dev only, while none exists yet)."""
    if settings.env != "dev":
        raise HTTPException(status_code=403, detail="Bootstrap solo disponible en dev")
    if not settings.admin_bootstrap_email:
        raise HTTPException(status_code=400, detail="ADMIN_BOOTSTRAP_EMAIL sin configurar")
    if permissions.count_admins() > 0:
        raise HTTPException(status_code=409, detail="Ya existe un administrador")

    email = settings.admin_bootstrap_email.strip().lower()
    try:
        uid = identity.create_identity(email, "Administrador")
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"No se pudo crear la identidad admin: {exc}")

    permissions.upsert_user(
        email, "Administrador", True, invited_by="bootstrap", firebase_uid=uid, status="invited",
    )
    try:
        identity.send_password_setup_email(email)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Admin bootstrap email failed: %s", exc)

    return {"status": "created", "email": email}
