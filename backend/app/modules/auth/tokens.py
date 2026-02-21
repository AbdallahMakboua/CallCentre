"""JWT access and refresh token creation and verification."""
from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from jose import JWTError, jwt

from app.config import settings
from app.modules.auth.models import UserRole


def create_access_token(
    user_id: uuid.UUID,
    tenant_id: uuid.UUID,
    role: UserRole,
) -> str:
    """
    Create a short-lived JWT access token.

    Payload:
    - sub: user_id
    - tid: tenant_id
    - role: user role
    - jti: unique token ID (for future revocation)
    - exp: expiry timestamp
    """
    now = datetime.now(UTC)
    expire = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {
        "sub": str(user_id),
        "tid": str(tenant_id),
        "role": role.value,
        "jti": str(uuid.uuid4()),
        "iat": now,
        "exp": expire,
        "type": "access",
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def create_refresh_token(
    user_id: uuid.UUID,
    tenant_id: uuid.UUID,
) -> str:
    """
    Create a long-lived JWT refresh token.

    Payload:
    - sub: user_id
    - tid: tenant_id
    - jti: unique token ID (stored in Redis for revocation)
    - exp: expiry timestamp
    """
    now = datetime.now(UTC)
    expire = now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    payload = {
        "sub": str(user_id),
        "tid": str(tenant_id),
        "jti": str(uuid.uuid4()),
        "iat": now,
        "exp": expire,
        "type": "refresh",
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_token(token: str) -> dict:
    """
    Decode and validate a JWT token.

    Raises:
        JWTError: if token is invalid or expired
    """
    return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])


def get_token_jti(token: str) -> str | None:
    """Extract the JTI from a token without raising (used for soft revocation)."""
    try:
        payload = decode_token(token)
        return payload.get("jti")
    except JWTError:
        return None
