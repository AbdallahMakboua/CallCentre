"""ORM models for SLA policies and tracking."""
from __future__ import annotations

import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin
from app.models.mixins import TenantMixin


class SLAPriority(str, enum.Enum):
    """SLA Priority enum - matches TicketPriority."""

    urgent = "urgent"
    high = "high"
    medium = "medium"
    low = "low"


class SLAPolicy(UUIDMixin, TenantMixin, TimestampMixin, Base):
    """SLA Policy model."""

    __tablename__ = "sla_policies"
    __table_args__ = (
        UniqueConstraint("tenant_id", "priority", name="uq_sla_policy_tenant_priority"),
    )

    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    priority: Mapped[SLAPriority] = mapped_column(
        Enum(SLAPriority, name="sla_priority"),
        nullable=False,
    )
    response_time_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    resolution_time_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    business_hours_only: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    # Relationships
    instances: Mapped[list[SLAInstance]] = relationship(
        "SLAInstance", back_populates="policy", cascade="all, delete-orphan"
    )


class SLAInstance(UUIDMixin, TenantMixin, TimestampMixin, Base):
    """SLA Instance tracking for individual tickets."""

    __tablename__ = "sla_instances"
    __table_args__ = (
        Index("ix_sla_instances_ticket", "ticket_id"),
        Index("ix_sla_instances_due", "response_due_at", "resolution_due_at"),
    )

    ticket_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("tickets.id", ondelete="CASCADE"),
        nullable=False,
    )
    policy_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sla_policies.id"),
        nullable=False,
    )
    response_due_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    resolution_due_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    response_met_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    resolution_met_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    response_breached: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    resolution_breached: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    # Relationships
    policy: Mapped[SLAPolicy] = relationship("SLAPolicy", back_populates="instances")
