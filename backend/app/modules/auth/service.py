"""Authentication service: register, login, refresh, logout."""
from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import redis.asyncio as aioredis
from jose import JWTError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.modules.auth.exceptions import (
    EmailAlreadyExists,
    InactiveUser,
    InvalidCredentials,
    InvalidToken,
    TenantNotFound,
    TokenRevoked,
)
from app.modules.auth.models import User, UserRole
from app.modules.auth.security import hash_password, verify_password
from app.modules.auth.tokens import (
    create_access_token,
    create_refresh_token,
    decode_token,
)
from app.modules.auth.schemas import LoginResponse, TokenRefreshResponse, UserResponse
from app.modules.tenants.models import Tenant

# Redis client (module-level, connection pooled)
_redis: aioredis.Redis | None = None


def _get_redis() -> aioredis.Redis:
    global _redis
    if _redis is None:
        _redis = aioredis.from_url(
            settings.REDIS_URL, encoding="utf-8", decode_responses=True
        )
    return _redis


def _refresh_token_key(jti: str) -> str:
    return f"refresh_token:{jti}"


def _reset_token_key(token: str) -> str:
    return f"password_reset:{token}"


class AuthService:
    """Stateless auth service — all methods accept db session as parameter."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.redis = _get_redis()

    async def _get_tenant_by_slug(self, slug: str) -> Tenant:
        result = await self.db.execute(
            select(Tenant).where(Tenant.slug == slug, Tenant.deleted_at.is_(None))
        )
        tenant = result.scalar_one_or_none()
        if tenant is None:
            raise TenantNotFound()
        return tenant

    async def _get_user_by_email(
        self, email: str, tenant_id: uuid.UUID
    ) -> User | None:
        result = await self.db.execute(
            select(User).where(
                User.email == email,
                User.tenant_id == tenant_id,
                User.deleted_at.is_(None),
            )
        )
        return result.scalar_one_or_none()

    def _make_tokens(self, user: User) -> tuple[str, str]:
        """Create (access_token, refresh_token) pair."""
        access = create_access_token(user.id, user.tenant_id, user.role)
        refresh = create_refresh_token(user.id, user.tenant_id)
        return access, refresh

    async def _store_refresh_token(self, token: str) -> None:
        """Store refresh token JTI in Redis with TTL."""
        try:
            payload = decode_token(token)
            jti = payload["jti"]
            ttl = settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400
            await self.redis.setex(_refresh_token_key(jti), ttl, "valid")
        except Exception:
            pass  # Redis failure should not break auth

    async def _revoke_refresh_token(self, token: str) -> None:
        """Remove refresh token JTI from Redis."""
        try:
            payload = decode_token(token)
            jti = payload["jti"]
            await self.redis.delete(_refresh_token_key(jti))
        except Exception:
            pass

    async def _is_refresh_token_valid(self, jti: str) -> bool:
        """Check if refresh token JTI exists in Redis (not revoked)."""
        try:
            result = await self.redis.get(_refresh_token_key(jti))
            return result == "valid"
        except Exception:
            return True  # Redis down: fail open (log in prod)

    async def register(
        self,
        email: str,
        password: str,
        first_name: str,
        last_name: str,
        tenant_slug: str,
    ) -> User:
        """Register a new user under an existing tenant."""
        tenant = await self._get_tenant_by_slug(tenant_slug)

        existing = await self._get_user_by_email(email, tenant.id)
        if existing is not None:
            raise EmailAlreadyExists()

        user = User(
            tenant_id=tenant.id,
            email=email.lower().strip(),
            password_hash=hash_password(password),
            first_name=first_name,
            last_name=last_name,
            role=UserRole.customer,
            is_active=True,
        )
        self.db.add(user)
        await self.db.commit()
        await self.db.refresh(user)
        return user

    async def login(
        self, email: str, password: str, tenant_slug: str
    ) -> LoginResponse:
        """Authenticate user and return token pair."""
        tenant = await self._get_tenant_by_slug(tenant_slug)
        user = await self._get_user_by_email(email.lower().strip(), tenant.id)

        if user is None or not verify_password(password, user.password_hash):
            raise InvalidCredentials()

        if not user.is_active:
            raise InactiveUser()

        access, refresh = self._make_tokens(user)
        await self._store_refresh_token(refresh)

        # Update last_login
        user.last_login = datetime.now(UTC)
        await self.db.commit()

        return LoginResponse(
            access_token=access,
            refresh_token=refresh,
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            user=UserResponse.model_validate(user),
        )

    async def refresh(self, refresh_token: str) -> TokenRefreshResponse:
        """Rotate refresh token and return new token pair."""
        try:
            payload = decode_token(refresh_token)
        except JWTError:
            raise InvalidToken()

        if payload.get("type") != "refresh":
            raise InvalidToken()

        jti = payload.get("jti", "")
        if not await self._is_refresh_token_valid(jti):
            raise TokenRevoked()

        user_id = uuid.UUID(payload["sub"])
        tenant_id = uuid.UUID(payload["tid"])

        result = await self.db.execute(
            select(User).where(
                User.id == user_id,
                User.tenant_id == tenant_id,
                User.is_active.is_(True),
                User.deleted_at.is_(None),
            )
        )
        user = result.scalar_one_or_none()
        if user is None:
            raise InvalidToken()

        # Revoke old, issue new
        await self._revoke_refresh_token(refresh_token)
        new_access, new_refresh = self._make_tokens(user)
        await self._store_refresh_token(new_refresh)

        return TokenRefreshResponse(
            access_token=new_access,
            refresh_token=new_refresh,
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        )

    async def logout(self, refresh_token: str) -> None:
        """Revoke the refresh token."""
        await self._revoke_refresh_token(refresh_token)

    async def get_current_user(self, token: str) -> User:
        """Validate access token and return the current user."""
        try:
            payload = decode_token(token)
        except JWTError:
            raise InvalidToken()

        if payload.get("type") != "access":
            raise InvalidToken()

        user_id = uuid.UUID(payload["sub"])
        tenant_id = uuid.UUID(payload["tid"])

        result = await self.db.execute(
            select(User).where(
                User.id == user_id,
                User.tenant_id == tenant_id,
                User.is_active.is_(True),
                User.deleted_at.is_(None),
            )
        )
        user = result.scalar_one_or_none()
        if user is None:
            raise InvalidToken()
        return user
