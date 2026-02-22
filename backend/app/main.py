"""FastAPI application factory."""
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.middleware.tenant import TenantMiddleware

logger = logging.getLogger(__name__)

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

API_PREFIX = "/api/v1"


def _safe_include_router(module_path: str, attr: str = "router", **kwargs):
    """Import and include a router, skipping if module has unresolved deps."""
    try:
        import importlib
        mod = importlib.import_module(module_path)
        router = getattr(mod, attr)
        app.include_router(router, prefix=API_PREFIX, **kwargs)
        logger.info("Loaded router: %s", module_path)
    except Exception as exc:
        logger.warning("Skipping router %s: %s", module_path, exc)


_safe_include_router("app.modules.auth.router")
_safe_include_router("app.modules.tenants.router")
_safe_include_router("app.modules.tickets.router")
_safe_include_router("app.modules.sla.router")
_safe_include_router("app.modules.notifications.router")
_safe_include_router("app.modules.dashboard.router")
_safe_include_router("app.modules.kb.router")
_safe_include_router("app.modules.ai.router")
_safe_include_router("app.modules.billing.router")
