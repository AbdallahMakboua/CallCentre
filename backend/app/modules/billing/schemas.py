from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel


class SubscriptionBase(BaseModel):
    id: UUID
    tenant_id: UUID
    stripe_customer_id: str
    stripe_subscription_id: Optional[str] = None
    plan: str
    status: str
    current_period_start: Optional[datetime] = None
    current_period_end: Optional[datetime] = None
    cancel_at_period_end: bool = False

    class Config:
        from_attributes = True


class SubscriptionCreate(SubscriptionBase):
    client_secret: Optional[str] = None


class InvoiceBase(BaseModel):
    id: UUID
    tenant_id: UUID
    subscription_id: UUID
    stripe_invoice_id: str
    amount_cents: int
    currency: str
    status: str
    invoice_url: Optional[str] = None
    invoice_pdf: Optional[str] = None
    period_start: datetime
    period_end: datetime
    paid_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class UsageRecordBase(BaseModel):
    id: UUID
    tenant_id: UUID
    period_start: datetime
    period_end: datetime
    tickets_created: int
    ai_conversations: int
    kb_articles: int
    storage_bytes: int
    active_users: int
    api_calls: int

    class Config:
        from_attributes = True


class PortalSessionResponse(BaseModel):
    url: str
