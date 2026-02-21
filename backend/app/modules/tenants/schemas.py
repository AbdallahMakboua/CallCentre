"""Pydantic v2 schemas for the tenants module."""
from __future__ import annotations

import re
import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, field_validator, model_validator

from app.modules.tenants.models import PlanTier, TenantStatus


# ── TenantSettings schemas ───────────────────────────────────────────────────

class TenantSettingsResponse(BaseModel):
    """Read schema for TenantSettings."""

    id: uuid.UUID
    tenant_id: uuid.UUID
    timezone: str
    business_hours: dict[str, Any]
    holidays: list[Any]
    ai_enabled: bool
    ai_confidence_threshold: float
    auto_close_hours: int
    custom_fields: dict[str, Any]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class TenantSettingsUpdate(BaseModel):
    """Partial-update schema for TenantSettings (all fields optional)."""

    timezone: str | None = None
    business_hours: dict[str, Any] | None = None
    holidays: list[Any] | None = None
    ai_enabled: bool | None = None
    ai_confidence_threshold: float | None = Field(default=None, ge=0.0, le=1.0)
    auto_close_hours: int | None = Field(default=None, ge=1)
    custom_fields: dict[str, Any] | None = None


# ── Tenant schemas ───────────────────────────────────────────────────────────

_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,98}[a-z0-9]$|^[a-z0-9]{1,2}$")


class TenantCreate(BaseModel):
    """Schema for creating a new tenant."""

    name: str = Field(..., min_length=2, max_length=255)
    slug: str = Field(..., min_length=2, max_length=100)
    plan: PlanTier = PlanTier.free

    @field_validator("slug")
    @classmethod
    def validate_slug(cls, v: str) -> str:
        slug = v.lower()
        if not re.match(r"^[a-z0-9][a-z0-9-]*[a-z0-9]$|^[a-z0-9]{1,2}$", slug):
            raise ValueError(
                "Slug must be lowercase alphanumeric with optional hyphens "
                "(cannot start or end with a hyphen)"
            )
        return slug


class TenantUpdate(BaseModel):
    """Partial-update schema for Tenant top-level fields."""

    name: str | None = Field(default=None, min_length=2, max_length=255)
    domain: str | None = None
    logo_url: str | None = None


class TenantResponse(BaseModel):
    """Read schema for Tenant (may include nested settings)."""

    id: uuid.UUID
    name: str
    slug: str
    domain: str | None
    logo_url: str | None
    status: TenantStatus
    plan: PlanTier
    created_at: datetime
    settings: TenantSettingsResponse | None = None

    model_config = {"from_attributes": True}


# ── Onboarding schemas ───────────────────────────────────────────────────────

_PASSWORD_UPPER = re.compile(r"[A-Z]")
_PASSWORD_DIGIT = re.compile(r"\d")


class OnboardingRequest(BaseModel):
    """Combined schema: tenant data + first admin user data."""

    # Tenant fields
    name: str = Field(..., min_length=2, max_length=255)
    slug: str = Field(..., min_length=2, max_length=100)
    plan: PlanTier = PlanTier.free

    # Admin user fields
    email: str = Field(..., max_length=255)
    password: str = Field(..., min_length=8)
    first_name: str = Field(..., min_length=1, max_length=100)
    last_name: str = Field(..., min_length=1, max_length=100)

    @field_validator("slug")
    @classmethod
    def validate_slug(cls, v: str) -> str:
        slug = v.lower()
        if not re.match(r"^[a-z0-9][a-z0-9-]*[a-z0-9]$|^[a-z0-9]{1,2}$", slug):
            raise ValueError(
                "Slug must be lowercase alphanumeric with optional hyphens "
                "(cannot start or end with a hyphen)"
            )
        return slug

    @field_validator("password")
    @classmethod
    def validate_password_complexity(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters long")
        if not _PASSWORD_UPPER.search(v):
            raise ValueError("Password must contain at least one uppercase letter")
        if not _PASSWORD_DIGIT.search(v):
            raise ValueError("Password must contain at least one digit")
        return v

    def to_tenant_create(self) -> TenantCreate:
        return TenantCreate(name=self.name, slug=self.slug, plan=self.plan)


class OnboardingResponse(BaseModel):
    """Response returned after successful tenant onboarding."""

    tenant: TenantResponse
    message: str

    model_config = {"from_attributes": True}
