"""Shared FastAPI dependencies."""
from __future__ import annotations

import uuid
from collections.abc import AsyncGenerator

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import AsyncSessionLocal, get_db_session


async def get_db(request: Request) -> AsyncGenerator[AsyncSession, None]:
    """
    Yield an async DB session with the tenant context set.

    Sets PostgreSQL session variable `app.current_tenant_id` so that
    Row-Level Security policies filter data to the current tenant.
    """
    async with AsyncSessionLocal() as session:
        try:
            tenant_id: uuid.UUID | None = getattr(
                request.state, "tenant_id", None
            )
            if tenant_id is not None:
                # Use set_config() for proper parameterization
                # set_config(setting_name, new_value, is_local)
                await session.execute(
                    text("SELECT set_config('app.current_tenant_id', :tid, true)"),
                    {"tid": str(tenant_id)},
                )
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


def get_tenant_id(request: Request) -> uuid.UUID:
    """Extract tenant_id from request state (set by TenantMiddleware)."""
    tenant_id: uuid.UUID | None = getattr(request.state, "tenant_id", None)
    if tenant_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )
    return tenant_id


# Alias for backward compatibility
get_current_tenant_id = get_tenant_id
