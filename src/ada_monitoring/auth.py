"""Optional internal JWT for ada-monitoring."""

from __future__ import annotations

import logging
from typing import Any

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from ada_monitoring.config import Settings, get_settings

log = logging.getLogger(__name__)
_bearer = HTTPBearer(auto_error=False)


def decode_internal_jwt(token: str, settings: Settings) -> dict[str, Any]:
    secret = (settings.monitoring_internal_jwt_secret or "").strip()
    if not secret:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="MONITORING_INTERNAL_JWT_SECRET not configured",
        )
    try:
        payload = jwt.decode(
            token,
            secret,
            algorithms=["HS256"],
            options={"verify_aud": False},
        )
    except jwt.ExpiredSignatureError as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token expired") from e
    except jwt.InvalidTokenError as e:
        log.warning("monitoring jwt invalid: %s", e)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token") from e

    expected = (settings.monitoring_internal_jwt_issuer or "ada-monitoring").strip()
    if str(payload.get("iss") or "") != expected:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token issuer",
        )
    return payload


def verify_optional(settings: Settings, creds: HTTPAuthorizationCredentials | None) -> dict[str, Any] | None:
    if not (settings.monitoring_internal_jwt_secret or "").strip():
        return None
    if creds is None or creds.scheme.lower() != "bearer":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing bearer token")
    return decode_internal_jwt(creds.credentials, settings)


def require_auth_if_configured():
    async def _dep(
        creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
    ) -> dict[str, Any] | None:
        settings = get_settings()
        return verify_optional(settings, creds)

    return _dep
