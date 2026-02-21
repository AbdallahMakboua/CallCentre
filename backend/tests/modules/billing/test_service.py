import pytest
from unittest.mock import AsyncMock, patch
from fastapi import HTTPException
from datetime import datetime

from app.modules.billing.service import BillingService
from app.modules.tenants.models import Tenant


@pytest.mark.asyncio
@patch("stripe.Customer.create")
async def test_create_customer(mock_create, db_session):
    """Test creating a Stripe customer"""
    mock_create.return_value = {"id": "cus_test123"}
    
    tenant = Tenant(id="00000000-0000-0000-0000-000000000001", name="Test Tenant")
    service = BillingService(db_session)
    
    customer_id = await service.create_customer(tenant, "test@example.com")
    
    assert customer_id == "cus_test123"
    mock_create.assert_called_once_with(
        email="test@example.com",
        name="Test Tenant",
        metadata={"tenant_id": str(tenant.id)}
    )


@pytest.mark.asyncio
@patch("stripe.Subscription.create")
async def test_create_subscription(mock_sub, db_session):
    """Test creating a subscription"""
    mock_sub.return_value = {
        "id": "sub_test123",
        "status": "active",
        "current_period_start": 1234567890,
        "current_period_end": 1234567890 + 2592000,  # 30 days
        "plan": {"product": "pro"}
    }
    
    tenant = Tenant(
        id="00000000-0000-0000-0000-000000000001",
        name="Test Tenant",
        stripe_customer_id="cus_test123"
    )
    service = BillingService(db_session)
    
    subscription = await service.create_subscription(tenant, "price_pro")
    
    assert subscription.stripe_subscription_id == "sub_test123"
    assert subscription.plan == "pro"
    assert subscription.status == "active"


@pytest.mark.asyncio
@patch("stripe.Webhook.construct_event")
async def test_handle_webhook(mock_webhook, db_session):
    """Test handling webhook events"""
    mock_webhook.return_value = {"type": "customer.subscription.updated", "data": {"object": {
        "id": "sub_test123",
        "status": "active",
        "current_period_start": 1234567890,
        "current_period_end": 1234567890 + 2592000,
        "cancel_at_period_end": False,
        "metadata": {"tenant_id": "00000000-0000-0000-0000-000000000001"}
    }}}
    
    service = BillingService(db_session)
    result = await service.handle_webhook(b"payload", "sig_header")
    
    assert result is True


@pytest.mark.asyncio
@patch("stripe.billing_portal.Session.create")
async def test_create_portal_session(mock_portal, db_session):
    """Test creating customer portal session"""
    mock_portal.return_value = {"url": "https://billing.stripe.com/session_123"}
    
    tenant = Tenant(
        id="00000000-0000-0000-0000-000000000001",
        stripe_customer_id="cus_test123"
    )
    service = BillingService(db_session)
    
    url = await service.create_portal_session(tenant)
    
    assert url == "https://billing.stripe.com/session_123"