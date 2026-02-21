import pytest
from unittest.mock import AsyncMock
from datetime import datetime, timedelta

from app.database import async_session_maker
from app.modules.tenants.models import Tenant
from app.modules.billing.models import Subscription, Invoice, UsageRecord


@pytest.fixture
def mock_stripe():
    """Mock Stripe API calls"""
    with patch("stripe.Customer.create") as mock_customer, \
         patch("stripe.Subscription.create") as mock_sub, \
         patch("stripe.Webhook.construct_event") as mock_webhook, \
         patch("stripe.billing_portal.Session.create") as mock_portal:
        
        mock_customer.return_value = {"id": "cus_test123"}
        mock_sub.return_value = {
            "id": "sub_test123",
            "status": "active",
            "current_period_start": int(datetime.now().timestamp()),
            "current_period_end": int((datetime.now() + timedelta(days=30)).timestamp()),
            "plan": {"product": "pro"}
        }
        mock_webhook.return_value = {"type": "customer.subscription.updated", "data": {"object": {
            "id": "sub_test123",
            "status": "active",
            "current_period_start": int(datetime.now().timestamp()),
            "current_period_end": int((datetime.now() + timedelta(days=30)).timestamp()),
            "cancel_at_period_end": False,
            "metadata": {"tenant_id": "00000000-0000-0000-0000-000000000001"}
        }}}
        mock_portal.return_value = {"url": "https://billing.stripe.com/session_123"}
        
        yield {"customer": mock_customer, "subscription": mock_sub, "webhook": mock_webhook, "portal": mock_portal}


@pytest.fixture
async def test_tenant(db_session):
    """Test tenant fixture"""
    tenant = Tenant(
        id="00000000-0000-0000-0000-000000000001",
        name="Test Tenant",
        stripe_customer_id="cus_test123"
    )
    db_session.add(tenant)
    await db_session.commit()
    return tenant


@pytest.fixture
async def test_subscription(db_session, test_tenant):
    """Test subscription fixture"""
    subscription = Subscription(
        id="00000000-0000-0000-0000-000000000002",
        tenant_id=test_tenant.id,
        stripe_customer_id=test_tenant.stripe_customer_id,
        stripe_subscription_id="sub_test123",
        plan="pro",
        status="active"
    )
    db_session.add(subscription)
    await db_session.commit()
    return subscription


@pytest.fixture
async def test_invoice(db_session, test_subscription):
    """Test invoice fixture"""
    invoice = Invoice(
        id="00000000-0000-0000-0000-000000000003",
        tenant_id=test_subscription.tenant_id,
        subscription_id=test_subscription.id,
        stripe_invoice_id="in_test123",
        amount_cents=999,
        currency="usd",
        status="paid",
        period_start=datetime.now(),
        period_end=datetime.now() + timedelta(days=30)
    )
    db_session.add(invoice)
    await db_session.commit()
    return invoice