from datetime import datetime
from typing import Optional, List
from uuid import UUID

from sqlalchemy import ForeignKey, String, Integer, Boolean, Numeric, JSON, Enum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, UUIDMixin, TimestampMixin


class Subscription(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "subscriptions"

    tenant_id: Mapped[UUID] = mapped_column(ForeignKey("tenants.id"), nullable=False)
    stripe_customer_id: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    stripe_subscription_id: Mapped[Optional[str]] = mapped_column(String(255), unique=True)
    plan: Mapped[str] = mapped_column(Enum("free", "pro", "enterprise", name="plan_tier"), nullable=False, default="free")
    status: Mapped[str] = mapped_column(
        Enum("active", "past_due", "cancelled", "trialing", "incomplete", "paused", name="subscription_status"),
        nullable=False,
        default="active"
    )
    current_period_start: Mapped[Optional[datetime]]
    current_period_end: Mapped[Optional[datetime]]
    cancel_at_period_end: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    trial_end: Mapped[Optional[datetime]]

    tenant: Mapped["Tenant"] = relationship(back_populates="subscription")
    invoices: Mapped[List["Invoice"]] = relationship(back_populates="subscription")


class Invoice(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "invoices"

    tenant_id: Mapped[UUID] = mapped_column(ForeignKey("tenants.id"), nullable=False)
    subscription_id: Mapped[UUID] = mapped_column(ForeignKey("subscriptions.id"), nullable=False)
    stripe_invoice_id: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    amount_cents: Mapped[int] = mapped_column(Integer, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="usd")
    status: Mapped[str] = mapped_column(
        Enum("draft", "open", "paid", "void", "uncollectible", name="invoice_status"),
        nullable=False
    )
    invoice_url: Mapped[Optional[str]] = mapped_column(String(500))
    invoice_pdf: Mapped[Optional[str]] = mapped_column(String(500))
    period_start: Mapped[datetime] = mapped_column(nullable=False)
    period_end: Mapped[datetime] = mapped_column(nullable=False)
    paid_at: Mapped[Optional[datetime]]

    subscription: Mapped["Subscription"] = relationship(back_populates="invoices")


class UsageRecord(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "usage_records"

    tenant_id: Mapped[UUID] = mapped_column(ForeignKey("tenants.id"), nullable=False)
    period_start: Mapped[datetime] = mapped_column(nullable=False)
    period_end: Mapped[datetime] = mapped_column(nullable=False)
    tickets_created: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    ai_conversations: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    kb_articles: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    storage_bytes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    active_users: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    api_calls: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    tenant: Mapped["Tenant"] = relationship(back_populates="usage_records")
