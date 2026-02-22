"""Service layer for the tenants module."""
from __future__ import annotations

import uuid
from typing import Sequence

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.modules.auth.models import User, UserRole
from app.modules.auth.security import hash_password
from app.modules.tenants.exceptions import (
    TenantNotFound,
    TenantSettingsNotFound,
    TenantSlugConflict,
)
from app.modules.tenants.models import Tenant, TenantSettings
from app.modules.tenants.schemas import (
    OnboardingRequest,
    TenantCreate,
    TenantSettingsUpdate,
    TenantUpdate,
)


class TenantService:
    """Async service for tenant CRUD and onboarding."""

    # ── Helpers ──────────────────────────────────────────────────────────────

    async def _slug_exists(self, db: AsyncSession, slug: str) -> bool:
        result = await db.execute(
            select(Tenant.slug).where(Tenant.slug == slug, Tenant.deleted_at.is_(None))
        )
        return result.scalar_one_or_none() is not None

    # ── Core CRUD ────────────────────────────────────────────────────────────

    async def create_tenant(self, db: AsyncSession, data: TenantCreate) -> Tenant:
        """
        Create a Tenant row + default TenantSettings row.

        Raises :class:`TenantSlugConflict` (HTTP 409) if the slug is taken.
        """
        if await self._slug_exists(db, data.slug):
            raise TenantSlugConflict(data.slug)

        tenant = Tenant(
            name=data.name,
            slug=data.slug,
            plan=data.plan,
        )
        db.add(tenant)
        # Flush to get tenant.id before creating settings
        await db.flush()

        settings = TenantSettings(tenant_id=tenant.id)
        db.add(settings)

        try:
            await db.commit()
        except IntegrityError:
            await db.rollback()
            raise TenantSlugConflict(data.slug)

        await db.refresh(tenant)
        await db.refresh(settings)
        return tenant

    async def onboard_tenant(
        self, db: AsyncSession, data: OnboardingRequest
    ) -> tuple[Tenant, User]:
        """
        Create a Tenant + admin User in a single transaction.

        Returns ``(tenant, user)`` after committing.
        """
        tenant_data = data.to_tenant_create()

        if await self._slug_exists(db, tenant_data.slug):
            raise TenantSlugConflict(tenant_data.slug)

        tenant = Tenant(
            name=tenant_data.name,
            slug=tenant_data.slug,
            plan=tenant_data.plan,
        )
        db.add(tenant)
        await db.flush()  # populate tenant.id

        settings = TenantSettings(tenant_id=tenant.id)
        db.add(settings)

        user = User(
            tenant_id=tenant.id,
            email=data.email,
            password_hash=hash_password(data.password),
            first_name=data.first_name,
            last_name=data.last_name,
            role=UserRole.admin,
            is_active=True,
        )
        db.add(user)

        try:
            await db.commit()
        except IntegrityError:
            await db.rollback()
            raise TenantSlugConflict(tenant_data.slug)

        # Eager load settings relationship to avoid lazy-load serialization errors
        await db.refresh(tenant, attribute_names=["settings"])
        await db.refresh(user)
        return tenant, user

    async def get_tenant(self, db: AsyncSession, tenant_id: uuid.UUID) -> Tenant:
        """
        Fetch a Tenant by PK with its settings eagerly loaded.

        Raises :class:`TenantNotFound` (HTTP 404) if not found or soft-deleted.
        """
        result = await db.execute(
            select(Tenant)
            .options(joinedload(Tenant.settings))
            .where(Tenant.id == tenant_id, Tenant.deleted_at.is_(None))
        )
        tenant = result.unique().scalar_one_or_none()
        if tenant is None:
            raise TenantNotFound(str(tenant_id))
        return tenant

    async def update_tenant(
        self, db: AsyncSession, tenant_id: uuid.UUID, data: TenantUpdate
    ) -> Tenant:
        """Partial-update top-level Tenant fields (only non-None values)."""
        tenant = await self.get_tenant(db, tenant_id)

        update_data = data.model_dump(exclude_none=True)
        for field, value in update_data.items():
            setattr(tenant, field, value)

        await db.commit()
        await db.refresh(tenant)
        return tenant

    async def update_settings(
        self,
        db: AsyncSession,
        tenant_id: uuid.UUID,
        data: TenantSettingsUpdate,
    ) -> TenantSettings:
        """Partial-update TenantSettings for the given tenant."""
        tenant = await self.get_tenant(db, tenant_id)
        settings: TenantSettings | None = tenant.settings
        if settings is None:
            raise TenantSettingsNotFound()

        update_data = data.model_dump(exclude_none=True)
        for field, value in update_data.items():
            setattr(settings, field, value)

        await db.commit()
        await db.refresh(settings)
        return settings

    async def list_tenants(
        self, db: AsyncSession, skip: int = 0, limit: int = 50
    ) -> Sequence[Tenant]:
        """
        List all tenants (super-admin use only).

        Ordered by creation date descending; no tenant filter applied.
        """
        result = await db.execute(
            select(Tenant)
            .options(joinedload(Tenant.settings))
            .where(Tenant.deleted_at.is_(None))
            .order_by(Tenant.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        return result.unique().scalars().all()
