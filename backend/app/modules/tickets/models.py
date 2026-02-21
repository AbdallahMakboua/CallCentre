"""ORM models for tickets module."""
from __future__ import annotations

import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    ARRAY,
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, SoftDeleteMixin, TimestampMixin, UUIDMixin
from app.models.mixins import TenantMixin


class TicketStatus(str, enum.Enum):
    """Ticket status enum."""

    open = "open"
    in_progress = "in_progress"
    pending = "pending"
    resolved = "resolved"
    closed = "closed"


class TicketPriority(str, enum.Enum):
    """Ticket priority enum."""

    low = "low"
    medium = "medium"
    high = "high"
    urgent = "urgent"


class TicketSource(str, enum.Enum):
    """Ticket source enum."""

    web = "web"
    email = "email"
    api = "api"
    ai = "ai"


class ActivityAction(str, enum.Enum):
    """Ticket activity action enum."""

    created = "created"
    status_changed = "status_changed"
    priority_changed = "priority_changed"
    assigned = "assigned"
    unassigned = "unassigned"
    commented = "commented"
    title_changed = "title_changed"
    description_changed = "description_changed"
    category_changed = "category_changed"
    tags_changed = "tags_changed"


class Ticket(UUIDMixin, TenantMixin, TimestampMixin, SoftDeleteMixin, Base):
    """Ticket model."""

    __tablename__ = "tickets"
    __table_args__ = (
        Index("ix_tickets_tenant_status", "tenant_id", "status"),
        Index("ix_tickets_tenant_assignee", "tenant_id", "assignee_id"),
        Index("ix_tickets_tenant_requester", "tenant_id", "requester_id"),
        Index("ix_tickets_tenant_created", "tenant_id", "created_at"),
        UniqueConstraint("tenant_id", "ticket_number", name="uq_tickets_tenant_number"),
    )

    ticket_number: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[TicketStatus] = mapped_column(
        Enum(TicketStatus, name="ticket_status"),
        nullable=False,
        default=TicketStatus.open,
    )
    priority: Mapped[TicketPriority] = mapped_column(
        Enum(TicketPriority, name="ticket_priority"),
        nullable=False,
        default=TicketPriority.medium,
    )
    category: Mapped[str | None] = mapped_column(String(100), nullable=True)
    tags: Mapped[list] = mapped_column(
        ARRAY(String), nullable=False, default=list, server_default="{}"
    )
    source: Mapped[TicketSource] = mapped_column(
        Enum(TicketSource, name="ticket_source"),
        nullable=False,
        default=TicketSource.web,
    )
    requester_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    assignee_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    metadata_: Mapped[dict] = mapped_column(
        "metadata", JSONB, nullable=False, default=dict, server_default="{}"
    )
    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    closed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Relationships
    comments: Mapped[list[TicketComment]] = relationship(
        "TicketComment", back_populates="ticket", cascade="all, delete-orphan"
    )
    activities: Mapped[list[TicketActivity]] = relationship(
        "TicketActivity", back_populates="ticket", cascade="all, delete-orphan"
    )


class TicketComment(UUIDMixin, TenantMixin, TimestampMixin, Base):
    """Ticket comment model."""

    __tablename__ = "ticket_comments"

    ticket_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("tickets.id", ondelete="CASCADE"),
        nullable=False,
    )
    author_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    is_internal: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    attachments: Mapped[list] = mapped_column(
        JSONB, nullable=False, default=list, server_default="[]"
    )

    # Relationships
    ticket: Mapped[Ticket] = relationship("Ticket", back_populates="comments")


class TicketActivity(UUIDMixin, TenantMixin, Base):
    """Ticket activity log model."""

    __tablename__ = "ticket_activities"

    ticket_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("tickets.id", ondelete="CASCADE"),
        nullable=False,
    )
    actor_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    action: Mapped[ActivityAction] = mapped_column(
        Enum(ActivityAction, name="activity_action"), nullable=False
    )
    old_value: Mapped[str | None] = mapped_column(String(500), nullable=True)
    new_value: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # Relationships
    ticket: Mapped[Ticket] = relationship("Ticket", back_populates="activities")
