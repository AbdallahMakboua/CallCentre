from fastapi import Request, HTTPException
from fastapi.responses import Response
from typing import Callable, Awaitable

from app.modules.tenants.models import Tenant


class FeatureGatingMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        # Skip middleware for certain paths
        if request.url.path.startswith("/api/v1/auth") or request.url.path.startswith("/api/v1/billing"):
            return await call_next(request)
            
        # Get tenant from request (set by auth middleware)
        tenant: Tenant = request.state.tenant
        
        # Check plan limits
        if tenant.plan == "free":
            # Free tier restrictions
            if request.url.path.startswith("/api/v1/ai"):
                raise HTTPException(
                    status_code=403,
                    detail="AI features require a paid plan"
                )
            elif request.url.path.startswith("/api/v1/kb"):
                # Limit KB articles for free tier
                if request.method == "POST" and tenant.kb_articles.count() >= 20:
                    raise HTTPException(
                        status_code=403,
                        detail="Free tier limited to 20 knowledge base articles"
                    )
        elif tenant.plan == "pro":
            # Pro tier restrictions
            if request.url.path.startswith("/api/v1/kb"):
                if request.method == "POST" and tenant.kb_articles.count() >= 500:
                    raise HTTPException(
                        status_code=403,
                        detail="Pro tier limited to 500 knowledge base articles"
                    )
        
        return await call_next(request)