"""The caller's own account: permissions used by the frontend to gate the UI."""
from __future__ import annotations

from fastapi import APIRouter, Request

from ..auth import caller_email
from ..schemas import ModelPermission, MyPermissions
from ..services import permissions

router = APIRouter()


@router.get("/permissions", response_model=MyPermissions)
def my_permissions(request: Request) -> MyPermissions:
    email = caller_email(request)
    perms = permissions.get_permissions(email)
    models = [
        ModelPermission(model_id=mid, can_view=acc["can_view"], can_infer=acc["can_infer"])
        for mid, acc in perms["models"].items()
    ]
    return MyPermissions(email=email, is_admin=perms["is_admin"], models=models)
