from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from typing import Optional

from app.database import get_db
from app.modules.tenants.models import Tenant
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import User
from app.modules.billing.service import BillingService
from app.modules.billing.schemas import SubscriptionCreate, PortalSessionResponse

router = APIRouter(prefix="/billing", tags=["billing"])


@router.post("/subscription", response_model=SubscriptionCreate)
async def create_subscription(
    price_id: str,
    current_user: User = Depends(get_current_user),
    billing_service: BillingService = Depends()
):
    """
    Create a new subscription for the tenant
    """
    if not current_user.tenant:
        raise HTTPException(status_code=400, detail="User has no tenant")
    
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Only admins can manage subscriptions")
    
    return await billing_service.create_subscription(current_user.tenant, price_id)


@router.post("/webhook")
async def stripe_webhook(
    request: Request,
    billing_service: BillingService = Depends()
):
    """
    Handle Stripe webhook events
    """
    payload = await request.body()
    sig_header = request.headers.get("stripe-signature")
    
    try:
        success = await billing_service.handle_webhook(payload, sig_header)
        return JSONResponse(content={"success": success})
    except HTTPException as e:
        return JSONResponse(
            status_code=e.status_code,
            content={"error": e.detail}
        )


@router.post("/portal-session", response_model=PortalSessionResponse)
async def create_portal_session(
    current_user: User = Depends(get_current_user),
    billing_service: BillingService = Depends()
):
    """
    Create a Stripe customer portal session
    Returns URL to redirect the user to
    """
    if not current_user.tenant:
        raise HTTPException(status_code=400, detail="User has no tenant")
    
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Only admins can manage billing")
    
    portal_url = await billing_service.create_portal_session(current_user.tenant)
    return {"url": portal_url}
