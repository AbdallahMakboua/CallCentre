import pytest
from uuid import UUID
from datetime import datetime, timedelta

from app.modules.billing.models import Subscription, Invoice, UsageRecord


@pytest.mark.asyncio
async def test_subscription_model(db_session):
    """Test Subscription model"""
    subscription = Subscription(
        tenant_id=UUID("00000000-0000-0000-0000-000000000001"),
        stripe_customer_id="cus_test123",
        plan="pro",
        status="active"
    )
    db_session.add(subscription)
    await db_session.commit()
    
    assert subscription.id is not None
    assert subscription.stripe_customer_id == "cus_test123"
    assert subscription.plan == "pro"
    assert subscription.status == "active"


@pytest.mark.asyncio
async def test_invoice_model(db_session):
    """Test Invoice model"""
    invoice = Invoice(
        tenant_id=UUID("00000000-0000-0000-0000-000000000001"),
        subscription_id=UUID("00000000-0000-0000-0000-000000000002"),
        stripe_invoice_id="in_test123",
        amount_cents=999,
        currency="usd",
        status="paid",
        period_start=datetime.utcnow(),
        period_end=datetime.utcnow() + timedelta(days=30)
    )
    db_session.add(invoice)
    await db_session.commit()
    
    assert invoice.id is not None
    assert invoice.stripe_invoice_id == "in_test123"
    assert invoice.amount_cents == 999
    assert invoice.status == "paid"


@pytest.mark.asyncio
async def test_usage_record_model(db_session):
    """Test UsageRecord model"""
    usage = UsageRecord(
        tenant_id=UUID("00000000-0000-0000-0000-000000000001"),
        period_start=datetime.utcnow(),
        period_end=datetime.utcnow() + timedelta(days=30),
        tickets_created=100,
        ai_conversations=50,
        kb_articles=20,
        storage_bytes=1024 * 1024,
        active_users=5,
        api_calls=1000
    )
    db_session.add(usage)
    await db_session.commit()
    
    assert usage.id is not None
    assert usage.tickets_created == 100
    assert usage.ai_conversations == 50
    assert usage.storage_bytes == 1024 * 1024