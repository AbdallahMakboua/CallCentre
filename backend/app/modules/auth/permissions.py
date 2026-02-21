"""RBAC FastAPI dependencies for role-based access control."""
from __future__ import annotations

from collections.abc import Callable

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import get_db
from app.modules.auth.exceptions import InsufficientPermissions
from app.modules.auth.models import User, UserRole
from app.modules.auth.service import AuthService


async def get_current_user(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> User:
    """FastAPI dependency: validate JWT and return current User."""
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authorization required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token = auth_header.removeprefix("Bearer ")
    service = AuthService(db)
    return await service.get_current_user(token)


async def get_current_active_user(
    user: User = Depends(get_current_user),
) -> User:
    """Dependency: ensure user is active."""
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive",
        )
    return user


def require_roles(*roles: UserRole) -> Callable:
    """
    Dependency factory: restrict access to users with specified roles.

    Usage:
        @router.get("/admin-only")
        async def admin_route(user: User = Depends(require_roles(UserRole.admin))):
            ...
    """
    async def checker(user: User = Depends(get_current_active_user)) -> User:
        if user.role not in roles:
            raise InsufficientPermissions(
                f"Required role(s): {[r.value for r in roles]}. "
                f"You have: {user.role.value}"
            )
        return user

    return checker


# Convenient shortcuts
require_admin = require_roles(UserRole.admin)
require_agent_or_admin = require_roles(UserRole.agent, UserRole.admin)
require_any_authenticated = require_roles(
    UserRole.admin, UserRole.agent, UserRole.customer, UserRole.ai_bot
)
