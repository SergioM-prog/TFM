"""User + per-model permission storage in BigQuery.

Two tables in the ``app_data`` dataset:

* ``app_users``               — one row per managed user (identity + admin flag).
* ``user_model_permissions``  — one row per user x model (can_view / can_infer).

Permissions are keyed by email (what the admin types); the Firebase uid is
filled in on first sign-in. Reads are cached briefly in-process so the
per-request authorization checks (Fase 2) do not hit BigQuery every time.
"""
from __future__ import annotations

import logging
import time
from typing import Any

from google.cloud import bigquery

from ..config import settings

logger = logging.getLogger(__name__)

# Short-lived cache of a user's resolved permissions, keyed by email.
_CACHE_TTL_S = 30
_perm_cache: dict[str, tuple[float, dict[str, Any]]] = {}

_client: bigquery.Client | None = None


def _bq() -> bigquery.Client:
    global _client
    if _client is None:
        _client = bigquery.Client(project=settings.project_id)
    return _client


def _users_ref() -> str:
    return f"`{settings.project_id}.{settings.app_dataset}.{settings.app_users_table}`"


def _perms_ref() -> str:
    return f"`{settings.project_id}.{settings.app_dataset}.{settings.user_permissions_table}`"


def _norm(email: str) -> str:
    return (email or "").strip().lower()


def _param(name: str, kind: str, value: Any) -> bigquery.ScalarQueryParameter:
    return bigquery.ScalarQueryParameter(name, kind, value)


def _run(query: str, params: list[bigquery.ScalarQueryParameter]) -> list[Any]:
    job = _bq().query(query, job_config=bigquery.QueryJobConfig(query_parameters=params))
    return list(job.result())


def invalidate(email: str | None = None) -> None:
    """Drop cached permissions for one user (or all) after a write."""
    if email is None:
        _perm_cache.clear()
    else:
        _perm_cache.pop(_norm(email), None)


# ---- Reads ---------------------------------------------------------------


def get_permissions(email: str) -> dict[str, Any]:
    """Resolve a user's access: {'exists', 'is_admin', 'models': {id: {...}}}.

    Cached for a few seconds. An unknown user resolves to no access.
    """
    key = _norm(email)
    cached = _perm_cache.get(key)
    now = time.time()
    if cached and now - cached[0] < _CACHE_TTL_S:
        return cached[1]

    user_rows = _run(
        f"SELECT is_admin FROM {_users_ref()} WHERE LOWER(email) = @email LIMIT 1",
        [_param("email", "STRING", key)],
    )
    if not user_rows:
        result = {"exists": False, "is_admin": False, "models": {}}
        _perm_cache[key] = (now, result)
        return result

    perm_rows = _run(
        f"""SELECT model_id, can_view, can_infer
            FROM {_perms_ref()} WHERE LOWER(email) = @email""",
        [_param("email", "STRING", key)],
    )
    models = {
        r["model_id"]: {"can_view": bool(r["can_view"]), "can_infer": bool(r["can_infer"])}
        for r in perm_rows
    }
    result = {"exists": True, "is_admin": bool(user_rows[0]["is_admin"]), "models": models}
    _perm_cache[key] = (now, result)
    return result


def is_admin(email: str) -> bool:
    return bool(get_permissions(email).get("is_admin"))


def count_admins() -> int:
    rows = _run(
        f"SELECT COUNT(*) AS n FROM {_users_ref()} WHERE is_admin = TRUE", []
    )
    return int(rows[0]["n"]) if rows else 0


def list_users() -> list[dict[str, Any]]:
    """All managed users with their per-model permissions, newest first."""
    users = _run(
        f"""SELECT email, full_name, is_admin, status, created_at
            FROM {_users_ref()} ORDER BY created_at DESC""",
        [],
    )
    perms = _run(
        f"SELECT email, model_id, can_view, can_infer FROM {_perms_ref()}", []
    )
    by_email: dict[str, list[dict[str, Any]]] = {}
    for p in perms:
        by_email.setdefault(_norm(p["email"]), []).append(
            {
                "model_id": p["model_id"],
                "can_view": bool(p["can_view"]),
                "can_infer": bool(p["can_infer"]),
            }
        )
    out: list[dict[str, Any]] = []
    for u in users:
        out.append(
            {
                "email": u["email"],
                "full_name": u["full_name"],
                "is_admin": bool(u["is_admin"]),
                "status": u["status"],
                "created_at": u["created_at"].isoformat() if u["created_at"] else "",
                "permissions": by_email.get(_norm(u["email"]), []),
            }
        )
    return out


# ---- Writes --------------------------------------------------------------


def upsert_user(
    email: str,
    full_name: str,
    is_admin_flag: bool,
    invited_by: str,
    firebase_uid: str | None = None,
    status: str = "invited",
) -> None:
    """Create or update a user row (idempotent MERGE keyed by email)."""
    query = f"""
        MERGE {_users_ref()} T
        USING (SELECT @email AS email) S
        ON LOWER(T.email) = LOWER(S.email)
        WHEN MATCHED THEN UPDATE SET
            full_name    = @full_name,
            is_admin     = @is_admin,
            firebase_uid = COALESCE(@firebase_uid, T.firebase_uid),
            status       = @status
        WHEN NOT MATCHED THEN INSERT
            (email, full_name, firebase_uid, is_admin, status, created_at, invited_by)
        VALUES
            (@email, @full_name, @firebase_uid, @is_admin, @status,
             CURRENT_TIMESTAMP(), @invited_by)
    """
    _run(
        query,
        [
            _param("email", "STRING", _norm(email)),
            _param("full_name", "STRING", full_name),
            _param("firebase_uid", "STRING", firebase_uid),
            _param("is_admin", "BOOL", is_admin_flag),
            _param("status", "STRING", status),
            _param("invited_by", "STRING", invited_by),
        ],
    )
    invalidate(email)


def set_admin(email: str, is_admin_flag: bool) -> None:
    _run(
        f"UPDATE {_users_ref()} SET is_admin = @is_admin WHERE LOWER(email) = @email",
        [_param("is_admin", "BOOL", is_admin_flag), _param("email", "STRING", _norm(email))],
    )
    invalidate(email)


def replace_permissions(email: str, permissions: list[dict[str, Any]]) -> None:
    """Replace a user's whole permission set (delete + insert the given rows)."""
    key = _norm(email)
    _run(
        f"DELETE FROM {_perms_ref()} WHERE LOWER(email) = @email",
        [_param("email", "STRING", key)],
    )
    for perm in permissions:
        model_id = perm.get("model_id")
        if model_id not in settings.allowed_models:
            continue
        # Skip rows that grant nothing (keeps the table minimal).
        if not perm.get("can_view") and not perm.get("can_infer"):
            continue
        _run(
            f"""INSERT INTO {_perms_ref()}
                (email, model_id, can_view, can_infer, updated_at)
                VALUES (@email, @model_id, @can_view, @can_infer, CURRENT_TIMESTAMP())""",
            [
                _param("email", "STRING", key),
                _param("model_id", "STRING", model_id),
                _param("can_view", "BOOL", bool(perm.get("can_view"))),
                _param("can_infer", "BOOL", bool(perm.get("can_infer"))),
            ],
        )
    invalidate(email)
