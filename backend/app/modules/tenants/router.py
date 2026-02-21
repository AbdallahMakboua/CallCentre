"""Tenant management API routes."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.dependencies import get_db, get_tenant_id
from app.modules.auth.models import User
from app.modules.auth.permissions import require_admin, require_any_authenticated
from app.modules.tenants.schemas import (
    OnboardingRequest,
    OnboardingResponse,
    TenantResponse,
    TenantSettingsResponse,
    TenantSettingsUpdate,
    TenantUpdate,
)
from app.modules.tenants.service import TenantService

router = APIRouter(prefix="/tenants", tags=["tenants"])

_service = TenantService()


# ── POST /tenants/onboard — public ───────────────────────────────────────────


@router.post(
    "/onboard",
    response_model=OnboardingResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Onboard a new tenant + admin user",
)
async def onboard_tenant(
    data: OnboardingRequest,
    db: AsyncSession = Depends(get_db),
) -> OnboardingResponse:
    """Public endpoint — creates a Tenant and its first admin User."""
    tenant, _user = await _service.onboard_tenant(db, data)
    return OnboardingResponse(
        tenant=TenantResponse.model_validate(tenant),
        message="Tenant created successfully. Please log in.",
    )


# ── GET /tenants/current — any authenticated ─────────────────────────────────


@router.get(
    "/current",
    response_model=TenantResponse,
    summary="Get current tenant",
)
async def get_current_tenant(
    tenant_id: uuid.UUID = Depends(get_tenant_id),
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(require_any_authenticated),
) -> TenantResponse:
    """Return the tenant associated with the authenticated user's token."""
    tenant = await _service.get_tenant(db, tenant_id)
    return TenantResponse.model_validate(tenant)


# ── PATCH /tenants/current — admin only ──────────────────────────────────────


@router.patch(
    "/current",
    response_model=TenantResponse,
    summary="Update current tenant (admin only)",
)
async def update_current_tenant(
    data: TenantUpdate,
    tenant_id: uuid.UUID = Depends(get_tenant_id),
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(require_admin),
) -> TenantResponse:
    """Partially update top-level tenant fields. Admin role required."""
    tenant = await _service.update_tenant(db, tenant_id, data)
    return TenantResponse.model_validate(tenant)


# ── GET /tenants/current/settings — any authenticated ────────────────────────


@router.get(
    "/current/settings",
    response_model=TenantSettingsResponse,
    summary="Get current tenant settings",
)
async def get_current_settings(
    tenant_id: uuid.UUID = Depends(get_tenant_id),
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(require_any_authenticated),
) -> TenantSettingsResponse:
    """Return settings for the authenticated user's tenant."""
    tenant = await _service.get_tenant(db, tenant_id)
    return TenantSettingsResponse.model_validate(tenant.settings)


# ── PATCH /tenants/current/settings — admin only ─────────────────────────────


@router.patch(
    "/current/settings",
    response_model=TenantSettingsResponse,
    summary="Update current tenant settings (admin only)",
)
async def update_current_settings(
    data: TenantSettingsUpdate,
    tenant_id: uuid.UUID = Depends(get_tenant_id),
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(require_admin),
) -> TenantSettingsResponse:
    """Partially update tenant settings. Admin role required."""
    settings = await _service.update_settings(db, tenant_id, data)
    return TenantSettingsResponse.model_validate(settings)
