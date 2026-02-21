"""FastAPI application factory."""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.middleware.tenant import TenantMiddleware

app = FastAPI(
    title="IT ServiceDesk API",
    description="AI-Powered IT ServiceDesk SaaS",
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# ── Middleware (order matters: outermost first) ──────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(TenantMiddleware)

# ── Health endpoints ─────────────────────────────────────────────────────────


@app.get("/health", tags=["ops"])
async def health():
    return {"status": "ok", "version": "0.1.0"}


@app.get("/ready", tags=["ops"])
async def ready():
    """Kubernetes readiness probe."""
    return {"status": "ready"}


# ── API Routers ──────────────────────────────────────────────────────────────
# Routers are imported here; stub routers from modules are empty APIRouters
# that produce no routes until implemented in later tasks.

from app.modules.auth.router import router as auth_router  # noqa: E402
from app.modules.tenants.router import router as tenants_router  # noqa: E402
from app.modules.tickets.router import router as tickets_router  # noqa: E402
from app.modules.ai.router import router as ai_router  # noqa: E402
from app.modules.kb.router import router as kb_router  # noqa: E402
from app.modules.sla.router import router as sla_router  # noqa: E402
from app.modules.billing.router import router as billing_router  # noqa: E402
from app.modules.notifications.router import router as notifications_router  # noqa: E402
from app.modules.dashboard.router import router as dashboard_router  # noqa: E402

API_PREFIX = "/api/v1"

app.include_router(auth_router, prefix=API_PREFIX)
app.include_router(tenants_router, prefix=API_PREFIX)
app.include_router(tickets_router, prefix=API_PREFIX)
app.include_router(ai_router, prefix=API_PREFIX)
app.include_router(kb_router, prefix=API_PREFIX)
app.include_router(sla_router, prefix=API_PREFIX)
app.include_router(billing_router, prefix=API_PREFIX)
app.include_router(notifications_router, prefix=API_PREFIX)
app.include_router(dashboard_router, prefix=API_PREFIX)
