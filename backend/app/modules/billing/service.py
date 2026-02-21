import stripe
from fastapi import Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional

from app.database import get_db
from app.modules.billing.models import Subscription, Invoice, UsageRecord
from app.modules.tenants.models import Tenant
from app.config import settings


class BillingService:
    def __init__(self, db: AsyncSession = Depends(get_db)):
        self.db = db
        stripe.api_key = settings.stripe_secret_key

    async def create_customer(self, tenant: Tenant, email: str) -> str:
        """
        Create a Stripe customer for a tenant
        Returns Stripe customer ID
        """
        try:
            customer = stripe.Customer.create(
                email=email,
                name=tenant.name,
                metadata={"tenant_id": str(tenant.id)}
            )
            return customer.id
        except stripe.error.StripeError as e:
            raise HTTPException(status_code=400, detail=f"Stripe error: {str(e)}")

    async def create_subscription(self, tenant: Tenant, price_id: str) -> Subscription:
        """
        Create a subscription for a tenant
        """
        if not tenant.stripe_customer_id:
            raise HTTPException(status_code=400, detail="Tenant has no Stripe customer ID")
            
        try:
            subscription = stripe.Subscription.create(
                customer=tenant.stripe_customer_id,
                items=[{"price": price_id}],
                payment_behavior="default_incomplete",
                expand=["latest_invoice.payment_intent"]
            )
            
            # Save subscription to database
            db_subscription = Subscription(
                tenant_id=tenant.id,
                stripe_customer_id=tenant.stripe_customer_id,
                stripe_subscription_id=subscription.id,
                plan=price_id.split("_")[-1],  # Extract plan from price ID
                status=subscription.status,
                current_period_start=datetime.fromtimestamp(subscription.current_period_start),
                current_period_end=datetime.fromtimestamp(subscription.current_period_end)
            )
            self.db.add(db_subscription)
            await self.db.commit()
            await self.db.refresh(db_subscription)
            
            return db_subscription
        except stripe.error.StripeError as e:
            raise HTTPException(status_code=400, detail=f"Stripe error: {str(e)}")

    async def handle_webhook(self, payload: bytes, sig_header: str) -> bool:
        """
        Process Stripe webhook events
        """
        try:
            event = stripe.Webhook.construct_event(
                payload, sig_header, settings.stripe_webhook_secret
            )
        except ValueError as e:
            raise HTTPException(status_code=400, detail=f"Invalid payload: {str(e)}")
        except stripe.error.SignatureVerificationError as e:
            raise HTTPException(status_code=400, detail=f"Invalid signature: {str(e)}")

        # Handle specific event types
        if event["type"] == "customer.subscription.updated":
            await self._handle_subscription_updated(event)
        elif event["type"] == "invoice.paid":
            await self._handle_invoice_paid(event)
        elif event["type"] == "invoice.payment_failed":
            await self._handle_payment_failed(event)
        
        return True

    async def _handle_subscription_updated(self, event) -> None:
        """Handle subscription changes"""
        subscription = event["data"]["object"]
        tenant_id = subscription["metadata"].get("tenant_id")
        
        if not tenant_id:
            return
            
        # Update subscription in database
        db_subscription = await self.db.get(Subscription, tenant_id)
        if db_subscription:
            db_subscription.status = subscription["status"]
            db_subscription.plan = subscription["plan"]["product"]
            db_subscription.current_period_start = datetime.fromtimestamp(subscription["current_period_start"])
            db_subscription.current_period_end = datetime.fromtimestamp(subscription["current_period_end"])
            db_subscription.cancel_at_period_end = subscription["cancel_at_period_end"]
            
            await self.db.commit()

    async def _handle_invoice_paid(self, event) -> None:
        """Handle successful payments"""
        invoice = event["data"]["object"]
        tenant_id = invoice["metadata"].get("tenant_id")
        
        if not tenant_id:
            return
            
        # Record invoice in database
        db_invoice = Invoice(
            tenant_id=tenant_id,
            subscription_id=invoice["subscription"],
            stripe_invoice_id=invoice["id"],
            amount_cents=invoice["amount_paid"],
            currency=invoice["currency"],
            status="paid",
            invoice_url=invoice["hosted_invoice_url"],
            invoice_pdf=invoice["invoice_pdf"],
            period_start=datetime.fromtimestamp(invoice["period_start"]),
            period_end=datetime.fromtimestamp(invoice["period_end"]),
            paid_at=datetime.fromtimestamp(invoice["status_transitions"]["paid_at"])
        )
        self.db.add(db_invoice)
        await self.db.commit()

    async def _handle_payment_failed(self, event) -> None:
        """Handle failed payments"""
        invoice = event["data"]["object"]
        tenant_id = invoice["metadata"].get("tenant_id")
        
        if not tenant_id:
            return
            
        # Update subscription status
        db_subscription = await self.db.get(Subscription, tenant_id)
        if db_subscription:
            db_subscription.status = "past_due"
            await self.db.commit()

    async def create_portal_session(self, tenant: Tenant) -> str:
        """
        Create a Stripe customer portal session
        Returns portal URL
        """
        if not tenant.stripe_customer_id:
            raise HTTPException(status_code=400, detail="Tenant has no Stripe customer ID")
            
        try:
            session = stripe.billing_portal.Session.create(
                customer=tenant.stripe_customer_id,
                return_url=settings.stripe_return_url
            )
            return session.url
        except stripe.error.StripeError as e:
            raise HTTPException(status_code=400, detail=f"Stripe error: {str(e)}")
