"""Tenant and TenantSettings ORM models."""
import enum
import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, SoftDeleteMixin, TimestampMixin, UUIDMixin


class TenantStatus(str, enum.Enum):
    active = "active"
    suspended = "suspended"
    cancelled = "cancelled"


class PlanTier(str, enum.Enum):
    free = "free"
    starter = "starter"
    professional = "professional"
    enterprise = "enterprise"


class Tenant(UUIDMixin, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "tenants"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(100), nullable=False, unique=True, index=True)
    domain: Mapped[str | None] = mapped_column(String(255), nullable=True)
    logo_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    status: Mapped[TenantStatus] = mapped_column(
        Enum(TenantStatus, name="tenant_status"),
        nullable=False,
        default=TenantStatus.active,
    )
    plan: Mapped[PlanTier] = mapped_column(
        Enum(PlanTier, name="plan_tier"),
        nullable=False,
        default=PlanTier.free,
    )

    # Relationships
    settings: Mapped["TenantSettings | None"] = relationship(
        "TenantSettings",
        back_populates="tenant",
        uselist=False,
        cascade="all, delete-orphan",
    )
    # Optional billing relationships (only if billing module is loaded)
    subscription: Mapped["Subscription | None"] = relationship(
        "Subscription",
        back_populates="tenant",
        uselist=False,
        cascade="all, delete-orphan",
        lazy="noload",  # Don't auto-load to avoid circular deps
    )
    usage_records: Mapped[list["UsageRecord"]] = relationship(
        "UsageRecord",
        back_populates="tenant",
        cascade="all, delete-orphan",
        lazy="noload",  # Don't auto-load to avoid circular deps
    )


class TenantSettings(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "tenant_settings"

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    timezone: Mapped[str] = mapped_column(
        String(50), nullable=False, default="UTC"
    )
    business_hours: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        default=lambda: {
            "mon": {"start": "09:00", "end": "17:00"},
            "tue": {"start": "09:00", "end": "17:00"},
            "wed": {"start": "09:00", "end": "17:00"},
            "thu": {"start": "09:00", "end": "17:00"},
            "fri": {"start": "09:00", "end": "17:00"},
        },
    )
    holidays: Mapped[list] = mapped_column(
        JSONB, nullable=False, default=list
    )
    ai_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
    )
    ai_confidence_threshold: Mapped[float] = mapped_column(
        nullable=False, default=0.75
    )
    auto_close_hours: Mapped[int] = mapped_column(
        Integer, nullable=False, default=48
    )
    custom_fields: Mapped[dict] = mapped_column(
        JSONB, nullable=False, default=dict
    )

    # Relationships
    tenant: Mapped["Tenant"] = relationship(
        "Tenant", back_populates="settings"
    )
