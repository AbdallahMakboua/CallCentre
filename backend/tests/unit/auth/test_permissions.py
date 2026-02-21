"""Unit tests for RBAC permission dependencies."""
import os
import uuid
import pytest
from unittest.mock import AsyncMock, MagicMock

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://x:x@localhost/x")
os.environ.setdefault("SECRET_KEY", "test-secret-key-that-is-at-least-64-characters-long-for-testing-ok")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")

from fastapi import HTTPException
from app.modules.auth.models import User, UserRole
from app.modules.auth.permissions import require_roles
from app.modules.auth.exceptions import InsufficientPermissions


def _make_user(role: UserRole) -> User:
    user = MagicMock(spec=User)
    user.role = role
    user.is_active = True
    user.id = uuid.uuid4()
    user.tenant_id = uuid.uuid4()
    return user


class TestRequireRoles:
    @pytest.mark.asyncio
    async def test_admin_passes_admin_check(self):
        admin_user = _make_user(UserRole.admin)
        checker = require_roles(UserRole.admin)
        result = await checker(user=admin_user)
        assert result == admin_user

    @pytest.mark.asyncio
    async def test_customer_fails_admin_check(self):
        customer = _make_user(UserRole.customer)
        checker = require_roles(UserRole.admin)
        with pytest.raises(InsufficientPermissions):
            await checker(user=customer)

    @pytest.mark.asyncio
    async def test_agent_passes_agent_or_admin_check(self):
        agent = _make_user(UserRole.agent)
        checker = require_roles(UserRole.agent, UserRole.admin)
        result = await checker(user=agent)
        assert result == agent

    @pytest.mark.asyncio
    async def test_admin_passes_agent_or_admin_check(self):
        admin = _make_user(UserRole.admin)
        checker = require_roles(UserRole.agent, UserRole.admin)
        result = await checker(user=admin)
        assert result == admin

    @pytest.mark.asyncio
    async def test_customer_fails_agent_or_admin_check(self):
        customer = _make_user(UserRole.customer)
        checker = require_roles(UserRole.agent, UserRole.admin)
        with pytest.raises(InsufficientPermissions):
            await checker(user=customer)
