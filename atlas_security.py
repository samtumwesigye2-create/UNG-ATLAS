"""JANUS-backed authorization for UNG-ATLAS protected APIs."""
import json
import os
import urllib.error
import urllib.request

from fastapi import Header, HTTPException

JANUS_BASE_URL = os.getenv("JANUS_BASE_URL", "https://ung-iam-production.up.railway.app").rstrip("/")
AUTH_TIMEOUT = max(1.0, float(os.getenv("ATLAS_JANUS_TIMEOUT", "5")))


def require_permission(permission: str, authorization: str | None) -> dict:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "JANUS bearer token required")
    token = authorization.split(" ", 1)[1].strip()
    if not token:
        raise HTTPException(401, "JANUS bearer token required")
    request = urllib.request.Request(
        JANUS_BASE_URL + "/v1/auth/introspect",
        data=b"",
        method="POST",
        headers={"Authorization": authorization, "User-Agent": "UNG-ATLAS/tdl-control"},
    )
    try:
        with urllib.request.urlopen(request, timeout=AUTH_TIMEOUT) as response:
            data = json.loads(response.read().decode() or "{}")
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403):
            raise HTTPException(401, "JANUS token invalid or expired") from exc
        raise HTTPException(503, "JANUS authorization unavailable") from exc
    except Exception as exc:
        raise HTTPException(503, "JANUS authorization unavailable") from exc

    principal = data.get("principal") or {}
    permissions = set(principal.get("permissions") or [])
    if permission not in permissions and "ung.admin" not in permissions:
        raise HTTPException(403, "missing_permission:" + permission)
    return principal


def permission_dependency(permission: str):
    def dependency(authorization: str | None = Header(default=None)):
        return require_permission(permission, authorization)
    dependency.__name__ = "require_" + permission.replace(".", "_")
    return dependency
