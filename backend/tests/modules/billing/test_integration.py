import pytest
from fastapi.testclient import TestClient
from datetime import datetime, timedelta

from app.main import app
from app.modules.tenants.models import Tenant
from app.modules.auth.models import User


@pytest.mark.asyncio
async def test_create_subscription_flow(client: TestClient, test_tenant, test_user_admin, mock_stripe):
    """Test full subscription creation flow"""
    # Login as admin
    login_response = client.post("/api/v1/auth/login", json={
        "email": "admin@test.com",
        "password": "password"
    })
    assert login_response.status_code == 200
    token = login_response.json()["access_token"]
    
    # Create subscription
    response = client.post(
        "/api/v1/billing/subscription",
        json={"price_id": "price_pro"},
        headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 200
    assert "stripe_subscription_id" in response.json()
    
    # Verify subscription in database
    async with async_session_maker() as session:
        subscription = await session.get(Subscription, test_tenant.id)
        assert subscription is not None
        assert subscription.plan == "pro"


@pytest.mark.asyncio
async def test_billing_portal_flow(client: TestClient, test_tenant, test_user_admin, test_subscription, mock_stripe):
    """Test billing portal access flow"""
    # Login as admin
    login_response = client.post("/api/v1/auth/login", json={
        "email": "admin@test.com",
        "password": "password"
    })
    assert login_response.status_code == 200
    token = login_response.json()["access_token"]
    
    # Get portal URL
    response = client.post(
        "/api/v1/billing/portal-session",
        headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 200
    assert "url" in response.json()
    assert response.json()["url"].startswith("https://billing.stripe.com")


@pytest.mark.asyncio
async def test_webhook_flow(client: TestClient, test_tenant, test_subscription, mock_stripe):
    """Test webhook handling flow"""
    # Simulate webhook event
    event = {
        "type": "customer.subscription.updated",
        "data": {
            "object": {
                "id": test_subscription.stripe_subscription_id,
                "status": "active",
                "current_period_start": int(datetime.now().timestamp()),
                "current_period_end": int((datetime.now() + timedelta(days=30)).timestamp()),
                "cancel_at_period_end": False,
                "metadata": {"tenant_id": str(test_tenant.id)}
            }
        }
    }
    
    response = client.post(
        "/api/v1/billing/webhook",
        json=event,
        headers={"Stripe-Signature": "test_sig"}
    )
    assert response.status_code == 200
    assert response.json()["success"] is True
    
    # Verify subscription was updated
    async with async_session_maker() as session:
        subscription = await session.get(Subscription, test_tenant.id)
        assert subscription.status == "active"